<div align="center">

# Diseño de la aplicación

**Emparejamiento y detección de smurfs con modelos probabilísticos de universo abierto**

**Proyecto de curso — Grupo 5 · Capítulo 18: Programación probabilística**

**ME01 — Modelos estocásticos y simulación en computación y comunicaciones**

**Universidad Nacional de Colombia**

Juan Jose Alvarez Lozano · Adrian Alexander Benavides Caguasango · Tomas Alejandro Bermudez Guaqueta ·
Miguel Angel Buitrago Castillo · Michael Daniels Oviedo Quiroga · Juan Sebastian Rodriguez Chiquiza

Profesor: Jorge Eduardo Ortiz Triviño

</div>

## 1. Introducción

Este documento describe el diseño de la aplicación que estudia el emparejamiento y la detección de
*smurfs* en un juego competitivo 5 contra 5 (un MOBA). Un smurf es una persona de mucha habilidad que
juega desde una cuenta nueva. El sistema de calificación ve cuentas, pero la habilidad es de las
personas, y no sabe cuántas personas hay ni de quién es cada cuenta. Es la incertidumbre de existencia
y de identidad de un modelo probabilístico de universo abierto [1, sec. 18.2], y un smurf es un *sybil*
dentro de un sistema de calificación [1, p. 648], [13].

La aplicación está escrita en Python con solo la biblioteca estándar [25] y guarda las partidas en
SQLite [26]. Tiene dos fuentes de partidas, un simulador y un descargador de la API de Riot [24], que
escriben el mismo esquema de base de datos. Sobre ese esquema corren cuatro sistemas de calificación
(Elo y tres variantes bayesianas), un lenguaje probabilístico propio con inferencia sobre trazas y un
MCMC de identidad que estima qué cuentas son secundarias y quién es su dueño. matplotlib [27] se usa
solo para dibujar figuras.

Los diagramas siguen UML 2.5.1 [28] (clases, secuencia, actividad) y se complementan con un diagrama de
bloques, una red de variables y un diagrama entidad-relación. Los nombres de clases, métodos,
atributos y parámetros son los del código en `codigo/`.

## 2. Arquitectura general

La aplicación es una tubería de cuatro etapas (figura 1).

![Figura 1. Arquitectura general: dos fuentes de partidas escriben el mismo esquema SQLite, sobre el que corren la inferencia, las métricas y las figuras.](diagramas/01-arquitectura.png)

1. **Fuentes de partidas.** El simulador (`mundo.Mundo`, `emparejamiento.Emparejador` y
   `simulador.simular`) genera personas, cuentas y partidas a partir de un `mundo.Config`. En cada
   partida consulta a un `Sistema` de calificación para emparejar y luego le entrega el resultado. El
   descargador (`descargar.py` con `riot.ClienteRiot`) baja partidas reales y las ingiere con
   `datos.ingerir`, que reemplaza cada identificador por un hash salado.
2. **Esquema SQLite común.** Las tablas `partidas` y `participantes` son iguales para datos simulados y
   reales. El simulador agrega las tablas con la verdad de terreno y el descargador agrega `rangos`.
3. **Inferencia.** `estadisticas.py` arma los duelos de línea y calibra su modelo de observación,
   `bayes.py` recalifica una base, `reales.py` convierte el rango público a la escala del modelo e
   `identidad.py` corre el MCMC de dueños y habilidades. Ninguno sabe si la base viene del simulador o
   de la API.
4. **Métricas y figuras.** `metricas.py` compara contra la verdad de terreno, así que solo sirve con
   bases simuladas. `escenarios.py` e `identidad_real.py` orquestan las corridas y escriben en
   `resultados/`. `exportar_figuras.py` calcula los datos de cada figura y `graficar.py` los dibuja.

El paquete `smurfs/` tiene 13 módulos y no tiene dependencias circulares. Los scripts de `codigo/` los
usan así:

| Script | Importa de `smurfs/` | Además |
|---|---|---|
| `simular.py` | `bayes`, `calificacion`, `estadisticas`, `identidad`, `metricas`, `mundo`, `simulador` | define `SISTEMAS` y `calibracion_sim` |
| `escenarios.py` | `bayes`, `identidad`, `metricas`, `mundo`, `simulador` | `SISTEMAS` y `calibracion_sim` de `simular.py` |
| `exportar_figuras.py` | `ppl`, `bayes`, `calificacion`, `estadisticas`, `identidad`, `metricas`, `mundo`, `reales` | `calibracion_sim` de `simular.py` |
| `identidad_real.py` | `identidad`, `modelo`, `reales` | — |
| `descargar.py` | `datos`, `riot` | — |
| `graficar.py` | ninguno | matplotlib, el único paquete externo |

Como solo `graficar.py` importa matplotlib, el resto de la aplicación y sus pruebas (`pruebas/`, con
`unittest`) corren sin instalar nada.

## 3. Modelo generativo

La figura 2 muestra el modelo como una red de variables. Los recuadros agrupan las variables que se
repiten por cuenta, por persona y por partida; los círculos son variables latentes y los
paralelogramos son observaciones.

![Figura 2. Modelo generativo de universo abierto: cuentas, personas (en número desconocido) y partidas, con sus dependencias.](diagramas/02-modelo-generativo.png)

Para cada cuenta c, la probabilidad previa de ser secundaria depende de su nivel: π = 0,30 si el
nivel es menor que 60. Por encima del umbral, `modelo.Previa` usa π = 0,02 e `identidad.py` trata la
cuenta como principal. Si la cuenta es principal, crea una persona nueva con
Habilidad ~ N(μ, σ²). Si es secundaria, su dueño se elige uniformemente entre las personas que ya
existen. Así el número de personas es igual al número de cuentas principales y no está fijo de
antemano, que es lo que hace al modelo de universo abierto [1, sec. 18.2], [8].

En cada partida, el desempeño de cada jugador es Desempeño(c, g) ~ N(Habilidad(Dueño(c)), β²) y gana
el equipo con la mayor suma. Al integrar los desempeños queda P(gana A) = Φ((Σ_A s − Σ_B s)/(√10 β)),
el modelo de calificación de jugadores del libro [1, sec. 18.1.2] y de TrueSkill [4]. Cada persona tiene un
vector de preferencias de campeones θ_p ~ Dirichlet(α) con α = 0,05, compartido por todas sus cuentas;
en la inferencia se integra y queda una Dirichlet-multinomial. El duelo de línea, la diferencia de
estadísticas contra el rival del mismo rol, es una observación lineal-gaussiana:
I ~ N(A₀ + B(s_i − s_j)/β + C·w, S²), con w = +1 si ganó el equipo 100. Una restricción dura impide
que una persona juegue dos cuentas en la misma partida. Los valores por defecto son μ = 1500,
σ = 350 y β = 200.

## 4. Clases

Casi todas las estructuras de datos son `dataclass`, y la variación entre sistemas de calificación se
resuelve con una interfaz estructural en vez de una jerarquía de herencia.

### 4.1 Calificación y emparejamiento

`Sistema` (figura 3) es un `typing.Protocol`: cualquier clase con `nombre`, `estimar`, `prob_gana_a` y
`actualizar` lo cumple sin heredar de él. El emparejador y el simulador solo conocen esa interfaz, así
que no saben qué sistema están usando.

![Figura 3. Diagrama de clases de calificación y emparejamiento: la interfaz Sistema, sus tres implementaciones y las clases de los duelos.](diagramas/03-clases-calificacion.png)

`Elo` compara el promedio de cada equipo y aplica el mismo cambio a todos sus jugadores, con K = 32.
Con `k_provisional` = 64 usa un K mayor en las primeras `partidas_provisionales` = 10 partidas de cada
cuenta y se llama `elo-k64`. `Bayesiano` guarda una creencia N(`mu`, `var`) por cuenta. Si recibe una
`Calibracion` también incorpora los duelos de línea y se llama `bayes+est`. Con `historial` activo
guarda cada partida, que es lo que necesita la identidad.

`BayesianoConIdentidad` envuelve un `Bayesiano` (atributo `base`) y le delega las tres operaciones de
la interfaz. Agrega `fin_de_dia`, que el simulador llama si existe y que corre el MCMC de identidad
periódicamente (sección 5). Con esta composición salen `bayes+id` y `bayes+est+id` sin duplicar la
lógica de calificación.

`Emparejador` mantiene una `cola` de `Entrada` (cuenta, rol y rondas de espera). `Calibracion` guarda un
`ParametrosRol` por rol (pesos a_k, A₀, B, C y S) y traduce cada `Duelo` en un índice y sus parámetros
con `observacion`. Se guarda y se carga como JSON.

### 4.2 Lenguaje probabilístico

La figura 4 muestra `ppl.py`. `Distribucion` es la clase abstracta con `muestrear` y `log_p`, y tiene
seis subclases: `Normal`, `Bernoulli`, `Categorica`, `UniformeEntera`, `Poisson` y `Gamma`. El
atributo de clase `continua` indica si MH puede proponer con caminata aleatoria.

![Figura 4. Diagrama de clases del lenguaje probabilístico: distribuciones, contexto de ejecución, trazas y resultado de MH.](diagramas/04-clases-ppl.png)

Un modelo es una función de Python que recibe un `_Contexto` y llama `sample(direccion, dist)`,
`observe(dist, valor)` y `factor(log_peso)` [1, sec. 18.4]. `ejecutar` crea un contexto nuevo por
ejecución y devuelve una `Traza` con las `Eleccion` hechas (valor, log p y distribución), indexadas por
dirección. Cuando recibe una traza anterior y un valor forzado, el contexto reutiliza las elecciones
que siguen siendo válidas. Así funciona el MH «ligero» sobre trazas [10], que devuelve un
`ResultadoMH`. `modelo.programa(ev, previa)` escribe el modelo de la sección 3 en este lenguaje, a
partir de una `Evidencia` y una `Previa`.

### 4.3 Identidad

`MuestreadorIdentidad` recibe un `Datos` (cuentas, nivel, partidas, duelos y conteos de campeones) y
una `Previa`. Su estado es `dueno` (cuenta → cuenta principal de su persona), `cuentas_de` (persona →
cuentas), `habilidad` y `pool` por persona. Para no recalcular todo en cada movimiento mantiene `dif`,
la diferencia de habilidad de cada partida, y precalcula `coinciden` (qué cuentas jugaron juntas) y los
vecinos del canopy. `correr` devuelve un `Resultado` con P(secundaria), el dueño más frecuente y la
habilidad posterior de cada cuenta. Su algoritmo está en la sección 6.2.

## 5. Simulación de una ronda

La figura 5 muestra la secuencia de `simulador.simular`. Cada día tiene 12 rondas. Al empezar el día
`dia_smurfs` (15), el mundo abre las cuentas secundarias. En cada ronda, `Mundo.quienes_juegan`
decide quién se conecta según su actividad y su horario preferido, y excluye a las personas que ya
tienen una cuenta en cola. Quien tiene secundaria la usa con probabilidad 0,6.

![Figura 5. Diagrama de secuencia de un día simulado: cola, emparejamiento, partida, actualización del sistema, escritura en SQLite e identidad al final del día.](diagramas/05-secuencia-ronda.png)

`Emparejador.emparejar` toma como ancla la entrada que más lleva esperando y busca, por bisección sobre
las calificaciones de cada rol, los 2 jugadores más cercanos dentro de una ventana de
100 + 75 · espera (`ventana_base` + `ventana_por_ronda` · espera). De las 2⁵ = 32 maneras de repartir
cada pareja de rol entre los equipos, `_repartir` elige la que deja P(gana A) más cerca de 0,5 según el
sistema. Las entradas que superan `espera_maxima` = 6 rondas salen de la cola.

Por cada partida armada, el simulador guarda primero la calificación de los 10 jugadores y P(gana A)
según el sistema y según las habilidades reales. Después juega la partida, entrega el resultado y las
estadísticas a `Sistema.actualizar` y escribe `partidas`, `participantes` y `verdad_partidas`. La
calificación se registra antes de la actualización, así que las métricas miden lo que el emparejador
sabía al decidir.

Al final de cada día el simulador llama `fin_de_dia` si el sistema lo tiene. En `BayesianoConIdentidad`
el MCMC corre desde el día de los smurfs y luego cada 2 días, con 20 barridos de quemado y 30 de
muestra sobre todo el historial. Cada cuenta con P(secundaria) ≥ 0,5 hereda la media posterior de la
habilidad de su dueño, con una varianza de al menos 40².

## 6. Inferencia

### 6.1 Metropolis-Hastings sobre trazas

La figura 6 muestra `ppl.metropolis_hastings`, el MCMC de un sitio sobre trazas [10], [15], [16].
En cada paso elige una dirección uniforme de la traza actual y propone un valor nuevo, de la previa
o, si la variable es continua y hay `paso_continuo`, con una caminata aleatoria simétrica. Luego vuelve
a correr el programa reutilizando los valores del resto de la traza.

![Figura 6. Diagrama de actividad del MH de un sitio sobre trazas, con la corrección por direcciones nuevas y desechadas.](diagramas/06-flujo-mh-trazas.png)

En universo abierto, la propuesta puede crear direcciones (frescas) o eliminarlas (desechadas). La
razón de aceptación corrige el cambio de dimensión con el número de direcciones de cada traza y con la
probabilidad de las direcciones frescas y desechadas. Si la propuesta obliga a reutilizar una
dirección cuyo valor dejó de ser válido, `_Contexto.sample` la remuestrea y marca la traza como
irreversible, y MH la rechaza. Sin esa regla la cadena no es reversible y sesga la posterior. El motor
se valida con el ejemplo de dos jugadores de [1, sec. 18.1.2] y con un mundo abierto de juguete enumerado
por completo.

### 6.2 Un barrido del MCMC de identidad

El MH genérico vuelve a correr el programa entero por cada propuesta, así que no escala a miles de
cuentas. `MuestreadorIdentidad` implementa el mismo modelo con dos movimientos escritos para él. La
figura 7 muestra `barrer`.

![Figura 7. Diagrama de actividad de MuestreadorIdentidad.barrer: Metropolis sobre la habilidad de cada persona y Gibbs restringido sobre el dueño de cada cuenta candidata.](diagramas/07-flujo-barrido-identidad.png)

El movimiento 1 recorre las personas y propone una habilidad nueva con caminata aleatoria, de paso
entre 25 y 250 según la desviación inicial de la persona. La verosimilitud se recalcula solo sobre las
partidas y duelos de sus cuentas, y `dif` se actualiza solo si se acepta.

El movimiento 2 recorre las cuentas candidatas (nivel < 60) en orden aleatorio. Una cuenta que es
principal de otras no se mueve. Para las demás, el muestreador saca la cuenta de su persona actual y
arma las opciones de un paso de Gibbs restringido [1, sec. 13.4.2]. La primera es ser su propia persona
con una de 3 habilidades auxiliares (algoritmo 8 de Neal [11]); si la cuenta ya era principal, una de
ellas es su habilidad actual. Las otras opciones son ser secundaria de una persona cercana. El bloque
sale del canopy [12]: los dueños de las 20 cuentas con campeones más parecidos por coseno, sin repetir,
hasta K = 10. De ahí se descartan las personas con alguna cuenta que coincidió con c en una partida.
El bloque depende del resto del estado y no de dónde está c, y si el dueño actual quedó fuera, c no se
mueve; así el paso es reversible. Cada opción se pondera con la previa, el cambio en la
Dirichlet-multinomial de campeones y la verosimilitud de las partidas y duelos de c.

### 6.3 Calificación en línea

`Bayesiano.actualizar` suma primero τ² = 5² a la varianza de cada jugador, porque la habilidad deriva.
Después aplica el filtrado de densidad supuesta (ADF) [14] de TrueSkill [4]: con c² = 10β² + Σσ² y
t = (Σ_ganador μ − Σ_perdedor μ)/c, calcula v(t) = φ(t)/Φ(t) y w(t) = v(t)(v(t) + t), mueve cada media
en ±σ²/c · v y multiplica cada varianza por 1 − σ²/c² · w.

Con calibración, cada duelo de línea es una observación lineal de la diferencia de habilidades:
y = I − A₀ − C·w = h(s_i − s_j) + ruido, con h = B/β y ruido de varianza S². Cada cuenta se actualiza
con la ecuación de Kalman [17], [1, sec. 14.4], con ganancia var · h_x / (h²(var_i + var_j) + S²), donde
h_x = +h para la cuenta del equipo 100 y −h para su rival. La covarianza entre las dos cuentas no se
guarda, así que cada una conserva una creencia independiente.

## 7. Datos

La figura 8 muestra el esquema SQLite. `partidas` y `participantes` (una fila por jugador, 10 por
partida, con clave primaria (`partida`, `cuenta`)) son comunes a las dos fuentes.

![Figura 8. Diagrama entidad-relación del esquema SQLite: tablas comunes, tablas de la simulación y tabla de rangos de los datos reales.](diagramas/08-modelo-datos.png)

Las bases simuladas agregan `verdad_cuentas` (persona, habilidad real y si es secundaria),
`verdad_partidas` (P(gana A) real y según el sistema, y si hubo smurf), `calificaciones` (la
calificación de cada cuenta justo antes de cada partida) y `config` (parámetros de la corrida). Las
bases reales agregan `rangos`; una fila con `cola` = `SIN_RANGO` marca una cuenta consultada que no
tiene rango. `partidas.remake` vale 1 si la partida duró menos de 300 s, y la inferencia excluye esas
partidas.

Los datos reales entran con `descargar.py`. Parte de una cuenta («Nombre#TAG») o de la escalera apex de
un servidor y recorre en anchura las partidas clasificatorias de las cuentas que va encontrando. Cada
solicitud pasa por un limitador de tasa propio y cada identificador se guarda como hash salado. El
uso de la descarga está en el manual (literal e). `identidad_real.py` corre el MCMC de identidad sobre
esas partidas con un control placebo, y los escenarios de prueba (`escenarios.py`) están en el
literal f.

## 8. Decisiones de diseño y supuestos

**Un solo esquema SQLite para partidas simuladas y reales.** El simulador y el descargador escriben
las mismas tablas `partidas` y `participantes`. Todo lo que infiere lee esas tablas, de modo que el
mismo código de calificación, calibración e identidad corre sobre datos con verdad de terreno y sin
ella. Lo exclusivo de cada fuente va en tablas aparte: la verdad del simulador y los rangos reales.
Sin este diseño, comparar el simulador con LAN y NA exigiría dos implementaciones de la inferencia.

**Interfaz común `Sistema`.** El emparejador y el simulador dependen de tres métodos y no de una
clase. Elo, `Bayesiano` y `BayesianoConIdentidad` se intercambian sin cambiar el bucle de simulación,
y los seis sistemas de los escenarios se construyen con una línea cada uno en `SISTEMAS`. La identidad
se agrega por composición sobre `Bayesiano`, no por herencia.

**PPL genérico y además implementaciones especializadas.** `ppl.py` y `modelo.py` son la definición
«de libro» del modelo [1, sec. 18.4]: el programa generativo con `sample` y `observe`, y MH sobre trazas.
Sirven para validar contra respuestas exactas en mundos pequeños. `mundo.py` e `identidad.py`
implementan el mismo modelo a escala en Python directo, porque el MH genérico vuelve a ejecutar el
programa completo por cada propuesta. Las dos versiones comparten `Previa`, `log_phi` y
`log_dirichlet_multinomial`.

**Calibrar en un mundo aparte.** El modelo de duelos se calibra con una simulación de otra semilla
(semilla + 1000) y sin smurfs, para no ajustar y evaluar con los mismos datos. La habilidad que se usa
para calibrar sale de una pasada previa solo con resultados (o del rango, en datos reales). Esa
medida tiene error, así que B sale atenuado y la evidencia de las estadísticas queda subestimada, no
inflada.

**Duelo contra el rival de línea.** Casi todas las estadísticas suben cuando el equipo gana, así que
compararlas en valor absoluto confunde habilidad con resultado. El duelo usa la diferencia contra el
rival del mismo rol y el modelo separa los dos efectos: B mide cuánto dice el duelo de la habilidad y
C cuánto dice de ganar. Los pesos de los rasgos se recortan a valores no negativos, porque con pocos
duelos reales un peso negativo volteaba el índice.

**Anonimización.** Ninguna base guarda Riot IDs ni puuids. Cada cuenta se identifica con un hash
salado de 12 caracteres; la sal y los JSON crudos quedan en `codigo/datos/`, fuera de git. Los
reportes muestran solo el tier del rango, y el CSV de la figura de identidad real no lleva hashes.

**Restricciones del curso.** Todo corre con la biblioteca estándar de Python ≥ 3.9. La eliminación
gaussiana de la calibración, log Φ estable en las colas, la Dirichlet-multinomial, el muestreo de
Poisson por tramos, Spearman [18] y el AUC [20] están escritos a mano. matplotlib solo dibuja CSV ya
calculados.

**Supuestos a declarar.** La conversión de rango a habilidad supone que un punto de liga equivale a un
punto de habilidad; como el rango solo entra como diferencia en la calibración y como punto de partida
del MCMC, una escala lineal distinta solo reescala B. El canopy limita los dueños posibles a K = 10
personas parecidas por campeones, así que una secundaria que juega campeones muy distintos de los de
su dueño no puede vincularse a él. Las métricas de ubicación comparan percentiles y no valores, porque
Elo y la habilidad real tienen escalas distintas. El efecto de estos supuestos sobre los resultados se
analiza en el literal f.

## 9. Referencias

[1] S. J. Russell y P. Norvig, *Artificial Intelligence: A Modern Approach*, 4.ª ed., Global ed. Harlow, Reino Unido: Pearson, 2022. ISBN 978-1-292-40113-3.

[4] R. Herbrich, T. Minka y T. Graepel, "TrueSkill™: A Bayesian skill rating system", en *Advances in Neural Information Processing Systems 19 (NIPS 2006)*, Cambridge, MA, EE. UU.: MIT Press, 2007, pp. 569–576.

[8] B. Milch, B. Marthi, S. Russell, D. Sontag, D. L. Ong y A. Kolobov, "BLOG: Probabilistic models with unknown objects", en *Proc. 19th Int. Joint Conf. on Artificial Intelligence (IJCAI-05)*, Edimburgo, Escocia, 2005, pp. 1352–1359.

[10] D. Wingate, A. Stuhlmüller y N. D. Goodman, "Lightweight implementations of probabilistic programming languages via transformational compilation", en *Proc. 14th Int. Conf. on Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 15, 2011, pp. 770–778.

[11] R. M. Neal, "Markov chain sampling methods for Dirichlet process mixture models", *Journal of Computational and Graphical Statistics*, vol. 9, n.º 2, pp. 249–265, 2000.

[12] A. McCallum, K. Nigam y L. H. Ungar, "Efficient clustering of high-dimensional data sets with application to reference matching", en *Proc. 6th ACM SIGKDD Int. Conf. on Knowledge Discovery and Data Mining (KDD '00)*, Boston, MA, EE. UU., 2000, pp. 169–178, doi: 10.1145/347090.347123.

[13] J. R. Douceur, "The Sybil attack", en *Peer-to-Peer Systems (IPTPS 2002)*, LNCS, vol. 2429. Berlín, Alemania: Springer, 2002, pp. 251–260.

[14] T. P. Minka, "A family of algorithms for approximate Bayesian inference", tesis doctoral, Massachusetts Institute of Technology, Cambridge, MA, EE. UU., 2001.

[15] N. Metropolis, A. W. Rosenbluth, M. N. Rosenbluth, A. H. Teller y E. Teller, "Equation of state calculations by fast computing machines", *The Journal of Chemical Physics*, vol. 21, n.º 6, pp. 1087–1092, 1953.

[16] W. K. Hastings, "Monte Carlo sampling methods using Markov chains and their applications", *Biometrika*, vol. 57, n.º 1, pp. 97–109, 1970.

[17] R. E. Kalman, "A new approach to linear filtering and prediction problems", *Journal of Basic Engineering*, vol. 82, n.º 1, pp. 35–45, 1960.

[18] C. Spearman, "The proof and measurement of association between two things", *The American Journal of Psychology*, vol. 15, n.º 1, pp. 72–101, 1904.

[20] J. A. Hanley y B. J. McNeil, "The meaning and use of the area under a receiver operating characteristic (ROC) curve", *Radiology*, vol. 143, n.º 1, pp. 29–36, 1982.

[24] Riot Games, "Riot Developer Portal: APIs (Account-V1, Match-V5, League-V4)". [En línea]. Disponible: https://developer.riotgames.com/apis

[25] Python Software Foundation, "The Python Standard Library", Python 3 documentation. [En línea]. Disponible: https://docs.python.org/3/library/

[26] SQLite Consortium, "SQLite". [En línea]. Disponible: https://www.sqlite.org/

[27] J. D. Hunter, "Matplotlib: A 2D graphics environment", *Computing in Science & Engineering*, vol. 9, n.º 3, pp. 90–95, 2007.

[28] Object Management Group, "OMG Unified Modeling Language (OMG UML), Version 2.5.1", formal/17-12-05, dic. 2017. [En línea]. Disponible: https://www.omg.org/spec/UML/2.5.1
