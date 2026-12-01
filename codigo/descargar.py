#!/usr/bin/env python3
"""Descarga partidas clasificatorias reales alrededor de una cuenta semilla.

Recorrido en anchura: las últimas N partidas de la semilla, luego las de las cuentas con
que se cruzó, y así hasta llegar a --max-partidas. Idempotente: lo ya descargado no
vuelve a pedirse. Solo baja la partida, no el timeline (el modelo no lo usa, y así cada
partida cuesta una solicitud y no dos).

    python3 descargar.py "Nombre#TAG" --por-cuenta 20 --max-partidas 300
    python3 descargar.py --importar ~/personal-projects/lol-coach/data/matches
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import deque
from pathlib import Path

from smurfs import datos
from smurfs.riot import COLA_CLASIFICATORIA, ClienteRiot, ErrorRiot, cargar_clave


def recorrer(cliente: ClienteRiot, semilla: str, por_cuenta: int, max_partidas: int,
             con_rangos: bool, rangos_min_partidas: int = 2) -> None:
    datos.CRUDOS.mkdir(parents=True, exist_ok=True)
    conexion = datos.conectar()
    sal = datos.sal()

    print(f"Resolviendo {semilla} en {cliente.region}…")
    puuid_semilla = cliente.puuid(semilla)
    print(f"  cuenta semilla: {datos.anonimizar(puuid_semilla, sal)}")

    frontera = deque([puuid_semilla])
    vistas_cuentas = {puuid_semilla}
    nuevas = 0
    total = 0

    while frontera and total < max_partidas:
        puuid = frontera.popleft()
        for id_ in cliente.ids_partidas(puuid, COLA_CLASIFICATORIA, por_cuenta):
            if total >= max_partidas:
                break
            ruta = datos.CRUDOS / f"{id_}.json"
            if ruta.exists():
                partida = json.loads(ruta.read_text(encoding="utf-8"))
            else:
                partida = cliente.partida(id_)
                ruta.write_text(json.dumps(partida), encoding="utf-8")
                nuevas += 1
            datos.ingerir(conexion, partida, sal)
            total += 1
            for otro in partida["metadata"]["participants"]:
                if otro not in vistas_cuentas:
                    vistas_cuentas.add(otro)
                    frontera.append(otro)
            if total % 25 == 0:
                conexion.commit()
                print(f"  …{total} partidas ({nuevas} nuevas), {len(vistas_cuentas)} cuentas vistas")
    conexion.commit()

    if con_rangos:
        # Una solicitud por cuenta: solo las que aparecen en varias partidas, que son las
        # únicas que se pueden calificar (las demás costarían casi una hora sin aportar).
        veces = dict(conexion.execute("SELECT cuenta, count(*) FROM participantes GROUP BY cuenta"))
        # Las ya consultadas (con rango o sin él) no se vuelven a pedir.
        consultadas = {c for (c,) in conexion.execute("SELECT DISTINCT cuenta FROM rangos")}
        elegibles = [p for p in vistas_cuentas
                     if veces.get(datos.anonimizar(p, sal), 0) >= rangos_min_partidas
                     and datos.anonimizar(p, sal) not in consultadas]
        print(f"Consultando rangos públicos (League-V4) de {len(elegibles)} cuentas "
              f"con ≥ {rangos_min_partidas} partidas (≈ {len(elegibles) * 4 / 3 / 60:.0f} min)…")
        hoy = time.strftime("%Y-%m-%d")
        for n, puuid in enumerate(elegibles, 1):
            cuenta = datos.anonimizar(puuid, sal)
            entradas = cliente.rangos(puuid)
            for r in entradas:
                conexion.execute(
                    "INSERT OR REPLACE INTO rangos VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (cuenta, r["queueType"], r["tier"], r["rank"], r["leaguePoints"],
                     r["wins"], r["losses"], hoy),
                )
            if not entradas:  # sin rango: se marca para no volver a consultarla
                conexion.execute("INSERT OR REPLACE INTO rangos VALUES (?, 'SIN_RANGO', NULL, NULL, NULL, NULL, NULL, ?)",
                                 (cuenta, hoy))
            if n % 50 == 0:
                conexion.commit()
                print(f"  …{n}/{len(elegibles)}")
        conexion.commit()

    print(f"\nListo: {total} partidas ({nuevas} descargadas ahora) en {datos.BD}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("semilla", nargs="?", help='Riot ID de la cuenta semilla, "Nombre#TAG"')
    p.add_argument("--por-cuenta", type=int, default=20, help="partidas recientes por cuenta (20)")
    p.add_argument("--max-partidas", type=int, default=300, help="tope total de partidas (300)")
    p.add_argument("--region", default="americas", help="ruta regional de Match-V5 (americas)")
    p.add_argument("--plataforma", default="la1", help="plataforma de League-V4 (la1 = LAN)")
    p.add_argument("--rangos", action="store_true",
                   help="consultar el rango público de cada cuenta vista (1 solicitud por cuenta)")
    p.add_argument("--rangos-min-partidas", type=int, default=2,
                   help="con --rangos, solo cuentas con al menos estas partidas (2)")
    p.add_argument("--importar", type=Path, metavar="DIR",
                   help="en vez de descargar, ingerir los JSON Match-V5 de un directorio")
    a = p.parse_args()

    try:
        if a.importar:
            nuevas, repetidas = datos.ingerir_directorio(datos.conectar(), a.importar.expanduser())
            print(f"Importadas {nuevas} partidas ({repetidas} ya estaban) en {datos.BD}")
            return 0
        if not a.semilla:
            p.error("falta la cuenta semilla (o use --importar)")
        cliente = ClienteRiot(cargar_clave(), a.region, a.plataforma)
        recorrer(cliente, a.semilla, a.por_cuenta, a.max_partidas, a.rangos, a.rangos_min_partidas)
        return 0
    except ErrorRiot as e:
        print(f"\n✖ {e}\n", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
