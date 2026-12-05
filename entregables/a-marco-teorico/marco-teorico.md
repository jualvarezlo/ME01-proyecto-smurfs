<div align="center">

# Marco teórico

**Emparejamiento y detección de smurfs con modelos probabilísticos de universo abierto**

**Proyecto de curso — Grupo 5 · Capítulo 18: Programación probabilística**

**ME01 — Modelos estocásticos y simulación en computación y comunicaciones**

**Universidad Nacional de Colombia**

Juan Jose Alvarez Lozano · Adrian Alexander Benavides Caguasango · Tomas Alejandro Bermudez Guaqueta ·
Miguel Angel Buitrago Castillo · Michael Daniels Oviedo Quiroga · Juan Sebastian Rodriguez Chiquiza

Profesor: Jorge Eduardo Ortiz Triviño

</div>

## 1. De las redes bayesianas a la programación probabilística

Una red bayesiana tiene un conjunto fijo y finito de variables, y en un dominio complejo resulta demasiado
grande para construirla a mano o aprenderla de datos [1, p. 641]. El capítulo 18 de AIMA presenta lenguajes
que representan cualquier modelo de probabilidad computable y traen algoritmos de inferencia de propósito
general. Un camino define probabilidades sobre mundos de primer orden: modelos relacionales (sección 18.1), de
universo abierto (sección 18.2) y su versión temporal (sección 18.3). El otro agrega elecciones aleatorias a
un lenguaje de programación, y cada programa define una distribución sobre sus trazas de ejecución (sección
18.4). Los dos llevan a un lenguaje de programación probabilística (PPL) [1, pp. 641–642].

En un juego competitivo 5 contra 5 (un MOBA), el emparejador ve cuentas, pero la habilidad es de las personas,
y no sabe cuántas personas hay detrás de las cuentas. El proyecto escribe ese modelo como modelo de universo
abierto y como programa generativo en un PPL propio, en Python con solo la biblioteca estándar.

## 2. Modelos probabilísticos relacionales (sección 18.1)

### 2.1 Semántica y desenrollado

Los modelos probabilísticos relacionales (RPM) asignan una probabilidad a cada mundo posible con nombres
únicos y clausura del dominio, sin suponer mundo cerrado: un hecho desconocido queda como variable aleatoria
[1, pp. 642–643]. Un RPM tiene una **firma de tipos** por función, **variables aleatorias básicas** que salen
de instanciar cada función con cada combinación de objetos, y una **dependencia** por función
[1, pp. 644–645]. Si lo desconocido es una relación, su valor cambia la estructura de dependencias: es la
**incertidumbre relacional** [1, p. 646]. Instanciar las dependencias (**desenrollado**) da una red bayesiana
equivalente, y la probabilidad de un mundo es el producto de sus probabilidades condicionales [1, p. 645].
MCMC muestrea mundos completos, así que en cada estado la estructura relacional queda fija y la incertidumbre
relacional aparece como transiciones que la cambian [1, p. 648].

### 2.2 Calificación de la habilidad de jugadores (sección 18.1.2)

Cada jugador $i$ tiene una habilidad latente, $\text{Habilidad}(i) \sim \mathcal{N}(\mu, \sigma^2)$, su
desempeño en la partida $g$ es $\text{Desempeño}(i, g) \sim \mathcal{N}(\text{Habilidad}(i), \beta^2)$, y gana
quien tenga mejor desempeño [1, p. 646]. En juegos por equipos, el desempeño del equipo es en primera
aproximación la suma de los de sus miembros. Ese es el modelo de TrueSkill, y el libro sugiere elaborarlo con
el rol de cada jugador y con tipos específicos de desempeño [1, p. 647]. Con dos equipos de cinco, la
diferencia de desempeños es normal con varianza $10\beta^2$:

$$
P(\text{gana A} \mid s) = \Phi\!\left(\frac{\sum_{i \in A} s_i - \sum_{j \in B} s_j}{\sqrt{10}\,\beta}\right),
$$

con $\Phi$ la distribución normal estándar acumulada. En el proyecto, los tipos son Persona, Cuenta, Partida y
Campeón, con $\mu = 1500$, $\sigma = 350$ y $\beta = 200$ en una escala tipo MMR (`modelo.Previa`,
`mundo.Config`). El desempeño de una cuenta depende de la habilidad de su dueño, que es la relación
desconocida (sección 4).

## 3. Calificación de habilidad

### 3.1 Elo, Thurstone y Glickman

Elo, del ajedrez, modela la probabilidad del resultado como función de las habilidades de los dos jugadores
[1, p. 646], [3]. Su versión gaussiana es en esencia el caso V de Thurstone [1, p. 666], [7], y la variante
logística corresponde al modelo de Bradley-Terry [4]. Glickman propuso una versión bayesiana con una creencia
gaussiana cuya varianza dice cuánto se sabe del jugador [4], [6]; TrueSkill parte de esa idea [1, p. 666].

La línea base (`calificacion.py`) es Elo logístico por equipos: con $\bar R$ el promedio de cada equipo,
$E_A = 1/\big(1 + 10^{(\bar R_B - \bar R_A)/400}\big)$ y todos los miembros reciben
$R \leftarrow R \pm K\,(S_A - E_A)$, con $S_A = 1$ si gana A y 0 si no, $K = 32$ y calificación inicial 1500.
La variante `elo-k64` usa $K = 64$ en las 10 primeras partidas de cada cuenta. Elo no lleva incertidumbre: una
cuenta nueva y una con mil partidas se mueven igual.

### 3.2 TrueSkill: filtrado de densidad supuesta

TrueSkill [4] escribe el modelo de la sección 2.2 como un grafo de factores y, después de cada partida,
aproxima la posterior con una gaussiana que sirve de previa para la siguiente: es el **filtrado de densidad
supuesta** (ADF) de Minka [14]. La posterior exacta tras una victoria es la previa por un factor $\Phi$; ADF
la reemplaza por la gaussiana con la misma media y varianza (**emparejamiento de momentos**) [4], [14]. Sin
empates y con dos equipos, `bayes.py` implementa

$$
c^2 = 10\beta^2 + \sum_{i} \sigma_i^2, \qquad
t = \frac{\sum_{\text{ganador}} \mu_i - \sum_{\text{perdedor}} \mu_j}{c}, \qquad
v(t) = \frac{\varphi(t)}{\Phi(t)}, \qquad w(t) = v(t)\,\big(v(t) + t\big),
$$

$$
\mu_i \leftarrow \mu_i \pm \frac{\sigma_i^2}{c}\, v(t), \qquad
\sigma_i^2 \leftarrow \sigma_i^2 \left(1 - \frac{\sigma_i^2}{c^2}\, w(t)\right),
$$

con $+$ para el ganador, $-$ para el perdedor y $\varphi$ la densidad normal estándar. Una cuenta con poca
historia, de varianza alta, se mueve más. Antes de cada partida se suma $\tau^2 = 5^2$ a cada varianza para
que la habilidad pueda cambiar [4]. El emparejador recibe
$P(\text{gana A}) = \Phi\big((\sum_A \mu_i - \sum_B \mu_j)/\sqrt{10\beta^2 + \sum_i \sigma_i^2}\big)$.

### 3.3 TrueSkill 2 y los duelos de línea

TrueSkill 2 [5] infiere la habilidad también de estadísticas individuales, como asesinatos y muertes, que se
predicen desde el mismo desempeño que decide el ganador [5]. Riot Games nombra TrueSkill 2 como un proyecto
para reducir el smurfing [22].

`estadisticas.py` lleva esa idea a un MOBA por roles. Casi todas las estadísticas suben con ganar, así que
cada jugador se compara con el rival de su mismo rol. Los rasgos son log1p de oro, cs, daño y visión por
minuto, y $\log\big((K + A + 1)/(D + 1)\big)$; el duelo es la diferencia de rasgos $x_k$ entre los dos
jugadores de la línea. Por rol y por mínimos cuadrados se ajusta
$x_k \approx \alpha_k + b_k (s_i - s_j)/\beta + c_k w$, con $w = \pm 1$ según el ganador, y los rasgos se
combinan en un índice $I = \sum_k a_k x_k$, con $a_k \propto \max(0, b_k)/\operatorname{var}_k$, que cumple
$I \sim \mathcal{N}\big(A_0 + B\,(s_i - s_j)/\beta + C\,w,\ S^2\big)$. $B/S$ mide cuánto dice un duelo de la
habilidad y $C/S$ cuánto dice del resultado. La observación entra a la creencia con una actualización de
Kalman (sección 7.4). La calibración se hace en un mundo aparte, con otra semilla y sin smurfs.

## 4. Modelos de universo abierto (sección 18.2)

### 4.1 Existencia, identidad e inferencia

En el ejemplo del libro, un cliente deshonesto de una tienda puede tener miles de nombres de usuario. Esas
identidades múltiples se llaman *sybils*, y su uso para engañar un sistema de reputación es un *ataque Sybil*
[1, p. 648], [13]. Aparecen la incertidumbre de **existencia** (qué objetos hay detrás de los datos) y la de
**identidad** (qué términos se refieren al mismo objeto) [1, p. 648]. Un smurf es un sybil en un sistema de
calificación.

Un modelo de universo abierto (OUPM) genera cada mundo en orden topológico, con pasos que crean objetos: los
**enunciados de número** [1, p. 649]. En el libro, $\#\text{LoginID}(\text{Owner} = c)$ vale 1 si el cliente
$c$ es honesto y es uniforme entre 2 y 5 si no; `Owner` es una **función de origen**, que dice de dónde salió
cada objeto [1, p. 649]. Si el número de objetos no tiene cota previa, la distribución más usada es Poisson, y
la probabilidad de un mundo es el producto de las probabilidades de los valores muestreados al generarlo
[1, p. 650].

La red implícita de un OUPM puede no tener cota, así que se usa MCMC, con pasos que cambian relaciones y
también agregan o quitan objetos. El cociente de probabilidades entre mundos vecinos depende solo de un
subgrafo de tamaño constante alrededor de las variables que cambian [1, p. 651], y la cadena recorre **mundos
parciales** [1, pp. 651–652]. En el **emparejamiento de citas**, el modelo genera artículos y citas en número
desconocido y pregunta si dos citas se refieren al mismo artículo [1, p. 653], [9]. Agrupar observaciones por
objeto se parece al agrupamiento del aprendizaje automático [1, pp. 654–655]. El primer lenguaje formal para
OUPM fue BLOG [1, p. 667], [8].

### 4.2 El modelo del proyecto como OUPM

El modelo recorre las cuentas en orden; cada una es principal (la de una persona nueva) o secundaria (de una
persona existente):

$$
\text{Secundaria}(c) \sim \text{Bernoulli}(\pi(\text{nivel}(c))), \qquad
\text{Dueño}(c) \mid \text{secundaria} \sim \text{Uniforme}(\text{personas existentes}),
$$

$$
\#\text{Personas} = \#\text{principales}, \qquad
\text{Habilidad}(p) \sim \mathcal{N}(\mu, \sigma^2), \qquad
\text{Desempeño}(c, g) \sim \mathcal{N}(\text{Habilidad}(\text{Dueño}(c)), \beta^2).
$$

$\pi = 0{,}30$ si el nivel es menor que 60; para nivel 60 o más, $\pi = 0{,}02$ en `modelo.py` y $\pi = 0$ en
`identidad.py`. `Dueño` hace el papel de `Owner`, y el número de personas es una variable de número. Cada
persona tiene preferencias de campeones $\theta_p \sim \text{Dirichlet}(\alpha)$, $\alpha = 0{,}05$,
compartidas por todas sus cuentas. Una restricción dura impide que una persona juegue dos cuentas en la misma
partida. Las consultas son $P(\text{Secundaria}(c))$, $P(\text{Dueño}(c_1) = \text{Dueño}(c_2))$,
$E[\text{Habilidad}(\text{Dueño}(c))]$ y, para emparejar, $P(\text{gana A})$ según la creencia actual.

## 5. Seguir un mundo complejo (sección 18.3)

La duda de cuál de varios objetos generó cada observación se llama **asociación de datos** [1, p. 655]. En el
rastreo de aviones por radar, con $n$ objetos y $T$ pasos hay $(n!)^T$ asignaciones, y no se conoce un
algoritmo exacto eficiente [1, pp. 657–658]. Un MCMC sobre historias de asignación puede cambiar de opinión
sobre decisiones anteriores, y con la idea de Rao-Blackwell, dada una asociación, el filtrado de cada objeto
se calcula de forma exacta, por ejemplo con Kalman [1, p. 658]. El primer MCMC para asociación de datos es de
Pasula et al. [1, p. 667]. En el emparejamiento de citas, Pasula et al. dividen los datos con una métrica
barata en **canopies**, subconjuntos solapados que pueden coincidir, y proponen dentro de ellos [9], [12].

Detectar smurfs es asociación de datos: las cuentas son las observaciones y las personas, los objetos. El MCMC
de `identidad.py` recorre asignaciones Dueño(c) y puede deshacer una en el barrido siguiente. Para cada cuenta
candidata calcula una vez las cuentas con campeones más parecidos por similitud coseno, y el paso de Gibbs
considera solo las $K = 10$ personas dueñas de esas cuentas (bloqueo tipo canopy [12]). El desempeño queda
integrado en $\Phi$ (sección 2.2) y las preferencias de campeones en la Dirichlet-multinomial (sección 7.3).
La restricción de no coincidir en una partida cumple el papel de la regla de que un avión deja un solo punto
por barrido.

## 6. Programas como modelos de probabilidad (sección 18.4)

### 6.1 Programa generativo y `ppl.py`

En un **programa generativo**, los mundos posibles son las trazas de ejecución y cada elección aleatoria
define una variable. Si $x_i$ es el valor de la $i$-ésima elección, la traza $\omega = \{x_i\}$ tiene
probabilidad $P(\omega) = \prod_i P(x_i \mid x_1, \ldots, x_{i-1})$, la misma forma que un mundo de un OUPM;
si el número de elecciones depende de una elección anterior, el programa define un modelo de universo abierto
[1, pp. 660–661].

El PPL del proyecto (`ppl.py`) está embebido en Python. Un modelo es una función que recibe un contexto `m`:
`m.sample(dirección, distribución)` hace una elección con nombre y la guarda en la traza,
`m.observe(distribución, valor)` suma $\log p(\text{valor})$ a la log-verosimilitud y `m.factor(log_peso)`
suma un peso arbitrario, como $\log\Phi(\cdot)$ por cada partida. Las distribuciones son `Normal`,
`Bernoulli`, `Categorica`, `UniformeEntera`, `Poisson` y `Gamma`. `modelo.py` escribe en este lenguaje el
modelo de la sección 4.2; la dirección del dueño incluye el número de personas, para que cambiar ese número
cree otra variable y no reutilice un índice que dejó de existir.

El libro describe tres métodos de inferencia en programas: muestreo por rechazo, **ponderación por
verosimilitud** y **MCMC sobre trazas**, este último para cuando los datos son improbables bajo el modelo
[1, pp. 663–664]. `ppl.ponderacion_por_verosimilitud` usa la previa como propuesta.

### 6.2 MH ligero sobre trazas

Wingate et al. [10] nombran cada elección según su posición estructural en la ejecución. Un paso elige una
elección, propone un valor y vuelve a correr el programa: las elecciones cuyo nombre sigue existiendo
reutilizan su valor, las nuevas salen de la previa y las que ya no aparecen se descartan [10]. En `ppl.py` las
direcciones de `sample` son esos nombres. `ppl.metropolis_hastings` elige una de las $|T|$ direcciones de la
traza $T$, propone de su previa (o con caminata aleatoria si es continua) y acepta $T'$ con

$$
\log \alpha = \log p(T') - \log p(T) + \log|T| - \log|T'| +
\Big[\log q(\text{viejo}) + \sum_{\text{desechadas}} \log p\Big] -
\Big[\log q(\text{nuevo}) + \sum_{\text{frescas}} \log p\Big],
$$

con $p$ la probabilidad conjunta de traza y evidencia. $\log|T| - \log|T'|$ corrige que las trazas tengan
distinto tamaño, y las sumas, que las elecciones frescas y desechadas salgan de la previa en un solo sentido.
Si la propuesta obliga a remuestrear una dirección cuyo valor dejó de ser válido, la traza se marca
irreversible y se rechaza, porque el movimiento inverso no regeneraría el valor viejo; sin esa regla, una
prueba de universo abierto de juguete daba $P(n = 1) = 0{,}78$ contra $0{,}12$ exacto. El MH genérico vuelve a
correr el programa entero en cada propuesta, así que sirve para mundos pequeños y para validar. El libro anota
que hacen falta propuestas específicas para que la cadena mezcle rápido [1, p. 664]: `mundo.py` escribe el
mismo modelo en Python directo, a escala de 1000 personas, e `identidad.py` es un MCMC hecho para ese modelo.

## 7. Inferencia aproximada

### 7.1 Metropolis–Hastings y Gibbs

MCMC genera cada muestra con un cambio aleatorio a la anterior [1, p. 459] y construye una cadena cuya
distribución estacionaria es la posterior. La estacionaria $\pi$ de un núcleo $k(x \to x')$ cumple
$\pi(x') = \sum_x \pi(x)\,k(x \to x')$; si el núcleo es ergódico es única, y el **balance detallado**
$\pi(x)\,k(x \to x') = \pi(x')\,k(x' \to x)$ implica estacionariedad [1, pp. 462–463]. Metropolis–Hastings
[15], [16] propone $x' \sim q(x' \mid x)$ y lo acepta con probabilidad [1, p. 465]

$$
a(x' \mid x) = \min\left(1,\ \frac{\pi(x')\,q(x \mid x')}{\pi(x)\,q(x' \mid x)}\right),
$$

que cumple el balance detallado [1, pp. 465–466]. La posterior solo aparece como cociente, y con propuestas
locales casi todos los factores se cancelan [1, p. 466]. Gibbs muestrea una variable condicionada a las demás
y es un caso de MH con aceptación 1 [1, pp. 460, 463, 466].

En `identidad.py`, la habilidad de cada persona se mueve con Metropolis de caminata aleatoria, y la
verosimilitud se recalcula solo sobre las partidas y duelos de sus cuentas. Dueño(c) se muestrea por Gibbs
entre «ser su propia persona» y las personas del bloque; como las opciones dependen solo del resto del estado,
el paso restringido sigue siendo reversible.

### 7.2 La opción «persona nueva»: algoritmo 8 de Neal

Que una cuenta sea su propia persona crea una habilidad que no existía, y la condicional de Gibbs pediría
integrarla. El algoritmo 8 de Neal [11] lo evita con $m$ variables auxiliares muestreadas de la previa, cada
una con peso dividido por $m$; si la cuenta ya estaba sola, su parámetro actual es una de ellas. El proyecto
usa $m = 3$ habilidades auxiliares $x \sim \mathcal{N}(\mu, \sigma^2)$. El peso de cada una combina la previa
de «principal», el cambio en la Dirichlet-multinomial, la verosimilitud de las partidas de la cuenta con
habilidad $x$ y el cambio en la probabilidad $1/\#\text{Personas}$ de las demás cuentas secundarias.

### 7.3 Dirichlet-multinomial colapsada

Si una persona juega $n_k$ veces el campeón $k$ de $K$, con $N = \sum_k n_k$ y
$\theta \sim \text{Dirichlet}(\alpha, \ldots, \alpha)$, integrar $\theta$ da

$$
P(n \mid \alpha) = \frac{\Gamma(K\alpha)}{\Gamma(K\alpha + N)} \prod_{k} \frac{\Gamma(\alpha + n_k)}{\Gamma(\alpha)}.
$$

Con $\alpha = 0{,}05$ la previa favorece pocos campeones por persona: juntar cuentas con campeones parecidos
sube esta probabilidad. `modelo.log_dirichlet_multinomial` la calcula con `math.lgamma`, y Gibbs usa la
diferencia entre el grupo de una persona con y sin la cuenta.

### 7.4 Filtro de Kalman para los duelos de línea

El filtro de Kalman estima variables continuas cuando la transición y el sensor son lineales con ruido
gaussiano; una creencia gaussiana sigue siéndolo tras predecir y observar [1, sec. 14.4], [17]. En `bayes.py`
la predicción es la deriva $\tau^2$. Un duelo es la observación
$y = I - A_0 - C w = h\,(s_i - s_j) + \varepsilon$, con $h = B/\beta$ y
$\varepsilon \sim \mathcal{N}(0, S^2)$. Con $S_{\text{tot}} = h^2(\sigma_i^2 + \sigma_j^2) + S^2$, $h_i = h$ y
$h_j = -h$, la ganancia de cada cuenta es $K_x = \sigma_x^2 h_x / S_{\text{tot}}$ y

$$
\mu_x \leftarrow \mu_x + K_x\,\big(y - h(\mu_i - \mu_j)\big), \qquad
\sigma_x^2 \leftarrow \sigma_x^2 - K_x h_x \sigma_x^2, \qquad x \in \{i, j\}.
$$

Es la actualización de Kalman [1, p. 501] para la media y la varianza de cada cuenta. La covarianza que el
duelo crea entre las dos cuentas no se guarda, porque la creencia se mantiene factorizada por cuenta, como en
ADF.

## 8. Simulación estocástica

### 8.1 Modelo de simulación

La simulación instancia un modelo y no lo valida por sí misma [2, cap. 1]. Zárate et al. distinguen la
simulación de Monte Carlo, sin el tiempo como variable independiente, de la de eventos discretos [2, p. 5],
cuyo reloj avanza al siguiente evento o en incrementos fijos $\Delta t$ [2, cap. 6, p. 129]. El simulador
avanza en incrementos fijos, 40 días de 12 rondas: en cada ronda las cuentas activas entran a la cola, el
emparejador arma partidas, se juegan, el sistema actualiza y todo se escribe en SQLite. Las personas tienen
atributos propios (habilidad, rol, campeones, horario), como en la simulación basada en agentes
[2, cap. 6, pp. 129–130]. El MCMC y la ponderación por verosimilitud son simulación de Monte Carlo.

El emparejador es una cola en tiempo discreto con llegadas de Bernoulli, una ventana de calificación que crece
con la espera y abandono tras 6 rondas. De las $2^5 = 32$ formas de repartir cada pareja de rol, elige la que
deja $P(\text{gana A})$ más cerca de 0,5.

Asesinatos, muertes y asistencias son Poisson. `ppl.muestrear_poisson` invierte la función de distribución en
tramos de $\lambda$ de a lo sumo 30, para que $e^{-\lambda}$ no se vuelva 0 en coma flotante, y suma los
tramos; es exacto porque la suma de Poisson independientes es Poisson.

### 8.2 Simulación terminal, réplicas y semillas

Una simulación **terminal** estudia un periodo que termina con un evento $E$ [2, p. 102]. Las observaciones
dentro de una réplica están autocorrelacionadas, así que el análisis usa $n$ réplicas con semillas distintas,
cuyos valores son independientes e idénticamente distribuidos [2, pp. 99–100]. $\bar X(n)$ es un estimador
insesgado de $E[X]$, con intervalo de confianza de $100(1-\alpha)\,\%$ [2, p. 103]:

$$
\bar X(n) \pm t_{n-1,\,1-\alpha/2}\sqrt{\frac{S^2(n)}{n}}, \qquad
S^2(n) = \frac{\sum_{i=1}^{n}\big(X_i - \bar X(n)\big)^2}{n - 1}.
$$

Cada corrida del proyecto es terminal (termina el día 40). Una réplica es una corrida con otra semilla de
`mundo.Config` y la misma configuración; los escenarios usan las semillas 1 a 5.

## 9. Métricas de evaluación

Las métricas usan la verdad del simulador (`metricas.py`); sus resultados son del literal f.

- **Partida desbalanceada:** $P(\text{gana A})$ real fuera de $[0{,}25;\ 0{,}75]$.
- **Spearman** [18]: correlación de Pearson entre rangos de la calificación final y la habilidad real, en
  cuentas principales con al menos 10 partidas.
- **Brier** [19]: $\frac{1}{N}\sum_g (p_g - o_g)^2$, con $p_g$ la probabilidad que el sistema dio a que
  ganara A y $o_g \in \{0, 1\}$ el resultado.
- **Partidas hasta ubicar un smurf:** la primera vez que el percentil de calificación de la secundaria llega
  a su percentil de habilidad real, con tolerancia 0,10.
- **AUC** [20], [21] de $P(\text{secundaria})$: la probabilidad de que una secundaria al azar tenga mayor
  puntaje que una principal al azar, calculada como Mann-Whitney [20],
  $\big(R_+ - n_+(n_+ + 1)/2\big)/(n_+ n_-)$, con $R_+$ la suma de rangos de los $n_+$ positivos y $n_-$ el
  número de negativos.
- **Precisión y exhaustividad** [21] con umbral 0,5, y fracción de aciertos con el dueño correcto.

## 10. Componentes aleatorios del modelo

La tabla resume qué es aleatorio en el simulador (`mundo.Config`, `mundo.py`) y con qué distribución.

| Componente | Distribución | Parámetros por defecto |
|---|---|---|
| Habilidad de cada persona | $\mathcal{N}(\mu, \sigma^2)$ | $\mu = 1500$, $\sigma = 350$ |
| Rol principal | Uniforme sobre 5 roles | |
| Rol pedido al entrar a la cola | El principal con prob. 0,85; si no, uniforme entre los otros 4 | `prob_rol_principal` = 0,85 |
| Grupo de campeones | Tamaño uniforme entero; campeones sin reemplazo; pesos Gamma(1, 1) | 3 a 8 de 60 |
| Campeón de cada partida | Uniforme sobre 60 con prob. 0,10; si no, categórica con los pesos del grupo | `prob_fuera_de_pool` = 0,10 |
| Actividad (partidas por día) | Gamma(2, media/2) | media 2,0 |
| Horario preferido | Uniforme continua sobre las 12 rondas | |
| Entrada a la cola en una ronda | Bernoulli(min(1, actividad/12 · peso del horario)), peso von Mises normalizado | `concentracion_horario` = 1,5 |
| Nivel de la cuenta principal | $30 + \lfloor \text{Gamma}(2, 120) \rfloor$, tope 1500 | |
| Quiénes abren secundaria | Ponderado sin reemplazo, peso $1/(1 + e^{-3(h - \mu)/\sigma})$ | 6 % (60 de 1000), día 15 |
| Nivel inicial de la secundaria | Uniforme entera | 30 a 45 |
| Jugar en la secundaria | Bernoulli | `prob_jugar_smurf` = 0,6 |
| Campeón al azar en la secundaria | Bernoulli; si sale, uniforme sobre 60 | `prob_disfraz_smurf` = 0 (0,5 y 0,9 en el escenario 3) |
| Desempeño en una partida | $\mathcal{N}(\text{habilidad}, \beta^2)$; gana el equipo de mayor suma | $\beta = 200$ |
| Duración | $\mathcal{N}(1800, 300^2)$ s, recortada entre 900 y 3000 s | |
| Choque común de una línea | $\mathcal{N}(0, 0{,}15^2)$, signo opuesto en cada lado | `ruido_linea` = 0,15 |
| Oro, cs, visión, daño | Base por rol y minuto, por $(1 + a z + b w)$, por $e^{\text{choque} + \mathcal{N}(0,\ 0{,}08^2)}$ | `ruido_estadisticas` = 0,08 |
| Asesinatos, muertes, asistencias | Poisson con base por rol, escalada por duración y por $e^{a z + b w}$ | |
| Inferencia (MCMC, auxiliares de Neal) | Semilla propia por corrida | |

Aquí $z$ es la diferencia de desempeño contra el rival de línea en unidades de $\beta$, por `peso_habilidad`
(1 por defecto, 0,15 en el escenario 4), y $w = \pm 1$ según si el equipo ganó. El nivel sube uno cada 3
partidas, sin azar, y el emparejador no usa números aleatorios. Cada métrica es una variable aleatoria que
cambia con la semilla; por eso cada escenario se corre con varias réplicas (sección 8.2).

## 11. Qué parte del capítulo 18 cubre la solución

El enunciado pide que al menos el 50 % de la solución use modelos, algoritmos, métodos y técnicas del
capítulo. La tabla relaciona cada sección con su uso y su módulo.

| Sección | Concepto | Uso en el proyecto | Módulo |
|---|---|---|---|
| 18.1.1, pp. 643–646 | RPM: tipos, firmas, variables básicas, dependencias; incertidumbre relacional | Persona, Cuenta, Partida, Campeón; Dueño(c) como relación desconocida | `modelo.py` |
| 18.1.2, pp. 646–647 | Habilidad, desempeño, suma por equipo; rol y tipos de desempeño | Modelo de la partida; ADF tipo TrueSkill; duelos por rol | `bayes.py`, `estadisticas.py` |
| 18.1.3, pp. 647–648 | MCMC con incertidumbre relacional | Cada estado fija todos los Dueño(c) | `identidad.py` |
| 18.2, pp. 648–650 | Sybils; existencia e identidad; enunciados de número, función de origen, Poisson | Smurf = sybil; #Personas = #principales; Dueño como origen; conteos de Poisson | `modelo.py`, `mundo.py`, `ppl.py` |
| 18.2.2, pp. 651–652 | MCMC sobre mundos con movimientos locales que crean o quitan objetos | Gibbs de Dueño(c) crea o elimina personas; verosimilitud local | `identidad.py` |
| 18.2.3, pp. 652–655 | Emparejamiento de citas; agrupar observaciones por objeto | Agrupar cuentas por persona | `identidad.py` |
| 18.3, pp. 655–659 | Asociación de datos; MCMC que cambia de opinión; Rao-Blackwell | Cuenta → persona; desempeños y campeones integrados; no coincidencia en una partida | `identidad.py`, `modelo.py` |
| 18.4.1–18.4.2, pp. 660–661 | Programa generativo; trazas; $P(\omega) = \prod_i P(x_i \mid \ldots)$ | `sample`, `observe`, `factor`; trazas de tamaño variable; mundo simulado | `ppl.py`, `mundo.py` |
| 18.4.5, pp. 663–664 | Ponderación por verosimilitud; MCMC sobre trazas; propuestas específicas | MH ligero; MCMC específico a escala | `ppl.py`, `identidad.py` |

El núcleo de la solución son el modelo (`modelo.py`, `mundo.py`), la calificación (`bayes.py`,
`estadisticas.py`), la inferencia de identidad (`identidad.py`) y el motor de inferencia (`ppl.py`), y las
cuatro partes aplican técnicas del capítulo. MCMC (sección 13.4.2) es la inferencia de las secciones 18.2.2 y
18.4.5, y el filtro de Kalman (sección 14.4) aparece en la sección 18.3 como el filtrado exacto de cada objeto
[1, p. 658].

Lo demás es infraestructura alrededor de ese núcleo: la descarga y el almacenamiento de datos reales, el
emparejador, el bucle de simulación, las métricas y las figuras. La línea base Elo solo sirve de comparación.

## 12. Referencias

[1] S. J. Russell y P. Norvig, *Artificial Intelligence: A Modern Approach*, 4.ª ed., Global ed. Harlow, Reino Unido: Pearson, 2022. ISBN 978-1-292-40113-3.

[2] H. Zárate Ceballos, J. E. Parra Amaris, H. Jiménez Jiménez, D. A. Romero Rincón, O. Agudelo Rojas y J. E. Ortiz Triviño, *Wireless Network Simulation: A Guide using Ad Hoc Networks and the ns-3 Simulator*. Berkeley, CA, EE. UU.: Apress, 2021, doi: 10.1007/978-1-4842-6849-0.

[3] A. E. Elo, *The Rating of Chessplayers, Past and Present*. Nueva York, NY, EE. UU.: Arco, 1978.

[4] R. Herbrich, T. Minka y T. Graepel, "TrueSkill™: A Bayesian skill rating system", en *Advances in Neural Information Processing Systems 19 (NIPS 2006)*, Cambridge, MA, EE. UU.: MIT Press, 2007, pp. 569–576.

[5] T. Minka, R. Cleven y Y. Zaykov, "TrueSkill 2: An improved Bayesian skill rating system", Microsoft Research, Tech. Rep. MSR-TR-2018-8, mar. 2018.

[6] M. E. Glickman, "Parameter estimation in large dynamic paired comparison experiments", *Journal of the Royal Statistical Society: Series C (Applied Statistics)*, vol. 48, n.º 3, pp. 377–394, 1999.

[7] L. L. Thurstone, "A law of comparative judgment", *Psychological Review*, vol. 34, n.º 4, pp. 273–286, 1927.

[8] B. Milch, B. Marthi, S. Russell, D. Sontag, D. L. Ong y A. Kolobov, "BLOG: Probabilistic models with unknown objects", en *Proc. 19th Int. Joint Conf. on Artificial Intelligence (IJCAI-05)*, Edimburgo, Escocia, 2005, pp. 1352–1359.

[9] H. Pasula, B. Marthi, B. Milch, S. Russell e I. Shpitser, "Identity uncertainty and citation matching", en *Advances in Neural Information Processing Systems 15 (NIPS 2002)*, Cambridge, MA, EE. UU.: MIT Press, 2003.

[10] D. Wingate, A. Stuhlmüller y N. D. Goodman, "Lightweight implementations of probabilistic programming languages via transformational compilation", en *Proc. 14th Int. Conf. on Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 15, 2011, pp. 770–778.

[11] R. M. Neal, "Markov chain sampling methods for Dirichlet process mixture models", *Journal of Computational and Graphical Statistics*, vol. 9, n.º 2, pp. 249–265, 2000.

[12] A. McCallum, K. Nigam y L. H. Ungar, "Efficient clustering of high-dimensional data sets with application to reference matching", en *Proc. 6th ACM SIGKDD Int. Conf. on Knowledge Discovery and Data Mining (KDD '00)*, Boston, MA, EE. UU., 2000, pp. 169–178, doi: 10.1145/347090.347123.

[13] J. R. Douceur, "The Sybil attack", en *Peer-to-Peer Systems (IPTPS 2002)*, LNCS, vol. 2429. Berlín, Alemania: Springer, 2002, pp. 251–260.

[14] T. P. Minka, "A family of algorithms for approximate Bayesian inference", tesis doctoral, Massachusetts Institute of Technology, Cambridge, MA, EE. UU., 2001.

[15] N. Metropolis, A. W. Rosenbluth, M. N. Rosenbluth, A. H. Teller y E. Teller, "Equation of state calculations by fast computing machines", *The Journal of Chemical Physics*, vol. 21, n.º 6, pp. 1087–1092, 1953.

[16] W. K. Hastings, "Monte Carlo sampling methods using Markov chains and their applications", *Biometrika*, vol. 57, n.º 1, pp. 97–109, 1970.

[17] R. E. Kalman, "A new approach to linear filtering and prediction problems", *Journal of Basic Engineering*, vol. 82, n.º 1, pp. 35–45, 1960.

[18] C. Spearman, "The proof and measurement of association between two things", *The American Journal of Psychology*, vol. 15, n.º 1, pp. 72–101, 1904.

[19] G. W. Brier, "Verification of forecasts expressed in terms of probability", *Monthly Weather Review*, vol. 78, n.º 1, pp. 1–3, 1950.

[20] J. A. Hanley y B. J. McNeil, "The meaning and use of the area under a receiver operating characteristic (ROC) curve", *Radiology*, vol. 143, n.º 1, pp. 29–36, 1982.

[21] T. Fawcett, "An introduction to ROC analysis", *Pattern Recognition Letters*, vol. 27, n.º 8, pp. 861–874, 2006.

[22] Riot Games, "/dev: Banning bots, boosters & more in 2025", *League of Legends*, 11 ago. 2025. [En línea]. Disponible: https://www.leagueoflegends.com/en-us/news/dev/dev-banning-bots-boosters-and-more-in-2025

