# Informe General del Proyecto: Emparejamiento y Detección de *Smurfs* con Modelos Probabilísticos de Universo Abierto

> Documento de referencia integral sobre qué es el proyecto, cómo funciona por dentro, qué decisiones técnicas y metodológicas se tomaron, qué tecnologías utiliza, qué resultados se obtuvieron y cuál es su estado actual.

---

## 1. ¿De qué se trata el proyecto?

### Contexto académico
Este proyecto corresponde al curso **ME01 Modelos Estocásticos (2026-02)**, realizado por el **Grupo 5** (20 % de la nota final). El enunciado exige proponer y resolver un problema de computación o comunicaciones donde **al menos el 50 % de la solución** utilice modelos, algoritmos y técnicas del capítulo asignado de *Artificial Intelligence: A Modern Approach* (AIMA, 4.ª ed. Global): el **Capítulo 18 — *Probabilistic Programming*** (pp. 641–668).

### El problema
En videojuegos competitivos por equipos 5 contra 5 (un MOBA al estilo de *League of Legends*), el sistema de emparejamiento (*matchmaking*) busca armar partidas balanceadas a partir de una estimación de la habilidad de cada jugador (MMR).

Un ***smurf*** es una persona con alta habilidad que juega desde una cuenta nueva o de nivel bajo. Como el sistema solo ve **cuentas** y no **personas**, esa cuenta arranca con una calificación baja, domina las partidas iniciales y arruina la experiencia competitiva de los otros nueve jugadores hasta que el sistema logra ubicarla en su nivel real.

Desde el punto de vista de la programación probabilística (AIMA §18.2), esto es un problema clásico de **universo abierto** con **incertidumbre de número e identidad**:
- El sistema observa **cuentas**, pero la habilidad pertenece a las **personas**.
- No se conoce cuántas personas reales existen detrás del conjunto de cuentas observadas.
- No se sabe qué cuentas pertenecen a la misma persona.
- En términos de AIMA (p. 648), un *smurf* es un ***sybil*** (identidad múltiple de un mismo agente para manipular o distorsionar un sistema de reputación/calificación).

### Preguntas que responde el proyecto
1. **Calificación base:** ¿Qué tan bien recupera cada sistema la habilidad real de los jugadores y qué tan parejas salen las partidas en una escalera sin *smurfs*?
2. **Velocidad de ubicación:** ¿Cuántas partidas tarda cada sistema en ubicar a un *smurf* en su nivel real y cuántas partidas desbalanceadas causa mientras tanto?
3. **Inferencia de identidad:** ¿Puede un muestreador MCMC de universo abierto descubrir qué cuentas son secundarias y quién es su dueño real (incluso si el *smurf* intenta disfrazarse)?
4. **Realismo de las estadísticas:** ¿Qué ocurre con los resultados cuando las estadísticas individuales por partida contienen tan poca información sobre la habilidad como en partidas reales de *League of Legends*?

*(Nota de alcance: League of Legends es el caso motivador y la fuente de datos reales; en los entregables académicos el problema se formula como un MOBA 5v5 genérico. Quedan fuera del alcance los grupos premade y el account sharing/boosting.)*

---

## 2. Base Teórica y Conexión con AIMA (Capítulo 18)

El proyecto cumple ampliamente el requisito de basar al menos el 50 % de la solución en el Capítulo 18, cubriendo sus cuatro secciones principales más algoritmos de inferencia de los capítulos 13 y 14:

| Sección de AIMA | Concepto / Técnica | Implementación en el proyecto |
|---|---|---|
| **§18.1** Modelos Probabilísticos Relacionales (RPM) y **§18.1.2** Calificación de jugadores | Habilidad latente por persona, desempeño ruidoso por partida, victoria por suma de desempeños (TrueSkill), roles y tipos de desempeño | `smurfs/modelo.py`, `smurfs/bayes.py`, `smurfs/estadisticas.py` |
| **§18.2** Modelos de Universo Abierto (OUPM) | Número desconocido de personas, incertidumbre de identidad (`Dueño(cuenta)`), *sybils*, MCMC sobre mundos posibles con cambios estructurales | `smurfs/modelo.py`, `smurfs/identidad.py` |
| **§18.3** Seguimiento de un mundo complejo | Asociación de datos (qué cuentas corresponden a la misma persona), restricción dura de no coincidencia en una misma partida | `smurfs/identidad.py` |
| **§18.4** Programas como modelos | Lenguaje probabilístico embebido (`sample`, `observe`, `factor`), distribución sobre trazas, ponderación por verosimilitud y MCMC sobre trazas (§18.4.5) | `smurfs/ppl.py`, `smurfs/modelo.py`, `smurfs/mundo.py` |
| **§13.4.2** MCMC | Metropolis-Hastings y muestreo de Gibbs | `smurfs/ppl.py`, `smurfs/identidad.py` |
| **§14.4** Filtro de Kalman | Incorporación de duelos de línea como observaciones lineal-gaussianas | `smurfs/bayes.py` |

### Fundamento bibliográfico principal
- **Calificación de habilidad:** Elo (1978), Thurstone (1927), Glickman (1999), **TrueSkill** (Herbrich, Minka y Graepel, NIPS 2006) y **TrueSkill 2** (Minka, Cleven y Zaykov, MSR-TR-2018-8), que añade estadísticas individuales.
- **Industria:** Publicaciones de Riot Games (VALORANT *Smurf Detection* 2022 y League of Legends `/dev: Banning Bots, Boosters & More` 2025, donde nombran a TrueSkill 2 como proyecto clave para ubicar *smurfs* ~3× más rápido).
- **Inferencia en universo abierto:** BLOG (Milch et al., 2005), incertidumbre de identidad (Pasula et al., 2003), **Lightweight MH sobre trazas** (Wingate, Stuhlmüller y Goodman, AISTATS 2011), **Algoritmo 8 de Neal** (2000) para estados/personas nuevas, y **bloqueo tipo *canopy*** (McCallum et al., 2000) para escalar la asociación de datos.

---

## 3. ¿Cómo funciona el sistema?

### 3.1 Arquitectura general

Una decisión clave de diseño es el **formato unificado en SQLite**: tanto el simulador como el descargador de partidas reales escriben en las mismas tablas (`partidas` y `participantes`). Así, exactamente el mismo código de calibración e inferencia corre sobre mundos simulados (con verdad de terreno) y sobre partidas reales de Riot (sin verdad de terreno).

```text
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
                     escenarios.py, identidad_real.py → resultados/ → exportar_figuras.py → graficar.py
```

### 3.2 El modelo probabilístico de universo abierto

El modelo generativo implementado se resume así:

```text
para cada cuenta c:
    Secundaria(c) ~ Bernoulli(π(nivel(c)))       # π = 0,30 si nivel < 60; 0 en identidad.py (0,02 en modelo.py) si nivel ≥ 60
    si es principal:  Habilidad(persona nueva) ~ N(μ, σ²)
    si es secundaria: Dueño(c) ~ Uniforme(personas existentes)
    #Personas = #cuentas principales             # número de entidades desconocido a priori

Desempeño(c, g) ~ N(Habilidad(Dueño(c)), β²)
Gana A ⇔ Σ_A Desempeño > Σ_B Desempeño          ⇒ P(gana A) = Φ((Σ_A s − Σ_B s) / (√10 · β))

Campeones(persona) ~ Dirichlet(α)                # α = 0,05, compartido por todas las cuentas de la persona
Duelo(i, j, g): I ~ N(A₀ + B·(s_i − s_j)/β + C·w, S²)   # por rol, contra el rival de la misma línea

Restricción dura: una misma persona no puede jugar dos cuentas en la misma partida.
```

Valores por defecto (escala tipo MMR): $\mu = 1500$, $\sigma = 350$, $\beta = 200$.

**Consultas de interés:** $P(\text{Secundaria}(c))$, $P(\text{Dueño}(c_1) = \text{Dueño}(c_2))$, $\mathbb{E}[\text{Habilidad}(\text{Dueño}(c))]$ y $P(\text{gana } A)$ para el emparejador.

### 3.3 Las cuatro piezas de inferencia

#### A. Motor probabilístico genérico (`smurfs/ppl.py` y `smurfs/modelo.py`)
- Lenguaje probabilístico embebido en Python donde los modelos se escriben como funciones que invocan `m.sample(dirección, distribución)`, `m.observe(distribución, valor)` y `m.factor(log_peso)`.
- Soporta distribuciones `Normal`, `Bernoulli`, `Categorica`, `UniformeEntera`, `Poisson` y `Gamma`, todo implementado desde cero.
- Cada ejecución produce una **traza** cuyo tamaño puede variar entre ejecuciones (universo abierto).
- Implementa dos algoritmos genéricos:
  1. **Ponderación por verosimilitud** (*likelihood weighting*).
  2. **Metropolis-Hastings de un sitio sobre trazas** (*Lightweight MH*, Wingate et al., 2011), corrigiendo la razón de aceptación por el cambio de dimensión (direcciones creadas o eliminadas) y rechazando trazas irreversibles.
- Se valida contra respuestas analíticas exactas: el ejemplo de dos jugadores de AIMA §18.1.2 ($P(A \text{ mejor} \mid A \text{ ganó}) = 3/4$) y la enumeración exacta de un mundo abierto de juguete.

#### B. Calificación bayesiana en línea (`smurfs/bayes.py`)
- Mantiene una creencia gaussiana $\mathcal{N}(\mu, \sigma^2)$ por cuenta.
- Antes de cada partida suma una deriva temporal $\tau^2 = 5^2$ a la varianza.
- Tras cada partida aplica **Filtrado de Densidad Supuesta (ADF)**, como en TrueSkill:
  $$c^2 = 10\beta^2 + \sum \sigma^2, \qquad t = \frac{\sum_{\text{ganador}}\mu - \sum_{\text{perdedor}}\mu}{c}$$
  $$v(t) = \frac{\phi(t)}{\Phi(t)}, \qquad w(t) = v(t)(v(t) + t)$$
  $$\mu \leftarrow \mu \pm \frac{\sigma^2}{c} v(t), \qquad \sigma^2 \leftarrow \sigma^2 \left(1 - \frac{\sigma^2}{c^2} w(t)\right)$$
- Si se habilitan estadísticas (`bayes+est`), cada duelo de línea entra como una observación lineal-gaussiana sobre $(s_i - s_j)$ mediante una **actualización de Kalman** exacta (sin guardar covarianzas entre cuentas, manteniendo creencias independientes por cuenta).

#### C. Duelos de línea y calibración por rol (`smurfs/estadisticas.py`)
- Extrae 5 rasgos por jugador: $\log(1 + \text{oro/min})$, $\log(1 + \text{cs/min})$, $\log(1 + \text{daño/min})$, $\log(1 + \text{visión/min})$ y $\log((K + A + 1)/(D + 1))$.
- En lugar de usar estadísticas absolutas (que suben simplemente por ganar la partida), calcula el **duelo de línea**: la diferencia de cada rasgo contra el rival del mismo rol.
- Calibra un modelo lineal por rol mediante mínimos cuadrados (con eliminación gaussiana propia y regularización de cresta $10^{-6}$):
  1. Ajusta cada rasgo $k$: $x_k \approx \alpha_k + b_k \frac{s_i - s_j}{\beta} + c_k w$, asignando peso $a_k = \max(0, b_k) / \text{var}_k$ (normalizados).
  2. Construye el índice $I = \sum a_k x_k$ y ajusta $I \approx A_0 + B \frac{s_i - s_j}{\beta} + C w$ con varianza residual $S^2$.
- Produce dos indicadores clave de diagnóstico: **$B/S$** (cuánto revela el duelo sobre la diferencia de habilidad) y **$C/S$** (cuánto revela sobre haber ganado la partida).

#### D. Inferencia de identidad por MCMC (`smurfs/identidad.py`)
- Opera sobre el historial completo de partidas. Las cuentas de nivel $< 60$ son candidatas a secundarias; arranca en universo cerrado (cada cuenta es su propia persona).
- Cada barrido MCMC realiza dos pasos:
  1. **Habilidad de cada persona:** Metropolis con caminata aleatoria, recalculando la verosimilitud solo en las partidas y duelos de las cuentas asignadas a esa persona.
  2. **Dueño de cada cuenta candidata:** Gibbs restringido entre «es su propia persona» y las $K = 10$ personas más similares en historial de campeones (**bloqueo tipo *canopy***).
     - Excluye cualquier persona que haya coincidido con la cuenta en una misma partida (restricción dura).
     - Integra analíticamente la distribución de campeones (**Dirichlet-multinomial colapsada**).
     - Evalúa la hipótesis «persona nueva» usando **3 variables auxiliares** (**Algoritmo 8 de Neal, 2000**).
- En modo en línea (`BayesianoConIdentidad`), el MCMC corre cada 2 días simulados (20 barridos de quemado + 30 muestras). Toda cuenta con $P(\text{secundaria}) \ge 0{,}5$ hereda la creencia posterior de habilidad de su dueño.

### 3.4 Sistemas comparados

Todos implementan la interfaz común `Sistema` (`smurfs/calificacion.py`):

| Sistema | Descripción |
|---|---|
| `elo` | Línea base: Elo por equipos ($K = 32$, inicial 1500), compara promedios de equipo. |
| `elo-k64` | Elo con $K = 64$ en las primeras 10 partidas de cada cuenta (partidas de posicionamiento). |
| `bayes` | Creencia gaussiana por cuenta actualizada con ADF tras cada partida (§18.1.2). |
| `bayes+est` | `bayes` + duelos de línea calibrados por rol vía actualización de Kalman (idea TrueSkill 2). |
| `bayes+id` | `bayes` + MCMC de identidad cada 2 días con herencia de habilidad (§18.2–18.3). |
| `bayes+est+id` | Modelo completo: calificación bayesiana + duelos de línea + MCMC de identidad. |

### 3.5 Simulador de escalera y emparejador (`mundo.py`, `simulador.py`, `emparejamiento.py`)
- **Población por defecto:** 1000 personas, 40 días simulados, 12 rondas por día, ~2 partidas/día por persona. Cada persona tiene habilidad $\sim \mathcal{N}(1500, 350^2)$, rol principal (85 %), un *pool* de 3 a 8 campeones (de 60 posibles, 10 % fuera de *pool*) y horario preferido (distribución von Mises).
- **Aparición de *smurfs*:** Desde el día 15, el 6 % de las personas crea una cuenta secundaria (nivel 30–45). La probabilidad crece logísticamente con la habilidad (`inclinacion_smurf = 3.0`). Juegan el 60 % de sus partidas en la secundaria; opcionalmente se «disfrazan» eligiendo campeones al azar (`prob_disfraz_smurf`).
- **Emparejador por roles:** La cuenta con mayor tiempo en cola actúa como ancla; busca por bisección los 2 jugadores más cercanos por rol dentro de una ventana que se ensancha con la espera (`ventana_base = 100`, `+75` por ronda, salida tras 6 rondas). Entre las $2^5 = 32$ combinaciones posibles de repartir cada pareja de rol entre Equipo A y Equipo B, elige la que deja $P(\text{gana } A)$ más cerca de $0{,}5$.

---

## 4. Resultados Obtenidos y Hallazgos Clave

Todos los escenarios simulados se ejecutaron con **1000 personas, 40 días y 5 semillas** (semillas 1 a 5), reportando media $\pm$ desviación estándar. Una partida se considera **desbalanceada** cuando $P(\text{gana } A)$ real está fuera de $[0{,}25;\, 0{,}75]$. Un *smurf* se considera **ubicado** cuando su percentil de calificación llega dentro de $\pm 0{,}10$ de su percentil de habilidad real.

### 4.1 Escenario 1: Escalera sin *smurfs*
Evalúa la calidad de recuperación de habilidad (correlación de Spearman en cuentas principales con $\ge 10$ partidas) y el balance de partidas.

| Sistema | Spearman (principales) | Frac. partidas desbalanceadas | Brier del sistema | Tiempo (s) |
|---|---:|---:|---:|---:|
| `elo` | 0,870 ± 0,018 | 50,7 % ± 2,9 % | 0,249 ± 0,0009 | 2,06 |
| `elo-k64` | 0,890 ± 0,008 | 49,4 % ± 3,4 % | 0,248 ± 0,0012 | 2,04 |
| `bayes` | 0,896 ± 0,016 | 46,4 % ± 3,2 % | 0,249 ± 0,0009 | 2,02 |
| `bayes+est` | **0,976 ± 0,002** | **19,7 % ± 2,6 %** | 0,248 ± 0,0014 | 4,56 |

### 4.2 Escenario 2: Escalera con *smurfs* (estadísticas fuertes, `peso_habilidad = 1.0`)
El 6 % de las personas abre cuenta secundaria el día 15.

| Sistema | Partidas hasta ubicar | Nunca ubicadas | Desbalanceadas antes de ubicar | Frac. desbal. con *smurf* | Spearman | Tiempo (s) |
|---|---:|---:|---:|---:|---:|---:|
| `elo` | 7,54 ± 1,30 | 12,2 ± 4,8 | 240 ± 29 | 46,1 % | 0,871 | 2,10 |
| `elo-k64` | 6,02 ± 1,20 | 9,8 ± 0,8 | 199 ± 37 | 44,0 % | 0,881 | 2,04 |
| `bayes` | 4,50 ± 0,59 | 7,6 ± 3,6 | 155 ± 29 | 42,9 % | 0,895 | 2,02 |
| `bayes+id` | 4,11 ± 0,71 | 4,2 ± 1,3 | 136 ± 21 | 40,2 % | 0,899 | 23,1 |
| `bayes+est` | 2,78 ± 0,31 | 4,0 ± 1,0 | 56,6 ± 5,1 | 13,7 % | 0,975 | 2,06 |
| `bayes+est+id` | **2,45 ± 0,42** | **1,6 ± 0,9** | **53,6 ± 6,0** | **13,4 %** | **0,978** | 41,0 |

### 4.3 Escenario 3: Inferencia de identidad y efecto del disfraz
Evalúa el MCMC fuera de línea cuando los *smurfs* eligen campeones al azar con probabilidad $0$, $0{,}5$ o $0{,}9$.

| Prob. disfraz | AUC $P(\text{sec})$ | Precisión | Exhaustividad | Dueño correcto entre aciertos | Tiempo (s) |
|---|---:|---:|---:|---:|---:|
| 0,0 (sin disfraz) | **0,976 ± 0,012** | 0,988 ± 0,011 | **0,816 ± 0,046** | **98,3 % ± 1,8 %** | 8,76 |
| 0,5 | 0,732 ± 0,036 | 1,000 ± 0,000 | 0,107 ± 0,073 | 80,6 % ± 6,8 % | 8,68 |
| 0,9 | 0,798 ± 0,033 | 1,000 ± 0,000 | 0,308 ± 0,074 | **0,0 % ± 0,0 %** | 8,50 |

### 4.4 Calibración contra datos reales de Riot Games (el hallazgo que motivó el Escenario 4)
Se descargaron dos bases de datos reales (cola 420 Solo/Dúo, anonimizadas):
- **LAN** (desde 1 cuenta semilla): 320 partidas sin *remakes*, 2864 cuentas (21 con $\ge 10$ partidas), 1414 duelos con ambos rangos.
- **NA Apex** (sembrada con toda la escalera Challenger + Grandmaster): 596 partidas sin *remakes*, 1079 cuentas (180 con $\ge 10$ partidas), 2756 duelos con ambos rangos.

Al calibrar el modelo de duelos usando el rango público como proxy de habilidad, se descubrió que **en partidas reales las estadísticas dicen entre 4 y 6 veces menos sobre la habilidad** de lo que asumía el simulador original, aunque dicen casi lo mismo sobre haber ganado:

| Fuente / Configuración | $B/S$ (señal de habilidad) | $C/S$ (señal de victoria) |
|---|---:|---:|
| Simulador original (`peso_habilidad = 1.0`) | 0,34 – 0,38 | 0,51 – 0,59 |
| **LAN real** (1414 duelos) | **0,04 – 0,11** | 0,41 – 0,72 |
| **NA Apex real** (2756 duelos) | **0,05 – 0,09** | 0,48 – 0,89 |
| Simulador realista (`peso_habilidad = 0.15`, Escenario 4) | **0,05 – 0,09** | 0,51 – 0,65 |

### 4.5 Escenario 4: Estadísticas realistas/débiles (`peso_habilidad = 0.15`)

| Sistema | Partidas hasta ubicar | Nunca ubicadas | Desbalanceadas antes de ubicar | Frac. desbal. con *smurf* | Spearman |
|---|---:|---:|---:|---:|---:|
| `elo` | 7,88 ± 0,52 | 17,2 ± 2,0 | 249 ± 11 | 47,8 % | 0,870 |
| `elo-k64` | 6,56 ± 0,97 | 9,8 ± 2,2 | 207 ± 28 | 45,1 % | 0,880 |
| `bayes` | 4,66 ± 0,28 | 6,0 ± 1,6 | 153 ± 17 | 41,3 % | 0,900 |
| `bayes+id` | 4,15 ± 0,59 | 4,4 ± 3,5 | 134 ± 24 | 40,3 % | 0,900 |
| `bayes+est` | 5,02 ± 0,70 | 8,2 ± 3,1 | 155 ± 21 | 39,6 % | 0,909 |
| `bayes+est+id` | **4,08 ± 0,72** | **4,4 ± 1,8** | **129 ± 24** | **38,4 %** | **0,909** |

*(Identidad fuera de línea en Escenario 4 sin disfraz: AUC = 0,982, precisión = 0,978, exhaustividad = 0,756, dueño correcto = 96,4 %.)*

### 4.6 Escenario R: Identidad sobre datos reales de NA Apex con control placebo
Sobre las 596 partidas de NA Apex hay 44 cuentas candidatas (nivel $< 60$). Como no existe verdad de terreno, se diseñó un **control placebo**: 3 sorteos de 44 cuentas de nivel $\ge 100$ (casi seguramente principales), emparejadas por número de partidas y disfrazadas como nivel 1 ante el modelo.

| Grupo | Marcadas ($P \ge 0{,}5$) | $P(\text{sec})$ media | $P$ máxima |
|---|---:|---:|---:|
| Placebo — sorteo 1 | 5 de 44 (11 %) | 0,22 | 0,99 |
| Placebo — sorteo 2 | 7 de 44 (16 %) | 0,24 | 0,94 |
| Placebo — sorteo 3 | 3 de 44 (7 %) | 0,19 | 0,77 |
| **Candidatas reales** | **9 de 44 (20 %)** | **0,25** | **0,98** |

### Síntesis de conclusiones
1. **Bayes supera claramente a Elo:** Sin estadísticas ni identidad, `bayes` reduce el tiempo de ubicación de ~7,5 a ~4,5 partidas y recorta las partidas desbalanceadas de ~240 a ~155. `elo-k64` queda en un punto intermedio (~6,0 partidas).
2. **Las estadísticas de línea brillan solo si son informativas:** En el mundo optimista (Escenario 2), `bayes+est` domina (Spearman 0,98; ubica en 2,8 partidas; reduce desbalanceadas a 57). Sin embargo, con señal realista (Escenario 4), **la ventaja de `bayes+est` desaparece por completo** (5,0 partidas, igual o ligeramente peor que `bayes`).
3. **La identidad aporta valor real cuando las estadísticas son débiles:** En el Escenario 4, `bayes+est+id` sigue bajando a 4,1 partidas hasta ubicar y reduce casi a la mitad los *smurfs* nunca ubicados (4,4 vs. 8,2).
4. **La identidad depende críticamente de los campeones:** Si el *smurf* disfraza sus campeones, la exhaustividad colapsa (de 82 % a 11–31 %), y con disfraz 0,9 las cuentas marcadas se asignan al dueño equivocado (0 % de dueños correctos).
5. **En datos reales (NA Apex), la señal apenas supera al placebo:** Se marcan 9 de 44 candidatas (20 %) frente a una tasa esperada de falsas alarmas de 5 de 44 (11 %), y un placebo alcanza $P = 0{,}99$. En el *high elo* muchos jugadores comparten el mismo conjunto reducido de campeones del *meta*, diluyendo la huella de identidad.
6. **Limitaciones reconocidas:** El rango público es un proxy ruidoso del MMR oculto (por lo que los $B/S$ reales son una cota inferior); 916 partidas totales no son una muestra exhaustiva; y el simulador no modela *premades*, *boosting* ni cambios de *meta*.

---

## 5. Decisiones Técnicas y de Diseño Clave

1. **Python puro (biblioteca estándar) sin dependencias:** Por restricción del curso, no se usa NumPy, SciPy, PyMC, Stan, Pyro ni `trueskill`. Se implementaron desde cero: el PPL y su MH sobre trazas, ADF, actualización de Kalman, eliminación gaussiana con cresta, $\log \Phi(x)$ numéricamente estable en las colas, muestreo exacto de Poisson por tramos ($\lambda \le 30$), distribución Dirichlet-multinomial, correlación de Spearman y AUC (Mann-Whitney).
2. **Doble implementación del modelo (`modelo.py` vs. `mundo.py` / `identidad.py`):** `modelo.py` expresa el modelo «de libro» en el PPL genérico para demostrar §18.4 y validar contra soluciones exactas en mundos pequeños. Para escalar a 1000 personas y miles de partidas, `mundo.py` e `identidad.py` implementan el mismo modelo directamente en Python, evitando re-ejecutar el programa entero en cada paso de MH.
3. **Corrección de irreversibilidad en MH sobre trazas (`ppl.py`):** En modelos de universo abierto, proponer un cambio que vuelve inválido un valor reutilizado en otra dirección rompe la reversibilidad detallada y sesga fuertemente la posterior (en la prueba unitaria daba $P(n=1)=0{,}78$ frente al $0{,}12$ exacto). Detectar y rechazar trazas irreversibles resolvió el sesgo por completo.
4. **Duelos contra el rival de línea y pesos no negativos (`estadisticas.py`):** Lección importada de un proyecto previo (`lol-coach`): las estadísticas absolutas se mueven con ganar o perder; comparar contra el rival del mismo rol aísla la habilidad individual. Además, se recortaron los pesos $a_k = \max(0, b_k)/\text{var}_k$ porque en muestras pequeñas reales un peso negativo invertía el signo del índice.
5. **Ajuste realista vía `peso_habilidad = 0.15` (y no `ruido_linea`):** Subir el ruido común de línea reducía $B/S$ pero también desplomaba $C/S$ (a 0,12), contradiciendo los datos reales donde $C/S$ sigue alto (0,41–0,89). Escalar `peso_habilidad` a 0,15 replicó simultáneamente $B/S$ y $C/S$ de LAN y NA.
6. **Calibración en un mundo independiente:** Para evitar fuga de datos (*data leakage*), `bayes+est` calibra los parámetros de duelos en una simulación separada (`semilla + 1000`, sin *smurfs*) y guarda la calibración por semilla y `peso_habilidad` (evitando reutilizar calibraciones de un mundo con otros parámetros).
7. **Siembra desde la escalera *apex* en NA:** Descargar en anchura desde una sola cuenta en LAN dejó el 97 % de las cuentas con una sola partida vista. Sembrar con Challenger + Grandmaster de NA concentró el grafo de partidas, logrando 180 cuentas con $\ge 10$ partidas.
8. **Privacidad, seguridad y resiliencia en la API de Riot:**
   - La clave API va en `codigo/.env` (fuera de git).
   - Los `puuid` se anonimizan inmediatamente con `sha256(sal + puuid)[:12]`; la sal y los JSON crudos nunca salen de `codigo/datos/` (fuera de git).
   - El limitador de tasa (12 req/s, 90 req/2 min) persiste su registro en disco porque la cuota es por clave, no por proceso.
   - Se maneja `Retry-After` (429), reintentos en 5xx/cortes de conexión, `User-Agent` propio (Cloudflare bloquea `urllib` con error 1010) y carga de certificados del sistema sin desactivar jamás TLS.
9. **Reutilización planificada de `lol-coach`:** Se portaron a Python las ideas y arquitectura de `riot.mjs` (cliente y rate limiter), el esquema SQLite (recortado y anonimizado) y la heurística de comparar contra el rival de línea. No se importó código JS porque el curso exige un único lenguaje y un paquete autocontenido.

---

## 6. Tecnologías, Estructura del Código y Pruebas

### Stack tecnológico
- **Lenguaje:** Python $\ge 3.9$ (fijado en 3.12 vía `.python-version` y `uv` opcional; probado en 3.9.6, 3.12.13, 3.13.5 y 3.14.5).
- **Dependencias de la aplicación:** **Ninguna** (100 % biblioteca estándar: `sqlite3`, `math`, `random`, `urllib`, `json`, `hashlib`, `unittest`, `argparse`, `csv`, etc.).
- **Gráficas:** `matplotlib` ($\ge 3.9.4$), autorizado explícitamente por el profesor el 2 de diciembre de 2026 **únicamente para graficar**. Solo lo importa `codigo/graficar.py` (grupo opcional `graficas` en `pyproject.toml`), leyendo los CSV ya calculados por la aplicación.
- **Almacenamiento:** SQLite (`sqlite3` de la biblioteca estándar) + CSV/JSON para resultados y calibraciones.
- **Documentación y diagramas:** Markdown, Mermaid (8 diagramas técnicos en `entregables/c-diseno/diagramas/`) y PDF.

### Mapa de archivos del código (~3.700 líneas en total)

| Ubicación | Archivo | Líneas | Rol principal |
|---|---|---:|---|
| **Librería `codigo/smurfs/`** | `ppl.py` | 262 | Motor probabilístico (`sample`/`observe`, trazas, LW, MH de un sitio) |
| | `modelo.py` | 82 | Modelo de universo abierto escrito en `ppl.py` |
| | `mundo.py` | 222 | Generador rápido del mundo simulado (personas, cuentas, *smurfs*, partidas) |
| | `simulador.py` | 98 | Bucle principal cola $\to$ emparejador $\to$ partida $\to$ sistema $\to$ SQLite |
| | `emparejamiento.py` | 97 | Emparejador por roles con ventana expansiva y 32 repartos |
| | `calificacion.py` | 46 | Interfaz `Sistema` y línea base `Elo` / `elo-k64` |
| | `bayes.py` | 119 | Calificación bayesiana en línea (ADF + Kalman) |
| | `estadisticas.py` | 123 | Duelos de línea y calibración por mínimos cuadrados por rol |
| | `identidad.py` | 352 | MCMC de identidad (Metropolis + Gibbs/Canopy/Neal 8) y `BayesianoConIdentidad` |
| | `metricas.py` | 140 | Spearman, Brier, partidas hasta ubicar, AUC, precisión/exhaustividad |
| | `riot.py` | 212 | Cliente HTTP para Riot API (Account-V1, Match-V5, League-V4) + rate limiter |
| | `datos.py` | 115 | Esquema SQLite común e ingesta anonimizada |
| | `reales.py` | 43 | Conversión de rango público a escala de habilidad para calibración |
| **Scripts CLI `codigo/`** | `simular.py` | 82 | Ejecuta una simulación individual y reporta métricas |
| | `escenarios.py` | 168 | Ejecuta escenarios 1–4 con múltiples semillas y genera `resultados/resumen.md` |
| | `descargar.py` | 147 | Descarga partidas reales (semilla o escalera *apex*) y rangos |
| | `identidad_real.py` | 199 | Corre MCMC de identidad sobre datos reales con control placebo |
| | `exportar_figuras.py` | 268 | Exporta los CSV de las 8 figuras para el entregable f (biblioteca estándar) |
| | `graficar.py` | 328 | Dibuja las 8 figuras en PNG y PDF con `matplotlib` |
| **Pruebas `codigo/pruebas/`** | 8 archivos `test_*.py` | 682 | **54 pruebas unitarias y de integración** (`unittest`, ~15 s, sin red) |

### Comandos principales
```bash
# Desde codigo/
python3 -m unittest discover -s pruebas       # Correr las 54 pruebas (~15 s, sin red)
python3 simular.py --sistema bayes+est        # Una simulación rápida (~2 s)
python3 escenarios.py                         # Correr escenarios 1–4, semillas 1–5 (~20 min)
python3 exportar_figuras.py                   # Generar CSV de las 8 figuras (~3 min)
uv run --group graficas graficar.py           # Dibujar PNG y PDF de las 8 figuras
python3 identidad_real.py                     # Identidad + placebo sobre na1-apex.db (~40 s)
```

---

## 7. Figuras Generadas para Experimentación (`codigo/resultados/figuras/`)

Ya se encuentran calculadas (CSV) y renderizadas (PNG y PDF) las 8 figuras de soporte:
1. `1-ubicacion-smurfs`: Brecha de percentil partida a partida hasta ubicar un *smurf* (Escenarios 2 y 4).
2. `2-sistemas-escenarios-2-y-4`: Barras comparativas de partidas hasta ubicar, nunca ubicados y desbalanceadas.
3. `3-calibracion-simulador-vs-real`: Dispersión $B/S$ vs. $C/S$ comparando simulador (fuerte y débil) con LAN y NA reales.
4. `4-roc-identidad`: Curvas ROC en escala logarítmica de $P(\text{secundaria})$ bajo distintos niveles de disfraz.
5. `5-identidad-real-vs-placebo`: Histogramas superpuestos de $P(\text{secundaria})$ en NA Apex vs. 3 sorteos placebo.
6. `6-convergencia-motor`: Convergencia de MH y ponderación por verosimilitud de `ppl.py` a la solución exacta ($3/4$).
7. `7-trayectoria-una-cuenta-smurf`: Evolución partida a partida de una misma cuenta *smurf* vista por `elo`, `bayes` y `bayes+est`.
8. `8-probabilidad-real-de-ganar`: Distribución de $P(\text{gana } A)$ real en el Escenario 1 (calidad del emparejamiento).

---

## 8. Estado Actual del Proyecto y Pendientes de Entrega

**Fecha límite de entrega:** lunes **7 de diciembre de 2026, 8:00 pm** (respondiendo únicamente al correo del profesor con los entregables comprimidos).

### Completado
- [x] **Implementación completa** del motor PPL, simulador, 6 sistemas de calificación, MCMC de identidad, cliente de Riot e ingesta anonimizada.
- [x] **54 pruebas automatizadas** pasando en Python 3.9–3.14.
- [x] **Experimentación ejecutada:** Escenarios 1 a 4 (5 semillas cada uno), descarga y calibración en LAN y NA Apex, e identidad real con control placebo.
- [x] **8 figuras** exportadas en CSV, PNG y PDF.
- [x] **Entregable a (Marco teórico):** redactado y compilado en PDF (`entregables/a-marco-teorico/marco-teorico.pdf`).
- [x] **Entregable b (Problema y justificación):** redactado y compilado en PDF (`entregables/b-problema/problema.pdf`).
- [x] **Entregable c (Diseño):** redactado con 8 diagramas Mermaid/PNG y compilado en PDF (`entregables/c-diseno/diseno.pdf`).
- [x] **Entregable e (Manual de usuario y técnico):** redactado y compilado en PDF (`entregables/e-manuales/manuales.pdf`).
- [x] **Entregable f (Experimentación y análisis — Markdown):** redactado en `entregables/f-experimentacion/experimentacion.md` integrando las 8 figuras, intervalos de confianza al 95 % (Zárate et al.), tabla de contraste de hipótesis H1–H6, conclusión general y 20 referencias IEEE verificadas.

### Pendiente antes del envío
- [ ] **Entregable f (PDF):** compilar `entregables/f-experimentacion/experimentacion.md` a PDF (`Proyecto_G5_f_experimentacion.pdf`).
- [ ] **Entregable d (Código fuente):** empaquetar el código en `Proyecto_G5_d_codigo.zip` (excluyendo `datos/`, `.env` y `.venv`) junto con la tabla de versiones.
- [ ] **Roles de integrantes:** completar la columna de roles y correos en `entregables/autores.md` (los 6 integrantes del Grupo 5) y verificar que todos los entregables incluyan los nombres completos según SIA.
- [ ] **Correo de entrega:** redactar título y resumen de $\le 250$ palabras, adjuntar los entregables a–f comprimidos y responder el correo original del profesor antes del lunes 7 de diciembre a las 8:00 pm.

---

## 9. Glosario y Aclaraciones Clave para Sustentación

Resumen de conceptos, métricas y matices técnicos útiles para explicar el proyecto con precisión:

- **«Escalera» (*ranked ladder*) y «Cima» (*apex*):** «Escalera» es la liga o cola clasificatoria donde las cuentas juegan partidas y suben o bajan de calificación (en los escenarios 1, 2 y 4 es la cola simulada de 40 días; en los datos reales es la clasificatoria Solo/Dúo de Riot). «Cima» traduce *apex tiers*: los rangos más altos de un servidor (en `na1-apex.db`, Challenger y Grandmaster).
- **Creación dinámica de *smurfs* (1000 → 1060 cuentas):** Las cuentas secundarias **no** existen desde el día 0. En el día 0 solo se crean las 1000 cuentas principales (`_crear_personas`). Al iniciar el día 15 (`abrir_smurfs`), 60 personas (6 %) abren una cuenta secundaria (nivel 30–45), dejando **1060 cuentas para 1000 personas** al final de la simulación. *(En la evaluación de identidad a veces aparecen 59 de 60 si una secundaria de baja actividad no alcanzó a jugar ninguna partida).*
- **`elo-k64`:** Variante de Elo que duplica el factor de actualización a $K = 64$ en las primeras 10 partidas de cada cuenta (como partidas de posicionamiento) y luego vuelve a $K = 32$. Sirve como contraste intermedio para mostrar que `bayes` supera a Elo por modelar incertidumbre continua ($\sigma^2$), no solo por mover rápido las cuentas nuevas.
- **Puntaje de Brier (`brier_sistema` ≈ 0,249):** Error cuadrático medio $\frac{1}{N}\sum(p_g - o_g)^2$ entre la probabilidad predicha por el sistema y el resultado binario. Como el emparejador siempre elige repartos con $p_g \approx 0{,}5$, cualquier sistema bien calibrado da cerca de $(0{,}5 - o_g)^2 = 0{,}25$. Confirma ausencia de sesgo, pero el balance verdadero debe medirse con $P(\text{gana } A)$ real (`frac_desbalanceadas`).
- **«Desbalanceadas antes de ubicar» (ej. 129,2 en `bayes+est+id` vs. 248,8 en `elo`):** Suma de todas las partidas realmente desbalanceadas ($P$ real fuera de $[0{,}25;\ 0{,}75]$) que alcanzan a jugar los ~60 *smurfs* antes de que el sistema los ubique en su nivel real. Mide el «daño total» causado a los otros 9 jugadores mientras el *smurf* sube.
- **«Cola de cuentas nunca ubicadas por resultados puros»:** Son los *smurfs* que, por jugar pocas partidas o sufrir rachas de derrotas, terminan los 40 días sin alcanzar su percentil real usando solo victorias/derrotas (`nunca_ubicadas`: 6,0–8,2). Correr el MCMC de identidad cada 2 días permite que hereden la habilidad de su cuenta principal, reduciendo esa cola a 4,4 (y hasta 1,6 en el escenario 2).
- **Barridos de quemado (*burn-in*), barridos de muestra y cadenas independientes:**
  - Un **barrido** (`barrer()`) es una iteración completa sobre todas las habilidades (Metropolis) y todos los dueños candidatos (Gibbs).
  - En el **quemado** (ej. 30 barridos en esc. 3; 200 en esc. R) la cadena avanza para olvidar el estado inicial artificial, pero **se descarta el conteo/registro** para las estadísticas finales.
  - En las **muestras** (ej. 60 en esc. 3; 400 en esc. R) sí se acumulan los estados visitados para estimar $P(\text{secundaria})$, dueño más probable y habilidad posterior.
  - En el escenario R se corren **3 cadenas independientes** (semillas 1, 2 y 3) para comprobar convergencia y estabilidad ($3 \times 400 = 1200$ muestras).
- **Curva ROC (Figura 4):** El eje X es la tasa de **falsos positivos** (escala logarítmica) y el eje Y es la tasa de **verdaderos positivos** (*smurfs* encontrados, no falsos negativos). Toda ROC termina en $(100\ \%,\ 100\ \%)$ porque con umbral $0$ se marcan todas las cuentas (100 % de *smurfs* atrapados y 100 % de principales acusadas por error). Su valor práctico está en el extremo izquierdo ($< 1\ \%$ de falsos positivos), donde sin disfraz se detecta ~80–85 % de los *smurfs* casi sin falsas alarmas, tanto con estadísticas fuertes como débiles.
- **$B/S$ y $C/S$ en los duelos de línea:** Son relaciones señal-ruido: $B/S$ mide cuánto revela el duelo de línea sobre la **diferencia de habilidad** (manteniendo fijo quién ganó), y $C/S$ cuánto refleja simplemente **haber ganado** la partida. Compararlos contra LAN y NA mostró que el simulador original tenía $B/S$ de 4 a 6 veces demasiado alto, motivando `peso_habilidad = 0.15` (Escenario 4).
- **Sal en el hash (`sha256(sal + puuid)[:12]`):** Como los `puuid` de Riot se pueden consultar públicamente, un hash sin sal permitiría reidentificar jugadores reales de Challenger en los reportes. La sal aleatoria local (`datos/sal.txt`, fuera de git) impide ese cruce manteniendo identificadores consistentes dentro del análisis.
- **Control placebo (Escenario R):** Al no existir verdad de terreno en Riot, se sortean 3 veces 44 cuentas de nivel $\ge 100$ (casi seguramente principales), emparejadas por número de partidas con las candidatas reales, y se presentan al MCMC como si tuvieran nivel 1. Cualquier marca en ellas es una falsa alarma (promedio 5 de 44 = 11 %, con un máximo de $P = 0{,}99$).
- **Identidad en Escenario 4 vs. Escenario R (sin contradicción):** La identidad resiste perfectamente que las estadísticas de línea sean débiles (en el Escenario 4 mantiene AUC = 0,982 y 96,4 % de dueños correctos porque depende de campeones y resultados). Lo que debilita la identidad en el Escenario R de NA es un factor distinto: en *high elo* muchos jugadores distintos comparten los mismos pocos campeones del *meta*, diluyendo la firma individual de campeones.
