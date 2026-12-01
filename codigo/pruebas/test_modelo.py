"""El modelo de universo abierto en un mundo diminuto, con el motor genérico.

Seis cuentas. «nueva» es de nivel 32 y juega los mismos campeones que «main_fuerte»;
«otra» también es de nivel bajo pero juega campeones distintos. El modelo debería
vincular «nueva» con «main_fuerte» y no con nadie más, y subir su habilidad estimada.
"""

import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smurfs import modelo, ppl  # noqa: E402


def evidencia(con_campeones=True):
    cuentas = ["main_fuerte", "main_a", "main_b", "main_c", "nueva", "otra"]
    nivel = {"main_fuerte": 400, "main_a": 300, "main_b": 250, "main_c": 500, "nueva": 32, "otra": 35}
    rng = random.Random(0)
    partidas = []
    # main_fuerte gana casi siempre; «nueva» también, contra rivales comunes.
    for _ in range(8):
        partidas.append((["main_fuerte"], [rng.choice(["main_a", "main_b", "main_c"])], True))
        partidas.append((["nueva"], [rng.choice(["main_a", "main_b", "main_c"])], True))
        partidas.append((["otra"], [rng.choice(["main_a", "main_b"])], rng.random() < 0.5))
    campeones = {}
    if con_campeones:
        campeones = {
            "main_fuerte": {"Ahri": 9, "Zed": 6, "Fizz": 5},
            "nueva": {"Ahri": 4, "Zed": 3, "Fizz": 1},
            "main_a": {"Garen": 7, "Darius": 5},
            "main_b": {"Lux": 6, "Morgana": 6},
            "main_c": {"Thresh": 8, "Leona": 4},
            "otra": {"Jinx": 4, "Caitlyn": 4},
        }
    return modelo.Evidencia(cuentas, nivel, partidas, campeones, n_campeones=170)


def posterior(ev, semilla, n=12_000):
    r = ppl.metropolis_hastings(modelo.programa(ev), n, random.Random(semilla),
                                quemado=3_000, adelgazar=5, paso_continuo=120.0)
    return r


class PruebasModelo(unittest.TestCase):
    def test_vincula_smurf_con_su_dueno(self):
        r = posterior(evidencia(), 1)
        p_mismo = sum(s["dueno"]["nueva"] == "main_fuerte" for s in r.muestras) / len(r.muestras)
        p_otra = sum(s["dueno"]["otra"] != "otra" for s in r.muestras) / len(r.muestras)
        self.assertGreater(p_mismo, 0.8)
        self.assertLess(p_otra, 0.3)

    def test_sin_campeones_no_hay_vinculo_claro(self):
        # Solo con resultados, «nueva» se parece a un jugador fuerte, pero no hay con qué
        # atarla a main_fuerte en particular.
        r = posterior(evidencia(con_campeones=False), 2)
        p_mismo = sum(s["dueno"]["nueva"] == "main_fuerte" for s in r.muestras) / len(r.muestras)
        self.assertLess(p_mismo, 0.6)

    def test_habilidad_de_la_cuenta_nueva_sube(self):
        r = posterior(evidencia(), 3)
        media = sum(s["habilidad"]["nueva"] for s in r.muestras) / len(r.muestras)
        self.assertGreater(media, 1500 + 350)

    def test_log_phi_continua_en_la_cola(self):
        # La pendiente ahí es ≈ 30, así que se comparan puntos a 1e-9 de cada lado.
        self.assertAlmostEqual(modelo.log_phi(-30 + 1e-9), modelo.log_phi(-30 - 1e-9), delta=1e-4)
        self.assertLess(modelo.log_phi(-60), modelo.log_phi(-40))  # sin -inf ni NaN
        self.assertAlmostEqual(modelo.log_phi(0.0), -0.6931471805599453)


if __name__ == "__main__":
    unittest.main()
