"""Pruebas de la ingesta: anonimización, guardas de duración y remakes."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smurfs import datos  # noqa: E402


def partida(id_="LA1_1", duracion=1800, ganador=100):
    participantes = []
    for i in range(10):
        equipo = 100 if i < 5 else 200
        participantes.append({
            "puuid": f"puuid-{i}", "teamId": equipo, "win": equipo == ganador,
            "teamPosition": ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"][i % 5],
            "championName": "Ahri", "summonerLevel": 30 + i, "kills": i, "deaths": 1,
            "assists": 2, "goldEarned": 10_000, "totalMinionsKilled": 150,
            "neutralMinionsKilled": 10, "visionScore": 20, "totalDamageDealtToChampions": 15_000,
            "riotIdGameName": "NoDebeGuardarse",
        })
    return {"metadata": {"matchId": id_, "participants": [p["puuid"] for p in participantes]},
            "info": {"gameDuration": duracion, "gameStartTimestamp": 1, "queueId": 420,
                     "gameVersion": "16.6.123.4567", "participants": participantes}}


class PruebasIngesta(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bd = datos.conectar(Path(self.tmp.name) / "p.db")

    def tearDown(self):
        self.bd.close()
        self.tmp.cleanup()

    def test_ingesta_idempotente(self):
        self.assertTrue(datos.ingerir(self.bd, partida(), "sal"))
        self.assertFalse(datos.ingerir(self.bd, partida(), "sal"))
        self.assertEqual(self.bd.execute("SELECT count(*) FROM participantes").fetchone()[0], 10)

    def test_no_guarda_puuid_ni_nombres(self):
        datos.ingerir(self.bd, partida(), "sal")
        volcado = "\n".join(self.bd.iterdump())
        self.assertNotIn("puuid-0", volcado)
        self.assertNotIn("NoDebeGuardarse", volcado)
        # el jugador 0 es el único con 0 asesinatos
        cuenta = self.bd.execute("SELECT cuenta FROM participantes WHERE asesinatos = 0").fetchone()[0]
        self.assertEqual(cuenta, datos.anonimizar("puuid-0", "sal"))

    def test_duracion_en_milisegundos(self):
        self.assertEqual(datos.duracion_segundos({"gameDuration": 1_800_000}), 1800)
        self.assertEqual(datos.duracion_segundos({"gameDuration": 1800}), 1800)

    def test_remake_y_campos(self):
        datos.ingerir(self.bd, partida("LA1_2", duracion=200), "sal")
        fila = self.bd.execute("SELECT remake, parche FROM partidas").fetchone()
        self.assertEqual(fila, (1, "16.6"))
        cs, gano = self.bd.execute(
            "SELECT cs, gano FROM participantes WHERE equipo = 100 LIMIT 1").fetchone()
        self.assertEqual((cs, gano), (160, 1))


if __name__ == "__main__":
    unittest.main()
