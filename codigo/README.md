# Código

Python 3 con **solo la biblioteca estándar** (probado con 3.13). Sin librería de estructuras de datos por
ahora. Los algoritmos del capítulo 18 se implementan desde cero.

```
codigo/
├── descargar.py        CLI: partidas reales de la API de Riot → datos/partidas.db
├── smurfs/
│   ├── riot.py         cliente Account-V1, Match-V5, League-V4 + limitador de tasa
│   └── datos.py        esquema SQLite e ingesta anonimizada
├── pruebas/            unittest, sin red
├── .env.example        plantilla de la clave de la API
└── datos/              (fuera de git) base, JSON crudos, sal del hash, registro de tasa
```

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
