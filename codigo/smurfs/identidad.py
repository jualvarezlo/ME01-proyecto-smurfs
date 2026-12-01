"""Inferencia de identidad: quién está detrás de cada cuenta (§18.2, §18.3).

Es el modelo de `modelo.py` a escala, con un MCMC escrito para él. El estado es:

    Dueño(c)       la cuenta principal de la persona dueña de c (c misma si es principal)
    Habilidad(p)   una por persona (es decir, por cuenta principal)

y la evidencia: resultados de partidas, duelos de línea (si hay calibración) y los
campeones jugados por cada cuenta.

Previa (cuentas secundarias = smurfs):
    Secundaria(c) ~ Bernoulli(π) solo si nivel(c) < umbral; si no, c es principal.
    Dueño(c) | secundaria ~ Uniforme(cuentas principales)
    Habilidad(p) ~ N(μ, σ²)
    Grupo de campeones de cada persona ~ Dirichlet(α), integrado (Dirichlet-multinomial).

Restricción dura: una persona no juega dos cuentas en la misma partida, así que dos
cuentas que coinciden en una partida no pueden tener el mismo dueño.

Movimientos (un barrido = uno de cada):
1. Habilidad(p): Metropolis con caminata aleatoria. El log-verosímil se calcula solo
   sobre las partidas y duelos de las cuentas de p (las sumas por partida se mantienen).
2. Dueño(c) para cada cuenta candidata: Gibbs entre «ser su propia persona» y las
   personas más parecidas por campeones (bloqueo tipo «canopy», como en el
   emparejamiento de citas del libro: comparar contra todas no escala). La opción de
   persona nueva usa variables auxiliares (algoritmo 8 de Neal, 2000).
"""

from __future__ import annotations

import math
import random
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .bayes import filas_por_partida
from .estadisticas import Calibracion, duelos_de_partida
from .modelo import Previa, log_dirichlet_multinomial, log_phi


@dataclass
class Datos:
    cuentas: list[str]
    nivel: dict[str, int]
    partidas: list[tuple[list[str], list[str], bool]]
    # (cuenta i, cuenta j, índice, parámetros del rol, w)
    duelos: list[tuple] = field(default_factory=list)
    campeones: dict[str, dict[str, int]] = field(default_factory=dict)

    @property
    def n_campeones(self) -> int:
        return max(1, len({k for conteo in self.campeones.values() for k in conteo}))


def datos_de_historial(historial, calibracion: Calibracion | None = None) -> Datos:
    """historial: [(partida, cuentas A, cuentas B, gana A, filas)] como lo guarda Bayesiano."""
    nivel: dict[str, int] = {}
    campeones: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    partidas, duelos = [], []
    for pid, a, b, gana_a, filas in historial:
        partidas.append((list(a), list(b), bool(gana_a)))
        for f in filas or []:
            c = f["cuenta"]
            nivel[c] = min(nivel.get(c, 10 ** 6), f.get("nivel_cuenta") or 10 ** 6)
            campeones[c][f["campeon"]] += 1
        if calibracion and filas:
            for d in duelos_de_partida(pid, filas, filas[0].get("duracion_s", 1800)):
                obs = calibracion.observacion(d)
                if obs:
                    duelos.append((d.cuenta_i, d.cuenta_j, obs[0], obs[1], d.w))
    cuentas = sorted({c for a, b, _ in partidas for c in a + b})
    for c in cuentas:
        nivel.setdefault(c, 10 ** 6)
    return Datos(cuentas, nivel, partidas, duelos, {c: dict(v) for c, v in campeones.items()})


def datos_de_bd(ruta: Path, calibracion: Calibracion | None = None) -> Datos:
    bd = sqlite3.connect(ruta)
    historial = []
    for pid, filas in filas_por_partida(bd):
        a = [f["cuenta"] for f in filas if f["equipo"] == 100]
        b = [f["cuenta"] for f in filas if f["equipo"] == 200]
        historial.append((pid, a, b, bool(next(f["gano"] for f in filas if f["equipo"] == 100)), filas))
    bd.close()
    return datos_de_historial(historial, calibracion)


@dataclass
class Resultado:
    p_secundaria: dict[str, float]
    dueno_moda: dict[str, str]
    p_dueno_moda: dict[str, float]
    habilidad_media: dict[str, float]   # habilidad de la PERSONA dueña de la cuenta
    habilidad_sd: dict[str, float]
    aceptacion_habilidad: float
    barridos: int


class MuestreadorIdentidad:
    def __init__(self, datos: Datos, previa: Previa = Previa(), semilla: int = 0,
                 habilidad_inicial: dict[str, float] | None = None,
                 sd_inicial: dict[str, float] | None = None,
                 vecinos: int = 10, auxiliares: int = 3, solo_candidatas: bool = True) -> None:
        self.d, self.previa, self.rng = datos, previa, random.Random(semilla)
        self.vecinos, self.auxiliares = vecinos, auxiliares
        self.escala = math.sqrt(10) * previa.beta
        self.alfa, self.k_camp = previa.alfa_campeones, datos.n_campeones

        cuentas = datos.cuentas
        # Partidas y duelos de cada cuenta, con su signo (+1 equipo A / i, −1 equipo B / j)
        self.partidas_de: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.gana_a = [g for _, _, g in datos.partidas]
        self.coinciden: dict[str, set[str]] = defaultdict(set)
        for gi, (a, b, _) in enumerate(datos.partidas):
            for c in a:
                self.partidas_de[c].append((gi, 1))
            for c in b:
                self.partidas_de[c].append((gi, -1))
            todos = set(a) | set(b)
            for c in todos:
                self.coinciden[c] |= todos
        self.duelos_de: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for di, (i, j, *_ ) in enumerate(datos.duelos):
            self.duelos_de[i].append((di, 1))
            self.duelos_de[j].append((di, -1))

        # Estado inicial: universo cerrado (cada cuenta es su propia persona)
        hab0 = habilidad_inicial or {}
        self.sd0 = sd_inicial or {}
        self.dueno = {c: c for c in cuentas}
        self.cuentas_de = {c: {c} for c in cuentas}
        self.habilidad = {c: hab0.get(c, previa.mu) for c in cuentas}
        self.pool = {c: dict(datos.campeones.get(c, {})) for c in cuentas}
        self.n_secundarias = 0
        self.dif = [0.0] * len(datos.partidas)
        for gi, (a, b, _) in enumerate(datos.partidas):
            self.dif[gi] = sum(self.habilidad[c] for c in a) - sum(self.habilidad[c] for c in b)

        # Solo las cuentas de nivel bajo pueden ser secundarias (π = 0 por encima del umbral).
        self.candidatas = [c for c in cuentas if datos.nivel[c] < previa.umbral_nivel] \
            if solo_candidatas else list(cuentas)
        self._vecinos = self._canopy()
        self.aceptadas = self.propuestas = 0

    # --- Bloqueo por campeones -------------------------------------------------------

    def _canopy(self) -> dict[str, list[str]]:
        """Para cada candidata, las `vecinos` cuentas con campeones más parecidos (coseno)."""
        normas = {}
        indice: dict[str, list[tuple[str, float]]] = defaultdict(list)
        for c, conteo in self.d.campeones.items():
            n = math.sqrt(sum(v * v for v in conteo.values())) or 1.0
            normas[c] = n
            for k, v in conteo.items():
                indice[k].append((c, v / n))
        vecinos = {}
        for c in self.candidatas:
            puntaje: dict[str, float] = defaultdict(float)
            for k, v in self.d.campeones.get(c, {}).items():
                vc = v / normas[c]
                for otra, vo in indice[k]:
                    if otra != c:
                        puntaje[otra] += vc * vo
            vecinos[c] = [o for o, s in sorted(puntaje.items(), key=lambda x: -x[1])[: self.vecinos * 2]]
        return vecinos

    # --- Verosimilitud ---------------------------------------------------------------

    def _ll_partida(self, gi: int, dif: float) -> float:
        z = dif / self.escala
        return log_phi(z if self.gana_a[gi] else -z)

    def _ll_duelo(self, di: int, s_i: float, s_j: float) -> float:
        _, _, indice, p, w = self.d.duelos[di]
        media = p.a0 + p.b * (s_i - s_j) / self.previa.beta + p.c * w
        r = (indice - media) / p.s
        return -0.5 * r * r

    def _s(self, cuenta: str) -> float:
        return self.habilidad[self.dueno[cuenta]]

    # --- Movimiento 1: habilidad de una persona ----------------------------------------

    def _mover_habilidad(self, p: str) -> None:
        coef: dict[int, int] = defaultdict(int)
        duelos: list[tuple[int, int]] = []
        for c in self.cuentas_de[p]:
            for gi, sg in self.partidas_de[c]:
                coef[gi] += sg
            duelos.extend(self.duelos_de[c])
        s = self.habilidad[p]
        paso = max(25.0, min(250.0, self.sd0.get(p, 150.0)))
        nuevo = s + self.rng.gauss(0.0, paso)
        delta = nuevo - s
        mu, sg2 = self.previa.mu, self.previa.sigma ** 2
        log_a = -0.5 * ((nuevo - mu) ** 2 - (s - mu) ** 2) / sg2
        for gi, k in coef.items():
            if k:
                log_a += self._ll_partida(gi, self.dif[gi] + k * delta) - self._ll_partida(gi, self.dif[gi])
        for di, lado in duelos:
            i, j = self.d.duelos[di][0], self.d.duelos[di][1]
            si, sj = self._s(i), self._s(j)
            log_a += (self._ll_duelo(di, si + delta * (lado == 1), sj + delta * (lado == -1))
                      - self._ll_duelo(di, si, sj))
        self.propuestas += 1
        if log_a >= 0 or self.rng.random() < math.exp(log_a):
            self.aceptadas += 1
            self.habilidad[p] = nuevo
            for gi, k in coef.items():
                self.dif[gi] += k * delta

    # --- Movimiento 2: dueño de una cuenta ----------------------------------------------

    def _ll_cuenta_con(self, c: str, x: float, s_actual: float) -> float:
        """Log-verosímil de las partidas y duelos de c si su persona tuviera habilidad x."""
        total = 0.0
        for gi, sg in self.partidas_de[c]:
            total += self._ll_partida(gi, self.dif[gi] + sg * (x - s_actual))
        for di, lado in self.duelos_de[c]:
            i, j = self.d.duelos[di][0], self.d.duelos[di][1]
            if lado == 1:
                total += self._ll_duelo(di, x, self._s(j))
            else:
                total += self._ll_duelo(di, self._s(i), x)
        return total

    def _mover_dueno(self, c: str) -> None:
        if len(self.cuentas_de.get(c, ())) > 1:
            return  # c es principal de otras cuentas: se queda como está
        pv, rng = self.previa, self.rng
        actual = self.dueno[c]
        s_actual = self.habilidad[actual]
        conteo_c = self.d.campeones.get(c, {})

        # Sacar c de su persona actual (las cantidades «sin c»)
        era_principal = actual == c
        principales_sin_c = len(self.cuentas_de) - (1 if era_principal else 0)
        secundarias_sin_c = self.n_secundarias - (0 if era_principal else 1)
        pool_dueno_sin_c = dict(self.pool[actual])
        for k, v in conteo_c.items():
            pool_dueno_sin_c[k] -= v
            if pool_dueno_sin_c[k] == 0:
                del pool_dueno_sin_c[k]

        def pool_de(q):
            return pool_dueno_sin_c if q == actual else self.pool[q]

        def delta_dm(base):
            con = dict(base)
            for k, v in conteo_c.items():
                con[k] = con.get(k, 0) + v
            return (log_dirichlet_multinomial(con, self.alfa, self.k_camp)
                    - log_dirichlet_multinomial(base, self.alfa, self.k_camp))

        opciones: list[tuple[str, float, float]] = []  # (dueño, habilidad, log peso)

        # (a) ser su propia persona: auxiliares de la previa (y su habilidad actual si ya lo era)
        log_previa_propia = (math.log1p(-pv.pi_nivel_bajo)
                             - secundarias_sin_c * math.log(principales_sin_c + 1)
                             - math.log(self.auxiliares))
        auxiliares = [s_actual] if era_principal else []
        while len(auxiliares) < self.auxiliares:
            auxiliares.append(rng.gauss(pv.mu, pv.sigma))
        dm_sola = delta_dm({})
        for x in auxiliares:
            opciones.append((c, x, log_previa_propia + dm_sola + self._ll_cuenta_con(c, x, s_actual)))

        # (b) ser secundaria de una persona parecida que no coincidió con c en ninguna partida.
        # El conjunto de candidatas depende solo del resto del estado (dueños de las cuentas
        # vecinas), no de dónde está c: así el paso de Gibbs restringido es reversible.
        candidatas = []
        vistas = set()
        for vecina in self._vecinos.get(c, []):
            q = self.dueno[vecina]
            if q == c or q in vistas:
                continue
            vistas.add(q)
            if any(o != c and o in self.coinciden[c] for o in self.cuentas_de[q]):
                continue
            candidatas.append(q)
            if len(candidatas) >= self.vecinos:
                break
        if not era_principal and actual not in candidatas:
            return  # el estado actual quedó fuera del bloque: no se mueve (transición identidad)
        if principales_sin_c > 0:
            log_previa_sec = math.log(pv.pi_nivel_bajo) - (secundarias_sin_c + 1) * math.log(principales_sin_c)
            for q in candidatas:
                x = self.habilidad[q]
                opciones.append((q, x, log_previa_sec + delta_dm(pool_de(q)) + self._ll_cuenta_con(c, x, s_actual)))

        maximo = max(lp for _, _, lp in opciones)
        pesos = [math.exp(lp - maximo) for _, _, lp in opciones]
        nuevo_dueno, x, _ = opciones[rng.choices(range(len(opciones)), weights=pesos)[0]]

        # Aplicar
        for gi, sg in self.partidas_de[c]:
            self.dif[gi] += sg * (x - s_actual)
        self.pool[actual] = pool_dueno_sin_c
        self.cuentas_de[actual].discard(c)
        if era_principal:
            del self.cuentas_de[c], self.pool[c], self.habilidad[c]
        else:
            self.n_secundarias -= 1
        if nuevo_dueno == c:
            self.cuentas_de[c] = {c}
            self.pool[c] = dict(conteo_c)
            self.habilidad[c] = x
        else:
            self.n_secundarias += 1
            self.cuentas_de[nuevo_dueno].add(c)
            pool = self.pool[nuevo_dueno]
            for k, v in conteo_c.items():
                pool[k] = pool.get(k, 0) + v
        self.dueno[c] = nuevo_dueno

    # --- Bucle ----------------------------------------------------------------------

    def barrer(self) -> None:
        for p in list(self.cuentas_de):
            self._mover_habilidad(p)
        orden = self.candidatas[:]
        self.rng.shuffle(orden)
        for c in orden:
            self._mover_dueno(c)

    def correr(self, quemado: int = 50, muestras: int = 100, progreso: bool = False) -> Resultado:
        for i in range(quemado):
            self.barrer()
            if progreso and (i + 1) % 25 == 0:
                print(f"  quemado {i + 1}/{quemado}")
        sec = defaultdict(int)
        duenos: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        suma, suma2 = defaultdict(float), defaultdict(float)
        for i in range(muestras):
            self.barrer()
            for c in self.d.cuentas:
                q = self.dueno[c]
                s = self.habilidad[q]
                sec[c] += q != c
                duenos[c][q] += 1
                suma[c] += s
                suma2[c] += s * s
            if progreso and (i + 1) % 25 == 0:
                print(f"  muestras {i + 1}/{muestras}")
        n = muestras
        moda = {c: max(duenos[c].items(), key=lambda kv: kv[1]) for c in self.d.cuentas}
        return Resultado(
            p_secundaria={c: sec[c] / n for c in self.d.cuentas},
            dueno_moda={c: m[0] for c, m in moda.items()},
            p_dueno_moda={c: m[1] / n for c, m in moda.items()},
            habilidad_media={c: suma[c] / n for c in self.d.cuentas},
            habilidad_sd={c: math.sqrt(max(0.0, suma2[c] / n - (suma[c] / n) ** 2)) for c in self.d.cuentas},
            aceptacion_habilidad=self.aceptadas / max(1, self.propuestas),
            barridos=quemado + muestras,
        )


class BayesianoConIdentidad:
    """Calificación en línea + inferencia de identidad periódica.

    Cada `cada_dias` días corre el MCMC de identidad sobre todo lo jugado hasta entonces
    (arrancando de las creencias en línea) y, para cada cuenta con P(secundaria) ≥ umbral,
    reemplaza su creencia por la habilidad posterior de su dueño: la cuenta nueva hereda
    lo que ya se sabía de la persona.
    """

    def __init__(self, base, previa: Previa = Previa(), cada_dias: int = 2, desde_dia: int = 0,
                 umbral: float = 0.5, quemado: int = 20, muestras: int = 30, semilla: int = 0) -> None:
        self.base = base
        if self.base.historial is None:
            self.base.historial = []
        self.previa, self.cada, self.desde, self.umbral = previa, cada_dias, desde_dia, umbral
        self.quemado, self.muestras, self.semilla = quemado, muestras, semilla
        self.nombre = base.nombre + "+id"
        self.ultimo: Resultado | None = None
        self.transferencias = 0

    # Interfaz de Sistema: se delega en la calificación en línea
    def estimar(self, cuenta):
        return self.base.estimar(cuenta)

    def prob_gana_a(self, a, b):
        return self.base.prob_gana_a(a, b)

    def actualizar(self, a, b, gana_a, filas=None, partida=""):
        self.base.actualizar(a, b, gana_a, filas, partida=partida)

    def fin_de_dia(self, dia: int) -> None:
        if dia < self.desde or (dia - self.desde) % self.cada:
            return
        datos = datos_de_historial(self.base.historial, self.base.calibracion)
        if not datos.partidas:
            return
        m = MuestreadorIdentidad(datos, self.previa, semilla=self.semilla + dia,
                                 habilidad_inicial=self.base.mu,
                                 sd_inicial={c: v ** 0.5 for c, v in self.base.var.items()})
        r = m.correr(self.quemado, self.muestras)
        self.ultimo = r
        for c, p in r.p_secundaria.items():
            if p >= self.umbral:
                self.base.mu[c] = r.habilidad_media[c]
                self.base.var[c] = max(r.habilidad_sd[c] ** 2, 40.0 ** 2)
                self.transferencias += 1
