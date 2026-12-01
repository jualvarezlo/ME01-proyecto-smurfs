"""Calificación bayesiana en línea: una creencia gaussiana N(μ, σ²) por cuenta.

Es la inferencia rápida que necesita el emparejador después de CADA partida. Usa el
mismo modelo que §18.1.2 (TrueSkill sin empates):

    Desempeño(c, g) ~ N(Habilidad(c), β²),   gana A ⇔ Σ_A Desempeño > Σ_B Desempeño

Tras observar el resultado, la posterior exacta ya no es gaussiana; se reemplaza por la
gaussiana con la misma media y varianza (filtrado de densidad supuesta, «ADF»):

    c² = 10β² + Σ σ²,   t = (Σ_ganador μ − Σ_perdedor μ) / c
    v(t) = φ(t)/Φ(t),   w(t) = v(t) (v(t) + t)
    ganador: μ += σ²/c · v      perdedor: μ −= σ²/c · v      todos: σ² ← σ² (1 − σ²/c² · w)

Con calibración, cada duelo de línea es una observación lineal-gaussiana más
(ver estadisticas.py) y se incorpora con una actualización de Kalman exacta sobre las
dos cuentas del duelo.

La creencia vive en la CUENTA: este sistema no sabe que dos cuentas pueden ser de la
misma persona. Eso lo agrega `identidad.py`.
"""

from __future__ import annotations

import math
import sqlite3
from pathlib import Path

from .estadisticas import Calibracion, calibrar, duelos_de_partida

RAIZ_2PI = math.sqrt(2 * math.pi)


def _v_w(t: float) -> tuple[float, float]:
    cdf = 0.5 * math.erfc(-t / math.sqrt(2))
    pdf = math.exp(-0.5 * t * t) / RAIZ_2PI
    if cdf < 1e-300:  # cola extrema: v(t) ≈ −t
        v = -t
    else:
        v = pdf / cdf
    return v, v * (v + t)


class Bayesiano:
    def __init__(self, mu0: float = 1500.0, sigma0: float = 350.0, beta: float = 200.0,
                 tau: float = 5.0, calibracion: Calibracion | None = None,
                 guardar_historial: bool = False, nombre: str | None = None) -> None:
        self.mu0, self.var0, self.beta, self.tau2 = mu0, sigma0 ** 2, beta, tau ** 2
        self.calibracion = calibracion
        self.mu: dict[str, float] = {}
        self.var: dict[str, float] = {}
        self.historial: list[tuple] | None = [] if guardar_historial else None
        self.nombre = nombre or ("bayes+est" if calibracion else "bayes")

    def estimar(self, cuenta: str) -> float:
        return self.mu.get(cuenta, self.mu0)

    def varianza(self, cuenta: str) -> float:
        return self.var.get(cuenta, self.var0)

    def prob_gana_a(self, equipo_a, equipo_b) -> float:
        a, b = list(equipo_a), list(equipo_b)
        dif = sum(map(self.estimar, a)) - sum(map(self.estimar, b))
        c = math.sqrt((len(a) + len(b)) * self.beta ** 2 + sum(map(self.varianza, a + b)))
        return 0.5 * math.erfc(-dif / c / math.sqrt(2))

    def actualizar(self, equipo_a, equipo_b, gana_a, filas=None, partida: str = "") -> None:
        a, b = list(equipo_a), list(equipo_b)
        for x in a + b:  # deriva: la habilidad puede cambiar un poco entre partidas
            self.mu.setdefault(x, self.mu0)
            self.var[x] = self.varianza(x) + self.tau2

        ganador, perdedor = (a, b) if gana_a else (b, a)
        c2 = (len(a) + len(b)) * self.beta ** 2 + sum(self.var[x] for x in a + b)
        c = math.sqrt(c2)
        t = (sum(self.mu[x] for x in ganador) - sum(self.mu[x] for x in perdedor)) / c
        v, w = _v_w(t)
        for equipo, signo in ((ganador, 1.0), (perdedor, -1.0)):
            for x in equipo:
                s2 = self.var[x]
                self.mu[x] += signo * s2 / c * v
                self.var[x] = s2 * max(1e-3, 1.0 - s2 / c2 * w)

        if self.calibracion and filas:
            duracion = filas[0].get("duracion_s", 1800)
            for d in duelos_de_partida(partida, filas, duracion):
                self._observar_duelo(d)

        if self.historial is not None:
            self.historial.append((partida, a, b, gana_a, filas))

    def _observar_duelo(self, duelo) -> None:
        obs = self.calibracion.observacion(duelo)
        if obs is None:
            return
        indice, p = obs
        i, j = duelo.cuenta_i, duelo.cuenta_j
        h = p.b / self.beta
        y = indice - p.a0 - p.c * duelo.w
        s_total = h * h * (self.var[i] + self.var[j]) + p.s * p.s
        innovacion = y - h * (self.mu[i] - self.mu[j])
        for x, hx in ((i, h), (j, -h)):
            ganancia = self.var[x] * hx / s_total
            self.mu[x] += ganancia * innovacion
            self.var[x] -= ganancia * hx * self.var[x]


def filas_por_partida(bd: sqlite3.Connection, excluir_remakes: bool = True):
    """Recorre una base (real o simulada) en orden cronológico: (partida, filas)."""
    bd.row_factory = sqlite3.Row
    partidas = bd.execute(
        "SELECT id, duracion_s FROM partidas " + ("WHERE remake = 0 " if excluir_remakes else "")
        + "ORDER BY inicio_ms, id").fetchall()
    filas: dict[str, list[dict]] = {}
    for f in bd.execute("SELECT * FROM participantes"):
        filas.setdefault(f["partida"], []).append(dict(f))
    for p in partidas:
        fs = filas.get(p["id"], [])
        if len(fs) != 10:
            continue
        for f in fs:
            f["duracion_s"] = p["duracion_s"]
        yield p["id"], fs
    bd.row_factory = None


def recalificar(ruta: Path, sistema) -> None:
    """Pasa todas las partidas de una base por un sistema de calificación, en orden."""
    bd = sqlite3.connect(ruta)
    for pid, filas in filas_por_partida(bd):
        a = [f["cuenta"] for f in filas if f["equipo"] == 100]
        b = [f["cuenta"] for f in filas if f["equipo"] == 200]
        gana_a = bool(next(f["gano"] for f in filas if f["equipo"] == 100))
        sistema.actualizar(a, b, gana_a, filas, partida=pid)
    bd.close()


def calibrar_bd(ruta: Path, beta: float = 200.0, **kw) -> Calibracion:
    """Calibra el modelo de los duelos con una base: primero califica solo con resultados,
    luego ajusta, por rol, la relación entre diferencias de estadísticas y de calificación."""
    sistema = Bayesiano(beta=beta)
    recalificar(ruta, sistema)
    bd = sqlite3.connect(ruta)
    duelos = [d for pid, filas in filas_por_partida(bd)
              for d in duelos_de_partida(pid, filas, filas[0]["duracion_s"])]
    bd.close()
    return calibrar(duelos, sistema.mu, beta, **kw)
