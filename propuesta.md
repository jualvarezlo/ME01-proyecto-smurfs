# Propuesta de trabajo (actualizada 2 dic)

> Nota de trabajo del grupo, no es un entregable. Fija el alcance y resume lo que ya está construido, para
> que los documentos (literales a, b, c, e, f) partan de lo mismo. Detalle técnico en
> [`codigo/ARQUITECTURA.md`](codigo/ARQUITECTURA.md); cómo correr todo en [`codigo/README.md`](codigo/README.md).

## Idea

Emparejamiento (*matchmaking*) y detección de *smurfs* en un juego competitivo 5 contra 5 al estilo de
League of Legends, planteado como un **modelo probabilístico de universo abierto** (cap. 18) y resuelto con
inferencia escrita desde cero.

Un *smurf* es una persona con mucha habilidad que juega desde una cuenta nueva. El sistema ve **cuentas**,
pero la habilidad es de las **personas**, y no sabe cuántas personas hay detrás de las cuentas. Es la
incertidumbre de número e identidad de §18.2. El ejemplo de calificación de jugadores de §18.1.2 (TrueSkill)
es la base y no el proyecto entero.

## Por qué se puede sustentar

- Riot Games nombra **TrueSkill 2** como su proyecto de largo plazo para reducir el smurfing mejorando la
  precisión del MMR (post `/dev` «Banning Bots, Boosters & More», 2025).
- TrueSkill (Herbrich, Minka y Graepel, NIPS 2006) es el modelo de §18.1.2. TrueSkill 2 (Minka, Cleven y
  Zaykov, MSR-TR-2018-8) agrega estadísticas individuales por partida, que es lo que permite ubicar rápido
  a un smurf.
- VALORANT, también de Riot, tiene una detección automática de smurfs que busca llevar esas cuentas a su
  MMR correcto lo antes posible.
- Algoritmos de inferencia que usa el código: MH ligero sobre trazas (Wingate, Stuhlmüller y Goodman,
  AISTATS 2011) y el algoritmo 8 de Neal (2000) para la opción «persona nueva».

Hay que leer y citar las fuentes primarias en el marco teórico. Las notas de prensa no bastan.

## Cómo encaja en el capítulo 18

| Sección | Qué aporta | Dónde está en el código |
|---|---|---|
| 18.1 RPM | Habilidad(persona), Desempeño(cuenta, partida), victoria por suma de desempeños; calificación TrueSkill | `modelo.py`, `bayes.py` |
| 18.2 Universo abierto | Número de personas desconocido, Dueño(cuenta) incierto, «¿esta cuenta es un smurf?» | `modelo.py`, `identidad.py` |
| 18.3 Seguir un mundo complejo | Asociación de datos: qué cuentas son de la misma persona; bloqueo tipo canopy y restricción de no coincidencia | `identidad.py` |
| 18.4 Programas como modelos | El modelo como programa generativo (`sample` / `observe`) e inferencia MCMC sobre trazas | `ppl.py`, `modelo.py`, `mundo.py` |

## Modelo (como quedó implementado)

```
para cada cuenta c:
    Secundaria(c) ~ Bernoulli(0,30) si nivel(c) < 60; si no, es principal
    principal:  Habilidad(persona nueva) ~ N(μ, σ²)
    secundaria: Dueño(c) ~ Uniforme(personas)
Desempeño(c, g) ~ N(Habilidad(Dueño(c)), β²)
Gana A ⇔ Σ_A Desempeño > Σ_B Desempeño
Campeones(persona) ~ Dirichlet(α), compartidos por todas sus cuentas
Duelo de línea: índice de diferencias de estadísticas contra el rival ~ N(A₀ + B Δs/β + C·ganó, S²)
Restricción: una persona no juega dos cuentas en la misma partida
```

Consultas: P(Secundaria(c)), P(Dueño(c₁) = Dueño(c₂)), E[Habilidad(Dueño(c))], y para emparejar,
P(gana A) según la creencia actual.

## Sistemas comparados

| Sistema | Qué usa | Capítulo |
|---|---|---|
| `elo`, `elo-k64` | Elo por equipos (línea base), con y sin K provisional | — |
| `bayes` | Creencia gaussiana por cuenta, ADF tras cada partida | §18.1.2 |
| `bayes+est` | Además, cada duelo de línea como observación (Kalman) | §18.1 + idea de TrueSkill 2 |
| `bayes+id`, `bayes+est+id` | Además, MCMC de identidad cada 2 días: las secundarias heredan la creencia de su dueño | §18.2, §18.3 |

## Escenarios (todos corridos, 5 semillas)

| # | Escenario | Pregunta |
|---|---|---|
| 1 | Escalera sin smurfs | ¿Qué tan bien se recupera la habilidad y qué tan parejas salen las partidas? |
| 2 | Escalera con smurfs (6 % de las personas, día 15) | ¿Cuántas partidas tarda cada sistema en ubicar a un smurf y cuántas desbalanceadas causa? |
| 3 | Identidad con disfraz (prob. 0; 0,5; 0,9 de jugar campeones al azar) | ¿El MCMC encuentra las secundarias y su dueño? |
| 4 | Estadísticas débiles (`peso_habilidad` = 0,15) | ¿Qué queda de 2 y 3 cuando las estadísticas dicen tan poco como las reales? |
| R | Datos reales de NA (cima de la escalera) | ¿Qué cuentas de nivel bajo parecen secundarias? Con control placebo, porque no hay verdad de terreno |

Escenario 4 y R salieron de la calibración con datos reales; no estaban en el plan del 30 nov. Los
grupos que entran juntos (*premades*) y las cuentas compartidas (*boosting*) quedan fuera.

## Hallazgos hasta ahora

Números completos en [`codigo/resultados/resumen.md`](codigo/resultados/resumen.md) y
[`codigo/resultados/identidad-na1-apex.md`](codigo/resultados/identidad-na1-apex.md).

1. **Bayes contra Elo** (escenarios 1 y 2):
   - Spearman 0,90 contra 0,87.
   - Elo tarda 7,5 partidas en ubicar a un smurf y causa 240 partidas desbalanceadas; bayes tarda 4,5 y
     causa 155.
2. **Las estadísticas de línea, si son informativas, son lo que más ayuda**: `bayes+est` sube Spearman a
   0,98, deja 20 % de desbalanceadas contra 46–51 %, y ubica en 2,8 partidas.
3. **En los datos reales las estadísticas dicen de 4 a 6 veces menos** de la habilidad que en el
   simulador. Hay dos descargas, LAN y NA, calibradas contra el rango público:
   - B/S de 0,04–0,11 contra 0,34 en el simulador;
   - lo que dicen de ganar (C/S) sí coincide.
4. **Con estadísticas realistas, la ventaja de `bayes+est` desaparece** (escenario 4): ubica en 5,0
   partidas, igual que `bayes`. La identidad sigue ayudando: `bayes+est+id` ubica en 4,1 partidas y deja
   4,4 smurfs sin ubicar, contra 8,2.
5. **La identidad depende de los campeones** (escenario 3):
   - Sin disfraz, AUC 0,98, precisión 0,99, exhaustividad 0,82 y dueño correcto en 98 % de los aciertos.
   - Con disfraz, la exhaustividad cae a 0,11–0,31.
   - Con disfraz 0,9, las cuentas que todavía marca quedan con el dueño equivocado.
6. **En datos reales, la identidad apenas supera al placebo.**
   - Se marcan 9 de 44 cuentas de nivel bajo de la cima de NA (20 %), contra 3 a 7 de 44 principales
     marcadas como placebo (7–16 %), y un placebo llega a P = 0,99: ninguna cuenta concreta se puede
     señalar con confianza.
   - En la cima muchos jugadores comparten los mismos pocos campeones, así que el simulador también es
     optimista en esto: en él, cada persona tiene un grupo de campeones propio.

Limitaciones para el análisis:

- El rango público es una medida ruidosa de la habilidad, así que los B/S reales son cota inferior.
- Los datos reales son 916 partidas en total, no una muestra representativa.
- El simulador no modela *premades*, cambios de meta ni el MMR oculto real.

## Lo que se reutilizó de `~/personal-projects/lol-coach`

Se trajo el conocimiento y se portó el código necesario a Python; no se importa el repositorio, porque el
proyecto admite **un solo lenguaje** y el zip del literal d debe ser autocontenido.

| De lol-coach | Quedó en |
|---|---|
| `scripts/lib/riot.mjs` (Account-V1, Match-V5, limitador 12 req/s y 90 req/2 min con registro en disco) | `smurfs/riot.py`, más League-V4 y la escalera apex |
| Esquema SQLite de partidas y participantes | `smurfs/datos.py`, recortado y anonimizado |
| «Casi todas las estadísticas se mueven con ganar»; el único punto de comparación honesto es el rival de línea; el soporte se mide distinto | `smurfs/estadisticas.py`: duelos contra el rival del mismo rol, calibrados por rol |
| La compuerta de 10 partidas de `RULES.md` | En el enfoque bayesiano la compuerta es la varianza de la posterior (contraste para el marco teórico) |
| La API no expone el MMR, la party ni el historial de maestría | El MMR es justo lo que se infiere; los *premades* quedan fuera |

## Restricciones técnicas

- Python ≥ 3.9 con biblioteca estándar, sin librería de estructuras de datos. Nada de `trueskill`, PyMC,
  Pyro, NumPy: el motor de inferencia, la eliminación gaussiana y las demás piezas numéricas están
  escritos desde cero.
- **Datos reales**:
  - La clave de la API va en `codigo/.env`, fuera de git, y nunca se copia la de lol-coach.
  - Las cuentas se guardan como hash salado.
  - Los JSON crudos, que traen Riot IDs, no salen de `codigo/datos/`.
  - Los reportes solo muestran hashes.
- **Gráficas**: matplotlib, autorizado por el profesor el 2 de diciembre de 2026 solo para graficar. Lo
  importa únicamente `codigo/graficar.py`, que dibuja los CSV de `codigo/resultados/figuras/`; los números
  los calcula la aplicación con la biblioteca estándar.
- **Nombres**: los documentos hablan de un MOBA 5 contra 5 genérico; LoL es el caso motivador y la fuente
  de los datos reales.

## Qué falta

Los documentos los escribe el grupo:

- a. Marco teórico
- b. Problema
- c. Diseño
- e. Manuales
- f. Experimentación
- Título, resumen de ≤ 250 palabras y roles

El código y los resultados ya están. Quedan pendientes el zip del literal d con su tabla de versiones y el
correo, antes del **lunes 7 de diciembre, 8:00 pm**.
