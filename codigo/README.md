# Código

Python ≥ 3.9 con **solo la biblioteca estándar**, sin librería de estructuras de datos. Los algoritmos del
capítulo 18 se implementan desde cero. La única excepción es matplotlib, autorizado solo para graficar y
usado solo en `graficar.py` (ver [Figuras](#figuras)). Cómo está hecho por dentro (módulos, modelo, algoritmos, esquema de
datos, decisiones): [`ARQUITECTURA.md`](ARQUITECTURA.md).

## Cómo correrlo

Con cualquier Python 3.9 o más reciente, sin instalar nada:

```bash
python3 simular.py
python3 -m unittest discover -s pruebas
```

O con [uv](https://docs.astral.sh/uv/), que usa la versión fijada en `.python-version` (3.12) y así todo
el grupo corre lo mismo sin importar qué `python3` tenga primero en el PATH:

```bash
uv run simular.py
uv run python -m unittest discover -s pruebas
```

`pyproject.toml` no declara dependencias: uv solo crea `.venv/` (fuera de git) y corre los scripts.

Las pruebas pasan con Python 3.9.6 (Apple), 3.12.13 (uv), 3.13.5 (python.org) y 3.14.5 (Homebrew), y una
misma simulación da resultados idénticos con uv y con `python3`.

```
codigo/
├── simular.py          CLI: escalera simulada con smurfs → datos/sim-*.db + métricas
├── escenarios.py       CLI: escenarios 1–4 con varias semillas → resultados/
├── descargar.py        CLI: partidas reales de la API de Riot → datos/*.db
├── identidad_real.py   CLI: identidad sobre partidas reales, con control placebo → resultados/
├── exportar_figuras.py CLI: datos de cada figura del literal f → resultados/figuras/*.csv
├── graficar.py         CLI: dibuja esos CSV con matplotlib → resultados/figuras/*.png y *.pdf
├── ARQUITECTURA.md     documentación técnica
├── smurfs/
│   ├── ppl.py          lenguaje probabilístico: sample/observe, trazas, ponderación, MH (§18.4)
│   ├── modelo.py       el modelo de universo abierto escrito en ppl.py (§18.2)
│   ├── mundo.py        el mismo mundo como generador rápido: personas, cuentas, smurfs, partidas
│   ├── emparejamiento.py  emparejador por roles con ventana que crece con la espera
│   ├── calificacion.py interfaz de sistemas de calificación + Elo (línea base)
│   ├── bayes.py        calificación bayesiana en línea (ADF por partida + Kalman por duelo)
│   ├── estadisticas.py duelos contra el rival de línea y su calibración por rol
│   ├── identidad.py    MCMC de habilidades y dueños: P(smurf), dueño, habilidad heredada
│   ├── simulador.py    bucle cola → emparejador → partida → calificación; escribe SQLite
│   ├── metricas.py     calidad del emparejamiento, Spearman, partidas hasta ubicar un smurf
│   ├── riot.py         cliente Account-V1, Match-V5, League-V4 + limitador de tasa
│   ├── datos.py        esquema SQLite e ingesta anonimizada
│   └── reales.py       rango público como medida externa de habilidad
├── pruebas/            unittest (54 pruebas, ~15 s, sin red)
├── resultados/         CSV y resúmenes de los escenarios (en git)
├── pyproject.toml, .python-version, uv.lock   opcionales, para uv
├── .env.example        plantilla de la clave de la API
└── datos/              (fuera de git) bases, JSON crudos, sal del hash, registro de tasa
```

## Simulación

```bash
python3 simular.py                    # 1000 personas, 40 días, smurfs desde el día 15, Elo
python3 simular.py --sistema elo-k64  # Elo con K = 64 en las 10 primeras partidas de cada cuenta
python3 simular.py --sistema bayes+est --peso-habilidad 0.15   # estadísticas tan débiles como las reales
```

Unos 2 s por corrida. La base de salida tiene las mismas tablas que la de datos reales (`partidas`,
`participantes`) más la verdad de terreno (`verdad_cuentas`, `verdad_partidas`, `calificaciones`).

Sistemas (`--sistema`):

| Sistema | Qué usa |
|---|---|
| `elo`, `elo-k64` | Elo por equipos; `k64` sube K en las 10 primeras partidas de cada cuenta |
| `bayes` | Creencia N(μ, σ²) por cuenta, actualizada con el resultado (§18.1.2) |
| `bayes+est` | Además, cada duelo de línea como observación lineal-gaussiana |
| `bayes+id`, `bayes+est+id` | Además, cada 2 días el MCMC de identidad; los smurfs detectados heredan la habilidad de su dueño |

`bayes+est` calibra el modelo de duelos en un mundo aparte (semilla + 1000, sin smurfs) y lo guarda en
`datos/calibracion-sim-s<semilla>.json`.

## Escenarios

```bash
python3 escenarios.py                              # 1 a 4, semillas 1–5, unos 20 min
python3 escenarios.py --escenarios 4 --semillas 1  # uno solo, rápido
```

Escribe `resultados/escenario-N.csv` (una fila por semilla y sistema) y `resultados/resumen.md` (media ±
desviación entre semillas). Todas las corridas: 1000 personas, 40 días; con smurfs, el 6 % de las personas
abre una secundaria el día 15. «Desbalanceada» = P(gana A) real fuera de [0,25; 0,75].

| Escenario | Pregunta | Configuración |
|---|---|---|
| 1 | ¿Qué tan bien recupera cada sistema la habilidad y qué tan parejas salen las partidas? | Sin smurfs |
| 2 | ¿Cuántas partidas tarda cada sistema en ubicar a un smurf y cuántas partidas desbalanceadas causa mientras tanto? | Con smurfs |
| 3 | ¿El MCMC de identidad encuentra a las secundarias y a su dueño? | Smurfs que eligen campeones al azar con prob. 0; 0,5; 0,9 |
| 4 | ¿Qué queda de lo anterior si las estadísticas dicen tan poco como las reales? | Escenarios 2 y 3 con `peso_habilidad` = 0,15 |

Resultados principales (5 semillas; tablas completas en [`resultados/resumen.md`](resultados/resumen.md)):

| Sistema | Spearman (esc. 1) | Desbalanceadas (esc. 1) | Partidas hasta ubicar (esc. 2) | Desbalanceadas antes de ubicar (esc. 2) | Partidas hasta ubicar (esc. 4) | Desbalanceadas antes de ubicar (esc. 4) |
|---|---|---|---|---|---|---|
| elo | 0,87 | 51 % | 7,5 ± 1,3 | 240 | 7,9 ± 0,5 | 249 |
| elo-k64 | 0,89 | 49 % | 6,0 ± 1,2 | 199 | 6,6 ± 1,0 | 207 |
| bayes | 0,90 | 46 % | 4,5 ± 0,6 | 155 | 4,7 ± 0,3 | 153 |
| bayes+id | — | — | 4,1 ± 0,7 | 136 | 4,2 ± 0,6 | 134 |
| bayes+est | 0,98 | 20 % | 2,8 ± 0,3 | 57 | 5,0 ± 0,7 | 155 |
| bayes+est+id | — | — | 2,5 ± 0,4 | 54 | 4,1 ± 0,7 | 129 |

Identidad fuera de línea (escenario 3, y escenario 4 sin disfraz):

| Disfraz | AUC | Precisión | Exhaustividad | Dueño correcto entre aciertos |
|---|---|---|---|---|
| 0 | 0,98 | 0,99 | 0,82 | 0,98 |
| 0,5 | 0,73 | 1,00 | 0,11 | 0,81 |
| 0,9 | 0,80 | 1,00 | 0,31 | 0,00 |
| 0, estadísticas débiles | 0,98 | 0,98 | 0,76 | 0,96 |

Lectura rápida (el análisis va en el literal f):

- La calificación bayesiana ubica a los smurfs antes que Elo, y Elo con K provisional queda en medio.
- Con estadísticas tan informativas como asume el simulador, los duelos de línea son lo que más
  ayuda (`bayes+est`). Con estadísticas tan débiles como las reales (escenario 4), esa ventaja
  desaparece: `bayes+est` tarda 5,0 partidas en ubicar a un smurf, igual que `bayes`. En ese caso lo que
  sigue ayudando es la identidad (`bayes+est+id`: 4,1 partidas y 4,4 smurfs nunca ubicados contra 8,2).
- En la simulación, la identidad depende sobre todo de los campeones: si el smurf los disfraza, la
  exhaustividad cae. Con disfraz 0,9 las cuentas que todavía marca quedan asignadas al dueño equivocado.
  En los datos reales de NA esa misma evidencia no distingue a las candidatas de un control placebo (ver
  abajo).

## Figuras

```bash
python3 exportar_figuras.py                    # después de escenarios.py; unos 3 min, solo biblioteca estándar
uv run --group graficas graficar.py            # dibuja las 8 figuras (PNG y PDF)
python3 -m pip install matplotlib && python3 graficar.py   # lo mismo, sin uv
```

Escribe en [`resultados/figuras/`](resultados/figuras/) un CSV por figura del documento de
experimentación, con biblioteca estándar: ubicación de smurfs partida a partida, sistemas en los escenarios
2 y 4, simulador contra datos reales, curvas ROC de la identidad, real contra placebo, convergencia del
motor a la respuesta exacta, la trayectoria de una cuenta smurf y la distribución de P(gana A). El
[README de esa carpeta](resultados/figuras/README.md) dice qué muestra cada figura y qué columnas usa.

`graficar.py` dibuja esos CSV con **matplotlib**, autorizado por el profesor el 2 de diciembre de 2026 solo
para graficar. Es el único archivo que lo importa: no calcula nada, y el resto del proyecto sigue corriendo
sin instalarlo. En uv, matplotlib es un grupo opcional (`graficas` en `pyproject.toml`), así que
`uv run simular.py` no lo instala.

## El motor probabilístico

`ppl.py` define modelos como funciones de Python con `m.sample(dirección, distribución)` y
`m.observe(distribución, valor)`. La inferencia es ponderación por verosimilitud o MH de un sitio sobre
trazas, que admite modelos cuyo número de variables cambia (universo abierto). Las pruebas lo comparan
contra la solución cerrada del ejemplo de dos jugadores de §18.1.2 (P(A mejor | A ganó) = 3/4) y contra
la enumeración exacta de un mundo abierto de juguete.

`modelo.py` escribe el modelo del proyecto en ese lenguaje: cuentas secundarias con previa que depende
del nivel, dueño incierto, resultados de partidas con el desempeño integrado (Φ) y grupos de campeones
compartidos por persona (Dirichlet-multinomial). En un mundo de 6 cuentas vincula la cuenta nueva con su
dueño (P > 0,8) solo cuando hay evidencia de campeones.

## Datos reales

Portado de lol-coach (`scripts/lib/riot.mjs`, `scripts/fetch.mjs`, `scripts/db.mjs`).

```bash
cp .env.example .env    # pegar la clave de https://developer.riotgames.com
python3 descargar.py "Nombre#TAG" --por-cuenta 20 --max-partidas 300 --rangos
```

- Recorre en anchura desde la cuenta semilla: sus partidas clasificatorias Solo/Dúo (cola 420), luego las
  de las cuentas con que se cruzó, hasta `--max-partidas`. Lo ya descargado no se vuelve a pedir.
- Solo baja la partida, no el timeline: una solicitud por partida. Con la clave de desarrollo
  (100 solicitudes cada 2 min), 300 partidas toman unos 7 minutos.
- `--rangos` agrega el rango público actual de cada cuenta vista (1 solicitud más por cuenta). Es un chequeo
  débil para el escenario real, porque el MMR no es público.
- `--importar DIR` ingiere JSON Match-V5 que ya estén en disco, sin usar la API.
- `--apex challenger grandmaster --plataforma na1 --bd datos/na1-apex.db` siembra con toda la escalera
  apex de un servidor. Desde una sola cuenta casi nadie se repite (en la primera descarga, 2661 de 2864
  cuentas salieron en una sola partida); en la cima la población es chica y las cuentas se cruzan muchas
  veces. El LP de las semillas viene en la escalera, sin solicitudes extra. La ruta regional se deduce
  de la plataforma (na1/la1 → americas, kr → asia, euw1 → europe).
- Cada descarga puede ir a su propia base con `--bd`. Si otro proceso escribe en la misma base, se
  espera hasta 60 s en vez de fallar.

La base no guarda puuids ni Riot IDs: cada cuenta es un hash salado de 12 caracteres (`datos/sal.txt`). Los
JSON crudos sí traen nombres, por eso todo `datos/` queda fuera de git.

### Las dos descargas que se usaron

```bash
python3 descargar.py "Nombre#TAG" --por-cuenta 20 --max-partidas 300 --rangos      # LAN → datos/partidas.db
python3 descargar.py --apex challenger grandmaster --plataforma na1 --bd datos/na1-apex.db \
    --por-cuenta 10 --max-partidas 600 --rangos                                    # NA, unos 20 min
```

| Base | Partidas (sin remakes) | Cuentas | Cuentas con ≥ 10 partidas | Cuentas con rango |
|---|---|---|---|---|
| LAN, una cuenta semilla | 320 | 2864 | 21 | 2508 |
| NA, escalera Challenger + Grandmaster | 596 | 1079 | 180 | 1122 |

### Calibración contra el rango público

`smurfs.reales.calibrar_con_rangos` ajusta el modelo de duelos usando el rango como habilidad. B/S es
cuánto dice un duelo de la habilidad y C/S cuánto dice de ganar:

| | B/S por rol | C/S por rol |
|---|---|---|
| LAN (1414 duelos) | 0,04–0,11 | 0,41–0,72 |
| NA (2756 duelos) | 0,05–0,09 | 0,48–0,89 |
| Simulador, `peso_habilidad` = 1 (escenarios 1–3) | 0,34–0,38 | 0,51–0,59 |
| Simulador, `peso_habilidad` = 0,15 (escenario 4) | 0,05–0,09 | 0,51–0,65 |

En las dos regiones, las estadísticas dicen de 4 a 6 veces menos de la habilidad de lo que asumía el
simulador. Por eso existe el escenario 4. Como el rango es una medida ruidosa de la habilidad, los B/S
reales son una cota inferior.

### Identidad sobre datos reales

```bash
python3 identidad_real.py                  # datos/na1-apex.db, 3 cadenas + 3 placebos, unos 40 s
```

Escribe [`resultados/identidad-na1-apex.md`](resultados/identidad-na1-apex.md): las 44 cuentas de nivel
< 60 con su P(secundaria), el dueño propuesto (hash), el rango de ambas y el parecido de campeones. Como no
hay verdad de terreno, corre un **control placebo**: cuentas de nivel ≥ 100 (casi seguro principales),
emparejadas por número de partidas y marcadas como nivel 1.

Resultado: 9 de 44 candidatas reales tienen P ≥ 0,5, contra 3 a 7 de 44 placebos (media 5), y algún
placebo llega a 0,99. **Con 596 partidas, las marcas sobre datos reales quedan apenas por encima de las
falsas alarmas, y ninguna cuenta concreta se separa de ellas.** En la cima de NA muchos jugadores juegan los mismos pocos campeones, así que el grupo de
campeones, que es la evidencia más fuerte en la simulación, deja de identificar a la persona.

## Pruebas

```bash
python3 -m unittest discover -s pruebas
```
