"""Base de datos SQLite de partidas reales, anonimizada.

Portado del esquema de lol-coach (scripts/db.mjs), recortado a lo que usa el modelo:
quién jugó con quién, quién ganó y qué tan bien jugó cada cuenta. No se guardan Riot
IDs ni puuids: cada cuenta se identifica con un hash salado. Los JSON crudos (que sí
traen nombres) quedan en datos/crudos/, fuera de git.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from pathlib import Path

from .riot import DATOS

BD = DATOS / "partidas.db"
CRUDOS = DATOS / "crudos" / "partidas"
SAL = DATOS / "sal.txt"

# Partidas más cortas que esto son «remakes» y no dicen nada de la habilidad.
SEGUNDOS_REMAKE = 300

ESQUEMA = """
CREATE TABLE IF NOT EXISTS partidas (
    id          TEXT PRIMARY KEY,
    inicio_ms   INTEGER,
    duracion_s  INTEGER,
    cola        INTEGER,
    parche      TEXT,
    remake      INTEGER
);
CREATE TABLE IF NOT EXISTS participantes (
    partida      TEXT REFERENCES partidas(id),
    cuenta       TEXT,      -- hash salado del puuid
    equipo       INTEGER,   -- 100 o 200
    gano         INTEGER,
    rol          TEXT,      -- TOP, JUNGLE, MIDDLE, BOTTOM, UTILITY
    campeon      TEXT,
    nivel_cuenta INTEGER,   -- summonerLevel: bajo + buen desempeño = señal de smurf
    asesinatos   INTEGER,
    muertes      INTEGER,
    asistencias  INTEGER,
    oro          INTEGER,
    cs           INTEGER,   -- súbditos + monstruos neutrales
    vision       INTEGER,
    dano         INTEGER,   -- daño a campeones
    PRIMARY KEY (partida, cuenta)
);
CREATE TABLE IF NOT EXISTS rangos (
    cuenta      TEXT,
    cola        TEXT,
    tier        TEXT,
    division    TEXT,
    lp          INTEGER,
    victorias   INTEGER,
    derrotas    INTEGER,
    consultado  TEXT,
    PRIMARY KEY (cuenta, cola)
);
CREATE INDEX IF NOT EXISTS participantes_cuenta ON participantes(cuenta);
"""


def sal() -> str:
    if not SAL.exists():
        SAL.parent.mkdir(parents=True, exist_ok=True)
        SAL.write_text(secrets.token_hex(16))
    return SAL.read_text().strip()


def anonimizar(puuid: str, sal_: str | None = None) -> str:
    return hashlib.sha256(((sal_ or sal()) + puuid).encode()).hexdigest()[:12]


def conectar(ruta: Path = BD) -> sqlite3.Connection:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    # Si otro proceso está escribiendo, esperar hasta 60 s en vez de fallar con «database is locked».
    conexion = sqlite3.connect(ruta, timeout=60)
    conexion.executescript(ESQUEMA)
    return conexion


def duracion_segundos(info: dict) -> int:
    """Match-V5 reportó gameDuration en ms durante parte de 2021; hoy viene en segundos."""
    d = info.get("gameDuration", 0)
    return round(d / 1000) if d > 10_000 else d


def parche(info: dict) -> str:
    return ".".join(info.get("gameVersion", "?").split(".")[:2])


def ingerir(conexion: sqlite3.Connection, partida: dict, sal_: str | None = None) -> bool:
    """Inserta una partida Match-V5. Devuelve False si ya estaba."""
    sal_ = sal_ or sal()
    id_ = partida["metadata"]["matchId"]
    if conexion.execute("SELECT 1 FROM partidas WHERE id = ?", (id_,)).fetchone():
        return False
    info = partida["info"]
    dur = duracion_segundos(info)
    conexion.execute(
        "INSERT INTO partidas VALUES (?, ?, ?, ?, ?, ?)",
        (id_, info.get("gameStartTimestamp"), dur, info.get("queueId"), parche(info),
         int(dur < SEGUNDOS_REMAKE)),
    )
    for p in info["participants"]:
        conexion.execute(
            "INSERT INTO participantes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                id_, anonimizar(p["puuid"], sal_), p["teamId"], int(p["win"]),
                p.get("teamPosition") or p.get("individualPosition"), p.get("championName"),
                p.get("summonerLevel"), p.get("kills"), p.get("deaths"), p.get("assists"),
                p.get("goldEarned"),
                p.get("totalMinionsKilled", 0) + p.get("neutralMinionsKilled", 0),
                p.get("visionScore"), p.get("totalDamageDealtToChampions"),
            ),
        )
    return True


def ingerir_directorio(conexion: sqlite3.Connection, directorio: Path) -> tuple[int, int]:
    """Ingiere todos los JSON Match-V5 de un directorio (ignora timelines)."""
    nuevas = repetidas = 0
    sal_ = sal()
    for archivo in sorted(directorio.glob("*.json")):
        if archivo.name.endswith(".timeline.json"):
            continue
        if ingerir(conexion, json.loads(archivo.read_text(encoding="utf-8")), sal_):
            nuevas += 1
        else:
            repetidas += 1
    conexion.commit()
    return nuevas, repetidas
