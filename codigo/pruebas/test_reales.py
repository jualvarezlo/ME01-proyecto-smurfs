"""Conversión de rango público a la escala de habilidad."""

import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smurfs import datos  # noqa: E402
from smurfs.reales import habilidad_por_rango, puntos_de_liga  # noqa: E402


class PruebasRango(unittest.TestCase):
    def test_puntos(self):
        self.assertEqual(puntos_de_liga("IRON", "IV", 0), 0)
        self.assertEqual(puntos_de_liga("GOLD", "IV", 0), 1200)
        self.assertEqual(puntos_de_liga("GOLD", "I", 99), 1599)
        self.assertEqual(puntos_de_liga("PLATINUM", "IV", 0), 1600)   # Oro I 99 LP < Platino IV
        self.assertEqual(puntos_de_liga("MASTER", "I", 0), 2800)
        self.assertEqual(puntos_de_liga("CHALLENGER", "I", 900), 3700)

    def test_habilidad_solo_cola_solo_y_con_rango(self):
        bd = sqlite3.connect(":memory:")
        bd.executescript(datos.ESQUEMA)
        bd.executemany("INSERT INTO rangos VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [
            ("a", "RANKED_SOLO_5x5", "GOLD", "IV", 0, 10, 10, "hoy"),
            ("a", "RANKED_FLEX_SR", "DIAMOND", "I", 50, 5, 5, "hoy"),
            ("b", "SIN_RANGO", None, None, None, None, None, "hoy"),
        ])
        self.assertEqual(habilidad_por_rango(bd), {"a": 1500.0})


if __name__ == "__main__":
    unittest.main()
