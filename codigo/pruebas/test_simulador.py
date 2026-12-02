"""Simulador, emparejador y Elo: invariantes que no deben romperse."""

import random
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smurfs.calificacion import Elo  # noqa: E402
from smurfs.emparejamiento import Emparejador  # noqa: E402
from smurfs.metricas import resumen, spearman  # noqa: E402
from smurfs.mundo import ROLES, Config, Mundo  # noqa: E402
from smurfs.simulador import simular  # noqa: E402

CONFIG = Config(semilla=11, personas=250, dias=12, dia_smurfs=5, frac_smurfs=0.08)


class PruebasSimulador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.ruta = simular(CONFIG, Elo(), Path(cls.tmp.name) / "a.db", progreso=False)
        cls.bd = sqlite3.connect(cls.ruta)

    @classmethod
    def tearDownClass(cls):
        cls.bd.close()
        cls.tmp.cleanup()

    def test_diez_jugadores_un_rol_por_equipo(self):
        malas = self.bd.execute(
            """SELECT partida, equipo, count(*), count(DISTINCT rol) FROM participantes
               GROUP BY partida, equipo HAVING count(*) != 5 OR count(DISTINCT rol) != 5""").fetchall()
        self.assertEqual(malas, [])
        roles = {r for (r,) in self.bd.execute("SELECT DISTINCT rol FROM participantes")}
        self.assertEqual(roles, set(ROLES))

    def test_un_ganador_por_partida(self):
        malas = self.bd.execute(
            "SELECT partida FROM participantes GROUP BY partida HAVING sum(gano) != 5").fetchall()
        self.assertEqual(malas, [])

    def test_cuenta_no_juega_dos_veces_en_la_misma_partida(self):
        dup = self.bd.execute(
            "SELECT partida, cuenta FROM participantes GROUP BY partida, cuenta HAVING count(*) > 1").fetchall()
        self.assertEqual(dup, [])

    def test_smurfs_solo_desde_su_dia(self):
        n = self.bd.execute(
            """SELECT count(*) FROM participantes p
               JOIN verdad_cuentas v ON v.cuenta = p.cuenta
               JOIN verdad_partidas t ON t.partida = p.partida
               WHERE v.secundaria = 1 AND t.dia < ?""", (CONFIG.dia_smurfs,)).fetchone()[0]
        self.assertEqual(n, 0)
        secundarias = self.bd.execute("SELECT count(*) FROM verdad_cuentas WHERE secundaria = 1").fetchone()[0]
        self.assertEqual(secundarias, round(CONFIG.frac_smurfs * CONFIG.personas))

    def test_smurfs_son_mas_habiles(self):
        # Sobre una población grande: con las ~20 secundarias del mundo de prueba la media
        # varía ±σ/√20 ≈ 80 entre semillas, y la prueba dependería de la suerte.
        mundo = Mundo(Config(semilla=3, personas=5000, frac_smurfs=0.06))
        secundarias = mundo.abrir_smurfs(dia=0)
        h_s = sum(c.persona.habilidad for c in secundarias) / len(secundarias)
        h_t = sum(p.habilidad for p in mundo.personas) / len(mundo.personas)
        self.assertGreater(h_s, h_t + 0.3 * CONFIG.sigma)

    def test_smurfs_tienen_nivel_bajo(self):
        (maximo,) = self.bd.execute(
            """SELECT max(p.nivel_cuenta) FROM participantes p
               JOIN verdad_cuentas v ON v.cuenta = p.cuenta WHERE v.secundaria = 1""").fetchone()
        self.assertLess(maximo, 80)

    def test_reproducible_con_la_misma_semilla(self):
        otra = simular(CONFIG, Elo(), Path(self.tmp.name) / "b.db", progreso=False)
        bd2 = sqlite3.connect(otra)
        q = "SELECT * FROM participantes ORDER BY partida, cuenta"
        self.assertEqual(self.bd.execute(q).fetchall(), bd2.execute(q).fetchall())
        bd2.close()

    def test_metricas_corren(self):
        r = resumen(self.ruta)
        self.assertGreater(r["precision"]["spearman_principales"], 0.3)
        self.assertLessEqual(r["smurfs"]["secundarias_que_jugaron"], round(CONFIG.frac_smurfs * CONFIG.personas))
        self.assertGreater(r["smurfs"]["secundarias_que_jugaron"], 0)


class PruebasElo(unittest.TestCase):
    def test_suma_cero_y_ganador_sube(self):
        elo = Elo()
        a, b = [f"a{i}" for i in range(5)], [f"b{i}" for i in range(5)]
        elo.actualizar(a, b, True)
        self.assertAlmostEqual(sum(elo.estimar(c) for c in a + b), 10 * 1500)
        self.assertAlmostEqual(elo.estimar("a0"), 1516.0)

    def test_k_provisional(self):
        elo = Elo(k=32, k_provisional=64, partidas_provisionales=1)
        elo.actualizar(["x"], ["y"], True)
        self.assertAlmostEqual(elo.estimar("x"), 1532.0)
        elo.actualizar(["x"], ["y"], True)
        self.assertLess(elo.estimar("x") - 1532.0, 16.0)


class PruebasEmparejador(unittest.TestCase):
    def test_reparte_roles_y_equilibra(self):
        elo = Elo()
        rng = random.Random(0)
        for i in range(10):
            elo.calificacion[f"j{i}"] = 1500 + rng.uniform(-80, 80)
        emp = Emparejador(elo)
        for i in range(10):
            emp.encolar(f"j{i}", ROLES[i % 5])
        partidas = emp.emparejar()
        self.assertEqual(len(partidas), 1)
        a, b = partidas[0]
        self.assertEqual(set(a), set(ROLES))
        self.assertEqual(set(b), set(ROLES))
        self.assertLess(abs(elo.prob_gana_a(a.values(), b.values()) - 0.5), 0.05)
        self.assertEqual(emp.cola, [])

    def test_espera_ensancha_la_ventana_y_expulsa(self):
        elo = Elo()
        for i in range(10):
            elo.calificacion[f"j{i}"] = 1500 + (600 if i == 9 else 0)
        emp = Emparejador(elo, ventana_base=100, ventana_por_ronda=200, espera_maxima=6)
        for i in range(10):
            emp.encolar(f"j{i}", ROLES[i % 5])
        self.assertEqual(emp.emparejar(), [])  # j9 está a 600: fuera de la ventana inicial
        rondas = 1
        while not emp.emparejar():
            rondas += 1
        self.assertGreaterEqual(rondas, 2)

        solo = Emparejador(elo, espera_maxima=2)
        solo.encolar("j0", "TOP")
        for _ in range(3):
            solo.emparejar()
        self.assertEqual(solo.cola, [])


class PruebasSpearman(unittest.TestCase):
    def test_extremos(self):
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)


if __name__ == "__main__":
    unittest.main()
