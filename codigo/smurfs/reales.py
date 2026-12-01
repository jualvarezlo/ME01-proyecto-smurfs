"""Datos reales: el rango público como medida externa de habilidad.

En una descarga de partidas reales casi todas las cuentas aparecen una sola vez (cada
cuenta expandida trae 20 partidas, pero sus rivales casi nunca se repiten). Con eso, la
calificación que sale solo de resultados es la previa más un empujón por el único
resultado, y «diferencia de calificación» y «quién ganó» quedan casi colineales: la
calibración de los duelos no puede separar el efecto de la habilidad del de ganar (en
la primera prueba, el efecto de ganar salió NEGATIVO en tres roles).

El rango público (tier, división, LP) es una medida de la habilidad de cada cuenta que
no depende de esas partidas. Se convierte a la escala del modelo así:

    puntos = 400 · índice del tier + 100 · (división: IV=0 … I=3) + LP
             (Master en adelante no tiene divisiones: 400 · 7 + LP)
    habilidad ≈ 300 + puntos      →  Oro IV = 1500 (cerca de la mediana global)

Es un supuesto: un punto de liga ≈ un punto de habilidad. No se usa para evaluar, solo
como diferencia (s_i − s_j) en la calibración, donde una escala lineal distinta solo
reescala el coeficiente B.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .bayes import filas_por_partida
from .estadisticas import Calibracion, calibrar, duelos_de_partida

TIERS = ("IRON", "BRONZE", "SILVER", "GOLD", "PLATINUM", "EMERALD", "DIAMOND",
         "MASTER", "GRANDMASTER", "CHALLENGER")
DIVISIONES = {"IV": 0, "III": 1, "II": 2, "I": 3}


def puntos_de_liga(tier: str, division: str | None, lp: int) -> int:
    i = TIERS.index(tier)
    if i >= TIERS.index("MASTER"):
        return 400 * TIERS.index("MASTER") + lp
    return 400 * i + 100 * DIVISIONES[division] + lp


def habilidad_por_rango(bd: sqlite3.Connection, cola: str = "RANKED_SOLO_5x5") -> dict[str, float]:
    return {c: 300.0 + puntos_de_liga(t, d, lp) for c, t, d, lp in bd.execute(
        "SELECT cuenta, tier, division, lp FROM rangos WHERE cola = ? AND tier IS NOT NULL", (cola,))}


def calibrar_con_rangos(ruta: Path, beta: float = 200.0, minimo: int = 100) -> tuple[Calibracion, dict]:
    """Calibra los duelos usando el rango como habilidad. Devuelve también un resumen."""
    bd = sqlite3.connect(ruta)
    habilidad = habilidad_por_rango(bd)
    duelos = [d for pid, filas in filas_por_partida(bd)
              for d in duelos_de_partida(pid, filas, filas[0]["duracion_s"])]
    bd.close()
    usables = [d for d in duelos if d.cuenta_i in habilidad and d.cuenta_j in habilidad]
    cal = calibrar(usables, habilidad, beta, minimo=minimo)
    return cal, {"duelos": len(duelos), "duelos_con_ambos_rangos": len(usables),
                 "cuentas_con_rango": len(habilidad)}
