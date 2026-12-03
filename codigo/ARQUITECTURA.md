# Arquitectura del código

Referencia técnica para quien lea o cambie el código: qué hace cada módulo, cómo fluye la información,
qué modelo y qué algoritmo implementa cada pieza, y por qué se tomaron ciertas decisiones. Cómo correrlo
está en [`README.md`](README.md).

## Vista general

Hay dos fuentes de partidas y un solo formato: tanto el simulador como el descargador escriben una base
SQLite con las tablas `partidas` y `participantes`. Todo lo que infiere lee esas tablas, así que el mismo
código corre sobre partidas simuladas (con verdad de terreno) y reales (sin ella).

```
                ┌──────────────┐                         ┌──────────────┐
 Config ──────► │  mundo.py    │  personas, cuentas,     │  riot.py     │ ◄── API de Riot
                │  (generador) │  smurfs, partidas       │  datos.py    │     (Account, Match, League)
                └──────┬───────┘                         └──────┬───────┘
                       │ cola                                    │ JSON Match-V5 → hash salado
                ┌──────▼──────────┐   P(gana A)   ┌──────────┐  │
                │ emparejamiento  │ ◄──────────── │ Sistema  │  │
                └──────┬──────────┘               │ (Elo,    │  │
                       │ partida                  │ Bayes…)  │  │
                ┌──────▼──────────┐  resultado +  │          │  │
                │ simulador.py    │ ────────────► │actualizar│  │
                └──────┬──────────┘  estadísticas └──────────┘  │
                       ▼                                         ▼
            SQLite: partidas, participantes          SQLite: partidas, participantes, rangos
            + verdad_cuentas, verdad_partidas,
              calificaciones, config
                       │                                         │
                       └──────────────┬──────────────────────────┘
                                      ▼
             bayes.py (recalificar, calibrar) · estadisticas.py (duelos) · reales.py (rango)
             identidad.py (MCMC de dueños y habilidades) · metricas.py (solo con verdad)
                                      ▼
                     escenarios.py, identidad_real.py → resultados/
```

## Módulos

| Módulo | Responsabilidad | Capítulo 18 |
|---|---|---|
| `smurfs/ppl.py` | Lenguaje probabilístico embebido: `sample`, `observe`, `factor`; trazas; ponderación por verosimilitud; MH de un sitio | §18.4 |
| `smurfs/modelo.py` | El modelo del proyecto escrito en `ppl.py` (mundos pequeños, validación) | §18.1, §18.2 |
| `smurfs/mundo.py` | El mismo modelo como generador rápido en Python directo | §18.4 (programa generativo) |
| `smurfs/emparejamiento.py` | Emparejador por roles | — (consumidor de la inferencia) |
| `smurfs/calificacion.py` | Interfaz `Sistema` y Elo por equipos (línea base) | — |
| `smurfs/bayes.py` | Calificación bayesiana en línea (ADF + Kalman) | §18.1.2 |
| `smurfs/estadisticas.py` | Duelos de línea, modelo de observación y su calibración | §18.1 (evidencia individual) |
| `smurfs/identidad.py` | MCMC de dueños y habilidades; integración en línea | §18.2, §18.3 |
| `smurfs/simulador.py` | Bucle cola → emparejador → partida → sistema; escribe SQLite | — |
| `smurfs/metricas.py` | Métricas contra la verdad del simulador | — |
| `smurfs/riot.py` | Cliente HTTP de la API de Riot con limitador de tasa | — |
| `smurfs/datos.py` | Esquema SQLite e ingesta anonimizada | — |
| `smurfs/reales.py` | Rango público como medida externa de habilidad | — |

Scripts: `simular.py` (una corrida), `escenarios.py` (escenarios 1–4 con varias semillas),
`descargar.py` (partidas reales), `identidad_real.py` (identidad sobre partidas reales con control
placebo), `exportar_figuras.py` (tablas para las figuras del literal f) y `graficar.py` (las dibuja con
matplotlib, el único paquete externo, autorizado solo para graficar).

## El modelo

Universo abierto (§18.2): el sistema ve cuentas, pero la habilidad es de las personas, y no se sabe
cuántas personas hay.

```
para cada cuenta c:
    Secundaria(c) ~ Bernoulli(π(nivel(c)))      π = 0,30 si nivel < 60; si no, c es principal
    si es principal:  Habilidad(persona nueva) ~ N(μ, σ²)
    si es secundaria: Dueño(c) ~ Uniforme(personas)
Desempeño(c, g) ~ N(Habilidad(Dueño(c)), β²)
Gana A ⇔ Σ_A Desempeño > Σ_B Desempeño        ⇒ P(gana A) = Φ((Σ_A s − Σ_B s) / (√10 β))
Campeones(persona) ~ Dirichlet(α)              compartido por todas sus cuentas (α = 0,05)
Duelo(i, j, g): I ~ N(A₀ + B (s_i − s_j)/β + C w, S²)   por rol, contra el rival de línea
```

Restricción dura: una persona no juega dos cuentas en la misma partida.

Valores por defecto: μ = 1500, σ = 350, β = 200 (`modelo.Previa`, `mundo.Config`).

## Inferencia

### Motor genérico (`ppl.py`)

- **Ponderación por verosimilitud**: corre el programa con la previa como propuesta y pondera por
  `observe`. Sirve para validar.
- **MH de un sitio sobre trazas** (Wingate et al., 2011): elige una dirección de la traza, propone un
  valor nuevo (de la previa o, para continuas, por caminata aleatoria), vuelve a correr el programa
  reutilizando el resto y acepta con la razón que corrige el cambio de dimensión (direcciones que
  aparecen o desaparecen). Si la propuesta obliga a reutilizar una dirección cuyo valor dejó de ser
  válido, la traza se marca irreversible y se rechaza: sin eso la cadena no es reversible y sesga
  (en la prueba de universo abierto daba P(n = 1) = 0,78 contra 0,12 exacto).
- `muestrear_poisson`: inversión exacta por tramos de λ ≤ 30 (la inversión directa no termina para
  λ grande porque exp(−λ) se vuelve 0).

Pruebas contra respuestas exactas: el ejemplo de dos jugadores de §18.1.2 (P(A mejor | A ganó) = 3/4)
y un mundo abierto de juguete enumerado por completo (`pruebas/test_ppl.py`, `test_modelo.py`).

### Calificación en línea (`bayes.py`)

Una creencia N(μ, σ²) por cuenta. Tras cada partida, filtrado de densidad supuesta (ADF, como TrueSkill):

```
c² = 10β² + Σ σ²,   t = (Σ_ganador μ − Σ_perdedor μ) / c
v(t) = φ(t)/Φ(t),   w(t) = v(t)(v(t) + t)
μ ± σ²/c · v,       σ² ← σ²(1 − σ²/c² · w)
```

Antes de cada partida se suma τ² = 5² a cada varianza (la habilidad deriva). Con calibración, cada duelo
de línea es una observación lineal-gaussiana sobre (s_i, s_j) y se incorpora con una actualización de
Kalman exacta.

### Duelos de línea (`estadisticas.py`)

Rasgos por jugador: log1p de oro/min, cs/min, daño/min y visión/min, y log de (K + A + 1)/(D + 1). El
duelo es la diferencia contra el rival del mismo rol, que es el único punto de comparación honesto
(casi todas las estadísticas suben con ganar). La calibración, por rol y por mínimos cuadrados:

1. Para cada rasgo k, ajusta x_k ≈ α_k + b_k·(s_i − s_j)/β + c_k·w. El peso es a_k = max(0, b_k)/var_k
   (pendiente de habilidad sobre varianza residual, como en una combinación de mínima varianza), y los
   pesos se normalizan. El recorte a ≥ 0 se agregó porque, con 123 duelos reales, un peso negativo
   volteaba el índice.
2. Con el índice I = Σ a_k x_k, ajusta I ≈ A₀ + B·(s_i − s_j)/β + C·w y su varianza residual S².

La habilidad usada para calibrar es una calificación previa solo con resultados (simulación) o el rango
público (datos reales). Las dos tienen error, así que B sale atenuado: la evidencia de las estadísticas
queda subestimada, no inflada. **B/S** («cuánto dice el duelo de la habilidad») y **C/S** («cuánto dice
de ganar») son los dos números con que se compara el simulador contra los datos reales.

### Identidad (`identidad.py`)

Estado: Dueño(c) para cada cuenta candidata (nivel < 60) y Habilidad(p) por persona. Un barrido:

1. **Habilidad(p)**: Metropolis con caminata aleatoria. La verosimilitud se recalcula solo sobre las
   partidas y duelos de las cuentas de p, con las sumas por partida mantenidas al día.
2. **Dueño(c)**: Gibbs restringido entre «es su propia persona» y las K = 10 personas más parecidas por
   campeones (bloqueo tipo canopy; comparar contra todas no escala). La opción «persona nueva» usa 3
   variables auxiliares (algoritmo 8 de Neal, 2000). Se excluyen las personas que coinciden con c en
   alguna partida. Los grupos de campeones entran integrados (Dirichlet-multinomial colapsado).

`BayesianoConIdentidad` corre ese MCMC cada 2 días simulados sobre todo lo jugado. Cada cuenta con
P(secundaria) ≥ 0,5 hereda la creencia posterior de su dueño.

## Simulador (`mundo.py`, `simulador.py`)

- **Personas**: habilidad ~ N(1500, 350²), rol principal (85 % de sus partidas), grupo de 3 a 8
  campeones, horario preferido (von Mises sobre 12 rondas por día).
- **Smurfs**: desde el día 15, el 6 % de las personas abre una cuenta secundaria (nivel 30 a 45). La
  probabilidad de abrirla crece con la habilidad (`inclinacion_smurf` = 3). Cuando la persona juega,
  usa la secundaria con probabilidad 0,6. Con `prob_disfraz_smurf`, la secundaria elige un campeón al
  azar para no delatarse.
- **Partidas**: el desempeño de cada jugador se muestrea y gana el equipo con mayor suma. Las
  estadísticas dependen de z (la diferencia de desempeño contra el rival de línea, en unidades de β,
  multiplicada por `peso_habilidad`), de ganar y de un choque común por línea (`ruido_linea`, el
  emparejamiento de campeones). K, D y A son Poisson.
- **`peso_habilidad`**: vale 1 en los escenarios 1 a 3 y 0,15 en el escenario 4. Con 0,15, B/S y C/S
  del simulador coinciden con los de LAN y NA. Subir `ruido_linea` no sirve para lo mismo: baja B/S pero
  también C/S, mientras que en los datos reales C/S sigue alto.

| Configuración | B/S | C/S |
|---|---|---|
| Simulador, `peso_habilidad` = 1 (calibraciones de los escenarios) | 0,36 (0,34–0,38) | 0,55 |
| Simulador, `peso_habilidad` = 0,15 (calibraciones de los escenarios) | 0,07 (0,05–0,09) | 0,58 |
| Simulador, `ruido_linea` = 1,2 | 0,06 | 0,12 |
| LAN real (1414 duelos con ambos rangos) | 0,04–0,11 | 0,41–0,72 |
| NA apex real (2756 duelos) | 0,05–0,09 | 0,48–0,89 |

## Emparejador (`emparejamiento.py`)

Cola por roles. La entrada que más lleva esperando es el ancla. Para cada rol se buscan, por bisección,
los 2 jugadores más cercanos a su calificación, dentro de una ventana que se ensancha con la espera. De
las 2⁵ = 32 maneras de repartir cada pareja de rol entre los equipos, se elige la que deja P(gana A) más
cerca de 0,5 según el sistema. Tras `espera_maxima` rondas sin partida, la entrada sale de la cola.

## Datos

### Esquema común

| Tabla | Columnas |
|---|---|
| `partidas` | id, inicio_ms, duracion_s, cola, parche, remake (duración < 300 s) |
| `participantes` | partida, cuenta (hash), equipo (100/200), gano, rol, campeon, nivel_cuenta, asesinatos, muertes, asistencias, oro, cs, vision, dano |
| `rangos` (reales) | cuenta, cola, tier, division, lp, victorias, derrotas, consultado. `cola = 'SIN_RANGO'` marca cuentas consultadas sin rango |
| `verdad_cuentas` (simulación) | cuenta, persona, habilidad, secundaria, creada_dia |
| `verdad_partidas` (simulación) | partida, dia, prob_a_real, prob_a_sistema, hay_smurf |
| `calificaciones` (simulación) | partida, cuenta, calificación antes de la partida |

### Datos reales

- **Anonimización**: cada puuid se guarda como sha256(sal + puuid), truncado a 12 caracteres. La sal
  (`datos/sal.txt`) y los JSON crudos, que traen Riot IDs, no salen de `datos/`, que está fuera de git.
- **API**: Account-V1 y Match-V5 por ruta regional (americas, asia, europe, sea); League-V4 y Summoner-V4
  por plataforma. Límite propio de 12 solicitudes/s y 90 cada 2 min (la clave de desarrollo permite 20
  y 100). El registro va en disco porque la cuota es por clave, no por proceso.
- **Errores**:
  - 429: espera lo que diga `Retry-After`.
  - 5xx y conexiones cortadas: reintenta con espera creciente.
  - 401/403: distingue un bloqueo de Cloudflare (cuerpo «error code: 1010», por el User-Agent) de una
    clave vencida.
  - Si Python no trae certificados raíz (el de python.org en macOS), carga los del sistema. Nunca
    desactiva la verificación.
- **Rango como habilidad** (`reales.py`): puntos = 400·tier + 100·división + LP, con Master en adelante
  sin división. Habilidad ≈ 300 + puntos, así que Oro IV = 1500. Se usa como diferencia en la
  calibración y como punto de partida del MCMC, nunca para evaluar.

## Métricas (`metricas.py`)

- **Partida desbalanceada**: P(gana A) real fuera de [0,25; 0,75].
- **Spearman**: calificación final contra habilidad real, en cuentas principales con suficientes
  partidas.
- **Partidas hasta ubicar un smurf**: la secundaria queda ubicada cuando su percentil de calificación
  llega a su percentil de habilidad real, con 0,10 de tolerancia. Se comparan percentiles porque Elo y
  la habilidad tienen escalas distintas.
- **Identidad**: AUC de P(secundaria) (Mann-Whitney), precisión y exhaustividad con umbral 0,5, y la
  fracción de aciertos cuyo dueño es correcto.
- **Datos reales, control placebo** (`identidad_real.py`): cuentas de nivel ≥ 100, emparejadas por
  número de partidas, se marcan como nivel 1. La fracción de placebos marcados estima la tasa de falsas
  alarmas.

## Decisiones y lecciones

- **Un solo lenguaje y biblioteca estándar**, por la regla del curso. No hay NumPy: la eliminación
  gaussiana, log Φ estable en las colas, la Dirichlet-multinomial y el AUC están escritos a mano.
- **Python directo para el generador, el PPL para la definición.** `modelo.py` es la definición «de
  libro» y valida el motor. `mundo.py` e `identidad.py` implementan el mismo modelo a escala, porque el
  MH genérico vuelve a correr el programa entero por cada propuesta.
- **Duelo contra el rival de línea y no estadísticas absolutas**: casi todas se mueven con el resultado
  (lección de lol-coach).
- **Calibrar en un mundo aparte** (semilla + 1000, sin smurfs) para no ajustar y evaluar con los mismos
  datos.
- **Semillas de la escalera apex** para datos reales. Desde una sola cuenta, el 97 % de las cuentas sale
  en una sola partida. En la cima de NA, 180 cuentas tienen 10 partidas o más.
- **Nunca se desactiva TLS, y nunca se guardan identificadores reales** fuera de `datos/`.
