"""Sistemas de calificación que alimentan al emparejador.

Todos ven solo CUENTAS y resultados, nunca la habilidad real ni el dueño. La interfaz es
mínima para que el emparejador y el simulador no sepan cuál están usando:

    estimar(cuenta) -> float        calificación actual (más alto = mejor)
    actualizar(equipo_a, equipo_b, gana_a, filas)
    prob_gana_a(equipo_a, equipo_b) -> float

Aquí está la línea base (Elo por equipos). La calificación bayesiana va en otro módulo.
"""

from __future__ import annotations

from typing import Iterable, Protocol


class Sistema(Protocol):
    nombre: str

    def estimar(self, cuenta: str) -> float: ...

    def prob_gana_a(self, equipo_a: Iterable[str], equipo_b: Iterable[str]) -> float: ...

    def actualizar(self, equipo_a: list[str], equipo_b: list[str], gana_a: bool,
                   filas: list[dict] | None = None, partida: str = "") -> None: ...


class Elo:
    """Elo por equipos: se compara el promedio de cada equipo y todos reciben el mismo cambio.

    `k_provisional` se usa en las primeras `partidas_provisionales` de una cuenta (como las
    partidas de clasificación): una contramedida simple contra smurfs que sirve de contraste.
    """

    def __init__(self, inicial: float = 1500.0, k: float = 32.0,
                 k_provisional: float | None = None, partidas_provisionales: int = 10) -> None:
        self.inicial = inicial
        self.k = k
        self.k_provisional = k_provisional if k_provisional is not None else k
        self.partidas_provisionales = partidas_provisionales
        self.calificacion: dict[str, float] = {}
        self.partidas: dict[str, int] = {}
        self.nombre = "elo" if self.k_provisional == k else f"elo-k{int(self.k_provisional)}"

    def estimar(self, cuenta: str) -> float:
        return self.calificacion.get(cuenta, self.inicial)

    def _promedio(self, equipo: Iterable[str]) -> float:
        equipo = list(equipo)
        return sum(self.estimar(c) for c in equipo) / len(equipo)

    def prob_gana_a(self, equipo_a, equipo_b) -> float:
        return 1.0 / (1.0 + 10 ** ((self._promedio(equipo_b) - self._promedio(equipo_a)) / 400.0))

    def actualizar(self, equipo_a, equipo_b, gana_a, filas=None, partida="") -> None:
        esperado = self.prob_gana_a(equipo_a, equipo_b)
        resultado = 1.0 if gana_a else 0.0
        for equipo, signo in ((equipo_a, 1.0), (equipo_b, -1.0)):
            for c in equipo:
                n = self.partidas.get(c, 0)
                k = self.k_provisional if n < self.partidas_provisionales else self.k
                self.calificacion[c] = self.estimar(c) + signo * k * (resultado - esperado)
                self.partidas[c] = n + 1
