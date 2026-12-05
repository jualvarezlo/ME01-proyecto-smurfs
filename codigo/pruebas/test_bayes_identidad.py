"""Calificación bayesiana en línea, calibración de duelos e inferencia de identidad."""

import math
import random
import sqlite3
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smurfs import estadisticas  # noqa: E402
from smurfs.bayes import Bayesiano, calibrar_bd, recalificar  # noqa: E402
from smurfs.identidad import BayesianoConIdentidad, MuestreadorIdentidad, datos_de_bd  # noqa: E402
from smurfs.metricas import auc, evaluar_identidad  # noqa: E402
from smurfs.mundo import Config  # noqa: E402
from smurfs.simulador import simular  # noqa: E402


class PruebasMinimosCuadrados(unittest.TestCase):
    def test_recupera_coeficientes(self):
        rng = random.Random(0)
        xs = [[1.0, rng.gauss(0, 1), rng.choice((-1.0, 1.0))] for _ in range(4000)]
        ys = [0.1 + 0.5 * u + 0.3 * w + rng.gauss(0, 0.2) for _, u, w in xs]
        coef, var = estadisticas.minimos_cuadrados(xs, ys)
        for c, v in zip(coef, (0.1, 0.5, 0.3)):
            self.assertAlmostEqual(c, v, delta=0.02)
        self.assertAlmostEqual(math.sqrt(var), 0.2, delta=0.01)


class PruebasBayesiano(unittest.TestCase):
    def test_ganador_sube_perdedor_baja_varianza_baja(self):
        b = Bayesiano(tau=0.0)
        a, c = [f"a{i}" for i in range(5)], [f"b{i}" for i in range(5)]
        b.actualizar(a, c, True)
        self.assertGreater(b.estimar("a0"), 1500)
        self.assertLess(b.estimar("b0"), 1500)
        self.assertAlmostEqual(b.estimar("a0") - 1500, 1500 - b.estimar("b0"))
        self.assertLess(b.varianza("a0"), 350 ** 2)

    def test_sorpresa_mueve_mas(self):
        b1, b2 = Bayesiano(tau=0.0), Bayesiano(tau=0.0)
        for b in (b1, b2):
            for i in range(5):
                b.mu[f"a{i}"], b.var[f"a{i}"] = 1300.0, 100.0 ** 2
                b.mu[f"b{i}"], b.var[f"b{i}"] = 1700.0, 100.0 ** 2
        b1.actualizar([f"a{i}" for i in range(5)], [f"b{i}" for i in range(5)], True)   # sorpresa
        b2.actualizar([f"a{i}" for i in range(5)], [f"b{i}" for i in range(5)], False)  # lo esperado
        self.assertGreater(b1.estimar("a0") - 1300, 1300 - b2.estimar("a0"))

    def test_prob_simetrica(self):
        b = Bayesiano()
        b.mu.update({"x": 1600.0, "y": 1400.0})
        self.assertAlmostEqual(b.prob_gana_a(["x"], ["y"]) + b.prob_gana_a(["y"], ["x"]), 1.0)


class PruebasMundoPequeno(unittest.TestCase):
    """Un mundo chico con smurfs: calibración, identidad y su integración en línea."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Config(semilla=21, personas=400, dias=24, dia_smurfs=8, frac_smurfs=0.08)
        cal_bd = simular(Config(semilla=99, personas=400, dias=16, frac_smurfs=0.0), Bayesiano(),
                         Path(cls.tmp.name) / "cal.db", progreso=False)
        cls.cal = calibrar_bd(cal_bd, minimo=100)
        cls.config = base
        cls.ruta = simular(base, Bayesiano(calibracion=cls.cal), Path(cls.tmp.name) / "m.db", progreso=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_calibracion_tiene_sentido(self):
        self.assertEqual(set(self.cal.por_rol), {"TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"})
        for p in self.cal.por_rol.values():
            self.assertGreater(p.b, 0)   # más habilidad que el rival → mejores estadísticas
            self.assertGreater(p.c, 0)   # ganar también sube las estadísticas
            self.assertGreater(p.s, 0)

    def _muestreador(self, semilla=1):
        d = datos_de_bd(self.ruta, self.cal)
        b = Bayesiano(calibracion=self.cal)
        recalificar(self.ruta, b)
        return MuestreadorIdentidad(d, semilla=semilla, habilidad_inicial=b.mu,
                                    sd_inicial={c: v ** 0.5 for c, v in b.var.items()})

    def test_invariantes_del_estado(self):
        m = self._muestreador()
        for _ in range(15):
            m.barrer()
        # Las sumas por partida se mantienen bien
        for gi, (a, b, _) in enumerate(m.d.partidas):
            esperado = sum(m.habilidad[m.dueno[c]] for c in a) - sum(m.habilidad[m.dueno[c]] for c in b)
            self.assertAlmostEqual(m.dif[gi], esperado, places=6)
        # Cada persona agrupa exactamente sus cuentas, y el conteo de secundarias cuadra
        for p, cuentas in m.cuentas_de.items():
            self.assertEqual(m.dueno[p], p)
            for c in cuentas:
                self.assertEqual(m.dueno[c], p)
            pool = Counter()
            for c in cuentas:
                pool.update(m.d.campeones.get(c, {}))
            self.assertEqual(dict(pool), {k: v for k, v in m.pool[p].items() if v})
        self.assertEqual(m.n_secundarias, sum(1 for c, q in m.dueno.items() if c != q))
        # Nadie comparte dueño con alguien con quien coincidió en una partida
        for c, q in m.dueno.items():
            for o in m.cuentas_de[q]:
                if o != c:
                    self.assertNotIn(o, m.coinciden[c])

    def test_detecta_smurfs(self):
        r = self._muestreador(2).correr(quemado=20, muestras=40)
        ev = evaluar_identidad(self.ruta, r)
        self.assertGreater(ev["auc_secundaria"], 0.9)
        self.assertGreater(ev["precision"], 0.8)
        self.assertGreaterEqual(ev["dueno_correcto_entre_aciertos"], 0.9)

    def test_en_linea_transfiere(self):
        s = BayesianoConIdentidad(Bayesiano(calibracion=self.cal), desde_dia=self.config.dia_smurfs,
                                  cada_dias=4, quemado=10, muestras=15)
        simular(self.config, s, Path(self.tmp.name) / "linea.db", progreso=False)
        self.assertGreater(s.transferencias, 0)
        self.assertIsNotNone(s.ultimo)


class PruebasAUC(unittest.TestCase):
    def test_auc(self):
        self.assertAlmostEqual(auc([0.9, 0.8, 0.1, 0.2], [True, True, False, False]), 1.0)
        self.assertAlmostEqual(auc([0.1, 0.2, 0.9, 0.8], [True, True, False, False]), 0.0)
        self.assertAlmostEqual(auc([0.5, 0.5], [True, False]), 0.5)


if __name__ == "__main__":
    unittest.main()
