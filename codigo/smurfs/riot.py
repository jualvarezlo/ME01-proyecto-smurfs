"""Cliente mínimo de la API de Riot (Account-V1, Match-V5, League-V4).

Portado de lol-coach (scripts/lib/riot.mjs) a Python con solo la biblioteca estándar.
Las claves de desarrollo permiten 20 solicitudes/s y 100 cada 2 min; nos quedamos por
debajo de ambos límites, porque una ráfaga solo compra un 429 y una espera forzada.
"""

from __future__ import annotations

import http.client
import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"

POR_SEGUNDO = 12
POR_DOS_MINUTOS = 90
VENTANA_MS = 120_000

COLA_CLASIFICATORIA = 420  # Solo/Dúo

# Match-V5 y Account-V1 se piden por ruta regional; League-V4 por plataforma (servidor).
REGION_DE = {
    "na1": "americas", "la1": "americas", "la2": "americas", "br1": "americas",
    "kr": "asia", "jp1": "asia",
    "euw1": "europe", "eun1": "europe", "tr1": "europe", "ru": "europe", "me1": "europe",
    "oc1": "sea", "sg2": "sea", "tw2": "sea", "vn2": "sea",
}
NIVELES_APEX = ("challenger", "grandmaster", "master")

# Cloudflare, delante de la API de Riot, bloquea el User-Agent por defecto de urllib
# («Python-urllib/3.x») con un 403 «error code: 1010». Se manda uno propio y genérico.
AGENTE = "smurfs-proyecto-ME01/1.0 (Python urllib)"


class ErrorRiot(RuntimeError):
    """Error de la API que el usuario puede resolver (clave vencida, Riot ID mal escrito)."""


# Paquetes de certificados del sistema, por si el de Python está vacío.
PAQUETES_DEL_SISTEMA = (
    "/etc/ssl/cert.pem",                   # macOS, Alpine
    "/etc/ssl/certs/ca-certificates.crt",  # Debian, Ubuntu
    "/etc/pki/tls/certs/ca-bundle.crt",    # Fedora, RHEL
)


def contexto_tls(candidatos=PAQUETES_DEL_SISTEMA) -> ssl.SSLContext:
    """Contexto TLS que SIEMPRE verifica el certificado del servidor.

    El Python de python.org en macOS no usa los certificados del sistema: trae su propio
    paquete, que queda vacío si no se corrió «Install Certificates.command», y entonces
    toda conexión HTTPS falla con CERTIFICATE_VERIFY_FAILED. En ese caso se cargan los
    certificados del sistema operativo. Nunca se desactiva la verificación.
    """
    contexto = ssl.create_default_context()
    if contexto.cert_store_stats().get("x509_ca", 0) > 0:
        return contexto
    for ruta in candidatos:
        if os.path.exists(ruta):
            contexto.load_verify_locations(cafile=ruta)
            if contexto.cert_store_stats().get("x509_ca", 0) > 0:
                return contexto
    raise ErrorRiot(
        "Python no encuentra certificados raíz para verificar HTTPS. En macOS con el Python de "
        "python.org, ejecute «/Applications/Python 3.x/Install Certificates.command»."
    )


def cargar_clave() -> str:
    """Lee RIOT_API_KEY del entorno o de codigo/.env."""
    clave = os.environ.get("RIOT_API_KEY", "").strip()
    if not clave:
        env = RAIZ / ".env"
        if env.exists():
            for linea in env.read_text(encoding="utf-8").splitlines():
                if linea.startswith("RIOT_API_KEY="):
                    clave = linea.split("=", 1)[1].strip()
    if not clave or "xxxx" in clave:
        raise ErrorRiot(
            "No hay RIOT_API_KEY. Copie .env.example a .env y pegue una clave de "
            "https://developer.riotgames.com (la de desarrollo vence cada 24 h)."
        )
    return clave


class LimitadorDeTasa:
    """Ventana deslizante de 1 s y 2 min, guardada en disco.

    La cuota es por CLAVE, no por proceso: dos comandos seguidos dentro de la misma
    ventana de 2 minutos chocarían si cada uno llevara su propio contador.
    """

    def __init__(self, registro: Path = DATOS / ".tasa.json") -> None:
        self.registro = registro
        self.recientes: list[float] = []

    def _cargar(self) -> None:
        try:
            self.recientes = json.loads(self.registro.read_text())
        except (OSError, ValueError):
            self.recientes = []

    def _guardar(self) -> None:
        try:
            self.registro.parent.mkdir(parents=True, exist_ok=True)
            self.registro.write_text(json.dumps(self.recientes))
        except OSError:
            pass  # sin registro se arriesga un 429, no la corrección

    def tomar(self) -> None:
        while True:
            self._cargar()
            ahora = time.time() * 1000
            self.recientes = [t for t in self.recientes if ahora - t < VENTANA_MS]
            ultimo_segundo = sum(1 for t in self.recientes if ahora - t < 1000)
            if ultimo_segundo < POR_SEGUNDO and len(self.recientes) < POR_DOS_MINUTOS:
                self.recientes.append(ahora)
                self._guardar()
                return
            if ultimo_segundo >= POR_SEGUNDO:
                espera = 0.12
            else:
                espera = (VENTANA_MS - (ahora - self.recientes[0]) + 100) / 1000
            time.sleep(espera)


class ClienteRiot:
    def __init__(self, clave: str, region: str | None = None, plataforma: str = "la1") -> None:
        self.clave = clave
        self.region = region or REGION_DE.get(plataforma, "americas")  # Account-V1 y Match-V5
        self.plataforma = plataforma  # League-V4
        self.limitador = LimitadorDeTasa()
        self.tls = contexto_tls()

    def obtener(self, url: str, reintentos: int = 4):
        for intento in range(reintentos + 1):
            self.limitador.tomar()
            pedido = urllib.request.Request(url, headers={"X-Riot-Token": self.clave,
                                                          "User-Agent": AGENTE})
            try:
                with urllib.request.urlopen(pedido, timeout=30, context=self.tls) as respuesta:
                    return json.load(respuesta)
            except urllib.error.HTTPError as e:
                if e.code == 429 and intento < reintentos:
                    espera = int(e.headers.get("Retry-After", "5"))
                    print(f"  429: límite de tasa, esperando {espera} s")
                    time.sleep(espera + 1)
                    continue
                if e.code in (401, 403):
                    cuerpo = e.read()[:300].decode(errors="replace")
                    de_cloudflare = "cloudflare" in (e.headers.get("Server") or "").lower()
                    if "error code: 10" in cuerpo or (de_cloudflare and not cuerpo.lstrip().startswith("{")):
                        raise ErrorRiot(
                            f"Cloudflare bloqueó la solicitud antes de llegar a Riot ({cuerpo.strip()[:40]}). "
                            "No es la clave: suele ser el User-Agent."
                        ) from None
                    raise ErrorRiot(
                        f"La API rechazó la clave ({e.code}). Las de desarrollo vencen cada 24 h."
                    ) from None
                if e.code == 404:
                    raise ErrorRiot(f"No encontrado: {url}") from None
                if e.code >= 500 and intento < reintentos:
                    time.sleep(2 * (intento + 1))
                    continue
                raise ErrorRiot(f"API de Riot {e.code} para {url}") from None
            except urllib.error.URLError as e:
                if intento < reintentos:
                    time.sleep(2 * (intento + 1))
                    continue
                raise ErrorRiot(f"Sin conexión con la API de Riot: {e.reason}") from None
            except (TimeoutError, ConnectionError, http.client.HTTPException) as e:
                # La conexión se cayó a mitad de la respuesta (no es URLError): se reintenta.
                if intento < reintentos:
                    time.sleep(2 * (intento + 1))
                    continue
                raise ErrorRiot(f"La conexión con la API de Riot se cortó: {e!r}") from None
        raise ErrorRiot(f"Se agotaron los reintentos para {url}")

    # --- Account-V1 -------------------------------------------------------------

    def puuid(self, riot_id: str) -> str:
        nombre, _, etiqueta = riot_id.partition("#")
        if not etiqueta:
            raise ErrorRiot(f'El Riot ID debe ser "Nombre#TAG", llegó "{riot_id}"')
        url = (
            f"https://{self.region}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/"
            f"{urllib.parse.quote(nombre)}/{urllib.parse.quote(etiqueta)}"
        )
        return self.obtener(url)["puuid"]

    # --- Match-V5 ---------------------------------------------------------------

    def ids_partidas(self, puuid: str, cola: int | None = COLA_CLASIFICATORIA,
                     cantidad: int = 20, inicio: int = 0) -> list[str]:
        ids: list[str] = []
        while len(ids) < cantidad:
            lote = min(100, cantidad - len(ids))
            consulta = {"start": inicio + len(ids), "count": lote}
            if cola is not None:
                consulta["queue"] = cola
            url = (
                f"https://{self.region}.api.riotgames.com/lol/match/v5/matches/by-puuid/"
                f"{puuid}/ids?{urllib.parse.urlencode(consulta)}"
            )
            pagina = self.obtener(url)
            ids.extend(pagina)
            if len(pagina) < lote:
                break
        return ids

    def partida(self, id_partida: str) -> dict:
        return self.obtener(f"https://{self.region}.api.riotgames.com/lol/match/v5/matches/{id_partida}")

    # --- League-V4 --------------------------------------------------------------

    def rangos(self, puuid: str) -> list[dict]:
        """Rango público actual (tier, división, LP, victorias, derrotas). No es el MMR."""
        return self.obtener(
            f"https://{self.plataforma}.api.riotgames.com/lol/league/v4/entries/by-puuid/{puuid}"
        )

    def liga_apex(self, nivel: str, cola: str = "RANKED_SOLO_5x5") -> list[dict]:
        """Toda la liga Challenger, Grandmaster o Master de la plataforma.

        Cada entrada trae LP, victorias y derrotas. Las respuestas recientes traen `puuid`;
        si una entrada solo trae `summonerId`, se resuelve con Summoner-V4.
        """
        if nivel not in NIVELES_APEX:
            raise ErrorRiot(f"nivel apex desconocido: {nivel}")
        liga = self.obtener(f"https://{self.plataforma}.api.riotgames.com/lol/league/v4/"
                            f"{nivel}leagues/by-queue/{cola}")
        entradas = []
        for e in liga.get("entries", []):
            puuid = e.get("puuid")
            if not puuid and e.get("summonerId"):
                puuid = self.obtener(f"https://{self.plataforma}.api.riotgames.com/lol/summoner/v4/"
                                     f"summoners/{e['summonerId']}")["puuid"]
            if puuid:
                entradas.append({**e, "puuid": puuid, "tier": liga.get("tier", nivel.upper())})
        return sorted(entradas, key=lambda e: -e.get("leaguePoints", 0))

