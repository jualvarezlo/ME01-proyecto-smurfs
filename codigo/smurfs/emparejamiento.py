"""Emparejador por roles: 10 jugadores, uno por rol en cada equipo, con calificaciones cercanas.

En cada ronda:

1. Se toma como ancla la entrada que más lleva esperando.
2. Se busca, para cada rol, a los 2 jugadores más cercanos a la calificación del ancla
   dentro de una ventana que se ensancha con la espera (como en los juegos reales:
   esperar más compra partidas menos parejas).
3. Con los 10 elegidos se prueban las 2⁵ = 32 maneras de repartir cada pareja de rol
   entre los dos equipos y se queda la que deja P(gana A) más cerca de 0,5 según el
   sistema de calificación.

Quien no consigue partida espera a la ronda siguiente; tras `espera_maxima` rondas sale
de la cola.
"""

from __future__ import annotations

import bisect
import itertools
from dataclasses import dataclass

from .calificacion import Sistema
from .mundo import ROLES


@dataclass
class Entrada:
    cuenta: str
    rol: str
    espera: int = 0


class Emparejador:
    def __init__(self, sistema: Sistema, ventana_base: float = 100.0,
                 ventana_por_ronda: float = 75.0, espera_maxima: int = 6) -> None:
        self.sistema = sistema
        self.ventana_base = ventana_base
        self.ventana_por_ronda = ventana_por_ronda
        self.espera_maxima = espera_maxima
        self.cola: list[Entrada] = []

    def ocupadas(self) -> set[str]:
        return {e.cuenta for e in self.cola}

    def encolar(self, cuenta: str, rol: str) -> None:
        self.cola.append(Entrada(cuenta, rol))

    def emparejar(self) -> list[tuple[dict[str, str], dict[str, str]]]:
        """Arma todas las partidas posibles. Devuelve [(rol→cuenta equipo A, rol→cuenta equipo B)]."""
        est = self.sistema.estimar
        partidas = []
        libres = sorted(self.cola, key=lambda e: -e.espera)
        usadas: set[int] = set()
        calif = {id(e): est(e.cuenta) for e in self.cola}
        # Por rol, entradas ordenadas por calificación: la búsqueda de vecinos es binaria.
        por_rol = {r: sorted((e for e in self.cola if e.rol == r), key=lambda e: calif[id(e)])
                   for r in ROLES}
        claves = {r: [calif[id(e)] for e in lista] for r, lista in por_rol.items()}

        def vecinas(rol, objetivo, ventana, cuantas, excluir):
            lista, ks = por_rol[rol], claves[rol]
            i = bisect.bisect_left(ks, objetivo)
            izq, der, halladas = i - 1, i, []
            while len(halladas) < cuantas and (izq >= 0 or der < len(lista)):
                d_izq = objetivo - ks[izq] if izq >= 0 else float("inf")
                d_der = ks[der] - objetivo if der < len(lista) else float("inf")
                if min(d_izq, d_der) > ventana:
                    break
                if d_izq <= d_der:
                    e, izq = lista[izq], izq - 1
                else:
                    e, der = lista[der], der + 1
                if id(e) not in usadas and e is not excluir:
                    halladas.append(e)
            return halladas

        for ancla in libres:
            if id(ancla) in usadas:
                continue
            objetivo = calif[id(ancla)]
            ventana = self.ventana_base + self.ventana_por_ronda * ancla.espera
            elegidas = {ancla.rol: [ancla]}
            completa = True
            for rol in ROLES:
                faltan = 2 - len(elegidas.get(rol, []))
                if faltan == 0:
                    continue
                candidatas = vecinas(rol, objetivo, ventana, faltan, ancla)
                if len(candidatas) < faltan:
                    completa = False
                    break
                elegidas.setdefault(rol, []).extend(candidatas)
            if not completa:
                continue
            for grupo in elegidas.values():
                usadas.update(id(e) for e in grupo)
            partidas.append(self._repartir({r: [e.cuenta for e in g] for r, g in elegidas.items()}))

        self.cola = [e for e in self.cola if id(e) not in usadas]
        for e in self.cola:
            e.espera += 1
        self.cola = [e for e in self.cola if e.espera <= self.espera_maxima]
        return partidas

    def _repartir(self, parejas: dict[str, list[str]]):
        mejor, mejor_gap = None, None
        for bits in itertools.product((0, 1), repeat=len(ROLES)):
            a = {r: parejas[r][b] for r, b in zip(ROLES, bits)}
            b_ = {r: parejas[r][1 - b] for r, b in zip(ROLES, bits)}
            gap = abs(self.sistema.prob_gana_a(a.values(), b_.values()) - 0.5)
            if mejor_gap is None or gap < mejor_gap:
                mejor, mejor_gap = (a, b_), gap
        return mejor
