"""Un lenguaje de programación probabilística mínimo, embebido en Python (AIMA §18.4).

Un modelo es una función de Python que recibe un contexto `m` y llama:

    m.sample(direccion, distribucion)   elige un valor aleatorio con nombre
    m.observe(distribucion, valor)      condiciona: suma log p(valor) a la verosimilitud
    m.factor(log_peso)                  condiciona con un peso arbitrario

Cada ejecución deja una **traza**: el conjunto de elecciones aleatorias que hizo, cada una
con su dirección. Como en §18.4.2, el modelo define una distribución sobre trazas, y el
número de elecciones puede cambiar de una ejecución a otra (universo abierto: el número
de personas, y por tanto de variables, no está fijo).

Inferencia, sin librerías externas:

- `ponderacion_por_verosimilitud`: muestreo de importancia con la previa como propuesta.
- `metropolis_hastings`: MCMC sobre trazas de un sitio a la vez («lightweight MH»,
  Wingate, Stuhlmüller y Goodman, 2011). Cambia un valor, vuelve a correr el programa
  reutilizando el resto y acepta o rechaza con la corrección por el cambio de dimensión.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any, Callable, Hashable

LOG_RAIZ_2PI = 0.5 * math.log(2 * math.pi)
MENOS_INF = float("-inf")


# --- Distribuciones -------------------------------------------------------------


class Distribucion:
    continua = False

    def muestrear(self, rng: random.Random) -> Any:
        raise NotImplementedError

    def log_p(self, x: Any) -> float:
        raise NotImplementedError


@dataclass(frozen=True)
class Normal(Distribucion):
    mu: float
    sigma: float
    continua = True

    def muestrear(self, rng):
        return rng.gauss(self.mu, self.sigma)

    def log_p(self, x):
        if not isinstance(x, (int, float)):
            return MENOS_INF
        z = (x - self.mu) / self.sigma
        return -0.5 * z * z - math.log(self.sigma) - LOG_RAIZ_2PI


@dataclass(frozen=True)
class Bernoulli(Distribucion):
    p: float

    def muestrear(self, rng):
        return rng.random() < self.p

    def log_p(self, x):
        if x is True:
            return math.log(self.p) if self.p > 0 else MENOS_INF
        if x is False:
            return math.log1p(-self.p) if self.p < 1 else MENOS_INF
        return MENOS_INF


class Categorica(Distribucion):
    """Valores con pesos (no hace falta normalizarlos)."""

    def __init__(self, pesos, valores=None):
        total = float(sum(pesos))
        self.probs = [w / total for w in pesos]
        self.valores = list(valores) if valores is not None else list(range(len(pesos)))
        self._indice = {v: i for i, v in enumerate(self.valores)}

    def muestrear(self, rng):
        return rng.choices(self.valores, weights=self.probs)[0]

    def log_p(self, x):
        i = self._indice.get(x)
        if i is None or self.probs[i] == 0:
            return MENOS_INF
        return math.log(self.probs[i])

    def __repr__(self):
        return f"Categorica({self.probs}, {self.valores})"


@dataclass(frozen=True)
class UniformeEntera(Distribucion):
    """Enteros de a a b, ambos incluidos."""
    a: int
    b: int

    def muestrear(self, rng):
        return rng.randint(self.a, self.b)

    def log_p(self, x):
        if isinstance(x, int) and not isinstance(x, bool) and self.a <= x <= self.b:
            return -math.log(self.b - self.a + 1)
        return MENOS_INF


POISSON_TRAMO = 30.0


def muestrear_poisson(rng, lam: float) -> int:
    """Muestra exacta de Poisson(lam) por inversión secuencial, para cualquier lam.

    La inversión arranca en exp(-lam), que se vuelve 0 en coma flotante para lam grande
    (≈ 745) y deja el bucle girando para siempre. Como la suma de Poissons independientes
    es Poisson, lam se parte en tramos de a lo sumo 30, donde exp(-30) ≈ 1e-13 es exacto.
    El corte con p == 0 cubre el caso en que el redondeo deja la acumulada apenas bajo u.
    """
    total = 0
    while lam > 0:
        tramo = min(lam, POISSON_TRAMO)
        lam -= tramo
        k, p = 0, math.exp(-tramo)
        acumulada, u = p, rng.random()
        while u > acumulada and p > 0:
            k += 1
            p *= tramo / k
            acumulada += p
        total += k
    return total


@dataclass(frozen=True)
class Poisson(Distribucion):
    lam: float

    def muestrear(self, rng):
        return muestrear_poisson(rng, self.lam)

    def log_p(self, x):
        if not isinstance(x, int) or isinstance(x, bool) or x < 0:
            return MENOS_INF
        return x * math.log(self.lam) - self.lam - math.lgamma(x + 1)


@dataclass(frozen=True)
class Gamma(Distribucion):
    forma: float
    escala: float
    continua = True

    def muestrear(self, rng):
        return rng.gammavariate(self.forma, self.escala)

    def log_p(self, x):
        if not isinstance(x, (int, float)) or x <= 0:
            return MENOS_INF
        k, t = self.forma, self.escala
        return (k - 1) * math.log(x) - x / t - math.lgamma(k) - k * math.log(t)


# --- Trazas ---------------------------------------------------------------------


@dataclass
class Eleccion:
    valor: Any
    log_p: float
    dist: Distribucion


@dataclass
class Traza:
    elecciones: dict[Hashable, Eleccion]
    log_verosimilitud: float
    retorno: Any
    frescas: set = field(default_factory=set)  # direcciones muestreadas de nuevo en esta corrida
    irreversible: bool = False

    @property
    def log_previa(self) -> float:
        return sum(e.log_p for e in self.elecciones.values())

    @property
    def log_conjunta(self) -> float:
        return self.log_previa + self.log_verosimilitud

    def __getitem__(self, direccion):
        return self.elecciones[direccion].valor


class _Contexto:
    def __init__(self, rng, anterior: Traza | None = None, forzado: tuple | None = None):
        self.rng = rng
        self.anterior = anterior.elecciones if anterior else {}
        self.forzado = forzado
        self.elecciones: dict[Hashable, Eleccion] = {}
        self.frescas: set = set()
        self.log_ver = 0.0
        # Una dirección que ya existía con un valor que ahora es imposible (p. ej. el dueño
        # de una cuenta apuntaba a una persona que dejó de existir) no se puede reutilizar.
        # Remuestrearla haría la propuesta irreversible: el movimiento contrario reutilizaría
        # el valor nuevo y nunca regeneraría el viejo. MH rechaza esas propuestas.
        self.irreversible = False

    def sample(self, direccion: Hashable, dist: Distribucion):
        if direccion in self.elecciones:
            raise ValueError(f"dirección repetida en la traza: {direccion!r}")
        if self.forzado is not None and direccion == self.forzado[0]:
            valor = self.forzado[1]
            lp = dist.log_p(valor)
        else:
            previa = self.anterior.get(direccion)
            lp = dist.log_p(previa.valor) if previa is not None else MENOS_INF
            if previa is not None and lp > MENOS_INF:
                valor = previa.valor
            else:
                if previa is not None:
                    self.irreversible = True
                valor = dist.muestrear(self.rng)
                lp = dist.log_p(valor)
                self.frescas.add(direccion)
        self.elecciones[direccion] = Eleccion(valor, lp, dist)
        return valor

    def observe(self, dist: Distribucion, valor) -> None:
        self.log_ver += dist.log_p(valor)

    def factor(self, log_peso: float) -> None:
        self.log_ver += log_peso


Programa = Callable[[_Contexto], Any]


def ejecutar(programa: Programa, rng: random.Random, anterior: Traza | None = None,
             forzado: tuple | None = None) -> Traza:
    m = _Contexto(rng, anterior, forzado)
    retorno = programa(m)
    return Traza(m.elecciones, m.log_ver, retorno, m.frescas, m.irreversible)


# --- Inferencia -----------------------------------------------------------------


def ponderacion_por_verosimilitud(programa: Programa, n: int, rng: random.Random,
                                  consulta: Callable[[Traza], Any] = lambda t: t.retorno):
    """Devuelve [(valor de la consulta, log peso)] con n muestras de la previa."""
    return [(consulta(t), t.log_verosimilitud) for t in (ejecutar(programa, rng) for _ in range(n))]


@dataclass
class ResultadoMH:
    muestras: list
    aceptadas: int
    propuestas: int

    @property
    def tasa_aceptacion(self) -> float:
        return self.aceptadas / max(1, self.propuestas)


def metropolis_hastings(programa: Programa, n: int, rng: random.Random,
                        consulta: Callable[[Traza], Any] = lambda t: t.retorno,
                        quemado: int = 0, adelgazar: int = 1, paso_continuo: float | None = None,
                        inicial: Traza | None = None) -> ResultadoMH:
    """MH de un sitio sobre trazas.

    En cada paso se elige una dirección al azar de la traza actual y se propone un valor
    nuevo: de su distribución previa o, si `paso_continuo` está dado y la variable es
    continua, una caminata aleatoria simétrica alrededor del valor actual. El resto del
    programa se vuelve a ejecutar reutilizando los valores que sigan siendo válidos.

    log α = log p(T') − log p(T) + log|T| − log|T'|
            + [log q(sitio ← viejo) + Σ log p(desechadas)] − [log q(sitio ← nuevo) + Σ log p(frescas)]
    """
    actual = inicial
    while actual is None or actual.log_conjunta == MENOS_INF:
        actual = ejecutar(programa, rng)
    muestras, aceptadas, propuestas = [], 0, 0

    for paso in range(quemado + n * adelgazar):
        direccion = rng.choice(list(actual.elecciones))
        sitio = actual.elecciones[direccion]
        if paso_continuo is not None and sitio.dist.continua:
            nuevo = sitio.valor + rng.gauss(0.0, paso_continuo)
            log_q_ida = log_q_vuelta = 0.0  # simétrica
        else:
            nuevo = sitio.dist.muestrear(rng)
            log_q_ida, log_q_vuelta = sitio.dist.log_p(nuevo), sitio.log_p

        propuesta = ejecutar(programa, rng, anterior=actual, forzado=(direccion, nuevo))
        propuestas += 1
        if not propuesta.irreversible and propuesta.log_conjunta > MENOS_INF:
            frescas = sum(propuesta.elecciones[d].log_p for d in propuesta.frescas)
            desechadas = sum(e.log_p for d, e in actual.elecciones.items()
                             if d not in propuesta.elecciones)
            log_alfa = (propuesta.log_conjunta - actual.log_conjunta
                        + math.log(len(actual.elecciones)) - math.log(len(propuesta.elecciones))
                        + log_q_vuelta + desechadas - log_q_ida - frescas)
            if log_alfa >= 0 or rng.random() < math.exp(log_alfa):
                actual = propuesta
                aceptadas += 1
        if paso >= quemado and (paso - quemado) % adelgazar == 0:
            muestras.append(consulta(actual))

    return ResultadoMH(muestras, aceptadas, propuestas)


# --- Resúmenes ------------------------------------------------------------------


def normalizar_log_pesos(log_pesos: list[float]) -> list[float]:
    maximo = max(log_pesos)
    if maximo == MENOS_INF:
        raise ValueError("todas las muestras tienen peso cero: la evidencia es imposible bajo la previa")
    w = [math.exp(lw - maximo) for lw in log_pesos]
    total = sum(w)
    return [x / total for x in w]


def media_ponderada(pares: list[tuple[float, float]]) -> float:
    pesos = normalizar_log_pesos([lw for _, lw in pares])
    return sum(v * w for (v, _), w in zip(pares, pesos))


def distribucion_ponderada(pares: list[tuple[Any, float]]) -> dict:
    pesos = normalizar_log_pesos([lw for _, lw in pares])
    dist: dict = {}
    for (v, _), w in zip(pares, pesos):
        dist[v] = dist.get(v, 0.0) + w
    return dist


def frecuencias(muestras: list) -> dict:
    dist: dict = {}
    for v in muestras:
        dist[v] = dist.get(v, 0) + 1
    return {v: c / len(muestras) for v, c in dist.items()}


def tamano_efectivo(log_pesos: list[float]) -> float:
    """Tamaño efectivo de muestra de la ponderación por verosimilitud (Kish)."""
    w = normalizar_log_pesos(log_pesos)
    return 1.0 / sum(x * x for x in w)
