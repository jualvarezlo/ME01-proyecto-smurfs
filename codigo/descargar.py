#!/usr/bin/env python3
"""Descarga partidas clasificatorias reales a partir de cuentas semilla.

Recorrido en anchura: las últimas N partidas de las semillas, luego las de las cuentas
con que se cruzaron, y así hasta llegar a --max-partidas partidas distintas. Idempotente:
lo ya descargado no vuelve a pedirse. Solo baja la partida, no el timeline (el modelo no
lo usa, y así cada partida cuesta una solicitud y no dos).

Semillas: una cuenta («Nombre#TAG») o toda la escalera apex de un servidor (--apex).
Con una sola cuenta casi nadie se repite: sus rivales no vuelven a cruzarse. En la cima
de la escalera la población es chica y las mismas cuentas se enfrentan una y otra vez,
que es lo que necesita la calificación. La escalera además trae el LP de cada semilla,
así que su rango no cuesta solicitudes extra.

    python3 descargar.py "Nombre#TAG" --por-cuenta 20 --max-partidas 300
    python3 descargar.py --apex challenger grandmaster --plataforma na1 --bd datos/na1-apex.db \\
        --por-cuenta 10 --max-partidas 600 --rangos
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


def semillas_apex(cliente: ClienteRiot, conexion, sal: str, niveles: list[str]) -> list[str]:
    """puuids de la escalera apex, de mayor a menor LP. Guarda su rango de paso."""
    hoy = time.strftime("%Y-%m-%d")
    puuids = []
    for nivel in niveles:
        entradas = cliente.liga_apex(nivel)
        print(f"  {nivel}: {len(entradas)} cuentas en {cliente.plataforma}")
        for e in entradas:
            puuids.append(e["puuid"])
            conexion.execute("INSERT OR REPLACE INTO rangos VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             (datos.anonimizar(e["puuid"], sal), "RANKED_SOLO_5x5", e["tier"],
                              e.get("rank", "I"), e.get("leaguePoints", 0), e.get("wins"),
                              e.get("losses"), hoy))
    conexion.commit()
    return puuids


def recorrer(cliente: ClienteRiot, semilla: str | None, por_cuenta: int, max_partidas: int,
             con_rangos: bool, rangos_min_partidas: int = 2, apex: list[str] | None = None,
             bd: Path = datos.BD) -> None:
    datos.CRUDOS.mkdir(parents=True, exist_ok=True)
    conexion = datos.conectar(bd)
    sal = datos.sal()

    semillas = []
    if semilla:
        print(f"Resolviendo {semilla} en {cliente.region}…")
        semillas.append(cliente.puuid(semilla))
        print(f"  cuenta semilla: {datos.anonimizar(semillas[0], sal)}")
    if apex:
        print(f"Escalera apex de {cliente.plataforma}…")
        semillas += semillas_apex(cliente, conexion, sal, apex)

    frontera = deque(dict.fromkeys(semillas))
    vistas_cuentas = set(frontera)
    vistas_partidas: set[str] = set()
    nuevas = 0
    total = 0

    while frontera and total < max_partidas:
        puuid = frontera.popleft()
        for id_ in cliente.ids_partidas(puuid, COLA_CLASIFICATORIA, por_cuenta):
            if total >= max_partidas:
                break
            if id_ in vistas_partidas:
                continue  # ya llegó por otra cuenta: no cuenta dos veces contra el tope
            vistas_partidas.add(id_)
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

    print(f"\nListo: {total} partidas ({nuevas} descargadas ahora) en {bd}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("semilla", nargs="?", help='Riot ID de la cuenta semilla, "Nombre#TAG"')
    p.add_argument("--por-cuenta", type=int, default=20, help="partidas recientes por cuenta (20)")
    p.add_argument("--max-partidas", type=int, default=300, help="tope total de partidas (300)")
    p.add_argument("--plataforma", default="la1",
                   help="servidor: la1 (LAN), na1, kr, euw1… (la1). La ruta regional se deduce")
    p.add_argument("--region", default=None, help="ruta regional de Match-V5, si no se deduce bien")
    p.add_argument("--apex", nargs="+", choices=["challenger", "grandmaster", "master"],
                   help="sembrar con toda la escalera apex del servidor en vez de (o además de) una cuenta")
    p.add_argument("--bd", type=Path, default=datos.BD, help=f"base de salida ({datos.BD.name})")
    p.add_argument("--rangos", action="store_true",
                   help="consultar el rango público de cada cuenta vista (1 solicitud por cuenta)")
    p.add_argument("--rangos-min-partidas", type=int, default=2,
                   help="con --rangos, solo cuentas con al menos estas partidas (2)")
    p.add_argument("--importar", type=Path, metavar="DIR",
                   help="en vez de descargar, ingerir los JSON Match-V5 de un directorio")
    a = p.parse_args()

    try:
        if a.importar:
            nuevas, repetidas = datos.ingerir_directorio(datos.conectar(a.bd), a.importar.expanduser())
            print(f"Importadas {nuevas} partidas ({repetidas} ya estaban) en {a.bd}")
            return 0
        if not a.semilla and not a.apex:
            p.error("falta la cuenta semilla, --apex o --importar")
        cliente = ClienteRiot(cargar_clave(), a.region, a.plataforma)
        recorrer(cliente, a.semilla, a.por_cuenta, a.max_partidas, a.rangos, a.rangos_min_partidas,
                 a.apex, a.bd)
        return 0
    except ErrorRiot as e:
        print(f"\n✖ {e}\n", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
