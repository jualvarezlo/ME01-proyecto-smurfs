<div align="center">

# Experimentación y análisis de resultados

**Emparejamiento y detección de smurfs con modelos probabilísticos de universo abierto**

**Proyecto de curso — Grupo 5 · Capítulo 18: Programación probabilística**

**ME01 — Modelos estocásticos y simulación en computación y comunicaciones**

**Universidad Nacional de Colombia**

Juan Jose Alvarez Lozano · Adrian Alexander Benavides Caguasango · Tomas Alejandro Bermudez Guaqueta ·
Miguel Angel Buitrago Castillo · Michael Daniels Oviedo Quiroga · Juan Sebastian Rodriguez Chiquiza

Profesor: Jorge Eduardo Ortiz Triviño

</div>

## 1. Diseño experimental y reproducibilidad

El proposito de este experimento es responder las cuatro preguntas formuladas en
la descripción del problema (literal b, sección 5) y contrastar las seis hipótesis (H1 a H6) planteadas
antes de experimentar.

El experimento combina dos fuentes de evidencia que comparten el mismo esquema SQLite [26] y el mismo código
de inferencia (literal c, sección 2):

1. **Cuatro escenarios de simulación con verdad de terreno**, donde el simulador genera personas, cuentas,
   *smurfs* y partidas bajo el modelo de universo abierto [1, sec. 18.2], y permite medir directamente cuánto
   se acerca cada sistema a la habilidad y a la identidad reales.
2. **Calibración y prueba de identidad sobre partidas reales** descargadas de la API de Riot [24] (regiones
   LAN y NA), donde no existe verdad de terreno y las falsas alarmas se estiman mediante un control placebo.

### 1.1 Réplicas e intervalos de confianza

Cada corrida simulada es una simulación terminal [2, p. 102] de 40 días de 12 rondas (480 rondas), con una
población fija de 1000 personas. Como las observaciones dentro de una misma corrida están autocorrelacionadas,
cada escenario se ejecuta en $n = 5$ réplicas independientes con las semillas 1, 2, 3, 4 y 5 de
`mundo.Config` [2, pp. 99–100]. Para cada métrica se reportan la media muestral $\bar X(5)$ y la desviación
estándar muestral $S(5)$ entre semillas; cuando se comparan sistemas en el análisis se incluye además el
intervalo de confianza al 95 % dado por el marco teórico (literal a, sección 8.2) [2, p. 103]:

$$
\bar X(n) \pm t_{n-1,\,1-\alpha/2}\,\frac{S(n)}{\sqrt{n}},
$$

con $t_{4,\,0{,}975} = 2{,}776$ para $n = 5$ (y $t_{3,\,0{,}975} = 3{,}182$ en el único caso de cuatro
réplicas válidas del escenario 3).

### 1.2 Parámetros fijos y escenarios

Los parámetros que no cambian entre los escenarios simulados son los valores por defecto de `mundo.Config`:
1000 personas con habilidad $\mathcal{N}(1500,\ 350^2)$ y desempeño $\mathcal{N}(\text{habilidad},\ 200^2)$,
en promedio 2,0 partidas por persona al día, 60 campeones con grupos individuales de 3 a 8 (`prob_fuera_de_pool`
= 0,10), rol principal en el 85 % de las partidas, emparejador por roles con ventana base 100 (+75 por ronda,
abandono tras 6 rondas) y `ruido_linea` = 0,15. En los escenarios con smurfs, el 6 % de las personas abre una cuenta secundaria el día 15 (nivel inicial entre
30 y 45) y la juega en el 60 % de sus partidas.

Los seis sistemas comparados cumplen la interfaz `Sistema` (literal c, sección 4.1): `elo` (Elo por equipos
[3], $K = 32$), `elo-k64` ($K = 64$ en las primeras 10 partidas de cada cuenta), `bayes` (filtrado de densidad
supuesta tipo TrueSkill [1, sec. 18.1.2], [4], [14]), `bayes+est` (`bayes` más duelos de línea calibrados por
rol vía actualización de Kalman [5], [17]), `bayes+id` (`bayes` más el MCMC de identidad cada 2 días desde el
día 15) y `bayes+est+id` (el modelo completo). Para no ajustar y evaluar con los mismos datos, `bayes+est` y
`bayes+est+id` calibran el modelo de duelos en un mundo aparte (semilla + 1000, sin smurfs).

| Escenario | Variables manipuladas | Sistemas / inferencia | Semillas / cadenas |
|---|---|---|---|
| **1. Sin smurfs** | `frac_smurfs` = 0 | `elo`, `elo-k64`, `bayes`, `bayes+est` | Semillas 1–5 |
| **2. Con smurfs** | `frac_smurfs` = 0,06 (día 15), `peso_habilidad` = 1,0 | Los 6 sistemas | Semillas 1–5 |
| **3. Identidad y disfraz** | `prob_disfraz_smurf` $\in \{0;\ 0{,}5;\ 0{,}9\}$, `peso_habilidad` = 1,0 | `bayes+est` + MCMC fuera de línea (30 + 60 barridos) | Semillas 1–5 |
| **4. Estadísticas débiles** | Escenarios 2 y 3 (sin disfraz) con `peso_habilidad` = 0,15 | Los 6 sistemas + MCMC fuera de línea | Semillas 1–5 |
| **R. Datos reales (NA)** | 596 partidas reales (44 cuentas nivel $< 60$) + control placebo | MCMC de identidad (200 + 400 barridos) | 3 cadenas + 3 sorteos placebo |

### 1.3 Reproducibilidad y entorno

Toda la inferencia y los cálculos corren con la biblioteca estándar de Python $\ge 3.9$ [25]; los CSV y
resúmenes quedan en `codigo/resultados/`. `matplotlib` [27], autorizado el 2 de diciembre de 2026 solo para
graficar, dibuja las figuras a partir de los CSV ya calculados en `codigo/resultados/figuras/`. La secuencia
completa desde `codigo/` es:

```bash
python3 -m unittest discover -s pruebas       # verificación: 54 pruebas (~15 s, sin red)
python3 escenarios.py                         # escenarios 1 a 4, semillas 1–5 (~20 min)
python3 identidad_real.py                     # escenario R sobre datos/na1-apex.db (~40 s)
python3 exportar_figuras.py                   # CSV de las figuras (~3 min, biblioteca estándar)
uv run --group graficas graficar.py           # PNG y PDF de las 8 figuras (matplotlib)
```

---

## 2. Verificación del motor probabilístico

Antes de medir sistemas sobre la escalera simulada, se verificó que la inferencia escrita desde cero en
`smurfs/ppl.py` [1, sec. 18.4] converge a las distribuciones posteriores exactas. La batería de 54 pruebas
(`pruebas/`, ~15 s, sin red) pasa en Python 3.9.6, 3.12.13, 3.13.5 y 3.14.5, y comprueba cada pieza
matemática (eliminación gaussiana, $\log\Phi$ en colas extremas, muestreo exacto de Poisson por tramos,
Dirichlet-multinomial, ADF, Kalman, Spearman y AUC).

La prueba central del motor genérico es el ejemplo de dos jugadores de AIMA [1, sec. 18.1.2]: dos habilidades
independientes $\mathcal{N}(0,\ 1)$, desempeños $\mathcal{N}(\text{habilidad},\ 1)$ y la observación de que
ganó el jugador A. La solución analítica exacta es

$$
P(\text{habilidad}_A > \text{habilidad}_B \mid \text{ganó } A)
= \frac{1}{2} + \frac{\arcsin(1/\sqrt{2})}{\pi} = \frac{3}{4} = 0{,}75.
$$

La figura 1 muestra cuatro cadenas independientes de Metropolis-Hastings de un sitio sobre trazas [10]
(semillas 0 a 3, `paso_continuo` = 0,8) y cuatro corridas de ponderación por verosimilitud (semillas 100 a
103) hasta 20 000 muestras.

![Figura 1. Convergencia del motor probabilístico propio (MH de un sitio sobre trazas y ponderación por verosimilitud) a la respuesta exacta P(A es mejor | A ganó) = 3/4 del ejemplo de AIMA sección 18.1.2.](../../codigo/resultados/figuras/6-convergencia-motor.png)

A partir de unas 4 000 muestras ambos métodos oscilan estrechamente alrededor de 0,75. Al completar las 20 000
muestras, las cuatro cadenas de MH estiman 0,743; 0,760; 0,754 y 0,749 (media 0,751), y las cuatro corridas de
ponderación estiman 0,756; 0,750; 0,748 y 0,741 (media 0,749).

En universo abierto (`pruebas/test_ppl.py` y `pruebas/test_modelo.py`), el mismo MH sobre trazas se contrastó
contra un modelo de juguete con número variable de objetos enumerado por completo. Esa verificación detectó un
error de reversibilidad: cuando una propuesta cambia el dominio de una elección posterior y obliga a
remuestrearla, aceptar esa traza rompe el balance detallado y sesgaba la posterior a $P(n = 1) = 0{,}78$
frente al valor exacto $0{,}12$. Al marcar dichas trazas como irreversibles y rechazarlas (literal c, sección
6.1), el muestreador recupera la distribución exacta. En `modelo.py`, sobre un mundo pequeño de 6 cuentas, el
motor vincula la cuenta secundaria a su dueño ($P > 0{,}8$) únicamente cuando existe evidencia compartida de
campeones.

---

## 3. Escenario 1: sin smurfs

El primer escenario evalúa la calidad de la calificación y del emparejamiento sin cuentas secundarias
(`frac_smurfs` = 0). Se comparan los cuatro sistemas que no requieren inferencia de identidad (`elo`,
`elo-k64`, `bayes` y `bayes+est`) a lo largo de 40 días (~6 200 partidas por semilla; entre 31 026 y 31 831
partidas acumuladas por sistema en las cinco semillas).

### 3.1 Resultados

| Sistema | Spearman principales | Frac. desbalanceadas | Desbalance medio | Brier del sistema | Tiempo (s) |
|---|---:|---:|---:|---:|---:|
| `elo` | 0,870 ± 0,018 | 0,507 ± 0,029 | 0,255 ± 0,011 | 0,249 ± 0,0009 | 2,06 ± 0,11 |
| `elo-k64` | 0,890 ± 0,008 | 0,494 ± 0,034 | 0,251 ± 0,013 | 0,249 ± 0,0012 | 2,04 ± 0,09 |
| `bayes` | 0,896 ± 0,016 | 0,464 ± 0,032 | 0,240 ± 0,011 | 0,249 ± 0,0009 | 2,02 ± 0,08 |
| `bayes+est` | **0,976 ± 0,002** | **0,197 ± 0,026** | **0,153 ± 0,009** | 0,248 ± 0,0014 | 4,56 ± 0,05 |

La figura 2 muestra la distribución de la probabilidad real de victoria del equipo A en todas las partidas del
escenario 1, separando las partidas parejas ($P \in [0{,}25;\ 0{,}75]$) de las desbalanceadas (zonas grises).

![Figura 2. Distribución de la probabilidad real de ganar del equipo A en el escenario 1 (sin smurfs, 5 semillas). Las zonas sombreadas indican partidas desbalanceadas (P menor que 0,25 o mayor que 0,75).](../../codigo/resultados/figuras/8-probabilidad-real-de-ganar.png)

### 3.2 Análisis

1. **Mejor `bayes` que `elo`.** Sin usar estadísticas individuales, la calificación bayesiana supera a
   Elo en ordenamiento de habilidades (correlación de Spearman [18] de 0,896, IC 95 % [0,877; 0,916], frente a
   0,870, IC 95 % [0,848; 0,892]) y reduce la fracción de partidas desbalanceadas en 4,3 puntos porcentuales
   (de 50,7 % a 46,4 %). La razón es que `bayes` ajusta el tamaño del paso según la varianza de cada cuenta: al
   inicio de la escalera mueve rápido las medias y luego estabiliza las cuentas con historial largo. `elo-k64`
   recupera parte de esa ganancia en Spearman (0,890), pero apenas reduce las partidas desbalanceadas (49,4 %),
   porque su factor provisional es fijo (10 partidas) e insensible a la incertidumbre real.
2. **Impacto de los duelos de línea con señal fuerte.** Con `peso_habilidad` = 1,0, `bayes+est` lleva
   Spearman a 0,976 (IC 95 % [0,973; 0,978]) y recorta las partidas desbalanceadas a 19,7 % (IC 95 %
   [16,5 %; 23,0 %]), menos de la mitad que `bayes`. En la figura 2, mientras `elo`, `elo-k64` y `bayes`
   dejan distribuciones casi planas con colas gruesas en los extremos ($P < 0{,}05$ y $P > 0{,}95$ suman
   12,5 % en `elo` y 10,2 % en `bayes`), `bayes+est` concentra la masa alrededor de 0,50 (solo 2,3 % en esos
   extremos). En un juego 5 contra 5, el resultado binario de equipo reparte la información entre diez
   jugadores; cuando las estadísticas de línea reflejan la diferencia individual de desempeño, cada partida
   entrega cinco observaciones directas adicionales.
3. **Lectura del puntaje de Brier.** En los cuatro sistemas el Brier del sistema queda en 0,248–0,249 [19].
   Esto no indica que todos predigan igual de bien en términos absolutos, sino que el emparejador elige
   siempre el reparto de equipos que deja $P(\text{gana A})$ del sistema lo más cerca posible de 0,50, donde
   cualquier resultado binario da $(0{,}5 - o)^2 = 0{,}25$. Un Brier cercano a 0,249 confirma que las
   probabilidades que entrega el sistema al emparejador no están sesgadas, pero la calidad real del
   emparejamiento debe medirse con $P(\text{gana A})$ real (`frac_desbalanceadas` y `desbalance_medio`).

---

## 4. Escenario 2: con smurfs

En el segundo escenario el 6 % de las personas (~60 por semilla, sesgadas hacia la parte alta de la
habilidad) crea una cuenta secundaria el día 15, manteniendo `peso_habilidad` = 1,0. Se comparan los seis
sistemas para responder cuántas partidas tarda cada uno en ubicar a un smurf y cuántas partidas
desbalanceadas causa mientras tanto.

### 4.1 Resultados

| Sistema | Partidas hasta ubicar (media) | Mediana | Nunca ubicadas (de ~60) | Desbalanceadas antes de ubicar | Frac. desbal. con smurf | Spearman principales | Tiempo (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `elo` | 7,54 ± 1,32 | 4,5 ± 2,1 | 12,2 ± 4,8 | 239,8 ± 29,4 | 0,461 ± 0,025 | 0,871 ± 0,011 | 2,1 ± 0,1 |
| `elo-k64` | 6,02 ± 1,24 | 3,3 ± 1,2 | 9,8 ± 0,8 | 198,6 ± 37,0 | 0,440 ± 0,016 | 0,881 ± 0,010 | 2,0 ± 0,1 |
| `bayes` | 4,50 ± 0,59 | 2,0 ± 0,7 | 7,6 ± 3,6 | 155,0 ± 29,1 | 0,429 ± 0,042 | 0,895 ± 0,008 | 2,0 ± 0,1 |
| `bayes+id` | 4,11 ± 0,71 | 1,9 ± 0,7 | 4,2 ± 1,3 | 136,0 ± 21,3 | 0,402 ± 0,032 | 0,899 ± 0,012 | 23,1 ± 2,6 |
| `bayes+est` | 2,78 ± 0,31 | 1,6 ± 0,5 | 4,0 ± 1,0 | 56,6 ± 5,1 | 0,137 ± 0,021 | 0,975 ± 0,002 | 2,1 ± 0,1 |
| `bayes+est+id` | **2,45 ± 0,42** | **1,2 ± 0,4** | **1,6 ± 0,9** | **53,6 ± 6,0** | **0,134 ± 0,030** | **0,978 ± 0,002** | 41,0 ± 4,4 |

### 4.2 Trayectoria de una cuenta smurf bajo tres sistemas

Para observar el mecanismo interno detrás de las medias anteriores, la figura 3 sigue la cuenta secundaria con
más partidas de la semilla 1 (64 partidas, habilidad real 2051, percentil 93,4) sobre exactamente la misma
secuencia de partidas armadas por `elo` (el *statu quo*), vista en paralelo por `elo`, `bayes` y `bayes+est`.

![Figura 3. Trayectoria de una misma cuenta smurf (habilidad real 2051, percentil 93,4) en las 64 partidas armadas por Elo en el escenario 2, semilla 1. Izquierda: percentil de calificación por sistema. Derecha: creencia bayesiana (media ± desviación estándar) frente a la habilidad real.](../../codigo/resultados/figuras/7-trayectoria-una-cuenta-smurf.png)

El ejemplo ilustra un fallo característico de los sistemas que solo miran el resultado del equipo: por puro
azar de compañeros, la cuenta smurf pierde 4 de sus primeras 6 partidas. Tanto `elo` como `bayes` la hunden
hasta los percentiles 32,6 y 35,6 en la partida 6, lejos del percentil 93,4 real; ambos necesitan luego una
racha larga de victorias (hasta las partidas 15–17) para cruzar el percentil 85 y vuelven a oscilar al perder
varias partidas seguidas después de la partida 37. En cambio, `bayes+est` observa que la cuenta gana sus
duelos de línea incluso cuando su equipo pierde: en la partida 2 (una derrota) su media sube de 1725 a 1814 y
en la partida 3 ya alcanza el percentil 94,3 (media 2035 ± 231), manteniéndose cerca del valor real durante el
resto de la historia. En el panel derecho, la desviación estándar de `bayes+est` cae de 295 en la partida 1 a
150 en la partida 10 y a 66 en la partida 64, casi la mitad de la incertidumbre residual de `bayes` (124).

### 4.3 Análisis comparativo

1. **Bayes contra Elo.** Los intervalos de confianza al 95 % para partidas hasta ubicar de `elo` [5,90;
   9,19] y `bayes` [3,77; 5,23] no se solapan: la varianza inicial alta de una cuenta nueva permite a
   `bayes` ubicar un smurf 3,0 partidas antes en promedio (40 % menos) y recortar en un 35 % las partidas
   desbalanceadas antes de ubicarlos (de 239,8 a 155,0). `elo-k64` queda exactamente en el punto medio (6,02
   partidas y 198,6 desbalanceadas), con mayor variabilidad entre semillas.
2. **Duelos de línea (`bayes+est`).** Con estadísticas tan informativas como en el simulador por defecto,
   `bayes+est` reduce el tiempo hasta ubicar a 2,78 partidas (IC 95 % [2,39; 3,17]), deja solo 56,6 partidas
   desbalanceadas antes de ubicar (76 % menos que Elo) y baja la fracción de partidas desbalanceadas con smurf
   de 46,1 % a 13,7 %.
3. **Aporte de la identidad en línea (`bayes+id`, `bayes+est+id`).** Correr el MCMC de identidad cada 2 días
   reduce de forma consistente la cola de cuentas que nunca llegan a ubicarse por resultados puros: pasa de
   7,6 a 4,2 en `bayes+id` y de 4,0 a 1,6 en `bayes+est+id` (IC 95 % [0,49; 2,71] frente a [2,76; 5,24] de
   `bayes+est`). El efecto sobre las partidas hasta ubicar es moderado en el escenario 2 porque `bayes+est` ya
   ubica en menos de 3 partidas, antes incluso de que transcurran varios ciclos de 2 días del MCMC.
4. **Costo computacional.** Las simulaciones sin identidad toman alrededor de 2 s. El MCMC periódico multiplica
   el tiempo a 23,1 s en `bayes+id` y a 41,0 s en `bayes+est+id` (donde cada movimiento evalúa además los
   duelos de línea).

---

## 5. Escenario 3: inferencia de identidad y efecto del disfraz

El tercer escenario evalúa `MuestreadorIdentidad` fuera de línea al final de los 40 días (30 barridos de
quemado y 60 de muestra, inicializado con `bayes+est`), variando `prob_disfraz_smurf` $\in \{0;\ 0{,}5;\
0{,}9\}$, es decir, la probabilidad de que la cuenta secundaria elija un campeón al azar entre los 60 en vez
de usar el grupo de campeones de su dueño.

### 5.1 Resultados

| Prob. disfraz | AUC $P(\text{sec})$ | Marcadas (de ~60) | Precisión | Exhaustividad | Dueño correcto entre aciertos | Tiempo (s) |
|---|---:|---:|---:|---:|---:|---:|
| 0,0 (sin disfraz) | **0,976 ± 0,012** | 49,4 ± 2,6 | 0,988 ± 0,011 | **0,816 ± 0,046** | **0,983 ± 0,018** | 8,8 ± 1,2 |
| 0,5 | 0,732 ± 0,036 | 6,4 ± 4,4 | 1,000 ± 0,000\* | 0,107 ± 0,073 | 0,806 ± 0,068\* | 8,7 ± 1,1 |
| 0,9 | 0,798 ± 0,033 | 18,4 ± 4,3 | 1,000 ± 0,000 | 0,308 ± 0,074 | **0,000 ± 0,000** | 8,5 ± 1,0 |

*\* Con disfraz 0,5, en la semilla 4 el muestreador no marcó ninguna cuenta ($P \ge 0{,}5$); precisión y dueño
correcto se promedian sobre las 4 semillas con al menos una cuenta marcada.*

La figura 4 reúne las curvas ROC [20], [21] de los tres niveles de disfraz del escenario 3 y del caso sin
disfraz con estadísticas débiles del escenario 4 (con el eje de falsos positivos en escala logarítmica, porque
casi toda la separación ocurre por debajo del 1 % de falsas alarmas).

![Figura 4. Curvas ROC de P(secundaria) en los escenarios 3 y 4 (5 semillas, ~5300 cuentas por caso), con tasa de falsos positivos en escala logarítmica.](../../codigo/resultados/figuras/4-roc-identidad.png)

### 5.2 Análisis

1. **Alto desempeño sin disfraz.** Cuando las cuentas secundarias comparten las preferencias de campeones de
   su dueño, el modelo separa con nitidez secundarias de principales: AUC = 0,976 (IC 95 % [0,961; 0,992]),
   precisión de 98,8 % y exhaustividad de 81,6 %. Además, en el 98,3 % de las secundarias detectadas el dueño
   más probable de la posterior coincide exactamente con la persona verdadera. El tramo recto final de las
   curvas ROC en la figura 4 refleja las cuentas de nivel $\ge 60$, que reciben $P(\text{secundaria}) = 0$ por
   la previa, junto con los smurfs de pocas partidas que el modelo nunca sospechó.
2. **Caída con disfraz parcial (0,5).** Si la mitad de las partidas de la secundaria se juegan con campeones
   aleatorios, la exhaustividad se desploma de 81,6 % a 10,7 % (6,4 cuentas marcadas en promedio; 0 en la
   semilla 4) y el AUC baja a 0,732. La precisión permanece en 1,00 y el dueño sigue siendo el real en el
   80,6 % de los pocos aciertos: el modelo se vuelve conservador, pues la Dirichlet-multinomial penaliza la
   dispersión de campeones.
3. **El caso revelador del disfraz extremo (0,9).** A primera vista sorprende que, al subir el disfraz de 0,5
   a 0,9, el AUC suba de 0,732 a 0,798 y la exhaustividad suba de 0,107 a 0,308, mientras el porcentaje de
   dueños correctos cae a **0,0 %** en las cinco semillas. La explicación muestra una interacción directa
   entre la estructura del modelo y el bloqueo *canopy* [12]: con 90 % de campeones al azar, la cuenta
   secundaria deja de parecerse a su dueño real y este queda fuera de los $K = 10$ vecinos del *canopy*; sin
   embargo, como la secundaria tiene nivel bajo y una habilidad inferida alta que encaja mal con la previa de
   una persona nueva, la verosimilitud de partidas y duelos termina asignándola a *alguna* persona de alta
   habilidad dentro del *canopy* con la que coincide por azar en algún campeón. Así, el muestreador acierta en
   que la cuenta es secundaria (precisión 1,00), pero siempre le atribuye el dueño equivocado. La identidad
   del dueño depende de los campeones; sin ellos, la habilidad alta solo señala anomalía.

---

## 6. Calibración con datos reales y escenario 4: estadísticas débiles

### 6.1 Calibración contra partidas reales de LAN y NA

Para contrastar el realismo del simulador, se descargaron dos conjuntos de partidas clasificatorias Solo/Dúo
(cola 420) mediante `descargar.py` y la API de Riot [24], anonimizando cada cuenta con un hash salado de 12
caracteres:

| Base | Estrategia de siembra | Partidas (sin *remakes*) | Cuentas vistas | Cuentas con $\ge 10$ partidas | Duelos con ambos rangos |
|---|---|---:|---:|---:|---:|
| LAN (`partidas.db`) | Una cuenta semilla (búsqueda en anchura) | 320 | 2864 | 21 | 1414 |
| NA apex (`na1-apex.db`) | Escalera completa Challenger + Grandmaster | 596 | 1079 | 180 | 2756 |

La primera descarga (LAN) mostró un problema práctico de muestreo: al crecer en anchura desde una sola cuenta,
2661 de las 2864 cuentas (93 %) aparecieron en una única partida, lo cual impide evaluar identidad. Sembrar
con la cima de un servidor (NA Challenger y Grandmaster) concentró el grafo de jugadores y produjo 180 cuentas
con al menos 10 partidas.

Sobre ambas bases se aplicó `reales.calibrar_con_rangos`, que ajusta el modelo de duelos por rol usando el
rango público convertido a escala de habilidad (literal c, sección 7). La tabla y la figura 5 comparan los
dos indicadores resultantes $B/S$ (señal del duelo sobre la habilidad) y $C/S$ (señal del duelo sobre ganar)
contra el simulador.

| Fuente / configuración | Rango de $B/S$ por rol | Rango de $C/S$ por rol |
|---|---:|---:|
| Simulador original (`peso_habilidad` = 1,0; escenarios 1–3) | 0,34 – 0,38 | 0,51 – 0,59 |
| **LAN real** (1414 duelos, rango público) | **0,04 – 0,11** | **0,41 – 0,72** |
| **NA apex real** (2756 duelos, rango público) | **0,05 – 0,09** | **0,48 – 0,89** |
| Prueba descartada (`ruido_linea` = 1,2) | 0,06 | 0,12 |
| **Simulador ajustado (`peso_habilidad` = 0,15; escenario 4)** | **0,05 – 0,09** | **0,51 – 0,65** |

![Figura 5. Relación entre la señal de habilidad (B/S) y la señal de victoria (C/S) en los duelos de línea por rol: simulador original, simulador ajustado con peso_habilidad = 0,15 y datos reales de LAN y NA.](../../codigo/resultados/figuras/3-calibracion-simulador-vs-real.png)

El hallazgo de esta calibración motivó el escenario 4: en ambas regiones reales, las estadísticas de línea
dicen **entre 4 y 6 veces menos** sobre la habilidad ($B/S$ entre 0,04 y 0,11) que lo que asumía el simulador
original ($B/S$ entre 0,34 y 0,38), mientras que su correlación con ganar ($C/S$) es igual o mayor (0,41 a
0,89). Como se comprobó al buscar el ajuste adecuado, aumentar `ruido_linea` a 1,2 no reproduce los datos
reales porque desploma $C/S$ a 0,12; reducir `peso_habilidad` a 0,15 sí ubica exactamente la nube del
simulador sobre los puntos de LAN y NA (figura 5). Dado que el rango público es una medida ruidosa del MMR
oculto, el error en la variable explicativa atenúa la pendiente $B$, por lo que los valores reales de $B/S$
deben interpretarse como una cota inferior de la señal verdadera.

### 6.2 Escenario 4: calificación e identidad con estadísticas débiles

El escenario 4 repite el escenario 2 (los seis sistemas) y el escenario 3 sin disfraz usando `peso_habilidad`
= 0,15, para responder cuánto sobrevive de la ventaja de `bayes+est` y de la identidad cuando las
estadísticas son tan débiles como en partidas reales.

#### Resultados de calificación (5 semillas)

| Sistema | Partidas hasta ubicar (media) | Mediana | Nunca ubicadas (de ~60) | Desbalanceadas antes de ubicar | Frac. desbal. con smurf | Spearman principales | Tiempo (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `elo` | 7,88 ± 0,52 | 5,3 ± 1,2 | 17,2 ± 2,0 | 248,8 ± 11,4 | 0,478 ± 0,037 | 0,870 ± 0,009 | 2,5 ± 1,1 |
| `elo-k64` | 6,56 ± 0,97 | 3,9 ± 1,4 | 9,8 ± 2,2 | 207,2 ± 27,6 | 0,451 ± 0,026 | 0,880 ± 0,012 | 2,3 ± 0,7 |
| `bayes` | 4,66 ± 0,28 | 2,6 ± 1,1 | 6,0 ± 1,6 | 152,8 ± 17,1 | 0,413 ± 0,041 | 0,900 ± 0,016 | 2,4 ± 0,9 |
| `bayes+id` | 4,15 ± 0,59 | 2,3 ± 0,7 | 4,4 ± 3,5 | 133,6 ± 24,4 | 0,403 ± 0,049 | 0,900 ± 0,011 | 22,3 ± 2,3 |
| `bayes+est` | 5,02 ± 0,70 | 2,7 ± 0,4 | 8,2 ± 3,1 | 154,8 ± 21,0 | 0,396 ± 0,055 | 0,909 ± 0,007 | 4,5 ± 0,1 |
| `bayes+est+id` | **4,08 ± 0,72** | **2,9 ± 0,9** | **4,4 ± 1,8** | **129,2 ± 24,1** | **0,384 ± 0,039** | **0,909 ± 0,010** | 41,6 ± 1,4 |

#### Resultados de identidad fuera de línea sin disfraz (5 semillas)

| Configuración | AUC $P(\text{sec})$ | Marcadas (de ~60) | Precisión | Exhaustividad | Dueño correcto entre aciertos | Tiempo (s) |
|---|---:|---:|---:|---:|---:|---:|
| Esc. 4 (`peso_habilidad` = 0,15) | 0,982 ± 0,016 | 46,2 ± 4,3 | 0,978 ± 0,031 | 0,756 ± 0,077 | 0,964 ± 0,027 | 8,0 ± 1,1 |

Las figuras 6 y 7 comparan directamente los escenarios 2 y 4: partida a partida en la fracción de smurfs ya
ubicados (figura 6) y en las tres métricas resumen por sistema (figura 7).

![Figura 6. Fracción de smurfs ya ubicados en su nivel real partida a partida, comparando el escenario 2 (estadísticas fuertes) y el escenario 4 (estadísticas débiles, peso_habilidad = 0,15).](../../codigo/resultados/figuras/1-ubicacion-smurfs.png)

![Figura 7. Comparación de los seis sistemas en los escenarios 2 y 4: partidas hasta ubicar un smurf, smurfs nunca ubicados y partidas desbalanceadas antes de ubicarlos (media ± desviación estándar entre 5 semillas).](../../codigo/resultados/figuras/2-sistemas-escenarios-2-y-4.png)

### 6.3 Análisis

1. **Desaparición de la ventaja de `bayes+est`.** En el escenario 2, al cabo de 5 partidas
   `bayes+est` ya ubicó al 84,6 % de los smurfs (frente a 67,3 % de `bayes` y 51,8 % de `elo`). En el
   escenario 4, al cabo de 5 partidas `bayes+est` cae al 64,9 %, prácticamente idéntico a `bayes` (65,3 %).
   En el promedio general, `bayes+est` pasa de 2,78 a 5,02 partidas hasta ubicar (IC 95 % [4,15; 5,88]) y de
   56,6 a 154,8 desbalanceadas, igualando a `bayes` (4,66 partidas, IC 95 % [4,31; 5,01]; 152,8
   desbalanceadas) e incluso dejando ligeramente más smurfs nunca ubicados (8,2 frente a 6,0), porque
   actualizaciones de Kalman con señal muy baja contraen la varianza ligeramente antes de recibir suficiente
   información útil. El Spearman de `bayes+est` también baja de 0,975 a 0,909, apenas una centésima por encima
   de `bayes` (0,900).
2. **Persistencia del aporte de la identidad.** A diferencia de los duelos de línea, la inferencia de
   identidad casi no pierde eficacia en el escenario 4: el MCMC fuera de línea alcanza AUC = 0,982 (IC 95 %
   [0,962; 1,000]), precisión = 0,978, exhaustividad = 0,756 y dueño correcto en 96,4 % de los aciertos (curva
   punteada en la figura 4). En línea, tanto `bayes+id` (4,15 partidas, IC 95 % [3,41; 4,88]; 133,6
   desbalanceadas; 4,4 nunca ubicadas) como `bayes+est+id` (4,08 partidas, IC 95 % [3,18; 4,98]; 129,2
   desbalanceadas; 4,4 nunca ubicadas) superan a los sistemas sin identidad —y sus intervalos de confianza se
   mantienen completamente separados de `elo` (7,88 partidas, IC 95 % [7,23; 8,53]). En la figura 6 (panel
   derecho), a partir de la partida 5 las dos curvas con marcador redondo se separan del resto: en la partida
   10 alcanzan 85,6 %–86,0 % de smurfs ubicados frente a 78,3 % de `bayes+est` y 56,7 % de `elo`, y en la
   partida 20 llegan al 91,6 %–92,3 %.
3. **Implicación práctica.** Mejorar la calificación con incertidumbre bayesiana (`bayes` frente a `elo`)
   ofrece una ganancia robusta que no depende de las estadísticas individuales (de 7,88 a 4,66 partidas y de
   248,8 a 152,8 desbalanceadas). En cambio, aprovechar estadísticas individuales exige rasgos con mayor
   relación señal-ruido que las cinco métricas agregadas por partida usadas aquí; mientras eso no ocurra, la
   asociación de identidad aporta una reducción adicional real en las cuentas más difíciles de ubicar.

---

## 7. Escenario R: identidad sobre datos reales con control placebo

El escenario final prueba `MuestreadorIdentidad` sobre la base real de la cima de NA (`datos/na1-apex.db`),
que contiene 596 partidas sin *remakes* y 1075 cuentas en el grafo de inferencia, de las cuales 44 tienen
nivel menor que 60 (las candidatas a secundaria). La previa de habilidad se centró en la distribución de
rangos de esa escalera ($\mu = 4837$, $\sigma = 455$, $\beta = 200$, $\pi = 0{,}30$), usando la calibración
de 2756 duelos con ambos rangos (2980 duelos observados). Se corrieron 3 cadenas independientes de 200
barridos de quemado y 400 muestras (`identidad_real.py`).

Como Riot no publica quién es dueño de cada cuenta, la prueba incorpora un **control placebo**: 3 sorteos de
44 cuentas de nivel $\ge 100$ (casi seguramente principales), emparejadas por número de partidas con las
candidatas reales y presentadas al muestreador como si tuvieran nivel 1. La tasa de placebos marcados con
$P(\text{secundaria}) \ge 0{,}5$ estima la tasa de falsas alarmas bajo las mismas condiciones estadísticas.

### 7.1 Resultados: candidatas reales frente a control placebo

| Grupo | Cuentas marcadas ($P \ge 0{,}5$) | Fracción marcada | $P(\text{sec})$ media | $P(\text{sec})$ máxima |
|---|---:|---:|---:|---:|
| Placebo — sorteo 1 | 5 de 44 | 11 % | 0,22 | 0,99 |
| Placebo — sorteo 2 | 7 de 44 | 16 % | 0,24 | 0,94 |
| Placebo — sorteo 3 | 3 de 44 | 7 % | 0,19 | 0,77 |
| **Promedio placebos** | **5,0 de 44** | **11 %** | **0,22** | **0,99** (máx. global) |
| **Candidatas reales (nivel $< 60$)** | **9 de 44** | **20 %** | **0,25** | **0,98** |

La figura 8 superpone las distribuciones de $P(\text{secundaria})$ de las 44 candidatas reales y de las
$3 \times 44 = 132$ cuentas placebo, marcando la previa (0,30) y el umbral de decisión (0,50).

![Figura 8. Distribución de P(secundaria) sobre las 44 cuentas reales de nivel < 60 de NA apex frente a los 3 sorteos placebo (132 cuentas principales presentadas como nivel 1).](../../codigo/resultados/figuras/5-identidad-real-vs-placebo.png)

La siguiente tabla resume las 9 cuentas candidatas que superaron el umbral $P \ge 0{,}5$ (identificadas solo
por su hash salado y su *tier* público, sin LP exacto para preservar el anonimato):

| Cuenta (hash) | Nivel | Partidas | Rango | $P(\text{sec})$ | Rango entre 3 cadenas | Dueño propuesto | Cadenas coincidentes | Rango del dueño | Coseno de campeones |
|---|---:|---:|---|---:|---|---|---:|---|---:|
| `e98c2ca1f3fc` | 50 | 61 | Challenger | 0,98 | 0,96–1,00 | `21aa8a4a5f34` | 3 / 3 | Grandmaster | 1,00 |
| `524d780c7ee2` | 50 | 9 | Challenger | 0,84 | 0,79–0,87 | `3db4754b66be` | 3 / 3 | Grandmaster | 0,97 |
| `73d3c2474aae` | 53 | 67 | Challenger | 0,77 | 0,65–0,88 | `5cffad9cbb8c` | 3 / 3 | Challenger | 0,73 |
| `9d7fc870da63` | 56 | 53 | Challenger | 0,66 | 0,61–0,70 | `5f1bb06cf894` | 2 / 3 | Grandmaster | 0,81 |
| `2222e4cd60d7` | 48 | 2 | Grandmaster | 0,66 | 0,61–0,72 | `401b48333c94` | 3 / 3 | Challenger | 0,73 |
| `ff566d57c7cb` | 54 | 3 | Grandmaster | 0,65 | 0,62–0,67 | `45b28d77f3b2` | 3 / 3 | Challenger | 0,63 |
| `d2d47598a722` | 57 | 5 | Grandmaster | 0,61 | 0,56–0,68 | `39f449fd4051` | 2 / 3 | Grandmaster | 0,99 |
| `b30757e53d02` | 41 | 9 | Master | 0,54 | 0,52–0,55 | `aeb832759747` | 2 / 3 | Challenger | 0,93 |
| `91cd3a9ca99d` | 45 | 17 | Grandmaster | 0,54 | 0,52–0,55 | — | 0 / 3 | — | — |

### 7.2 Análisis

1. **Señal apenas por encima de las falsas alarmas.** Aunque el modelo marca 9 de 44 candidatas reales (20 %)
   —y en 5 de ellas las tres cadenas coinciden exactamente en el mismo dueño propuesto—, el control placebo
   marca entre 3 y 7 de 44 cuentas principales (media 5,0, es decir, 11 % de falsas alarmas esperadas). La
   probabilidad media entre candidatas reales (0,25) y entre placebos (0,22) queda incluso por debajo de la
   previa de 0,30, y ninguna candidata real supera la probabilidad máxima alcanzada por un placebo (0,99
   frente a 0,98). En consecuencia, **con 596 partidas no puede señalarse ninguna cuenta individual con
   confianza estadística**.
2. **Por qué la huella de campeones se debilita en datos reales.** En las 9 cuentas marcadas, la similitud
   coseno de campeones con el dueño propuesto oscila entre 0,63 y 1,00; ese mismo nivel de coincidencia
   aparece en los placebos. En el nivel competitivo más alto (Challenger y Grandmaster), muchos jugadores del
   mismo rol juegan el mismo conjunto pequeño de campeones fuertes del parche (*meta*), y los jugadores
   especializados en un solo campeón (*one-tricks*) coinciden con coseno cercano a 1,00 aunque sean personas
   distintas. Aquí el control placebo revela un supuesto optimista del simulador: el generador sortea grupos de
   3 a 8 campeones independientes para cada persona entre 60 con igual popularidad, lo cual hace que el grupo
   de campeones identifique a la persona con mucha más fuerza que en la cima de un servidor real.
3. **Valor metodológico del control placebo.** Sin el control placebo, encontrar una cuenta nivel 50 en
   Challenger con $P(\text{secundaria}) = 0{,}98$, coincidencia en las 3 cadenas y coseno 1,00 habría parecido
   una detección concluyente. El placebo demuestra que un perfil idéntico surge por azar en cuentas
   principales, y evita sobredimensionar un resultado sin verdad de terreno.

---

## 8. Contraste de hipótesis y limitaciones

### 8.1 Evaluación de las hipótesis H1 a H6

La tabla contrasta cada hipótesis formulada en el literal b (sección 5) contra los resultados medidos.

| Hipótesis | Veredicto | Evidencia experimental |
|---|---|---|
| **H1.** `bayes` supera a `elo` en recuperación de habilidad y partidas parejas. | **Confirmada** | Esc. 1: Spearman 0,896 frente a 0,870; desbalanceadas 46,4 % frente a 50,7 %. |
| **H2.** `bayes` ubica a un smurf antes que `elo`; `elo-k64` queda en medio. | **Confirmada** | Esc. 2: `bayes` 4,50 ± 0,59; `elo-k64` 6,02 ± 1,24; `elo` 7,54 ± 1,32 partidas. Se repite en el esc. 4 (4,66; 6,56; 7,88). |
| **H3.** Los duelos de línea acortan el tiempo hasta ubicar si reflejan la habilidad. | **Confirmada con condición** | En el esc. 2 (`peso_habilidad` = 1,0), `bayes+est` baja a 2,78 partidas y 56,6 desbalanceadas (76 % menos que Elo). La condición importa: ver H5. |
| **H4.** La identidad detecta secundarias por campeones y cae con disfraz. | **Confirmada y matizada** | Esc. 3: sin disfraz AUC = 0,976, exhaustividad 0,816 y dueño correcto 98,3 %. Con disfraz 0,5 la exhaustividad cae a 0,107; con disfraz 0,9 marca 30,8 % pero con 0 % de dueños correctos. |
| **H5.** Con estadísticas débiles se reduce la ventaja de `bayes+est` y la identidad conserva utilidad. | **Confirmada (efecto más fuerte de lo esperado)** | En el esc. 4 (`peso_habilidad` = 0,15), la ventaja de `bayes+est` **desaparece** (5,02 partidas frente a 4,66 de `bayes`). La identidad sí conserva utilidad: `bayes+est+id` baja a 4,08 partidas y 4,4 nunca ubicadas (frente a 8,2), con AUC = 0,982 fuera de línea. |
| **H6.** En datos reales la señal es más débil y debe juzgarse contra un control. | **Confirmada** | $B/S$ real es 4 a 6 veces menor que en el simulador (0,04–0,11 frente a 0,34–0,38). En NA apex, las candidatas marcadas (20 %) apenas superan al placebo (7 %–16 %, media 11 %) y ninguna rebasa la $P$ máxima placebo (0,99). |

### 8.2 Relación con los resultados reportados en la industria

Los órdenes de magnitud obtenidos son consistentes con los reportes públicos de Riot Games citados en el
literal b: en sus pruebas con TrueSkill 2 en League of Legends, los jugadores de alta habilidad llegan a su
nivel en unas 5 partidas [22], y en VALORANT las cuentas ajustadas llegan en unas 4 partidas [23]. En el
escenario 4 (calibrado a la fuerza real de las estadísticas), `bayes` ubica en 4,7 partidas y `bayes+est+id`
en 4,1 partidas, frente a 7,9 de `elo`. La diferencia frente a la ganancia mucho mayor que promete TrueSkill 2
[5] apunta a que cinco estadísticas agregadas por partida no bastan por sí solas y que en producción se
requieren señales adicionales (comportamiento dentro de la partida, historial de modos o red de compañeros).

### 8.3 Limitaciones y amenazas a la validez

1. **Rango público como medida de habilidad.** El MMR real no es público; usar el rango en la calibración de
   LAN y NA introduce ruido en la variable explicativa y atenúa $B/S$. Los valores reales de $B/S$ (0,04–0,11)
   son una cota inferior, no una medida exacta.
2. **Tamaño y composición de las muestras reales.** Las 916 partidas descargadas (320 de LAN y 596 de NA) no
   constituyen una muestra representativa de toda la población de jugadores. Además, NA apex concentra cuentas
   de nivel altísimo donde la popularidad desigual de campeones comprime la diversidad del *meta*.
3. **Simplificaciones del simulador.** El generador no modela grupos *premade*, cuentas compartidas
   (*boosting*), popularidad desigual de campeones entre jugadores, cambios de parche ni evolución de la
   habilidad a largo plazo más allá de la deriva $\tau$. Tampoco se modelaron restricciones de red ni latencia
   del servicio de emparejamiento.
4. **Compromiso entre escalabilidad y precisión en el MCMC.** El bloqueo *canopy* ($K = 10$) permite correr
   el MCMC en decenas de segundos en Python puro, pero impide asociar a su dueño real una cuenta cuyos
   campeones no se parezcan a los de la cuenta principal (como quedó en evidencia con disfraz 0,9). A su vez,
   en línea el MCMC corre cada 2 días con 20 + 30 barridos, lo que representa un compromiso entre tiempo de
   ejecución (23–41 s por corrida) y convergencia de la cadena.

---

## 9. Conclusiones

Retomando las cuatro preguntas iniciales del proyecto (literal b, sección 5):

1. **Recuperación de habilidad y balance de partidas.** La calificación bayesiana con incertidumbre (`bayes`)
   supera de forma consistente a Elo tanto en correlación con la habilidad real (Spearman 0,896 frente a
   0,870) como en proporción de partidas balanceadas (46,4 % frente a 50,7 % desbalanceadas), con el mismo
   costo computacional (~2 s). Añadir duelos de línea lleva el desempeño a Spearman 0,976 y 19,7 % de
   desbalanceadas si las estadísticas tienen señal fuerte, pero solo a 0,909 cuando la señal es realista.
2. **Identificacion de smurfs.** Reemplazar Elo por inferencia bayesiana recorta el tiempo medio de ubicación de
   7,5–7,9 partidas a 4,5–4,7 partidas y elimina cerca de un tercio de las partidas desbalanceadas antes de
   ubicarlos (de ~240–249 a ~153–155). Elo con $K$ provisional reduce parte de la brecha (~6,0–6,6 partidas),
   pero sin alcanzar a una varianza que se adapta a la evidencia.
3. **Inferencia de identidad en universo abierto.** El MCMC de universo abierto con bloqueo *canopy* y
   algoritmo 8 de Neal [11] identifica secundarias y a su dueño con alta precisión cuando existen patrones
   propios de campeones (AUC 0,98, precisión 0,98–0,99, dueño correcto 96 %–98 %), y reduce a la mitad el
   número de smurfs que quedan sin ubicar. Sin embargo, depende críticamente de la señal de campeones: bajo
   disfraz pierde exhaustividad o atribuye dueños equivocados, y en la cima real de NA la concentración del
   *meta* hace que las marcas (20 %) apenas superen las falsas alarmas medidas con control placebo (11 %).
4. **Lección del contraste con datos reales.** Calibrar el simulador contra partidas reales de LAN y NA
   resultó decisivo: reveló que las estadísticas agregadas por partida cargan 4 a 6 veces menos información de
   habilidad de lo que un simulador ingenuo supone, y demostró que en ese régimen la ventaja de `bayes+est`
   desaparece mientras la calificación bayesiana base y la inferencia de identidad siguen aportando valor en
   simulación.

En conjunto, los cinco escenarios muestran que abordar el emparejamiento y el
*smurfing* desde la programación probabilística de universo abierto [1, cap. 18] permite separar con claridad qué parte del problema resuelve cada fuente de evidencia. La
ganancia más robusta y económica proviene de modelar explícitamente la incertidumbre sobre la habilidad
(`bayes`), que reduce de forma estable tanto el tiempo hasta ubicar a un smurf como las partidas
desbalanceadas sin depender de supuestos fuertes sobre las estadísticas. Las mejoras mas extensas dependen
directamente de la calidad de la señal disponible: los duelos de línea solo aceleran la ubicación si los
rasgos reflejan habilidad más allá del resultado del equipo, y la inferencia de identidad solo distingue
cuentas secundarias de falsas alarmas cuando el comportamiento del jugador (sus campeones principales)
conserva una firma propia que no quede diluida por el disfraz ni por la concentración del *meta*. Para llevar
un enfoque como este a producción, el paso siguiente seria incorporar observaciones con mayor poder discriminativo (por ejemplo, señales temporales dentro de la
partida o patrones de juego propios del usuario) y validarlas siempre frente a controles placebo cuando no
exista verdad de terreno.

---

## 10. Referencias

[1] S. J. Russell y P. Norvig, *Artificial Intelligence: A Modern Approach*, 4.ª ed., Global ed. Harlow, Reino Unido: Pearson, 2022. ISBN 978-1-292-40113-3.

[2] H. Zárate Ceballos, J. E. Parra Amaris, H. Jiménez Jiménez, D. A. Romero Rincón, O. Agudelo Rojas y J. E. Ortiz Triviño, *Wireless Network Simulation: A Guide using Ad Hoc Networks and the ns-3 Simulator*. Berkeley, CA, EE. UU.: Apress, 2021, doi: 10.1007/978-1-4842-6849-0.

[3] A. E. Elo, *The Rating of Chessplayers, Past and Present*. Nueva York, NY, EE. UU.: Arco, 1978.

[4] R. Herbrich, T. Minka y T. Graepel, "TrueSkill™: A Bayesian skill rating system", en *Advances in Neural Information Processing Systems 19 (NIPS 2006)*, Cambridge, MA, EE. UU.: MIT Press, 2007, pp. 569–576.

[5] T. Minka, R. Cleven y Y. Zaykov, "TrueSkill 2: An improved Bayesian skill rating system", Microsoft Research, Tech. Rep. MSR-TR-2018-8, mar. 2018.

[10] D. Wingate, A. Stuhlmüller y N. D. Goodman, "Lightweight implementations of probabilistic programming languages via transformational compilation", en *Proc. 14th Int. Conf. on Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 15, 2011, pp. 770–778.

[11] R. M. Neal, "Markov chain sampling methods for Dirichlet process mixture models", *Journal of Computational and Graphical Statistics*, vol. 9, n.º 2, pp. 249–265, 2000.

[12] A. McCallum, K. Nigam y L. H. Ungar, "Efficient clustering of high-dimensional data sets with application to reference matching", en *Proc. 6th ACM SIGKDD Int. Conf. on Knowledge Discovery and Data Mining (KDD '00)*, Boston, MA, EE. UU., 2000, pp. 169–178, doi: 10.1145/347090.347123.

[14] T. P. Minka, "A family of algorithms for approximate Bayesian inference", tesis doctoral, Massachusetts Institute of Technology, Cambridge, MA, EE. UU., 2001.

[17] R. E. Kalman, "A new approach to linear filtering and prediction problems", *Journal of Basic Engineering*, vol. 82, n.º 1, pp. 35–45, 1960.

[18] C. Spearman, "The proof and measurement of association between two things", *The American Journal of Psychology*, vol. 15, n.º 1, pp. 72–101, 1904.

[19] G. W. Brier, "Verification of forecasts expressed in terms of probability", *Monthly Weather Review*, vol. 78, n.º 1, pp. 1–3, 1950.

[20] J. A. Hanley y B. J. McNeil, "The meaning and use of the area under a receiver operating characteristic (ROC) curve", *Radiology*, vol. 143, n.º 1, pp. 29–36, 1982.

[21] T. Fawcett, "An introduction to ROC analysis", *Pattern Recognition Letters*, vol. 27, n.º 8, pp. 861–874, 2006.

[22] Riot Games, "/dev: Banning bots, boosters & more in 2025", *League of Legends*, 11 ago. 2025. [En línea]. Disponible: https://www.leagueoflegends.com/en-us/news/dev/dev-banning-bots-boosters-and-more-in-2025

[23] B. Chang (Riot Games), "VALORANT systems health series – Smurf detection", *VALORANT*, 20 dic. 2022. [En línea]. Disponible: https://playvalorant.com/en-us/news/dev/valorant-systems-health-series-smurf-detection/

[24] Riot Games, "Riot Developer Portal: APIs (Account-V1, Match-V5, League-V4)". [En línea]. Disponible: https://developer.riotgames.com/apis

[25] Python Software Foundation, "The Python Standard Library", Python 3 documentation. [En línea]. Disponible: https://docs.python.org/3/library/

[26] SQLite Consortium, "SQLite". [En línea]. Disponible: https://www.sqlite.org/

[27] J. D. Hunter, "Matplotlib: A 2D graphics environment", *Computing in Science & Engineering*, vol. 9, n.º 3, pp. 90–95, 2007.
