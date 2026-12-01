# Código

Python ≥ 3.9 con **solo la biblioteca estándar**. Sin librería de estructuras de datos por ahora. Los
algoritmos del capítulo 18 se implementan desde cero.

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

Las 47 pruebas pasan con Python 3.9.6 (Apple), 3.12.13 (uv), 3.13.5 (python.org) y 3.14.5 (Homebrew), y
una misma simulación da resultados idénticos con uv y con `python3`.

```
codigo/
├── simular.py          CLI: escalera simulada con smurfs → datos/sim-*.db + métricas
├── escenarios.py       CLI: escenarios 1–3 con varias semillas → resultados/
├── descargar.py        CLI: partidas reales de la API de Riot → datos/partidas.db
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
│   └── datos.py        esquema SQLite e ingesta anonimizada
├── pruebas/            unittest (53 pruebas, ~15 s, sin red)
├── pyproject.toml, .python-version, uv.lock   opcionales, para uv
├── .env.example        plantilla de la clave de la API
└── datos/              (fuera de git) bases, JSON crudos, sal del hash, registro de tasa
```

## Simulación

```bash
python3 simular.py                    # 1000 personas, 40 días, smurfs desde el día 15, Elo
python3 simular.py --sistema elo-k64  # Elo con K = 64 en las 10 primeras partidas de cada cuenta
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

Una sola corrida (semilla 7, 1000 personas, 40 días, 60 smurfs con habilidad media +0,75 σ). Los
escenarios con varias semillas están por hacer:

| Sistema | Spearman | Desbalanceadas | Partidas hasta ubicar un smurf (media) | Nunca ubicados | Desbalanceadas antes de ubicar | Tiempo |
|---|---|---|---|---|---|---|
| Elo | 0,871 | 51 % | 8,3 | 12 | 276 | 2 s |
| Elo, K provisional 64 | 0,880 | 50 % | 7,5 | 11 | 229 | 2 s |
| bayes | 0,886 | 49 % | 5,2 | 7 | 149 | 2 s |
| bayes+id | 0,901 | 47 % | 3,3 | 4 | 98 | 23 s |
| bayes+est | 0,977 | 19 % | 2,2 | 3 | 50 | 5 s |
| bayes+est+id | 0,979 | 19 % | 2,0 | 6 | 52 | 43 s |

«Desbalanceada» = P(gana A) real fuera de [0,25; 0,75].

Identidad fuera de línea sobre la corrida `bayes+est` (60 barridos, 6 s): AUC de P(secundaria) = 0,99;
con umbral 0,5 marca 43 de 60 smurfs, sin falsos positivos, y acierta el dueño de los 43. Los que no marca
tienen pocas partidas (1 a 8) o un dueño que reparte sus partidas entre varios campeones: no hay evidencia
suficiente, y más barridos no lo cambian.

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

## Pruebas

```bash
python3 -m unittest discover -s pruebas
```
