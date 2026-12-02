"""El motor probabilístico contra respuestas exactas.

1. Ejemplo de §18.1.2 con dos jugadores y una partida: hay solución cerrada.
2. Un mundo abierto de juguete (número de personas desconocido, dueño de cada cuenta
   desconocido) pequeño como para enumerar todas las trazas.
"""

import itertools
import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smurfs import ppl  # noqa: E402


def dos_jugadores(m):
    # Habilidad(i) ~ N(0, 1); Desempeño(i, g) ~ N(Habilidad(i), 1); A ganó.
    a = m.sample("habilidad_a", ppl.Normal(0, 1))
    b = m.sample("habilidad_b", ppl.Normal(0, 1))
    pa = m.sample("desempeno_a", ppl.Normal(a, 1))
    pb = m.sample("desempeno_b", ppl.Normal(b, 1))
    m.factor(0.0 if pa > pb else ppl.MENOS_INF)
    return a - b


# Con σ = β = 1: D = a − b ~ N(0, 2), D + ruido ~ N(0, 4), correlación ρ = 1/√2.
EXACTA_P_A_MEJOR = 0.5 + math.asin(1 / math.sqrt(2)) / math.pi  # = 3/4
EXACTA_MEDIA_DIF = 2 / 2 * math.sqrt(2 / math.pi)              # ≈ 0.798

COLORES = 3
CUENTAS = 3
OBSERVADOS = [0, 0, 1]  # color visto en cada cuenta
ACIERTO = 0.9


def mundo_abierto(m):
    n = m.sample("personas", ppl.UniformeEntera(1, 4))
    color = [m.sample(("color", p), ppl.UniformeEntera(0, COLORES - 1)) for p in range(n)]
    duenos = []
    for c in range(CUENTAS):
        d = m.sample(("dueno", c), ppl.UniformeEntera(0, n - 1))
        duenos.append(d)
        pesos = [ACIERTO if k == color[d] else (1 - ACIERTO) / (COLORES - 1) for k in range(COLORES)]
        m.observe(ppl.Categorica(pesos), OBSERVADOS[c])
    return n


def posterior_exacta_personas():
    pesos = {}
    for n in range(1, 5):
        total = 0.0
        for color in itertools.product(range(COLORES), repeat=n):
            for duenos in itertools.product(range(n), repeat=CUENTAS):
                p = (1 / COLORES) ** n * (1 / n) ** CUENTAS
                for c, d in enumerate(duenos):
                    p *= ACIERTO if OBSERVADOS[c] == color[d] else (1 - ACIERTO) / (COLORES - 1)
                total += p
        pesos[n] = total / 4
    z = sum(pesos.values())
    return {n: w / z for n, w in pesos.items()}


class PruebasMotor(unittest.TestCase):
    def test_ponderacion_dos_jugadores(self):
        rng = random.Random(1)
        pares = ppl.ponderacion_por_verosimilitud(dos_jugadores, 40_000, rng)
        media = ppl.media_ponderada(pares)
        p_mejor = ppl.media_ponderada([(float(v > 0), lw) for v, lw in pares])
        self.assertAlmostEqual(media, EXACTA_MEDIA_DIF, delta=0.03)
        self.assertAlmostEqual(p_mejor, EXACTA_P_A_MEJOR, delta=0.015)

    def test_mh_dos_jugadores(self):
        rng = random.Random(2)
        # Propuestas desde la previa: mezcla rápida, tolerancia estrecha.
        r = ppl.metropolis_hastings(dos_jugadores, 30_000, rng, quemado=2_000, adelgazar=4)
        media = sum(r.muestras) / len(r.muestras)
        p_mejor = sum(v > 0 for v in r.muestras) / len(r.muestras)
        self.assertAlmostEqual(media, EXACTA_MEDIA_DIF, delta=0.04)
        self.assertAlmostEqual(p_mejor, EXACTA_P_A_MEJOR, delta=0.025)
        self.assertGreater(r.tasa_aceptacion, 0.2)

    def test_mh_caminata_dos_jugadores(self):
        # Caminata aleatoria: sin sesgo pero muy autocorrelacionada con la restricción dura,
        # así que se promedian varias cadenas independientes.
        medias = []
        for semilla in range(4):
            r = ppl.metropolis_hastings(dos_jugadores, 25_000, random.Random(10 + semilla),
                                        quemado=2_000, adelgazar=4, paso_continuo=0.8)
            medias.append(sum(r.muestras) / len(r.muestras))
        self.assertAlmostEqual(sum(medias) / len(medias), EXACTA_MEDIA_DIF, delta=0.04)

    def test_mh_universo_abierto(self):
        # El número de elecciones cambia con «personas»: prueba la corrección por dimensión.
        # Antes de corregir las propuestas irreversibles, P(n=1) salía 0,78 contra 0,12.
        exacta = posterior_exacta_personas()
        muestras = []
        for semilla in range(4):
            r = ppl.metropolis_hastings(mundo_abierto, 30_000, random.Random(20 + semilla),
                                        quemado=2_000, adelgazar=3)
            muestras += r.muestras
        estimada = ppl.frecuencias(muestras)
        for n in range(1, 5):
            self.assertAlmostEqual(estimada.get(n, 0.0), exacta[n], delta=0.025, msg=f"n={n}")

    def test_ponderacion_universo_abierto(self):
        exacta = posterior_exacta_personas()
        pares = ppl.ponderacion_por_verosimilitud(mundo_abierto, 60_000, random.Random(4))
        estimada = ppl.distribucion_ponderada(pares)
        for n in range(1, 5):
            self.assertAlmostEqual(estimada.get(n, 0.0), exacta[n], delta=0.025, msg=f"n={n}")

    def test_direccion_repetida(self):
        def malo(m):
            m.sample("x", ppl.Normal(0, 1))
            m.sample("x", ppl.Normal(0, 1))

        with self.assertRaises(ValueError):
            ppl.ejecutar(malo, random.Random(0))

    def test_densidades(self):
        self.assertAlmostEqual(math.exp(ppl.Normal(0, 1).log_p(0.0)), 1 / math.sqrt(2 * math.pi))
        self.assertAlmostEqual(sum(math.exp(ppl.Poisson(3.0).log_p(k)) for k in range(60)), 1.0)
        rng = random.Random(5)
        muestras = [ppl.Poisson(4.0).muestrear(rng) for _ in range(20_000)]
        self.assertAlmostEqual(sum(muestras) / len(muestras), 4.0, delta=0.06)

    def test_poisson_tasas_grandes(self):
        # Antes, con lam ≳ 745, exp(-lam) daba 0 y la inversión no terminaba nunca.
        rng = random.Random(9)
        for lam in (0.3, 29.0, 75.0, 2000.0):
            n = 4000
            xs = [ppl.muestrear_poisson(rng, lam) for _ in range(n)]
            media = sum(xs) / n
            var = sum((x - media) ** 2 for x in xs) / (n - 1)
            self.assertAlmostEqual(media, lam, delta=5 * math.sqrt(lam / n))
            self.assertAlmostEqual(var / lam, 1.0, delta=0.12)
        self.assertEqual(ppl.muestrear_poisson(rng, 0.0), 0)


if __name__ == "__main__":
    unittest.main()
