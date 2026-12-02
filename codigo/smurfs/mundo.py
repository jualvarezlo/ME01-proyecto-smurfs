"""El mundo simulado: personas, cuentas y partidas 5 contra 5.

Es el programa generativo del proyecto escrito en Python directo (por velocidad). Las
mismas reglas, en el lenguaje de `ppl.py`, están en `modelo.py` para mundos pequeños.

    Habilidad(p)          ~ N(μ, σ²)                    una por PERSONA
    Dueño(c)              = la persona detrás de la cuenta c (oculto para el sistema)
    Desempeño(c, g)       ~ N(Habilidad(Dueño(c)), β²)
    Gana(A, g)            = Σ Desempeño(A) > Σ Desempeño(B)
    Estadísticas(c, g)    dependen de z = (Desempeño(c, g) − Desempeño(rival de línea, g)) / β
                          y de si su equipo ganó (w = ±1)

Un smurf es una cuenta SECUNDARIA: la abre una persona que ya tiene cuenta, empieza
con la calificación por defecto y nivel bajo, pero juega con la habilidad de su dueño.
La probabilidad de abrir una crece con la habilidad (los buenos jugadores son los que
smurfean). El grupo de campeones y el horario de juego son de la persona, así que sus
cuentas se parecen: esa es la evidencia para vincularlas.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .ppl import muestrear_poisson

ROLES = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY")


@dataclass
class Config:
    semilla: int = 7
    personas: int = 1000
    dias: int = 40
    rondas_por_dia: int = 12
    partidas_por_dia: float = 2.0      # media por persona; la actividad individual varía
    # Escala tipo MMR
    mu: float = 1500.0
    sigma: float = 350.0
    beta: float = 200.0                # ruido de desempeño de una persona en una partida
    # Campeones y roles
    campeones: int = 60
    pool_min: int = 3
    pool_max: int = 8
    prob_fuera_de_pool: float = 0.10
    prob_rol_principal: float = 0.85
    concentracion_horario: float = 1.5
    # Smurfs
    frac_smurfs: float = 0.06          # fracción de personas que abren una cuenta secundaria
    inclinacion_smurf: float = 3.0     # pendiente logística en σ: más habilidad, más smurfeo
    dia_smurfs: int = 15               # antes de este día no hay smurfs (las demás cuentas se asientan)
    prob_jugar_smurf: float = 0.6      # qué parte de sus partidas juega en la secundaria
    prob_disfraz_smurf: float = 0.0    # en la secundaria, P(elegir un campeón al azar para no delatarse)
    nivel_smurf: tuple = (30, 45)
    # Partida
    duracion_media_s: float = 1800.0
    duracion_desv_s: float = 300.0
    # Ruido de las estadísticas. `ruido_linea` es un choque común a TODAS las estadísticas
    # de un duelo (el enfrentamiento de campeones, un mal inicio): no se promedia sumando
    # rasgos, así que limita cuánto dicen las estadísticas sobre la habilidad.
    ruido_estadisticas: float = 0.08
    ruido_linea: float = 0.15
    # Cuánto pesa el desempeño (y por tanto la habilidad) en las estadísticas; 1 es el
    # mundo de los escenarios 1–3. En datos reales de LAN y NA las estadísticas dependen
    # de ganar tanto como aquí pero de la habilidad de 4 a 6 veces menos (b/s ≈ 0.05–0.09
    # contra ≈ 0.34): `peso_habilidad` = 0.15 reproduce ambas (b/s ≈ 0.08, c/s ≈ 0.58) sin tocar la dependencia de ganar.
    peso_habilidad: float = 1.0


@dataclass
class Persona:
    id: int
    habilidad: float
    rol: str
    pool: list[int]
    pesos_pool: list[float]
    actividad: float                   # partidas por día
    horario: float                     # ronda preferida del día
    cuentas: list["Cuenta"] = field(default_factory=list)


@dataclass
class Cuenta:
    id: str
    persona: Persona
    creada_dia: int
    nivel: int
    secundaria: bool = False
    partidas: int = 0

    def subir_nivel(self) -> None:
        self.partidas += 1
        if self.partidas % 3 == 0:
            self.nivel += 1


# Tasas por minuto (oro, cs, visión, daño) y por partida de 30 min (K, D, A), por rol.
BASE = {
    #            oro   cs   visión daño  K    D    A
    "TOP":     (390, 7.0, 0.6, 700, 4.5, 5.0, 5.0),
    "JUNGLE":  (380, 5.8, 0.9, 550, 5.0, 5.0, 8.0),
    "MIDDLE":  (410, 7.3, 0.7, 800, 5.5, 5.0, 6.0),
    "BOTTOM":  (430, 7.8, 0.6, 850, 6.0, 5.0, 6.0),
    "UTILITY": (270, 1.2, 2.2, 300, 1.5, 5.0, 12.0),
}


_poisson = muestrear_poisson  # exacta para cualquier tasa (ver ppl)


class Mundo:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.rng = random.Random(config.semilla)
        self.personas: list[Persona] = []
        self.cuentas: dict[str, Cuenta] = {}
        self._crear_personas()

    # --- Población ------------------------------------------------------------------

    def _nueva_cuenta(self, persona: Persona, dia: int, nivel: int, secundaria: bool) -> Cuenta:
        cuenta = Cuenta(f"c{len(self.cuentas) + 1:05d}", persona, dia, nivel, secundaria)
        persona.cuentas.append(cuenta)
        self.cuentas[cuenta.id] = cuenta
        return cuenta

    def _crear_personas(self) -> None:
        c, rng = self.config, self.rng
        for i in range(c.personas):
            tam = rng.randint(c.pool_min, c.pool_max)
            pool = rng.sample(range(1, c.campeones + 1), tam)
            pesos = [rng.gammavariate(1.0, 1.0) for _ in pool]
            persona = Persona(
                id=i,
                habilidad=rng.gauss(c.mu, c.sigma),
                rol=rng.choice(ROLES),
                pool=pool,
                pesos_pool=pesos,
                actividad=rng.gammavariate(2.0, c.partidas_por_dia / 2.0),
                horario=rng.uniform(0, c.rondas_por_dia),
            )
            self.personas.append(persona)
            nivel = min(1500, 30 + int(rng.gammavariate(2.0, 120.0)))
            self._nueva_cuenta(persona, 0, nivel, secundaria=False)

    def abrir_smurfs(self, dia: int) -> list[Cuenta]:
        """Las personas elegidas abren su cuenta secundaria. Muestreo ponderado sin reemplazo."""
        c, rng = self.config, self.rng
        n = round(c.frac_smurfs * len(self.personas))
        candidatos = list(self.personas)
        pesos = [1 / (1 + math.exp(-c.inclinacion_smurf * (p.habilidad - c.mu) / c.sigma))
                 for p in candidatos]
        nuevas = []
        for _ in range(n):
            elegida = rng.choices(range(len(candidatos)), weights=pesos)[0]
            persona = candidatos.pop(elegida)
            pesos.pop(elegida)
            nuevas.append(self._nueva_cuenta(persona, dia, rng.randint(*c.nivel_smurf), secundaria=True))
        return nuevas

    # --- Quién juega ----------------------------------------------------------------

    def _peso_horario(self, persona: Persona, ronda: int) -> float:
        c = self.config
        angulo = 2 * math.pi * (ronda - persona.horario) / c.rondas_por_dia
        # Normalizado para que el promedio sobre el día sea 1 (Bessel I0 por suma directa).
        norma = sum(math.exp(c.concentracion_horario * math.cos(2 * math.pi * k / c.rondas_por_dia))
                    for k in range(c.rondas_por_dia)) / c.rondas_por_dia
        return math.exp(c.concentracion_horario * math.cos(angulo)) / norma

    def quienes_juegan(self, dia: int, ronda: int, ocupadas: set[str]) -> list[tuple[Cuenta, str]]:
        """Cuentas que entran a la cola en esta ronda, con el rol que piden."""
        c, rng = self.config, self.rng
        entradas = []
        for persona in self.personas:
            if any(ct.id in ocupadas for ct in persona.cuentas):
                continue
            p = persona.actividad / c.rondas_por_dia * self._peso_horario(persona, ronda)
            if rng.random() >= min(1.0, p):
                continue
            cuenta = persona.cuentas[0]
            secundarias = [ct for ct in persona.cuentas if ct.secundaria and ct.creada_dia <= dia]
            if secundarias and rng.random() < c.prob_jugar_smurf:
                cuenta = secundarias[0]
            if rng.random() < c.prob_rol_principal:
                rol = persona.rol
            else:
                rol = rng.choice([r for r in ROLES if r != persona.rol])
            entradas.append((cuenta, rol))
        return entradas

    # --- Una partida ----------------------------------------------------------------

    def campeon(self, cuenta: Cuenta) -> int:
        persona = cuenta.persona
        if cuenta.secundaria and self.rng.random() < self.config.prob_disfraz_smurf:
            return self.rng.randint(1, self.config.campeones)
        if self.rng.random() < self.config.prob_fuera_de_pool:
            return self.rng.randint(1, self.config.campeones)
        return self.rng.choices(persona.pool, weights=persona.pesos_pool)[0]

    def jugar(self, equipo_a: dict[str, Cuenta], equipo_b: dict[str, Cuenta]) -> dict:
        """equipo_x: rol → cuenta. Devuelve el resultado y una fila por jugador."""
        c, rng = self.config, self.rng
        desempeno = {}
        for equipo in (equipo_a, equipo_b):
            for rol, cuenta in equipo.items():
                desempeno[cuenta.id] = rng.gauss(cuenta.persona.habilidad, c.beta)
        suma_a = sum(desempeno[ct.id] for ct in equipo_a.values())
        suma_b = sum(desempeno[ct.id] for ct in equipo_b.values())
        gana_a = suma_a > suma_b
        duracion = min(3000.0, max(900.0, rng.gauss(c.duracion_media_s, c.duracion_desv_s)))
        minutos = duracion / 60.0

        choque = {rol: rng.gauss(0.0, c.ruido_linea) for rol in equipo_a}
        filas = []
        for equipo, rival, gano, codigo, lado in ((equipo_a, equipo_b, gana_a, 100, 1.0),
                                                  (equipo_b, equipo_a, not gana_a, 200, -1.0)):
            for rol, cuenta in equipo.items():
                z = c.peso_habilidad * (desempeno[cuenta.id] - desempeno[rival[rol].id]) / c.beta
                w = 1.0 if gano else -1.0
                filas.append(self._estadisticas(cuenta, rol, codigo, gano, z, w, minutos,
                                                lado * choque[rol]))
        return {"gana_a": gana_a, "duracion_s": round(duracion), "filas": filas}

    def _estadisticas(self, cuenta: Cuenta, rol: str, equipo: int, gano: bool,
                      z: float, w: float, minutos: float, choque: float = 0.0) -> dict:
        rng = self.rng
        oro, cs, vision, dano, k, d, a = BASE[rol]
        sd = self.config.ruido_estadisticas
        ruido = lambda: math.exp(choque + rng.gauss(0.0, sd))  # noqa: E731
        escala = minutos / 30.0
        return {
            "cuenta": cuenta.id,
            "equipo": equipo,
            "gano": int(gano),
            "rol": rol,
            "campeon": f"C{self.campeon(cuenta):02d}",
            "nivel_cuenta": cuenta.nivel,
            # K/D/A dependen mucho de ganar (lección de lol-coach: confundidos con el resultado)
            "asesinatos": _poisson(rng, k * escala * math.exp(0.25 * z + 0.35 * w + 2 * choque)),
            "muertes": _poisson(rng, d * escala * math.exp(-0.20 * z - 0.35 * w - 2 * choque)),
            "asistencias": _poisson(rng, a * escala * math.exp(0.05 * z + 0.30 * w)),
            "oro": round(minutos * oro * (1 + 0.06 * z + 0.05 * w) * ruido()),
            "cs": round(minutos * cs * (1 + 0.07 * z + 0.02 * w) * ruido()),
            "vision": round(minutos * vision * (1 + 0.03 * z + 0.02 * w) * ruido()),
            "dano": round(minutos * dano * (1 + 0.08 * z + 0.06 * w) * ruido()),
        }

    def prob_real_gana_a(self, equipo_a, equipo_b) -> float:
        """P(gana A | habilidades reales) = Φ((ΣA − ΣB) / (√10 β))."""
        dif = (sum(ct.persona.habilidad for ct in equipo_a.values())
               - sum(ct.persona.habilidad for ct in equipo_b.values()))
        return 0.5 * (1 + math.erf(dif / (math.sqrt(10) * self.config.beta) / math.sqrt(2)))
