"""El modelo de universo abierto escrito en el lenguaje probabilístico de `ppl.py`.

Es la definición «de libro» del proyecto (§18.2 y §18.4) y corre con el motor genérico,
así que sirve para mundos pequeños y para validar los algoritmos especializados:

    para cada cuenta c (en orden):
        Secundaria(c) ~ Bernoulli(π(nivel(c)))           # cuentas de nivel bajo: más sospechosas
        si no es secundaria: c es la cuenta principal de una persona NUEVA
            Habilidad(persona) ~ N(μ, σ²)
        si es secundaria: Dueño(c) ~ Uniforme(personas)  # incertidumbre de identidad
    #Personas = #cuentas principales                     # número desconocido de objetos

    evidencia:
        cada partida:  P(gana A) = Φ((Σ_A Habilidad − Σ_B Habilidad) / (√10 β))
                       (el desempeño de cada jugador está integrado analíticamente)
        campeones:     las cuentas de una misma persona comparten un grupo de campeones
                       preferidos ~ Dirichlet(α); se integra (Dirichlet-multinomial)

Consultas típicas: P(Dueño(c) = Dueño(c')), P(Secundaria(c)), E[Habilidad(Dueño(c))].
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import ppl


@dataclass
class Evidencia:
    cuentas: list[str]
    nivel: dict[str, int]
    # (cuentas equipo A, cuentas equipo B, gana A)
    partidas: list[tuple[list[str], list[str], bool]]
    # cuenta → {campeón: veces}
    campeones: dict[str, dict[str, int]] = field(default_factory=dict)
    n_campeones: int = 170


@dataclass
class Previa:
    mu: float = 1500.0
    sigma: float = 350.0
    beta: float = 200.0
    pi_nivel_bajo: float = 0.30   # P(secundaria) si la cuenta tiene nivel < umbral
    pi_nivel_alto: float = 0.02
    umbral_nivel: int = 60
    alfa_campeones: float = 0.05  # α pequeño: cada persona juega pocos campeones


def log_phi(x: float) -> float:
    """log Φ(x), estable en las colas."""
    if x > -30:
        return math.log(0.5 * math.erfc(-x / math.sqrt(2)))
    # erfc se desborda a 0 cerca de x = −38: expansión asintótica de Mills con corrección
    x2 = x * x
    return -0.5 * x2 - math.log(-x) - 0.5 * math.log(2 * math.pi) + math.log1p(-1 / x2 + 3 / (x2 * x2))


def log_dirichlet_multinomial(conteos: dict[str, int], alfa: float, k: int) -> float:
    n = sum(conteos.values())
    return (math.lgamma(k * alfa) - math.lgamma(k * alfa + n)
            + sum(math.lgamma(alfa + c) - math.lgamma(alfa) for c in conteos.values()))


def programa(ev: Evidencia, previa: Previa = Previa()):
    """Devuelve el programa generativo condicionado en la evidencia."""

    def modelo(m):
        personas: list[str] = []          # cuenta principal de cada persona
        dueno: dict[str, str] = {}        # cuenta → cuenta principal de su persona
        habilidad: dict[str, float] = {}  # cuenta principal → habilidad

        for c in ev.cuentas:
            pi = previa.pi_nivel_bajo if ev.nivel[c] < previa.umbral_nivel else previa.pi_nivel_alto
            secundaria = bool(personas) and m.sample(("secundaria", c), ppl.Bernoulli(pi))
            if secundaria:
                # La dirección incluye cuántas personas hay: si ese número cambia, la elección
                # es otra variable (evita reutilizar un índice que dejó de existir).
                i = m.sample(("dueno", c, len(personas)), ppl.UniformeEntera(0, len(personas) - 1))
                dueno[c] = personas[i]
            else:
                personas.append(c)
                dueno[c] = c
                habilidad[c] = m.sample(("habilidad", c), ppl.Normal(previa.mu, previa.sigma))

        escala = math.sqrt(10) * previa.beta
        for a, b, gana_a in ev.partidas:
            dif = (sum(habilidad[dueno[c]] for c in a) - sum(habilidad[dueno[c]] for c in b)) / escala
            m.factor(log_phi(dif if gana_a else -dif))

        if ev.campeones:
            por_persona: dict[str, dict[str, int]] = {}
            for c, conteos in ev.campeones.items():
                acumulado = por_persona.setdefault(dueno[c], {})
                for campeon, n in conteos.items():
                    acumulado[campeon] = acumulado.get(campeon, 0) + n
            for conteos in por_persona.values():
                m.factor(log_dirichlet_multinomial(conteos, previa.alfa_campeones, ev.n_campeones))

        return {"dueno": dueno, "habilidad": {c: habilidad[dueno[c]] for c in ev.cuentas},
                "personas": len(personas)}

    return modelo
