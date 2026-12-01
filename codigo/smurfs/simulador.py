"""Corre el mundo: cola → emparejador → partida → sistema de calificación, ronda a ronda.

La salida es una base SQLite con las MISMAS tablas que la de datos reales (`partidas`,
`participantes`), así que la inferencia lee igual una que otra. Además guarda lo que solo
el simulador sabe:

    verdad_cuentas   dueño, habilidad real y si es secundaria
    verdad_partidas  P(gana A) real y según el sistema, para medir la calidad del emparejamiento
    calificaciones   calificación de cada cuenta justo antes de cada partida
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from . import datos
from .calificacion import Sistema
from .emparejamiento import Emparejador
from .mundo import Config, Mundo

ESQUEMA_VERDAD = """
CREATE TABLE IF NOT EXISTS verdad_cuentas (
    cuenta      TEXT PRIMARY KEY,
    persona     INTEGER,
    habilidad   REAL,
    secundaria  INTEGER,
    creada_dia  INTEGER
);
CREATE TABLE IF NOT EXISTS verdad_partidas (
    partida         TEXT PRIMARY KEY,
    dia             INTEGER,
    prob_a_real     REAL,
    prob_a_sistema  REAL,
    hay_smurf       INTEGER
);
CREATE TABLE IF NOT EXISTS calificaciones (
    partida   TEXT,
    cuenta    TEXT,
    antes     REAL,
    PRIMARY KEY (partida, cuenta)
);
CREATE TABLE IF NOT EXISTS config (clave TEXT PRIMARY KEY, valor TEXT);
"""

MS_DIA = 86_400_000


def simular(config: Config, sistema: Sistema, salida: Path, progreso: bool = True) -> Path:
    salida.parent.mkdir(parents=True, exist_ok=True)
    if salida.exists():
        salida.unlink()
    bd = datos.conectar(salida)
    bd.executescript(ESQUEMA_VERDAD)
    bd.executemany("INSERT INTO config VALUES (?, ?)",
                   [(k, str(v)) for k, v in vars(config).items()] + [("sistema", sistema.nombre)])

    mundo = Mundo(config)
    emparejador = Emparejador(sistema)
    n_partida = 0

    for dia in range(config.dias):
        if dia == config.dia_smurfs:
            mundo.abrir_smurfs(dia)
        for ronda in range(config.rondas_por_dia):
            for cuenta, rol in mundo.quienes_juegan(dia, ronda, emparejador.ocupadas()):
                emparejador.encolar(cuenta.id, rol)
            for roles_a, roles_b in emparejador.emparejar():
                n_partida += 1
                pid = f"SIM_{n_partida:06d}"
                equipo_a = {r: mundo.cuentas[c] for r, c in roles_a.items()}
                equipo_b = {r: mundo.cuentas[c] for r, c in roles_b.items()}
                ids_a, ids_b = list(roles_a.values()), list(roles_b.values())

                prob_sistema = sistema.prob_gana_a(ids_a, ids_b)
                prob_real = mundo.prob_real_gana_a(equipo_a, equipo_b)
                bd.executemany("INSERT INTO calificaciones VALUES (?, ?, ?)",
                               [(pid, c, sistema.estimar(c)) for c in ids_a + ids_b])

                resultado = mundo.jugar(equipo_a, equipo_b)
                for f in resultado["filas"]:
                    f["duracion_s"] = resultado["duracion_s"]
                sistema.actualizar(ids_a, ids_b, resultado["gana_a"], resultado["filas"], partida=pid)

                inicio = dia * MS_DIA + ronda * (MS_DIA // config.rondas_por_dia)
                bd.execute("INSERT INTO partidas VALUES (?, ?, ?, ?, ?, ?)",
                           (pid, inicio, resultado["duracion_s"], 420, "sim", 0))
                bd.executemany(
                    "INSERT INTO participantes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [(pid, f["cuenta"], f["equipo"], f["gano"], f["rol"], f["campeon"],
                      f["nivel_cuenta"], f["asesinatos"], f["muertes"], f["asistencias"],
                      f["oro"], f["cs"], f["vision"], f["dano"]) for f in resultado["filas"]],
                )
                hay_smurf = any(ct.secundaria for ct in (*equipo_a.values(), *equipo_b.values()))
                bd.execute("INSERT INTO verdad_partidas VALUES (?, ?, ?, ?, ?)",
                           (pid, dia, prob_real, prob_sistema, int(hay_smurf)))
                for ct in (*equipo_a.values(), *equipo_b.values()):
                    ct.subir_nivel()
        if hasattr(sistema, "fin_de_dia"):
            sistema.fin_de_dia(dia)
        if progreso and (dia + 1) % 10 == 0:
            print(f"  día {dia + 1}/{config.dias}: {n_partida} partidas")

    bd.executemany(
        "INSERT INTO verdad_cuentas VALUES (?, ?, ?, ?, ?)",
        [(ct.id, ct.persona.id, ct.persona.habilidad, int(ct.secundaria), ct.creada_dia)
         for ct in mundo.cuentas.values()],
    )
    bd.commit()
    bd.close()
    return salida


def leer_config(bd: sqlite3.Connection) -> dict[str, str]:
    return dict(bd.execute("SELECT clave, valor FROM config"))
