# Propuesta de trabajo (borrador interno, 30 nov)

> Nota de trabajo del grupo, no es un entregable. Sirve para acordar el alcance antes de diseñar.

## Idea

Emparejamiento (*matchmaking*) y detección de *smurfs* en un juego competitivo 5 contra 5 al estilo de
League of Legends, planteado como un **modelo probabilístico de universo abierto** (cap. 18) y resuelto con
inferencia escrita desde cero.

Un *smurf* es una persona con mucha habilidad que juega desde una cuenta nueva. El sistema ve **cuentas**,
pero la habilidad es de las **personas**, y no sabe cuántas personas hay detrás de las cuentas. Eso es
exactamente la incertidumbre de número e identidad de §18.2. El ejemplo de calificación de jugadores de
§18.1.2 (TrueSkill) queda como base y no como el proyecto entero.

## Por qué se puede sustentar

- Riot Games nombra **TrueSkill 2** como su proyecto de largo plazo para reducir el smurfing mejorando la
  precisión del MMR (post `/dev` «Banning Bots, Boosters & More», 2025).
- TrueSkill (Herbrich, Minka y Graepel, NIPS 2006) es el modelo de §18.1.2. TrueSkill 2 (Minka, Cleven y
  Zaykov, MSR-TR-2018-8) agrega estadísticas individuales por partida, que es lo que permite ubicar rápido
  a un smurf.
- VALORANT, también de Riot, tiene una detección automática de smurfs que busca llevar esas cuentas a su
  MMR correcto lo antes posible.

Hay que leer y citar las fuentes primarias en el marco teórico. Las notas de prensa no bastan.

## Cómo encaja en el capítulo 18

| Sección | Qué aporta al proyecto |
|---|---|
| 18.1 RPM | Habilidad(persona), Desempeño(cuenta, partida), victoria del equipo por suma de desempeños |
| 18.2 Universo abierto | Número de personas desconocido; Dueño(cuenta) incierto; consulta «¿esta cuenta es un smurf?» |
| 18.3 Seguir un mundo complejo | Asociación de datos: qué cuentas son de la misma persona a lo largo del tiempo |
| 18.4 Programas como modelos | El modelo se escribe como programa generativo (`sample` / `observe`) y la inferencia es MCMC sobre trazas |

## Modelo (primer boceto)

```
#Persona ~ desconocido                       # universo abierto
Habilidad(p) ~ N(μ, σ²)
Dueño(c) ∈ Personas                          # incertidumbre de identidad
Desempeño(c, g) ~ N(Habilidad(Dueño(c)), β²)
DesempeñoEquipo(t, g) = Σ Desempeño(c, g), c ∈ t
Gana(t, g) = DesempeñoEquipo(t, g) > DesempeñoEquipo(t', g)
Estadísticas(c, g) ~ f(Desempeño(c, g))      # KDA, oro/min: más evidencia por partida (idea de TrueSkill 2)
```

Consultas:

- P(Habilidad(Dueño(c)) muy por encima del nivel de las partidas de c): probabilidad de smurf.
- P(Dueño(c₁) = Dueño(c₂)): vinculación de cuentas.
- Emparejamiento: armar 2 equipos de 5 que dejen P(gana A) lo más cerca posible de 0,5 según la posterior.

## Sistema y experimentos

El mismo programa generativo sirve de **simulador**: crea la población, mete smurfs, juega las partidas que
arma el emparejador, y el motor de inferencia actualiza las creencias. Comparar tres sistemas:

1. Elo clásico (línea base)
2. Calificación bayesiana (§18.1)
3. Calificación bayesiana + detección de smurfs (§18.2)

Escenarios (se piden mínimo 3):

1. **Escalera sin smurfs.** ¿La posterior recupera la habilidad real? Calidad de partidas frente a Elo.
2. **Inyección de smurfs.** Un porcentaje de jugadores fuertes abre cuentas nuevas: partidas hasta
   ubicarlos, partidas desbalanceadas que causan y efecto sobre los demás.
3. **Vinculación de cuentas.** Personas con varias cuentas. ¿El modelo infiere quién es dueño de qué?
4. (Si hay tiempo) Grupos que entran juntos (*premades*) o cuentas compartidas (*boosting*).

Métricas: error de habilidad, partidas hasta ubicar a un smurf, tasa de partidas desbalanceadas, precisión
y exhaustividad de la detección.

## Lo que se reutiliza de `~/personal-projects/lol-coach` (revisado 30 nov)

lol-coach es un proyecto personal (Node.js, cero dependencias) que ya descarga partidas reales con la API
de Riot, las guarda en SQLite y evalúa el desempeño por partida. Se trae el **conocimiento** y se porta el
código necesario; no se importa el repositorio, porque el proyecto admite **un solo lenguaje** y el zip del
literal d debe ser autocontenido.

| De lol-coach | Para qué sirve aquí |
|---|---|
| `scripts/lib/riot.mjs`: Account-V1 (Riot ID → puuid), Match-V5 (ids por puuid, partida, timeline), ruteo `americas`/`la1`, limitador 12 req/s y 90 req/2 min con registro en disco | Ingesta de datos reales para un escenario de validación |
| Esquema SQLite (`matches`, `participants`, `frames`, `events`, `death_damage`) | Fuente de la evidencia del modelo: 10 jugadores por partida, resultado, estadísticas |
| Campos de Match-V5 por participante: `summonerLevel`, `kills/deaths/assists`, `goldEarned`, `totalMinionsKilled`, `visionScore`, `teamPosition`, `challenges` | `summonerLevel` bajo + desempeño alto es la señal clásica de smurf; las estadísticas son la evidencia individual al estilo TrueSkill 2 |
| `LEAKS.md` y «Metrics that were built and found nothing» en `TOOLS.md` | Qué estadísticas sí discriminan. Varias están **confundidas con ganar** (oro enterrado = muertes disfrazadas; el oro ocioso sube en las victorias), así que la observación debe depender del desempeño y del rol, no del resultado. La participación en asesinatos no discrimina |
| Rol de soporte (`UTILITY`): sus números propios casi no dicen nada; se mide por pareja | Las estadísticas se normalizan **por rol** en el modelo de observación |
| `RULES.md`: compuerta de 10 partidas | En el enfoque bayesiano la compuerta se vuelve la varianza de la posterior. Buen contraste para el marco teórico |
| Límites de la API: no expone el MMR, ni la party/lobby, y la maestría es solo la actual | El MMR oculto es justo lo que se infiere. Los grupos que entran juntos quedan solo en simulación; en clasificatoria solo/dúo el máximo es 2 |

### Escenario adicional: datos reales

Descargar las partidas clasificatorias recientes alrededor de un jugador (sus partidas y las de las cuentas
con que se cruzó), correr la inferencia y listar las cuentas con mayor probabilidad posterior de ser smurf.
No hay verdad de terreno: como chequeo débil, comparar contra el rango público actual (League-V4) y el nivel
de la cuenta. La parte simulada aporta la verdad de terreno y la parte real aporta credibilidad.

Cuidado con los datos reales:

- La clave de la API va en `.env`, fuera de git. **Nunca** se copia la clave de lol-coach a este repositorio.
- Las partidas traen Riot IDs y puuids de terceros: se anonimizan (hash) antes de cualquier entregable y las
  partidas crudas no entran a git.
- La clave de desarrollo vence cada 24 h y permite 100 solicitudes cada 2 min. Unas 300 partidas
  (sin timeline) toman unos 7 minutos.

## Restricciones técnicas

- Python con biblioteca estándar (`random`, `math`, `statistics`, `json`, `csv`). `math.erf` da la CDF normal.
- Ni `trueskill`, ni PyMC, ni Pyro, etc.: el motor de inferencia (MCMC sobre trazas) se escribe desde cero.
- Gráficas: pedir permiso para matplotlib (solo para graficar) o exportar CSV y graficar aparte.
- Datos sintéticos generados por el propio modelo. La API de Riot exige clave y términos de uso, así que
  queda fuera salvo que el grupo quiera validar distribuciones con datos públicos.
- La aplicación habla de un MOBA 5 contra 5 genérico; LoL aparece solo como caso motivador en los documentos.
