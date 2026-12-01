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

## Restricciones técnicas

- Python con biblioteca estándar (`random`, `math`, `statistics`, `json`, `csv`). `math.erf` da la CDF normal.
- Ni `trueskill`, ni PyMC, ni Pyro, etc.: el motor de inferencia (MCMC sobre trazas) se escribe desde cero.
- Gráficas: pedir permiso para matplotlib (solo para graficar) o exportar CSV y graficar aparte.
- Datos sintéticos generados por el propio modelo. La API de Riot exige clave y términos de uso, así que
  queda fuera salvo que el grupo quiera validar distribuciones con datos públicos.
- La aplicación habla de un MOBA 5 contra 5 genérico; LoL aparece solo como caso motivador en los documentos.
