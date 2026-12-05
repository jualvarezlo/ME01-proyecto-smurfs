# Hechos del sistema (contexto compartido para los entregables)

Resumen técnico sacado del código (`codigo/smurfs/*.py`, los scripts de `codigo/`) y de
[`codigo/ARQUITECTURA.md`](../../codigo/ARQUITECTURA.md). Es la **fuente de verdad** para los documentos
a, b, c y e: todos usan estos nombres y números. Los resultados de los experimentos son del literal f; los
demás documentos no los analizan.

## 1. Título y propósito

**Título:** Emparejamiento y detección de smurfs con modelos probabilísticos de universo abierto.

En un juego competitivo 5 contra 5 (un MOBA al estilo de League of Legends), el emparejador arma partidas
parejas usando una calificación de cada cuenta. Un *smurf* es una persona de mucha habilidad que juega
desde una cuenta nueva: la cuenta empieza con una calificación baja, gana con facilidad y deja partidas
desbalanceadas para los otros nueve jugadores hasta que el sistema la ubica.

El sistema ve **cuentas**, pero la habilidad es de las **personas**, y no sabe cuántas personas hay detrás
de las cuentas ni de quién es cada una. Es la incertidumbre de existencia y de identidad de AIMA sección 18.2; el
libro llama *sybils* a las identidades múltiples de un usuario y *ataque Sybil* a su uso para engañar un
sistema de reputación [1, p. 648]. Un smurf es un sybil en un sistema de calificación.

La aplicación responde:

1. ¿Qué tan bien recupera cada sistema la habilidad real y qué tan parejas salen las partidas?
2. ¿Cuántas partidas tarda cada sistema en ubicar a un smurf y cuántas partidas desbalanceadas causa
   mientras tanto?
3. ¿Puede la inferencia de identidad encontrar qué cuentas son secundarias y quién es su dueño?
4. ¿Qué queda de lo anterior cuando las estadísticas por partida dicen tan poco de la habilidad como en
   partidas reales?

LoL es el caso motivador y la fuente de los datos reales; los documentos hablan de un MOBA 5 contra 5
genérico.

## 2. Restricciones del curso que cumple

- **Lenguaje:** Python ≥ 3.9 con solo la biblioteca estándar. Sin librería de estructuras de datos (la
  regla permite una; no se usó ninguna).
- **Desde cero:** el lenguaje probabilístico, MH, Gibbs, ADF, Kalman, la eliminación gaussiana, log Φ
  estable, la Dirichlet-multinomial, el muestreo de Poisson, Spearman y el AUC. Nada de NumPy, PyMC, Stan,
  Pyro, `trueskill`.
- **matplotlib:** autorizado por el profesor el 2 de diciembre de 2026 solo para graficar. Lo importa solo
  `graficar.py`, que dibuja CSV ya calculados.
- **uv** (opcional): fija Python 3.12 (`.python-version`) para que todo el grupo corra lo mismo.
  `pyproject.toml` no declara dependencias; matplotlib va en el grupo opcional `graficas`.
- Pruebas: 54 (`unittest`, unos 15 s, sin red). Pasan con Python 3.9.6, 3.12.13, 3.13.5 y 3.14.

## 3. Relación con el capítulo 18 (el «al menos 50 %»)

| Sección de AIMA | Qué se usa | Módulo |
|---|---|---|
| 18.1 RPM; 18.1.2 calificación de jugadores (pp. 646–647) | Habilidad(persona) ~ N(μ, σ²), Desempeño ~ N(Habilidad, β²), equipo = suma de desempeños; TrueSkill; el libro sugiere incluir el rol en el equipo y tipos de desempeño | `modelo.py`, `bayes.py`, `estadisticas.py` |
| 18.2 OUPM (pp. 648–655) | Número de personas desconocido; Dueño(cuenta) incierto; sybils; MCMC sobre mundos posibles (18.2.2), con movimientos locales que cambian la estructura | `modelo.py`, `identidad.py` |
| 18.3 Seguir un mundo complejo (pp. 655–659) | Asociación de datos (qué cuentas son de la misma persona); restricción de que una persona no juega dos cuentas en una partida | `identidad.py` |
| 18.4 Programas como modelos (pp. 660–664) | Programa generativo con `sample`/`observe`; distribución sobre trazas; ponderación por verosimilitud y MCMC sobre trazas (18.4.5) | `ppl.py`, `modelo.py`, `mundo.py` |
| 13.4.2 MCMC (Gibbs, MH) | Base de los muestreadores | `ppl.py`, `identidad.py` |
| 14.4 Filtro de Kalman | Duelos de línea como observaciones lineal-gaussianas | `bayes.py` |

Notas bibliográficas del cap. 18 que respaldan las piezas: Elo (1978) ≈ Thurstone Caso V (1927); TrueSkill
(Herbrich et al., 2007; Minka et al., 2018) se basa en Glickman (1999); Pasula et al. (1999, 2003) para
identidad y MCMC de asociación; BLOG (Milch et al., 2005); Wingate et al. (2011) [1, pp. 665–668].

## 4. El modelo

```
para cada cuenta c:
    Secundaria(c) ~ Bernoulli(π)        π = 0,30 si nivel(c) < 60; 0,02 en modelo.py y 0 en identidad.py si nivel ≥ 60
    si es principal:  es la cuenta de una persona NUEVA;  Habilidad(persona) ~ N(μ, σ²)
    si es secundaria: Dueño(c) ~ Uniforme(personas existentes)
    #Personas = #cuentas principales    (número desconocido de objetos)
Desempeño(c, g) ~ N(Habilidad(Dueño(c)), β²)
Gana A ⇔ Σ_A Desempeño > Σ_B Desempeño   ⇒  P(gana A) = Φ((Σ_A s − Σ_B s) / (√10 β))
Campeones(persona) ~ Dirichlet(α), α = 0,05, compartidos por todas sus cuentas (se integra: Dirichlet-multinomial)
Duelo(i, j, g): I ~ N(A₀ + B (s_i − s_j)/β + C·w, S²)    por rol, contra el rival de la misma línea
Restricción dura: una persona no juega dos cuentas en la misma partida
```

Valores por defecto: μ = 1500, σ = 350, β = 200 (`modelo.Previa`, `mundo.Config`). La escala es tipo MMR.

Consultas: P(Secundaria(c)); P(Dueño(c₁) = Dueño(c₂)); E[Habilidad(Dueño(c))]; para emparejar,
P(gana A) según la creencia actual.

## 5. Inferencia implementada

### 5.1 Motor probabilístico genérico (`ppl.py`, sección 18.4)

- Un modelo es una función de Python que recibe un contexto `m` y llama `m.sample(dirección,
  distribución)`, `m.observe(distribución, valor)` y `m.factor(log_peso)`.
- Distribuciones: `Normal`, `Bernoulli`, `Categorica`, `UniformeEntera`, `Poisson`, `Gamma`.
- Cada ejecución deja una **traza** (elecciones con dirección, valor y log p). El número de elecciones
  puede cambiar entre ejecuciones (universo abierto).
- `ponderacion_por_verosimilitud`: corre el programa con la previa como propuesta y pondera por `observe`.
- `metropolis_hastings`: MH de un sitio sobre trazas («lightweight MH», Wingate et al., 2011). Elige una
  dirección al azar, propone de la previa (o caminata aleatoria para continuas), vuelve a correr el
  programa reutilizando el resto y acepta con
  `log α = log p(T') − log p(T) + log|T| − log|T'| + [log q(viejo) + Σ log p(desechadas)] − [log q(nuevo) + Σ log p(frescas)]`.
  Si la propuesta obliga a reutilizar un valor que dejó de ser válido, la traza se marca irreversible y se
  rechaza; sin eso, la cadena sesgaba (P(n = 1) = 0,78 contra 0,12 exacto en la prueba de universo
  abierto).
- `muestrear_poisson`: inversión exacta por tramos de λ ≤ 30.
- Validación: el ejemplo de dos jugadores de la sección 18.1.2 (P(A mejor | A ganó) = 3/4) y un mundo abierto de
  juguete enumerado por completo (`pruebas/test_ppl.py`, `test_modelo.py`).

`modelo.py` escribe el modelo del proyecto en ese lenguaje (definición «de libro», mundos pequeños).
`mundo.py` e `identidad.py` implementan el mismo modelo a escala en Python directo, porque el MH genérico
vuelve a correr el programa entero por cada propuesta.

### 5.2 Calificación en línea (`bayes.py`, sección 18.1.2 y TrueSkill)

Creencia N(μ, σ²) por cuenta; después de cada partida, filtrado de densidad supuesta (ADF):

```
c² = 10β² + Σ σ²,   t = (Σ_ganador μ − Σ_perdedor μ) / c
v(t) = φ(t)/Φ(t),   w(t) = v(t)(v(t) + t)
μ ← μ ± σ²/c · v,   σ² ← σ²(1 − σ²/c² · w)
```

Antes de cada partida se suma τ² = 5² a cada varianza (la habilidad deriva). Con calibración
(`bayes+est`), cada duelo de línea es una observación lineal-gaussiana sobre (s_i − s_j) y entra con una
actualización de Kalman sobre la media y la varianza de cada cuenta. La covarianza que el duelo crea entre
las dos cuentas no se guarda: cada cuenta conserva una creencia gaussiana independiente, como en TrueSkill.

### 5.3 Duelos de línea (`estadisticas.py`, idea de TrueSkill 2)

- Rasgos por jugador: log1p de oro/min, cs/min, daño/min, visión/min, y log((K + A + 1)/(D + 1)).
- Duelo = diferencia contra el rival del mismo rol (casi todas las estadísticas suben con ganar; el rival de
  línea es el único punto de comparación honesto).
- Calibración por rol con mínimos cuadrados (eliminación gaussiana propia, con cresta 1e-6):
  1. Por rasgo k: x_k ≈ α_k + b_k (s_i − s_j)/β + c_k w; peso a_k = max(0, b_k)/var_k, normalizado.
  2. Índice I = Σ a_k x_k; ajuste I ≈ A₀ + B (s_i − s_j)/β + C w, varianza residual S².
- **B/S** = cuánto dice un duelo de la habilidad; **C/S** = cuánto dice de ganar.
- La calibración se hace en un mundo aparte (semilla + 1000, sin smurfs) y se guarda en
  `datos/calibracion-sim-s<semilla>.json`.

### 5.4 Identidad (`identidad.py`, sección 18.2–18.3)

Estado: Dueño(c) para cada cuenta candidata (nivel < 60) y Habilidad(p) por persona. Arranca en universo
cerrado (cada cuenta es su propia persona). Un barrido:

1. **Habilidad(p):** Metropolis con caminata aleatoria; la verosimilitud se recalcula solo sobre las
   partidas y duelos de las cuentas de p.
2. **Dueño(c):** Gibbs entre «es su propia persona» y las K = 10 personas más parecidas por campeones
   (bloqueo tipo canopy, McCallum et al., 2000). La opción «persona nueva» usa 3 variables auxiliares
   (algoritmo 8 de Neal, 2000). Se excluyen las personas que coinciden con c en alguna partida. Los grupos
   de campeones entran integrados (Dirichlet-multinomial colapsada).

Salida: P(secundaria) por cuenta, dueño más probable, habilidad posterior.

`BayesianoConIdentidad` (`bayes+id`, `bayes+est+id`): cada 2 días simulados, desde el día de los smurfs,
corre el MCMC (20 barridos de quemado + 30 muestras) sobre todo lo jugado. Cada cuenta con
P(secundaria) ≥ 0,5 hereda la creencia posterior de su dueño.

### 5.5 Línea base: Elo (`calificacion.py`)

Elo por equipos: compara el promedio de cada equipo y todos reciben el mismo cambio. K = 32, inicial 1500.
`elo-k64` usa K = 64 en las 10 primeras partidas de cada cuenta (como partidas de clasificación).

Todos los sistemas cumplen la interfaz `Sistema`: `estimar(cuenta)`, `prob_gana_a(equipo_a, equipo_b)`,
`actualizar(equipo_a, equipo_b, gana_a, filas, partida)`.

## 6. Simulador (`mundo.py`, `simulador.py`, `emparejamiento.py`)

Valores por defecto de `mundo.Config`:

| Parámetro | Valor | Qué es |
|---|---|---|
| `personas` | 1000 | |
| `dias`, `rondas_por_dia` | 40, 12 | |
| `partidas_por_dia` | 2,0 | media por persona; la actividad individual varía |
| `mu`, `sigma`, `beta` | 1500, 350, 200 | |
| `campeones` | 60 | |
| `pool_min`, `pool_max` | 3, 8 | tamaño del grupo de campeones de cada persona |
| `prob_fuera_de_pool` | 0,10 | |
| `prob_rol_principal` | 0,85 | |
| `concentracion_horario` | 1,5 | horario preferido, von Mises sobre las 12 rondas |
| `frac_smurfs` | 0,06 | fracción de personas que abre una cuenta secundaria |
| `inclinacion_smurf` | 3,0 | pendiente logística en σ: más habilidad, más smurfeo |
| `dia_smurfs` | 15 | antes de ese día no hay smurfs |
| `prob_jugar_smurf` | 0,6 | parte de sus partidas que juega en la secundaria |
| `prob_disfraz_smurf` | 0,0 | P(elegir un campeón al azar en la secundaria) |
| `nivel_smurf` | (30, 45) | nivel inicial de la secundaria |
| `duracion_media_s`, `duracion_desv_s` | 1800, 300 | |
| `ruido_estadisticas`, `ruido_linea` | 0,08, 0,15 | ruido propio y choque común por línea |
| `peso_habilidad` | 1,0 | cuánto pesa la habilidad en las estadísticas; 0,15 en el escenario 4 |

Partida: se muestrea el desempeño de cada jugador y gana el equipo con mayor suma. Las estadísticas
dependen de z (diferencia de desempeño contra el rival de línea, en unidades de β, por `peso_habilidad`),
de ganar y del choque común de la línea. Asesinatos, muertes y asistencias son Poisson.

Bucle por ronda (`simulador.py`): las cuentas activas entran a la cola con su rol → el emparejador arma
partidas → se juega cada partida → el sistema actualiza → se escribe en SQLite.

Emparejador: cola por roles (5 roles). La entrada que más lleva esperando es el ancla. Para cada rol busca,
por bisección, los 2 jugadores más cercanos a su calificación dentro de una ventana que crece con la espera
(`ventana_base` = 100, `ventana_por_ronda` = 75). De las 2⁵ = 32 formas de repartir cada pareja entre los
equipos elige la que deja P(gana A) más cerca de 0,5. Tras `espera_maxima` = 6 rondas sin partida, la
entrada sale de la cola.

## 7. Datos

Mismo esquema SQLite para partidas simuladas y reales:

| Tabla | Columnas |
|---|---|
| `partidas` | id, inicio_ms, duracion_s, cola, parche, remake (duración < 300 s) |
| `participantes` | partida, cuenta (hash), equipo (100/200), gano, rol, campeon, nivel_cuenta, asesinatos, muertes, asistencias, oro, cs, vision, dano |
| `rangos` (reales) | cuenta, cola, tier, division, lp, victorias, derrotas, consultado |
| `verdad_cuentas` (simulación) | cuenta, persona, habilidad, secundaria, creada_dia |
| `verdad_partidas` (simulación) | partida, dia, prob_a_real, prob_a_sistema, hay_smurf |
| `calificaciones` (simulación) | partida, cuenta, calificación antes de la partida |
| `config` (simulación) | parámetros de la corrida |

Datos reales (`riot.py`, `datos.py`, `reales.py`, `descargar.py`):

- API de Riot [24]: Account-V1 y Match-V5 por ruta regional; League-V4 por plataforma. Cola 420
  (clasificatoria Solo/Dúo). Limitador propio de 12 solicitudes/s y 90 cada 2 min, con registro en disco.
- La clave va en `codigo/.env` (plantilla `.env.example`), fuera de git.
- Anonimización: cada puuid se guarda como sha256(sal + puuid) truncado a 12 caracteres. La sal y los JSON
  crudos no salen de `codigo/datos/`.
- Rango como habilidad externa: puntos = 400·tier + 100·división + LP; habilidad ≈ 300 + puntos (Oro IV =
  1500). Se usa para calibrar y para arrancar el MCMC, nunca para evaluar.
- Descargas usadas: LAN desde una cuenta semilla (320 partidas sin remakes, 2864 cuentas) y NA desde la
  escalera Challenger + Grandmaster (596 partidas, 1079 cuentas).

## 8. Métricas (`metricas.py`)

- **Partida desbalanceada:** P(gana A) real fuera de [0,25; 0,75].
- **Spearman** [18]: calificación final contra habilidad real, en cuentas principales con al menos 10
  partidas.
- **Brier** [19] del sistema: error cuadrático de P(gana A) del sistema contra el resultado.
- **Partidas hasta ubicar un smurf:** la secundaria queda ubicada la primera vez que su percentil de
  calificación llega a su percentil de habilidad real, con tolerancia 0,10. Percentiles porque Elo y la
  habilidad tienen escalas distintas.
- **Identidad:** AUC de P(secundaria) calculada como Mann-Whitney [20], precisión y exhaustividad con
  umbral 0,5, y fracción de aciertos con el dueño correcto.
- **Control placebo en datos reales** (`identidad_real.py`): cuentas de nivel ≥ 100, emparejadas por
  número de partidas, se marcan como nivel 1; la fracción de placebos marcados estima las falsas alarmas.

## 9. Escenarios (detalle y resultados en el literal f)

Todas las corridas: 1000 personas, 40 días, semillas 1 a 5.

| # | Escenario | Configuración | Sistemas |
|---|---|---|---|
| 1 | Escalera sin smurfs | `frac_smurfs` = 0 | elo, elo-k64, bayes, bayes+est |
| 2 | Escalera con smurfs | 6 % de las personas abre secundaria el día 15 | los 6 |
| 3 | Identidad con disfraz | `prob_disfraz_smurf` = 0; 0,5; 0,9; MCMC fuera de línea (30 + 60 barridos) | bayes+est + MCMC |
| 4 | Estadísticas débiles | escenarios 2 y 3 (sin disfraz) con `peso_habilidad` = 0,15 | los 6 + MCMC |
| R | Datos reales de NA | identidad con control placebo (3 cadenas de 200 + 400 barridos, 3 sorteos de placebos) | MCMC |

## 10. Archivos y comandos

```
codigo/
├── simular.py          CLI: una escalera simulada → datos/sim-<sistema>-s<semilla>.db + métricas
├── escenarios.py       CLI: escenarios 1–4 con varias semillas → resultados/
├── descargar.py        CLI: partidas reales de la API de Riot → datos/*.db
├── identidad_real.py   CLI: identidad sobre partidas reales con placebo → resultados/
├── exportar_figuras.py CLI: CSV de cada figura → resultados/figuras/
├── graficar.py         CLI: dibuja esos CSV con matplotlib → PNG y PDF
├── smurfs/             ppl, modelo, mundo, emparejamiento, calificacion, bayes, estadisticas,
│                       identidad, simulador, metricas, riot, datos, reales
├── pruebas/            unittest, 54 pruebas
├── resultados/         CSV y resúmenes (en git)
└── datos/              (fuera de git) bases, JSON crudos, sal, calibraciones, registro de tasa
```

Opciones de `simular.py`: `--sistema {elo, elo-k64, bayes, bayes+est, bayes+id, bayes+est+id}`,
`--personas`, `--dias`, `--dia-smurfs`, `--frac-smurfs`, `--semilla` (7 por defecto),
`--peso-habilidad`, `--salida`. Unos 2 s por corrida con `bayes`; los sistemas con identidad tardan de 20
a 40 s.

Opciones de `escenarios.py`: `--escenarios` (1 2 3 4), `--semillas` (1 2 3 4 5). Todo junto, unos 20 min.

Opciones de `descargar.py`: `semilla` ("Nombre#TAG"), `--por-cuenta` (20), `--max-partidas` (300),
`--plataforma` (la1), `--region`, `--apex {challenger, grandmaster, master}`, `--bd`, `--rangos`,
`--rangos-min-partidas` (2), `--importar DIR`.

Opciones de `identidad_real.py`: `--bd` (datos/na1-apex.db), `--cadenas` (3), `--quemado` (200),
`--muestras` (400), `--placebos` (3), `--salida`.

`exportar_figuras.py` y `graficar.py`: `--figuras` (por defecto todas).
