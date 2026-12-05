<div align="center">

# Descripción y justificación del problema

**Emparejamiento y detección de smurfs con modelos probabilísticos de universo abierto**

**Proyecto de curso — Grupo 5 · Capítulo 18: Programación probabilística**

**ME01 — Modelos estocásticos y simulación en computación y comunicaciones**

**Universidad Nacional de Colombia**

Juan Jose Alvarez Lozano · Adrian Alexander Benavides Caguasango · Tomas Alejandro Bermudez Guaqueta ·
Miguel Angel Buitrago Castillo · Michael Daniels Oviedo Quiroga · Juan Sebastian Rodriguez Chiquiza

Profesor: Jorge Eduardo Ortiz Triviño

</div>

## 1. Contexto: calificación de habilidad y emparejamiento

En un juego competitivo en línea de equipos, como un MOBA 5 contra 5, un servicio llamado emparejador toma
de una cola a diez jugadores que no se conocen y arma los dos equipos. Para que la partida sea pareja,
necesita una estimación de la habilidad de cada jugador: la calificación (*rating*). La más conocida es la
de Elo para el ajedrez [3], que AIMA presenta como un sistema con base estadística pero con elementos
*ad hoc* [1, p. 646]. TrueSkill reemplaza ese número por una creencia gaussiana, con media y varianza, e
infiere la habilidad de cada jugador a partir de resultados de equipo [4].

La calificación depende de que la cuenta tenga historia. Un *smurf* es una persona con mucha habilidad que
juega desde una cuenta nueva. La cuenta arranca con una calificación baja, el emparejador la pone con
jugadores de menos nivel y la persona gana con facilidad. Mientras la calificación sube hasta su nivel
real, deja partidas desbalanceadas para los otros nueve jugadores: cuatro compañeros que ganan sin una
partida pareja y cinco rivales que pierden sin opción.

Riot Games, que publica League of Legends (LoL) y VALORANT, describe así el problema. En LoL, el
*smurfing* agrupa varias conductas con el mismo resultado: nueve personas enfrentan a un jugador mucho
mejor que ellas. Riot permite las cuentas secundarias de uso propio, pero trabaja en ubicar mejor su
nivel, y nombra a TrueSkill 2 como su proyecto de largo plazo contra el *smurfing*: en sus pruebas, los
jugadores de mucha habilidad llegan a partidas de su nivel en unas 5 partidas, unas 3 veces más rápido que
con el sistema anterior [22]. TrueSkill 2 agrega información de cada jugador en la partida, como su
experiencia o sus asesinatos [5]. En VALORANT, antes de la detección automática de cuentas alternas, el
32 % de las partidas con un smurf terminaba en paliza (un equipo ganaba por 8 rondas o más). Con la
detección, las cuentas ajustadas llegaron a su nivel en 4 partidas; las del grupo de control seguían a
unas 3 divisiones de su nivel después de 10 partidas [23]. LoL es el caso motivador y la fuente de los
datos reales; el modelo describe un MOBA 5 contra 5 genérico.

## 2. El problema planteado

El sistema de calificación observa **cuentas**: quién jugó cada partida, en qué equipo, con qué campeón y
en qué rol, quién ganó y qué estadísticas hizo. La habilidad es de las **personas**, y la relación entre
cuentas y personas no se observa. El sistema no sabe cuántas personas hay ni de quién es cada cuenta, así
que no sabe si una cuenta nueva es la principal de una persona nueva o la secundaria de alguien que ya
juega con otra.

AIMA llama *sybils* a las identidades múltiples que crea un usuario deshonesto para confundir un sistema
de reputación [1, p. 648]. El término viene de las redes entre pares: una entidad con varias identidades
puede controlar una parte grande del sistema, y sin una autoridad central que las certifique el ataque
siempre es posible [13]. Un smurf es un sybil que busca que
el sistema lo califique por debajo de su habilidad. La aplicación resuelve dos problemas:

1. **Calificar**: estimar la habilidad detrás de cada cuenta con su incertidumbre, para armar partidas
   parejas y ubicar rápido a las cuentas nuevas.
2. **Identificar**: estimar la probabilidad de que cada cuenta de nivel bajo sea secundaria y quién es su
   dueño más probable, para que herede la creencia sobre esa persona en vez de arrancar de cero.

## 3. Por qué es un problema de computación y comunicaciones

El emparejamiento es un servicio en línea: recibe jugadores por la red, mantiene colas por rol y consulta
la calificación de cada cuenta, que funciona como su base de datos de reputación. Pertenece a una familia
de problemas donde las identidades observadas no coinciden con las entidades reales:

| Dominio | Identidad observada | Entidad real | Pregunta |
|---|---|---|---|
| Emparejamiento (este proyecto) | cuenta | persona | ¿cuántas personas hay y de quién es cada cuenta? |
| Sistemas de reputación en línea | identificador de usuario | cliente | ¿qué calificaciones vienen del mismo cliente? [1, p. 648] |
| Redes entre pares | identidad de nodo | entidad que controla nodos | ¿cuántas entidades independientes hay? [13] |
| Deduplicación de registros | registro en una base de datos | persona, empresa o artículo | ¿qué registros son del mismo objeto? [1, p. 666], [9] |
| Direcciones de red | dirección IP | dispositivo | ¿cuántos equipos hay detrás de un conjunto de direcciones? |

El último renglón es una aplicación posible que este proyecto no prueba: un equipo puede cambiar de
dirección (DHCP) y varios pueden salir por una sola (NAT). El emparejamiento sirve de caso de estudio
porque tiene una salida medible, la partida desbalanceada, y se puede simular con verdad de terreno.

## 4. Por qué hacen falta las técnicas del capítulo 18

### 4.1 Lo que no alcanza

Elo guarda un número por cuenta sin su incertidumbre: no distingue una cuenta con tres partidas de una con
trescientas, y la calificación se trata como provisional durante un número fijo de partidas, por ejemplo
20 [4]. Tampoco puede expresar que dos cuentas comparten la misma habilidad. Una red bayesiana tiene un
conjunto fijo de variables [1, p. 641], pero aquí el número de personas, y con él el de variables
Habilidad(persona), es una incógnita. Un modelo de probabilidad relacional (RPM) usa una regla para todas
las cuentas y partidas, pero asume nombres únicos y dominio cerrado [1, p. 643]: cada cuenta sería su
propia persona, que es el supuesto que explota un smurf.

### 4.2 Lo que se necesita

1. **Un modelo relacional** (sección 18.1): Habilidad(persona), Desempeño(cuenta, partida) y la victoria
   como comparación de la suma de desempeños de cada equipo. Es el modelo de calificación de jugadores de
   la sección 18.1.2, que el libro propone extender con el rol y con tipos de desempeño [1, pp. 646–647].
2. **Un modelo de universo abierto** (sección 18.2): el número de personas es desconocido y Dueño(cuenta)
   es una función de origen incierta, como la función Owner del ejemplo del libro sobre identificadores
   de ingreso de clientes [1, p. 649]. La inferencia exacta no es práctica; se usa MCMC sobre mundos
   posibles, con movimientos que cambian relaciones y agregan o quitan objetos [1, p. 651].
3. **Asociación de datos** (sección 18.3): decidir qué cuentas son de la misma persona es decidir qué
   observaciones produjo cada objeto [1, p. 655], con la restricción de que una persona no juega dos
   cuentas en la misma partida, como un avión da una sola detección por instante [1, p. 656]. MCMC permite
   revisar asignaciones pasadas cuando llega evidencia nueva [1, p. 658].
4. **Un programa generativo con inferencia general** (sección 18.4): el modelo es un programa que muestrea
   personas, cuentas, partidas y estadísticas; sus mundos posibles son las trazas de ejecución
   [1, p. 660], y la inferencia (ponderación por verosimilitud y MCMC sobre trazas) no depende del modelo
   concreto [1, pp. 663–664], [10].

### 4.3 Peso del capítulo en la solución

| Parte de la solución | Técnica | Sección de AIMA | Módulo |
|---|---|---|---|
| Lenguaje probabilístico propio: `sample`, `observe`, trazas | programa generativo, distribución sobre trazas | 18.4 | `ppl.py` |
| Ponderación por verosimilitud y MH de un sitio sobre trazas | inferencia en programas generativos [10] | 18.4.5 | `ppl.py` |
| Modelo cuenta–persona escrito en ese lenguaje | RPM y OUPM | 18.1, 18.2 | `modelo.py` |
| Generador de personas, cuentas, smurfs y partidas | programa generativo del mismo modelo | 18.4 | `mundo.py` |
| Calificación bayesiana en línea | modelo de habilidad de 18.1.2 con inferencia tipo TrueSkill [4] | 18.1.2 | `bayes.py` |
| Duelos de línea contra el rival del mismo rol | tipos de desempeño por rol, idea de TrueSkill 2 [5] | 18.1.2 | `estadisticas.py` |
| P(secundaria), dueño más probable, habilidad heredada | MCMC sobre mundos posibles; asociación de datos con restricción de no coincidencia | 18.2.2, 18.3 | `identidad.py` |
| Opción «persona nueva» y candidatos por campeones | algoritmo 8 de Neal [11]; bloqueo tipo *canopy* [12] | 18.2, 18.3 | `identidad.py` |
| Elo por equipos | línea base de comparación | — | `calificacion.py` |
| Emparejador por roles, simulador, métricas, datos reales | entorno de prueba | — | `emparejamiento.py`, `simulador.py`, `metricas.py`, `riot.py`, `datos.py`, `reales.py` |

El núcleo de la solución son técnicas del capítulo 18: el modelo, la calificación, la inferencia de
identidad y el motor de inferencia. Lo demás (descarga de datos, emparejador, métricas y figuras) es
infraestructura alrededor de ese núcleo.

## 5. Preguntas que responde la aplicación

La aplicación compara seis sistemas de calificación: Elo (`elo`), Elo con K mayor en las primeras
partidas (`elo-k64`), calificación bayesiana (`bayes`), bayesiana con duelos de línea (`bayes+est`), y
las dos últimas con inferencia de identidad (`bayes+id`, `bayes+est+id`). Con ellos responde:

1. ¿Qué tan bien recupera cada sistema la habilidad real y qué tan parejas salen las partidas?
2. ¿Cuántas partidas tarda cada sistema en ubicar a un smurf y cuántas desbalanceadas causa mientras tanto?
3. ¿Puede la inferencia de identidad encontrar qué cuentas son secundarias y quién es su dueño?
4. ¿Qué queda de lo anterior cuando las estadísticas dicen tan poco de la habilidad como en partidas reales?

Antes de experimentar, el grupo esperaba lo siguiente; el literal f lo contrasta con los resultados:

- **H1.** La calificación bayesiana debería recuperar la habilidad mejor que Elo y dejar menos partidas
  desbalanceadas, porque la varianza alta de una cuenta nueva hace que cada resultado la mueva más.
- **H2.** Por la misma razón, debería ubicar a un smurf en menos partidas que Elo. Subir K al inicio
  debería acercar a Elo, sin igualar una varianza que se ajusta según la evidencia.
- **H3.** Si las estadísticas dependen de la habilidad, los duelos de línea deberían acortar el tiempo
  hasta ubicar a un smurf, porque agregan evidencia individual al resultado del equipo.
- **H4.** La identidad debería encontrar las secundarias que comparten los campeones de su dueño; si el
  smurf elige campeones al azar, la detección debería caer.
- **H5.** Con estadísticas débiles, la ventaja de los duelos de línea debería reducirse; la identidad,
  que se apoya sobre todo en campeones y resultados, debería conservar parte de su utilidad.
- **H6.** En datos reales la señal debería ser más débil que en el simulador, y marcar cuentas como
  secundarias solo es evidencia si el sistema marca menos cuentas de control.

## 6. Para quién

- **Jugadores**, los nueve perjudicados de cada partida con un smurf. En las encuestas de VALORANT, los
  smurfs son el problema que más mencionan los jugadores del modo competitivo [23].
- **Diseñadores de emparejamiento y de calificación**, que necesitan saber qué parte del problema resuelve
  una mejor calificación y qué parte requiere razonar sobre identidad.
- **Quien opera sistemas de reputación o servicios con cuentas**: el modelo cuenta–persona es el de la
  sección 3, y la aplicación muestra cómo inferir sobre él y medir falsas alarmas sin verdad de terreno.

La aplicación estima y no sanciona. Riot permite las cuentas secundarias de uso propio [22], y en VALORANT
la razón más común para crearlas es jugar con amigos de otro rango [23].

## 7. Variables

### 7.1 Variables que se controlan

| Variable | Parámetro | Niveles |
|---|---|---|
| Sistema de calificación | `--sistema` | `elo`, `elo-k64`, `bayes`, `bayes+est`, `bayes+id`, `bayes+est+id` |
| Presencia de smurfs | `frac_smurfs` | 0 (sin smurfs); 0,06 de las personas abre una secundaria el día 15 |
| Disfraz del smurf | `prob_disfraz_smurf` | 0; 0,5; 0,9 (probabilidad de elegir un campeón al azar en la secundaria) |
| Peso de la habilidad en las estadísticas | `peso_habilidad` | 1,0; 0,15 (calibrado contra las partidas reales) |

### 7.2 Variables que se miden

| Métrica | Definición |
|---|---|
| Partidas desbalanceadas | fracción de partidas con P(gana A) real fuera de [0,25; 0,75] |
| Spearman [18] | correlación de rangos entre la calificación final y la habilidad real, en cuentas principales con al menos 10 partidas |
| Brier [19] | error cuadrático de la P(gana A) del sistema contra el resultado |
| Partidas hasta ubicar un smurf | primera partida en que el percentil de calificación de la secundaria llega a su percentil de habilidad real, con tolerancia 0,10 (percentiles, porque Elo y la habilidad usan escalas distintas) |
| AUC [20] | capacidad de P(secundaria) para separar secundarias de principales, calculada como Mann-Whitney |
| Precisión y exhaustividad | de las cuentas marcadas con P(secundaria) ≥ 0,5 |
| Dueño correcto | fracción de secundarias bien marcadas cuyo dueño más probable es el real |
| Placebos marcados (datos reales) | fracción de cuentas de control marcadas como secundarias; estima las falsas alarmas |

### 7.3 Variables fijas

Todas las corridas simuladas usan 1000 personas, 40 días de 12 rondas, en promedio 2 partidas por persona
al día y las semillas 1 a 5. La previa de habilidad es N(1500, 350²) y el desempeño se aleja de la
habilidad con desviación estándar β = 200. Hay 60 campeones; cada persona tiene un grupo de 3 a 8 y juega
su rol principal en el 85 % de sus partidas. La secundaria empieza con nivel entre 30 y 45, y su dueño la
usa en el 60 % de sus partidas desde el día 15. El emparejador y los parámetros del MCMC tampoco cambian.

## 8. Método

1. **Simulación con verdad de terreno.** El generador produce personas, cuentas, smurfs y partidas según
   el modelo; el simulador corre la cola, el emparejador y la calificación en un bucle y guarda el dueño y
   la habilidad real de cada cuenta para calcular las métricas. Los escenarios combinan las variables de
   la sección 7.1: escalera sin smurfs, con smurfs, identidad con disfraz y estadísticas débiles.
2. **Datos reales con control placebo.** Se descargan partidas clasificatorias de LoL de LAN y de NA con
   la API de Riot [24]; ambas calibran los duelos de línea y la de NA prueba además la identidad. Como
   nadie sabe de quién es cada cuenta real, cada cuenta de nivel bajo recibe una cuenta de control de
   nivel ≥ 100 (casi seguro principal) con un número de partidas parecido, que se presenta al modelo como
   de nivel 1. Si el modelo marca las de control tanto como las de nivel bajo, no separa señal de ruido.

Los escenarios, las corridas y los resultados son del literal f.

## 9. Alcance y supuestos

Quedan fuera los grupos que entran juntos a la cola (*premades*), porque la API no informa con quién entró
cada jugador; las cuentas compartidas y el *boosting*, que Riot describe como una persona con más
habilidad que juega en la cuenta de otra para subirla de rango [22] (el modelo asume un dueño por cuenta);
la fuerza de cada campeón y sus cambios entre parches, y el MMR oculto real, que Riot no publica.

Supuestos y limitaciones:

- El rango público es una medida ruidosa de la habilidad: en datos reales calibra los duelos de línea y
  arranca el MCMC, nunca evalúa.
- Los datos reales son pocos: 916 partidas, 320 de LAN a partir de una cuenta semilla y 596 de la cima de
  la escalera de NA. Sirven para calibrar y para la prueba con placebo, no como muestra representativa.
- Las cuentas de una persona comparten sus preferencias de campeones, la señal principal de la identidad.
  El escenario de disfraz mide cuánto cuesta un smurf que juega otros campeones.
- Solo las cuentas de nivel menor que 60 son candidatas a secundaria.
- Cada identificador de jugador se guarda como un hash salado de 12 caracteres. La sal y las respuestas
  crudas de la API, con los nombres de las cuentas, no salen de la carpeta local de datos.

## Referencias

[1] S. J. Russell y P. Norvig, *Artificial Intelligence: A Modern Approach*, 4.ª ed., Global ed. Harlow, Reino Unido: Pearson, 2022. ISBN 978-1-292-40113-3.

[3] A. E. Elo, *The Rating of Chessplayers, Past and Present*. Nueva York, NY, EE. UU.: Arco, 1978.

[4] R. Herbrich, T. Minka y T. Graepel, "TrueSkill™: A Bayesian skill rating system", en *Advances in Neural Information Processing Systems 19 (NIPS 2006)*, Cambridge, MA, EE. UU.: MIT Press, 2007, pp. 569–576.

[5] T. Minka, R. Cleven y Y. Zaykov, "TrueSkill 2: An improved Bayesian skill rating system", Microsoft Research, Tech. Rep. MSR-TR-2018-8, mar. 2018.

[9] H. Pasula, B. Marthi, B. Milch, S. Russell e I. Shpitser, "Identity uncertainty and citation matching", en *Advances in Neural Information Processing Systems 15 (NIPS 2002)*, Cambridge, MA, EE. UU.: MIT Press, 2003.

[10] D. Wingate, A. Stuhlmüller y N. D. Goodman, "Lightweight implementations of probabilistic programming languages via transformational compilation", en *Proc. 14th Int. Conf. on Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 15, 2011, pp. 770–778.

[11] R. M. Neal, "Markov chain sampling methods for Dirichlet process mixture models", *Journal of Computational and Graphical Statistics*, vol. 9, n.º 2, pp. 249–265, 2000.

[12] A. McCallum, K. Nigam y L. H. Ungar, "Efficient clustering of high-dimensional data sets with application to reference matching", en *Proc. 6th ACM SIGKDD Int. Conf. on Knowledge Discovery and Data Mining (KDD '00)*, Boston, MA, EE. UU., 2000, pp. 169–178, doi: 10.1145/347090.347123.

[13] J. R. Douceur, "The Sybil attack", en *Peer-to-Peer Systems (IPTPS 2002)*, LNCS, vol. 2429. Berlín, Alemania: Springer, 2002, pp. 251–260.

[18] C. Spearman, "The proof and measurement of association between two things", *The American Journal of Psychology*, vol. 15, n.º 1, pp. 72–101, 1904.

[19] G. W. Brier, "Verification of forecasts expressed in terms of probability", *Monthly Weather Review*, vol. 78, n.º 1, pp. 1–3, 1950.

[20] J. A. Hanley y B. J. McNeil, "The meaning and use of the area under a receiver operating characteristic (ROC) curve", *Radiology*, vol. 143, n.º 1, pp. 29–36, 1982.

[22] Riot Games, "/dev: Banning bots, boosters & more in 2025", *League of Legends*, 11 ago. 2025. [En línea]. Disponible: https://www.leagueoflegends.com/en-us/news/dev/dev-banning-bots-boosters-and-more-in-2025

[23] B. Chang (Riot Games), "VALORANT systems health series – Smurf detection", *VALORANT*, 20 dic. 2022. [En línea]. Disponible: https://playvalorant.com/en-us/news/dev/valorant-systems-health-series-smurf-detection/

[24] Riot Games, "Riot Developer Portal: APIs (Account-V1, Match-V5, League-V4)". [En línea]. Disponible: https://developer.riotgames.com/apis
