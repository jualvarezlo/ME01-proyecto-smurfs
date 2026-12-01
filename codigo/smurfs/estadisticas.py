"""Evidencia individual: el duelo de cada jugador contra su rival de línea.

Lección de lol-coach: casi todas las estadísticas se mueven con el resultado (el equipo
que gana junta más oro, más asesinatos, más daño), y el único punto de comparación
honesto es el rival de línea. Por eso la observación es la DIFERENCIA de estadísticas
contra el rival del mismo rol, y el modelo separa lo que explica el resultado de lo
que explica la habilidad:

    x_k = f_k(jugador del equipo 100) − f_k(su rival del equipo 200)
    índice I = Σ a_k x_k                         (una sola observación por línea)
    I ~ N(A₀ + B · (s_i − s_j)/β + C · w, S²)    w = +1 si ganó el equipo 100, −1 si no

Los coeficientes se calibran por rol con mínimos cuadrados, usando como (s_i − s_j) la
diferencia de calificaciones de una pasada previa que solo mira resultados. Esa
diferencia tiene error, así que B sale atenuado (sesgo hacia cero): la evidencia de las
estadísticas queda subestimada, no inflada.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from .mundo import ROLES

NOMBRES = ("oro/min", "cs/min", "daño/min", "visión/min", "kda")


def rasgos(fila: dict, duracion_s: float) -> list[float]:
    m = max(1.0, duracion_s / 60.0)
    kda = (fila["asesinatos"] + fila["asistencias"] + 1) / (fila["muertes"] + 1)
    return [
        math.log1p(fila["oro"] / m),
        math.log1p(fila["cs"] / m),
        math.log1p(fila["dano"] / m),
        math.log1p(fila["vision"] / m),
        math.log(kda),
    ]


@dataclass
class Duelo:
    partida: str
    rol: str
    cuenta_i: str        # equipo 100
    cuenta_j: str        # equipo 200
    x: list[float]       # diferencia de rasgos i − j
    w: float             # +1 si ganó el equipo 100


def duelos_de_partida(partida: str, filas: list[dict], duracion_s: float) -> list[Duelo]:
    por_lado = {(f["equipo"], f["rol"]): f for f in filas}
    duelos = []
    for rol in ROLES:
        i, j = por_lado.get((100, rol)), por_lado.get((200, rol))
        if i is None or j is None:
            continue
        ri, rj = rasgos(i, duracion_s), rasgos(j, duracion_s)
        duelos.append(Duelo(partida, rol, i["cuenta"], j["cuenta"],
                            [a - b for a, b in zip(ri, rj)], 1.0 if i["gano"] else -1.0))
    return duelos


# --- Mínimos cuadrados sin numpy ------------------------------------------------


def _resolver(a: list[list[float]], b: list[float]) -> list[float]:
    """Eliminación gaussiana con pivoteo parcial."""
    n = len(b)
    m = [fila[:] + [b[i]] for i, fila in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        m[col], m[piv] = m[piv], m[col]
        if abs(m[col][col]) < 1e-12:
            raise ValueError("sistema singular")
        for r in range(n):
            if r != col:
                f = m[r][col] / m[col][col]
                for k in range(col, n + 1):
                    m[r][k] -= f * m[col][k]
    return [m[i][n] / m[i][i] for i in range(n)]


def minimos_cuadrados(xs: list[list[float]], ys: list[float], cresta: float = 1e-6):
    """Devuelve (coeficientes, varianza residual)."""
    p = len(xs[0])
    xtx = [[sum(x[i] * x[j] for x in xs) + (cresta if i == j else 0.0) for j in range(p)] for i in range(p)]
    xty = [sum(x[i] * y for x, y in zip(xs, ys)) for i in range(p)]
    coef = _resolver(xtx, xty)
    res = [y - sum(c * v for c, v in zip(coef, x)) for x, y in zip(xs, ys)]
    var = sum(r * r for r in res) / max(1, len(ys) - p)
    return coef, var


@dataclass
class ParametrosRol:
    pesos: list[float]   # a_k
    a0: float
    b: float
    c: float
    s: float             # desviación residual del índice

    def indice(self, x: list[float]) -> float:
        return sum(a * v for a, v in zip(self.pesos, x))


class Calibracion:
    def __init__(self, por_rol: dict[str, ParametrosRol], beta: float) -> None:
        self.por_rol = por_rol
        self.beta = beta

    def observacion(self, duelo: Duelo):
        """(índice, parámetros del rol) o None si el rol no está calibrado."""
        p = self.por_rol.get(duelo.rol)
        return None if p is None else (p.indice(duelo.x), p)

    def guardar(self, ruta: Path) -> None:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps({"beta": self.beta, "por_rol": {r: vars(p) for r, p in self.por_rol.items()}},
                                   indent=2, ensure_ascii=False))

    @classmethod
    def cargar(cls, ruta: Path) -> "Calibracion":
        d = json.loads(ruta.read_text())
        return cls({r: ParametrosRol(**p) for r, p in d["por_rol"].items()}, d["beta"])


def calibrar(duelos: list[Duelo], calificacion: dict[str, float], beta: float,
             minimo: int = 200) -> Calibracion:
    """Ajusta, por rol, los pesos del índice y su modelo de observación."""
    por_rol: dict[str, ParametrosRol] = {}
    for rol in ROLES:
        filas = [d for d in duelos if d.rol == rol
                 and d.cuenta_i in calificacion and d.cuenta_j in calificacion]
        if len(filas) < minimo:
            continue
        reg = [[1.0, (calificacion[d.cuenta_i] - calificacion[d.cuenta_j]) / beta, d.w] for d in filas]
        pesos = []
        for k in range(len(NOMBRES)):
            coef, var = minimos_cuadrados(reg, [d.x[k] for d in filas])
            # Más habilidad no empeora ninguna de estas estadísticas: un peso negativo es
            # ruido de muestra pequeña (pasó con 123 duelos reales) y volteaba el índice.
            pesos.append(max(0.0, coef[1]) / var if var > 0 else 0.0)
        # Normalizar para que el índice quede en unidades legibles
        norma = math.sqrt(sum(p * p for p in pesos)) or 1.0
        pesos = [p / norma for p in pesos]
        indices = [sum(a * v for a, v in zip(pesos, d.x)) for d in filas]
        (a0, b, c), var = minimos_cuadrados(reg, indices)
        por_rol[rol] = ParametrosRol(pesos, a0, b, c, math.sqrt(var))
    return Calibracion(por_rol, beta)
