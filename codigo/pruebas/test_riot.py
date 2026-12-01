"""Pruebas sin red del cliente de Riot: URLs, reintentos y errores de clave."""

import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smurfs import riot  # noqa: E402


def respuesta(cuerpo):
    r = mock.MagicMock()
    r.__enter__.return_value = io.BytesIO(json.dumps(cuerpo).encode())
    return r


def error_http(codigo, cabeceras=None, cuerpo=b""):
    return urllib.error.HTTPError("u", codigo, "x", cabeceras or {}, io.BytesIO(cuerpo))


class PruebasCliente(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cliente = riot.ClienteRiot("RGAPI-prueba")
        self.cliente.limitador = riot.LimitadorDeTasa(Path(self.tmp.name) / "tasa.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_puuid_codifica_nombre_y_etiqueta(self):
        with mock.patch("urllib.request.urlopen", return_value=respuesta({"puuid": "abc"})) as abrir:
            self.assertEqual(self.cliente.puuid("Año Nuevo#LAN"), "abc")
        pedido = abrir.call_args.args[0]
        self.assertIn("/by-riot-id/A%C3%B1o%20Nuevo/LAN", pedido.full_url)
        self.assertEqual(pedido.get_header("X-riot-token"), "RGAPI-prueba")

    def test_riot_id_sin_etiqueta(self):
        with self.assertRaises(riot.ErrorRiot):
            self.cliente.puuid("SinEtiqueta")

    def test_ids_pagina_de_a_100(self):
        paginas = [respuesta([f"LA1_{i}" for i in range(100)]), respuesta(["LA1_x"] * 30)]
        with mock.patch("urllib.request.urlopen", side_effect=paginas) as abrir:
            ids = self.cliente.ids_partidas("p", cantidad=150)
        self.assertEqual(len(ids), 130)
        segunda = abrir.call_args_list[1].args[0].full_url
        self.assertIn("start=100", segunda)
        self.assertIn("count=50", segunda)
        self.assertIn("queue=420", segunda)

    def test_429_espera_y_reintenta(self):
        efectos = [error_http(429, {"Retry-After": "0"}), respuesta({"ok": 1})]
        with mock.patch("urllib.request.urlopen", side_effect=efectos), \
             mock.patch("time.sleep") as dormir:
            self.assertEqual(self.cliente.obtener("https://x"), {"ok": 1})
        dormir.assert_called_with(1)

    def test_clave_vencida_es_error_legible(self):
        riot_403 = error_http(403, {"Server": "envoy"},
                              b'{"status": {"message": "Forbidden", "status_code": 403}}')
        with mock.patch("urllib.request.urlopen", side_effect=riot_403):
            with self.assertRaisesRegex(riot.ErrorRiot, "24 h"):
                self.cliente.obtener("https://x")

    def test_corte_a_mitad_de_respuesta_se_reintenta(self):
        efectos = [TimeoutError("The read operation timed out"), respuesta({"ok": 1})]
        with mock.patch("urllib.request.urlopen", side_effect=efectos), mock.patch("time.sleep"):
            self.assertEqual(self.cliente.obtener("https://x"), {"ok": 1})

    def test_bloqueo_de_cloudflare_no_culpa_a_la_clave(self):
        bloqueo = error_http(403, {"Server": "cloudflare"}, b"error code: 1010")
        with mock.patch("urllib.request.urlopen", side_effect=bloqueo):
            with self.assertRaisesRegex(riot.ErrorRiot, "Cloudflare.*No es la clave"):
                self.cliente.obtener("https://x")

    def test_manda_user_agent_propio(self):
        # Sin esto Cloudflare responde 403 «error code: 1010» a Python-urllib.
        with mock.patch("urllib.request.urlopen", return_value=respuesta({})) as abrir:
            self.cliente.obtener("https://x")
        agente = abrir.call_args.args[0].get_header("User-agent")
        self.assertEqual(agente, riot.AGENTE)
        self.assertNotIn("Python-urllib", agente.split(" ")[0])


class PruebasTLS(unittest.TestCase):
    """El Python de python.org en macOS arranca sin certificados raíz."""

    def _vacio(self):
        import ssl
        return ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # verifica, pero sin certificados

    def test_carga_los_del_sistema_si_el_de_python_esta_vacio(self):
        import os
        import ssl
        paquete = next((r for r in riot.PAQUETES_DEL_SISTEMA if os.path.exists(r)), None)
        if paquete is None:
            self.skipTest("este sistema no tiene un paquete de certificados conocido")
        with mock.patch("ssl.create_default_context", self._vacio):
            ctx = riot.contexto_tls((paquete,))
        self.assertGreater(ctx.cert_store_stats()["x509_ca"], 0)
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)

    def test_sin_certificados_falla_con_instrucciones(self):
        with mock.patch("ssl.create_default_context", self._vacio):
            with self.assertRaisesRegex(riot.ErrorRiot, "Install Certificates"):
                riot.contexto_tls(("/no/existe.pem",))


class PruebasLimitador(unittest.TestCase):
    def test_no_pasa_de_90_en_dos_minutos(self):
        with tempfile.TemporaryDirectory() as tmp:
            lim = riot.LimitadorDeTasa(Path(tmp) / "tasa.json")
            ahora = 1_000_000.0
            # 90 solicitudes repartidas en el último minuto: la siguiente debe esperar.
            lim.registro.write_text(json.dumps([ahora * 1000 - 60_000 + i for i in range(90)]))
            esperas = []

            def dormir(s):
                esperas.append(s)
                raise StopIteration

            with mock.patch("time.time", return_value=ahora), mock.patch("time.sleep", dormir):
                with self.assertRaises(StopIteration):
                    lim.tomar()
            self.assertGreater(esperas[0], 59)


if __name__ == "__main__":
    unittest.main()
