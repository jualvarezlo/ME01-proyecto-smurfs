# Código

Python 3 con **solo la biblioteca estándar** (probado con 3.13). Sin librería de estructuras de datos por
ahora. Los algoritmos del capítulo 18 se implementan desde cero.

```
codigo/
├── simular.py          CLI: escalera simulada con smurfs → datos/sim-*.db + métricas
├── descargar.py        CLI: partidas reales de la API de Riot → datos/partidas.db
├── smurfs/
│   ├── ppl.py          lenguaje probabilístico: sample/observe, trazas, ponderación, MH (§18.4)
│   ├── modelo.py       el modelo de universo abierto escrito en ppl.py (§18.2)
│   ├── mundo.py        el mismo mundo como generador rápido: personas, cuentas, smurfs, partidas
│   ├── emparejamiento.py  emparejador por roles con ventana que crece con la espera
│   ├── calificacion.py interfaz de sistemas de calificación + Elo (línea base)
│   ├── simulador.py    bucle cola → emparejador → partida → calificación; escribe SQLite
│   ├── metricas.py     calidad del emparejamiento, Spearman, partidas hasta ubicar un smurf
│   ├── riot.py         cliente Account-V1, Match-V5, League-V4 + limitador de tasa
│   └── datos.py        esquema SQLite e ingesta anonimizada
├── pruebas/            unittest (34 pruebas, ~11 s, sin red)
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

Primeras líneas base (semilla 7, 1000 personas, 40 días, 60 smurfs con habilidad media +0,75 σ):

| Sistema | Spearman (principales) | Partidas desbalanceadas | Partidas hasta ubicar un smurf (mediana) | Nunca ubicados | Desbalanceadas antes de ubicar |
|---|---|---|---|---|---|
| Elo, K = 32 | 0,871 | 51 % | 6,5 | 12 | 276 |
| Elo, K provisional = 64 | 0,880 | 50 % | 5 | 11 | 229 |

«Desbalanceada» = P(gana A) real fuera de [0,25; 0,75]. Al final de la corrida baja a ~39 % con Elo: la
calificación converge despacio.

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

La base no guarda puuids ni Riot IDs: cada cuenta es un hash salado de 12 caracteres (`datos/sal.txt`). Los
JSON crudos sí traen nombres, por eso todo `datos/` queda fuera de git.

## Pruebas

```bash
python3 -m unittest discover -s pruebas
```
