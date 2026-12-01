"""Recorrido de descarga con un cliente falso: semillas apex, partidas repetidas, rangos."""

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import descargar  # noqa: E402
from smurfs import datos, riot  # noqa: E402


def partida(id_, puuids):
    return {"metadata": {"matchId": id_, "participants": puuids},
            "info": {"gameDuration": 1800, "gameStartTimestamp": 1, "queueId": 420,
                     "gameVersion": "16.20.1", "participants": [
                         {"puuid": p, "teamId": 100 if i < 5 else 200, "win": i < 5,
                          "teamPosition": ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"][i % 5],
                          "championName": "Ahri", "summonerLevel": 300, "kills": 1, "deaths": 1,
                          "assists": 1, "goldEarned": 9000, "totalMinionsKilled": 150,
                          "neutralMinionsKilled": 0, "visionScore": 20,
                          "totalDamageDealtToChampions": 12000} for i, p in enumerate(puuids)]}}


class ClienteFalso:
    """Diez cuentas apex que juegan siempre las mismas dos partidas entre ellas."""
    plataforma, region = "na1", "americas"

    def __init__(self):
        self.jugadores = [f"p{i}" for i in range(10)]
        self.pedidas: list[str] = []

    def liga_apex(self, nivel):
        if nivel != "challenger":
            return []
        return [{"puuid": p, "tier": "CHALLENGER", "rank": "I", "leaguePoints": 1000 - i,
                 "wins": 50, "losses": 40} for i, p in enumerate(self.jugadores)]

    def ids_partidas(self, puuid, cola, cantidad):
        return ["NA1_1", "NA1_2"]

    def partida(self, id_):
        self.pedidas.append(id_)
        return partida(id_, self.jugadores)

    def rangos(self, puuid):
        raise AssertionError("las semillas apex ya traen su rango: no hay que pedirlo")


class PruebasRecorrido(unittest.TestCase):
    def test_apex_sin_repetir_partidas_ni_rangos(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(datos, "CRUDOS", Path(tmp) / "crudos"), \
                mock.patch.object(datos, "SAL", Path(tmp) / "sal.txt"):
            cliente = ClienteFalso()
            bd = Path(tmp) / "apex.db"
            descargar.recorrer(cliente, None, por_cuenta=2, max_partidas=50, con_rangos=True,
                               rangos_min_partidas=1, apex=["challenger"], bd=bd)
            self.assertEqual(sorted(cliente.pedidas), ["NA1_1", "NA1_2"])  # una vez cada una
            con = sqlite3.connect(bd)
            self.assertEqual(con.execute("SELECT count(*) FROM partidas").fetchone()[0], 2)
            self.assertEqual(con.execute(
                "SELECT count(*) FROM rangos WHERE tier = 'CHALLENGER'").fetchone()[0], 10)
            con.close()


class PruebasApex(unittest.TestCase):
    def test_region_se_deduce_de_la_plataforma(self):
        with mock.patch.object(riot, "contexto_tls"):
            self.assertEqual(riot.ClienteRiot("k", plataforma="kr").region, "asia")
            self.assertEqual(riot.ClienteRiot("k", plataforma="na1").region, "americas")
            self.assertEqual(riot.ClienteRiot("k", plataforma="euw1").region, "europe")

    def test_liga_apex_ordena_y_resuelve_summoner_id(self):
        with mock.patch.object(riot, "contexto_tls"):
            c = riot.ClienteRiot("k", plataforma="na1")
        respuestas = {
            "challengerleagues": {"tier": "CHALLENGER", "entries": [
                {"puuid": "a", "leaguePoints": 900, "rank": "I"},
                {"summonerId": "s-b", "leaguePoints": 1500, "rank": "I"}]},
            "summoners/s-b": {"puuid": "b"},
        }

        def obtener(url):
            return next(v for k, v in respuestas.items() if k in url)

        with mock.patch.object(c, "obtener", side_effect=obtener):
            entradas = c.liga_apex("challenger")
        self.assertEqual([e["puuid"] for e in entradas], ["b", "a"])
        self.assertTrue(all(e["tier"] == "CHALLENGER" for e in entradas))


if __name__ == "__main__":
    unittest.main()
