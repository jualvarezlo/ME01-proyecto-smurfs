<div align="center">

# Manual de usuario y manual técnico

**Emparejamiento y detección de smurfs con modelos probabilísticos de universo abierto**

**Proyecto de curso — Grupo 5 · Capítulo 18: Programación probabilística**

**ME01 — Modelos estocásticos y simulación en computación y comunicaciones**

**Universidad Nacional de Colombia**

Juan Jose Alvarez Lozano · Adrian Alexander Benavides Caguasango · Tomas Alejandro Bermudez Guaqueta ·
Miguel Angel Buitrago Castillo · Michael Daniels Oviedo Quiroga · Juan Sebastian Rodriguez Chiquiza

Profesor: Jorge Eduardo Ortiz Triviño


Este documento tiene dos partes: el manual de usuario, para quien corre la aplicación y lee los
resultados, y el manual técnico, para quien mantiene o modifica el código. La aplicación está escrita en
Python con solo la biblioteca estándar [25] y guarda sus datos en SQLite [26]; matplotlib [27] solo dibuja
las figuras. Corra todos los comandos desde la carpeta `codigo/` del repositorio.

---

# Parte I. Manual de usuario

## 1. Qué hace la aplicación

Un *smurf* es una persona de mucha habilidad que juega desde una cuenta nueva en un juego competitivo 5
contra 5 (un MOBA): la cuenta empieza con una calificación baja, gana con facilidad y deja partidas
desbalanceadas hasta que el sistema la ubica. El sistema ve cuentas, pero la habilidad es de las personas,
y no sabe cuántas personas hay ni de quién es cada cuenta: es la incertidumbre de existencia y de
identidad de los modelos de universo abierto [1, sec. 18.2]. Un smurf es un *sybil* en un sistema de
calificación [1, p. 648].

La aplicación:

- simula una escalera clasificatoria con smurfs;
- califica las cuentas con Elo por equipos [3], con una calificación bayesiana en línea al estilo de
  TrueSkill [4] y con la misma más los duelos de línea como evidencia [5], y mide cada sistema contra la
  verdad del simulador;
- infiere identidad con un MCMC: para cada cuenta de nivel bajo estima P(secundaria), su dueño más
  probable y la habilidad de ese dueño;
- corre esa inferencia sobre partidas reales de la API de Riot [24], anonimizadas, con un control
  placebo. Las partidas simuladas y las reales usan el mismo formato de base de datos.

| Script | Qué hace | Escribe en |
|---|---|---|
| `simular.py` | Una escalera simulada con un sistema de calificación; imprime sus métricas | `datos/sim-<sistema>-s<semilla>.db` |
| `escenarios.py` | Los escenarios 1 a 4 con varias semillas | `datos/escenarios/`, `resultados/` |
| `descargar.py` | Partidas reales de la API de Riot | `datos/*.db`, `datos/crudos/` |
| `identidad_real.py` | Identidad sobre partidas reales, con control placebo | `resultados/identidad-<bd>.md` |
| `exportar_figuras.py` | Los datos de cada figura del literal f, en CSV | `resultados/figuras/*.csv` |
| `graficar.py` | Dibuja esos CSV con matplotlib | `resultados/figuras/*.png`, `*.pdf` |

La pregunta de investigación está en el literal b, la arquitectura en el literal c
(`../c-diseno/diseno.md`) y el análisis de resultados en el literal f.

## 2. Requisitos

- **Python 3.9 o más reciente**, sin instalar nada más.
- **uv (opcional)** [29]: `.python-version` fija Python 3.12 y `uv run` lo descarga si hace falta.
  `pyproject.toml` no declara dependencias.
- **matplotlib (opcional)**, solo para `graficar.py`. En uv está en el grupo opcional `graficas`
  (matplotlib 3.9.4 en `uv.lock`).
- **Clave de la API de Riot (opcional)**, solo para descargar partidas reales (sección 6).

Compruebe la instalación con `python3 simular.py --help`. Con uv, anteponga `uv run` a cualquier comando,
por ejemplo `uv run simular.py` o `uv run --group graficas graficar.py`.

## 3. Correr una simulación

```bash
python3 simular.py                                             # 1000 personas, 40 días, elo, semilla 7
python3 simular.py --sistema bayes --semilla 3 --salida datos/prueba.db
python3 simular.py --sistema bayes+est --peso-habilidad 0.15   # estadísticas tan débiles como las reales
```

| Sistema | Qué usa |
|---|---|
| `elo` | Elo por equipos, K = 32 |
| `elo-k64` | Elo con K = 64 en las 10 primeras partidas de cada cuenta |
| `bayes` | Creencia N(μ, σ²) por cuenta, actualizada con el resultado [1, sec. 18.1.2] |
| `bayes+est` | Además, cada duelo de línea como observación lineal-gaussiana |
| `bayes+id` | `bayes` más el MCMC de identidad cada 2 días; los smurfs detectados heredan la habilidad de su dueño |
| `bayes+est+id` | `bayes+est` más el MCMC de identidad |

Una corrida tarda de 2 a 5 s con `elo` o `bayes`, y de 20 a 40 s con los sistemas con identidad.
`--salida` elige la base de salida; si ya existe, `simular.py` la sobrescribe sin preguntar. La primera
vez que corre `bayes+est` o `bayes+est+id` con una configuración, imprime
`Calibrando el modelo de duelos en un mundo aparte…` y guarda la calibración en
`datos/calibracion-sim-s<semilla><sufijo>.json` (sección 9.1) para las corridas siguientes.

Ejemplo de salida:

```text
$ python3 simular.py --sistema bayes --personas 300 --dias 20 --dia-smurfs 8 --salida /tmp/demo.db
Simulando 300 personas, 20 días, sistema bayes…
  día 10/20: 459 partidas
  día 20/20: 894 partidas
Listo en 0.5 s → /tmp/demo.db
```

Después imprime un JSON con los grupos `calidad`, `precision` y `smurfs` (en el ejemplo,
`spearman_principales` = 0,766). Sus claves:

| Clave | Qué mide |
|---|---|
| `desbalance_medio` | Promedio de \|P(gana A) real − 0,5\| |
| `frac_desbalanceadas` | Fracción de partidas con P(gana A) real fuera de [0,25; 0,75] |
| `frac_desbalanceadas_con_smurf`, `_sin_smurf` | Lo mismo desde el día de los smurfs, en partidas con y sin una cuenta secundaria |
| `partidas_con_smurf` | Partidas con al menos una secundaria |
| `brier_sistema` | Error cuadrático medio de la P(gana A) del sistema contra el resultado [19]; predecir siempre 0,5 da 0,25 |
| `cuentas_evaluadas`, `spearman_principales` | Correlación de rangos [18] entre calificación final y habilidad real, en cuentas principales con al menos 10 partidas |
| `secundarias_que_jugaron` | Cuentas secundarias con al menos una partida |
| `partidas_hasta_ubicar_mediana`, `_media` | Partidas hasta que el percentil de calificación de la secundaria llega a su percentil de habilidad real, con tolerancia 0,10 |
| `nunca_ubicadas` | Secundarias que no se ubicaron; entran en la media con todas sus partidas |
| `desbalanceadas_antes_de_ubicar` | Partidas desbalanceadas en que jugó una secundaria todavía sin ubicar |

Si `--dias` no pasa de `--dia-smurfs`, no hay smurfs y esas claves salen en `null` o en 0.

## 4. Parámetros

El rango razonable es orientativo; el programa no lo impone.

### 4.1 Opciones de `simular.py`

| Opción | Qué controla | Por defecto | Rango razonable |
|---|---|---|---|
| `--sistema` | Sistema de calificación | `elo` | los 6 de la sección 3 |
| `--personas` | Personas del mundo, cada una con su cuenta principal | `1000` | 200–5000 |
| `--dias` | Días simulados | `40` | 10–100 |
| `--dia-smurfs` | Día en que se abren las cuentas secundarias | `15` | de 5 a `--dias` − 5 |
| `--frac-smurfs` | Fracción de personas que abre una secundaria | `0.06` | 0–0,2 |
| `--semilla` | Semilla del generador | `7` | cualquier entero |
| `--peso-habilidad` | Cuánto pesa la habilidad en las estadísticas | `1.0` | 0–1; 0,15 imita los datos reales |
| `--salida` | Base SQLite de salida | `datos/sim-<sistema>-s<semilla>.db` | cualquier ruta `.db` |

Con menos de unas 200 personas el emparejador arma pocas partidas, porque cada una necesita dos
jugadores por rol dentro de la ventana de calificación.

### 4.2 Parámetros de `mundo.Config`

| Parámetro | Qué controla | Por defecto | Rango razonable |
|---|---|---|---|
| `rondas_por_dia` | Rondas de emparejamiento por día | `12` | 6–24 |
| `partidas_por_dia` | Media de partidas por persona y día; la de cada persona es Gamma(2, media/2) | `2.0` | 0,5–5 |
| `mu` | Media de la habilidad (escala tipo MMR) | `1500.0` | fija la escala |
| `sigma` | Desviación de la habilidad entre personas | `350.0` | 200–500 |
| `beta` | Ruido de desempeño de una persona en una partida | `200.0` | 100–400 |
| `campeones` | Campeones disponibles | `60` | 20–170 |
| `pool_min`, `pool_max` | Tamaño del grupo de campeones de cada persona | `3`, `8` | 1–15 |
| `prob_fuera_de_pool` | P(elegir un campeón al azar, fuera del grupo) | `0.10` | 0–0,3 |
| `prob_rol_principal` | P(pedir el rol principal de la persona) | `0.85` | 0,5–1 |
| `concentracion_horario` | Concentración de von Mises del horario preferido; 0 = cualquier hora | `1.5` | 0–4 |
| `frac_smurfs` | Fracción de personas que abre una secundaria | `0.06` | 0–0,2 |
| `inclinacion_smurf` | Pendiente logística en unidades de σ: más habilidad, más smurfeo | `3.0` | 0–5 |
| `dia_smurfs` | Día en que se abren las secundarias | `15` | de 5 a `dias` − 5 |
| `prob_jugar_smurf` | Parte de sus partidas que el dueño juega en la secundaria | `0.6` | 0,2–1 |
| `prob_disfraz_smurf` | P(que la secundaria elija un campeón al azar para no delatarse) | `0.0` | 0–1 |
| `nivel_smurf` | Nivel inicial de la secundaria (mínimo, máximo) | `(30, 45)` | por debajo de 60 |
| `duracion_media_s`, `duracion_desv_s` | Duración de la partida (s), recortada a [900, 3000] | `1800.0`, `300.0` | 1200–2400, 100–600 |
| `ruido_estadisticas` | Ruido propio de cada estadística (log-normal) | `0.08` | 0–0,3 |
| `ruido_linea` | Choque común a todas las estadísticas de un duelo de línea | `0.15` | 0–1,2 |
| `peso_habilidad` | Cuánto pesa la habilidad en las estadísticas | `1.0` | 0–1 |

`nivel_smurf` debe quedar por debajo de 60, porque la identidad solo considera candidatas a las cuentas de
nivel menor que `Previa.umbral_nivel` = 60. El emparejador tiene sus propios parámetros en `Emparejador`:
`ventana_base` = 100, `ventana_por_ronda` = 75 y `espera_maxima` = 6 rondas. Para cambiar un parámetro
sin opción, cree el `Config` desde un script guardado en `codigo/`:

```python
from pathlib import Path
from smurfs.bayes import Bayesiano
from smurfs.metricas import resumen
from smurfs.mundo import Config
from smurfs.simulador import simular

config = Config(personas=500, dias=30, prob_disfraz_smurf=0.5, semilla=3)
ruta = simular(config, Bayesiano(config.mu, config.sigma, config.beta), Path("datos/disfraz.db"))
print(resumen(ruta)["smurfs"])
```

## 5. Correr los escenarios

`escenarios.py` corre los escenarios del literal f, todos con 1000 personas y 40 días:

| # | Escenario | Configuración | Sistemas |
|---|---|---|---|
| 1 | Escalera sin smurfs | `frac_smurfs` = 0 | `elo`, `elo-k64`, `bayes`, `bayes+est` |
| 2 | Escalera con smurfs | 6 % de las personas abre una secundaria el día 15 | los 6 |
| 3 | Identidad con disfraz | `prob_disfraz_smurf` = 0; 0,5; 0,9; MCMC fuera de línea (30 + 60 barridos) | `bayes+est` + MCMC |
| 4 | Estadísticas débiles | escenarios 2 y 3 (sin disfraz) con `peso_habilidad` = 0,15 | los 6 + MCMC |

```bash
python3 escenarios.py                              # escenarios 1 a 4, semillas 1 a 5: unos 20 min
python3 escenarios.py --escenarios 1 --semillas 1  # uno solo: unos 30 s
```

Imprime una línea por corrida con su métrica principal (por ejemplo, `e1 s1 elo: Spearman 0.854`) y
escribe:

- `resultados/escenario-N.csv`: una fila por semilla y sistema, o por semilla y disfraz en el escenario 3.
  El escenario 4 escribe `escenario-4.csv` y `escenario-4-identidad.csv`.
- `resultados/resumen.md`: media ± desviación estándar entre semillas, una sección por escenario con sus
  semillas. Reemplaza solo las secciones de los escenarios que corrió y conserva las demás.
- `datos/escenarios/eN-<sistema>-s<semilla>.db` y `eN-d<disfraz>-s<semilla>.db`: las bases que lee
  `exportar_figuras.py`.

## 6. Datos reales

### 6.1 La clave

Entre a <https://developer.riotgames.com>, copie la clave de desarrollo (`RGAPI-…`, vence cada 24 h),
ejecute `cp .env.example .env` y pegue la clave en `RIOT_API_KEY=`. También puede pasarla como variable
de entorno (`RIOT_API_KEY=… python3 descargar.py …`), que tiene prioridad sobre `.env`. `.env` está en
`.gitignore`: no lo suba ni lo comparta.

### 6.2 Descargar partidas

`descargar.py` hace un recorrido en anchura: baja las últimas partidas clasificatorias Solo/Dúo (cola 420)
de las semillas y luego las de las cuentas con que se cruzaron, hasta `--max-partidas` partidas distintas.
No vuelve a pedir lo que ya está en disco.

| Opción | Qué controla | Por defecto |
|---|---|---|
| `semilla` | Riot ID de la cuenta semilla, `"Nombre#TAG"` | ninguna |
| `--por-cuenta` | Partidas recientes que se piden por cuenta | `20` |
| `--max-partidas` | Tope total de partidas distintas | `300` |
| `--plataforma` | Servidor: `la1` (LAN), `na1`, `kr`, `euw1`… | `la1` |
| `--region` | Ruta regional de Match-V5, si no se deduce bien de la plataforma | deducida |
| `--apex` | Sembrar con la escalera `challenger`, `grandmaster` o `master` (uno o varios) | no |
| `--bd` | Base de salida | `datos/partidas.db` |
| `--rangos` | Consultar el rango público de cada cuenta vista (1 solicitud por cuenta) | no |
| `--rangos-min-partidas` | Con `--rangos`, solo cuentas con al menos estas partidas | `2` |
| `--importar DIR` | Ingerir los JSON Match-V5 de un directorio, sin usar la API | no |

```bash
python3 descargar.py "Nombre#TAG" --por-cuenta 20 --max-partidas 300 --rangos
python3 descargar.py --apex challenger grandmaster --plataforma na1 --bd datos/na1-apex.db \
    --por-cuenta 10 --max-partidas 600 --rangos
python3 descargar.py --importar ruta/a/partidas --bd datos/importadas.db
```

Prefiera `--apex`: en la cima de la escalera las mismas cuentas se enfrentan muchas veces, y desde una
sola cuenta casi nadie se repite. Con el límite propio de 12 solicitudes por segundo y 90 cada 2 minutos,
300 partidas desde una cuenta toman unos 7 minutos y 600 de la escalera de NA con `--rangos`, unos 20. Si
interrumpe con Ctrl+C, repita el mismo comando: lo bajado queda en `datos/crudos/partidas/`.

### 6.3 Privacidad

La base no guarda puuids ni Riot IDs: cada cuenta es `sha256(sal + puuid)` truncado a 12 caracteres, con
una sal aleatoria en `datos/sal.txt`. Los JSON crudos sí traen Riot IDs; toda la carpeta `datos/` está
fuera de git. Los reportes muestran solo hashes y el tier del rango, porque el LP exacto de una cuenta
Challenger la identificaría. No copie la sal, los JSON crudos ni las bases fuera de `datos/`: con la sal y
un puuid se recalcula el hash.

## 7. Identidad sobre datos reales

| Opción | Qué controla | Por defecto |
|---|---|---|
| `--bd` | Base de partidas reales | `datos/na1-apex.db` |
| `--cadenas` | Cadenas MCMC independientes | `3` |
| `--quemado` | Barridos de quemado por cadena | `200` |
| `--muestras` | Barridos que se promedian por cadena | `400` |
| `--placebos` | Sorteos de cuentas placebo (0 = sin control) | `3` |
| `--salida` | Reporte Markdown | `resultados/identidad-<nombre de la bd>.md` |

```bash
python3 identidad_real.py                                  # unos 40 s con la base de NA
python3 identidad_real.py --bd datos/partidas.db --muestras 800
```

La base debe tener rangos (descárguela con `--rangos`): el script calibra los duelos y centra la previa de
habilidad con el rango público. En la base de NA la media de la previa queda cerca de 4800, no de 1500,
porque toda la escalera está en la cima. El **control placebo** toma cuentas de nivel ≥ 100 (casi seguro
principales), con el mismo número de partidas que las candidatas, les asigna nivel 1 y corre el mismo
MCMC; la fracción de placebos marcados estima la tasa de falsas alarmas.

El script escribe `resultados/identidad-<bd>.md` y `resultados/figuras/5-identidad-<bd>-vs-placebo.csv`
(datos de la figura 5, sin hashes). El reporte trae los supuestos, el resumen de candidatas con
P(secundaria) ≥ 0,5, el control placebo por sorteo y la tabla de candidatas con su dueño propuesto y el
coseno entre los conteos de campeones de ambas cuentas. La previa es 0,30: una P cerca de 0,30 significa
que los datos no dicen nada, y si las candidatas se marcan tanto como los placebos, no hay señal.

## 8. Figuras

```bash
python3 escenarios.py                  # deja las bases en datos/escenarios/
python3 exportar_figuras.py            # CSV de las figuras 1-4 y 6-8, unos 3 min
python3 identidad_real.py              # CSV de la figura 5 (necesita datos/na1-apex.db)
uv run --group graficas graficar.py    # PNG y PDF de las 8 figuras
```

Sin uv, instale matplotlib con `python3 -m pip install matplotlib` y corra `python3 graficar.py`. Las dos
herramientas aceptan `--figuras` (por defecto, todas), por ejemplo `python3 exportar_figuras.py --figuras
2 6`. La figura 3 usa además `datos/partidas.db` y `datos/na1-apex.db`; si faltan, sale solo con los
puntos del simulador. `graficar.py` escribe `resultados/figuras/N-nombre.png` (200 ppp) y `.pdf`; el
`README.md` de esa carpeta describe cada figura y sus columnas.

## 9. Archivos de salida

### 9.1 Archivos de `datos/` (fuera de git)

Las bases SQLite tienen las tablas `partidas` y `participantes`; las simuladas agregan `verdad_cuentas`,
`verdad_partidas`, `calificaciones` y `config`, y las reales, `rangos` (esquema en la Parte II,
sección 6). Ábralas con cualquier cliente de SQLite o desde Python:

```bash
python3 -c "import sqlite3; print(sqlite3.connect('datos/sim-elo-s7.db').execute('SELECT count(*) FROM partidas').fetchone())"
```

| Archivo | Qué es |
|---|---|
| `calibracion-sim-s<semilla><sufijo>.json` | Calibración de los duelos por rol (`pesos` de los cinco rasgos, `a0`, `b`, `c`, `s`) |
| `calibracion-sim-s<semilla><sufijo>.db` | El mundo aparte usado para calibrar |
| `crudos/partidas/*.json` | JSON Match-V5 tal como llegan de la API |
| `sal.txt` | Sal del hash de las cuentas |
| `.tasa.json` | Registro de las solicitudes recientes, para el límite de tasa |

El sufijo de la calibración (`simular._sufijo_calibracion`) está vacío con los valores por defecto de
`Config`. Lleva `-p<peso>` si `peso_habilidad` no es 1, y un hash de 8 caracteres si cambia otro
parámetro que altera el mundo de calibración (todos menos la semilla, que ya va en el nombre, y los de
smurfs). Así cada mundo distinto tiene su propia calibración.

### 9.2 Archivos de `resultados/` (en git)

| Archivo | Columnas o contenido |
|---|---|
| `escenario-1.csv` | `semilla`, `sistema`, `segundos`, `spearman_principales`, `frac_desbalanceadas`, `desbalance_medio`, `brier_sistema` |
| `escenario-2.csv`, `escenario-4.csv` | `semilla`, `sistema`, `segundos`, `partidas_hasta_ubicar_media`, `partidas_hasta_ubicar_mediana`, `nunca_ubicadas`, `desbalanceadas_antes_de_ubicar`, `frac_desbalanceadas_con_smurf`, `frac_desbalanceadas`, `spearman_principales`, `brier_sistema` |
| `escenario-3.csv`, `escenario-4-identidad.csv` | `semilla`, `disfraz`, `segundos`, `auc_secundaria`, `secundarias_reales`, `marcadas`, `precision`, `exhaustividad`, `dueno_correcto_entre_aciertos` |

`resumen.md` (sección 5), `identidad-na1-apex.md` (sección 7) y `figuras/` (sección 8) completan la
carpeta. `auc_secundaria` es el AUC de P(secundaria) calculado como Mann-Whitney [20]; `precision` y
`exhaustividad` usan el umbral 0,5; `dueno_correcto_entre_aciertos` es la fracción de secundarias bien
marcadas cuyo dueño más probable es el correcto; `segundos` es el tiempo de cómputo de la fila.

## 10. Problemas frecuentes

| Mensaje o síntoma | Solución |
|---|---|
| `✖ No hay RIOT_API_KEY. Copie .env.example a .env…` | Cree `codigo/.env` con `RIOT_API_KEY=RGAPI-…`. |
| `✖ La API rechazó la clave (401)` o `(403)` | La clave venció (dura 24 h): genere otra y reemplácela en `.env`. |
| `✖ Python no encuentra certificados raíz para verificar HTTPS…` | En macOS con el Python de python.org, ejecute `/Applications/Python 3.x/Install Certificates.command`. |
| `✖ Sin conexión con la API de Riot` o `✖ La conexión con la API de Riot se cortó` | Revise la red y repita el comando; lo ya bajado no se pide otra vez. |
| `✖ No encontrado: https://…` | Revise el Riot ID y `--plataforma`. |
| `✖ El Riot ID debe ser "Nombre#TAG"…` | Escriba el Riot ID completo, entre comillas. |
| `✖ No existe datos/na1-apex.db. Descárguela con descargar.py (ver README).` | Descargue la base o indique otra con `--bd`. |
| `✖ <base> no tiene rangos. Vuelva a descargar con --rangos (ver README).` | Descargue de nuevo esa base con `--rangos`. |
| `✖ Falta matplotlib: uv run --group graficas graficar.py…` | Corra con `uv run --group graficas` o instale matplotlib con pip. |
| `✖ Falta resultados/figuras/….csv: corra primero exportar_figuras.py` | Corra `exportar_figuras.py` (o `identidad_real.py` para la figura 5). |
| `✖ Falta datos/escenarios/….db: corra primero python3 escenarios.py` | Corra `escenarios.py` antes de `exportar_figuras.py`. |
| `ModuleNotFoundError: No module named 'smurfs'` | Guarde su script dentro de `codigo/`. |
| Aparecen `datos/` o `resultados/` en otra carpeta | Corra los scripts desde `codigo/`: usan rutas relativas al directorio actual. |

---

# Parte II. Manual técnico

## 1. Arquitectura y estructura del código

El simulador (`mundo.py`, `simulador.py`) y el descargador (`riot.py`, `datos.py`) escriben bases SQLite
con las mismas tablas `partidas` y `participantes`. La inferencia (`bayes.py`, `estadisticas.py`,
`reales.py`, `identidad.py`) lee esas tablas, así que corre igual sobre partidas simuladas y reales.
`metricas.py` compara contra la verdad del simulador. Los diagramas y las decisiones de diseño están en
el literal c (`../c-diseno/diseno.md`); la referencia corta del código, en `codigo/ARQUITECTURA.md`.

Los scripts están en la tabla de la Parte I, sección 1. `simular.py` define además `SISTEMAS` y
`calibracion_sim`, que usan los otros scripts.

| Módulo de `smurfs/` | Responsabilidad | Piezas principales |
|---|---|---|
| `ppl.py` | Lenguaje probabilístico embebido [1, sec. 18.4] | `Distribucion` y subclases, `Traza`, `ejecutar`, `ponderacion_por_verosimilitud`, `metropolis_hastings`, `muestrear_poisson` |
| `modelo.py` | El modelo del proyecto escrito en `ppl.py` | `Previa`, `Evidencia`, `programa`, `log_phi`, `log_dirichlet_multinomial` |
| `mundo.py` | El mismo modelo como generador rápido | `Config`, `Persona`, `Cuenta`, `Mundo`, `ROLES` |
| `emparejamiento.py` | Emparejador por roles | `Emparejador.emparejar`, `_repartir` |
| `calificacion.py` | Interfaz de sistemas y línea base | `Sistema` (Protocol), `Elo` |
| `bayes.py` | Calificación bayesiana en línea | `Bayesiano`, `_v_w`, `filas_por_partida`, `recalificar`, `calibrar_bd` |
| `estadisticas.py` | Duelos de línea y su calibración | `rasgos`, `Duelo`, `duelos_de_partida`, `minimos_cuadrados`, `Calibracion`, `calibrar` |
| `identidad.py` | MCMC de dueños y habilidades | `Datos`, `datos_de_bd`, `MuestreadorIdentidad`, `Resultado`, `BayesianoConIdentidad` |
| `simulador.py` | Bucle ronda a ronda y escritura en SQLite | `simular`, `ESQUEMA_VERDAD` |
| `metricas.py` | Métricas contra la verdad del simulador | `resumen`, `spearman`, `auc`, `evaluar_identidad` |
| `riot.py` | Cliente de la API con límite de tasa | `ClienteRiot`, `LimitadorDeTasa`, `contexto_tls`, `cargar_clave`, `REGION_DE` |
| `datos.py` | Esquema SQLite e ingesta anonimizada | `ESQUEMA`, `conectar`, `anonimizar`, `ingerir`, `ingerir_directorio` |
| `reales.py` | Rango público como medida externa de habilidad | `puntos_de_liga`, `habilidad_por_rango`, `calibrar_con_rangos` |

`riot.py` y `datos.py` resuelven `datos/` como ruta absoluta (`codigo/datos/`); los scripts usan
`Path("datos")` y `Path("resultados")`, relativas al directorio actual.

## 2. El modelo y los algoritmos

Todo está implementado desde cero, con la biblioteca estándar. Esta sección resume las ecuaciones que
implementa cada función; la explicación está en las secciones 3, 5 y 6 del literal c.

### 2.1 El modelo generativo

```
para cada cuenta c:
    Secundaria(c) ~ Bernoulli(π)     π = 0,30 si nivel(c) < 60; si no, 0,02 en modelo.py y 0 en identidad.py
    si es principal:  persona nueva,  Habilidad(persona) ~ N(μ, σ²)
    si es secundaria: Dueño(c) ~ Uniforme(personas existentes)
Desempeño(c, g) ~ N(Habilidad(Dueño(c)), β²)
Gana A ⇔ Σ_A Desempeño > Σ_B Desempeño   ⇒   P(gana A) = Φ((Σ_A s − Σ_B s) / (√10 β))
Campeones(persona) ~ Dirichlet(α), α = 0,05, compartidos por sus cuentas (integrado)
Duelo(i, j, g): I ~ N(A₀ + B (s_i − s_j)/β + C·w, S²)
Restricción: una persona no juega dos cuentas en la misma partida
```

`modelo.programa` lo escribe en `ppl.py` para mundos pequeños; `mundo.py` e `identidad.py` lo
implementan a escala. Términos de verosimilitud compartidos, en `modelo.py`:

- `log_phi(x)`: log Φ(x) con `erfc`; para x ≤ −30, `−x²/2 − log(−x) − ½ log 2π + log(1 − 1/x² + 3/x⁴)`.
- `log_dirichlet_multinomial(n, α, K)`: `log Γ(Kα) − log Γ(Kα + N) + Σ_k [log Γ(α + n_k) − log Γ(α)]`.

### 2.2 Motor probabilístico (`ppl.py`)

`ejecutar` corre un modelo y devuelve una `Traza` (dirección → `Eleccion(valor, log_p, dist)`).
`ponderacion_por_verosimilitud` devuelve pares (consulta, log peso), que resumen `distribucion_ponderada`,
`media_ponderada` y `tamano_efectivo` (Kish, 1/Σw²). `metropolis_hastings`, MH de un sitio sobre trazas
[10], [15], [16], acepta con

```
log α = log p(T') − log p(T) + log|T| − log|T'|
        + [log q(viejo) + Σ log p(desechadas)] − [log q(nuevo) + Σ log p(frescas)]
```

Las frescas son direcciones nuevas; las desechadas, las que dejaron de aparecer. Si un valor reutilizado
dejó de ser válido (log p = −∞), la traza queda `irreversible` y MH rechaza la propuesta.
`muestrear_poisson` invierte la acumulada por tramos de λ ≤ 30, porque `exp(−λ)` se vuelve 0 cerca de
λ = 745.

### 2.3 Calificación en línea (`bayes.py`, `calificacion.py`)

`Bayesiano.actualizar` aplica filtrado de densidad supuesta (ADF) [14], como TrueSkill [4] sin empates:

```
antes:   σ² ← σ² + τ²,  τ = 5                          (deriva de la habilidad)
c² = 10β² + Σ σ²,   t = (Σ_ganador μ − Σ_perdedor μ) / c
v(t) = φ(t)/Φ(t),   w(t) = v(t)(v(t) + t)              (_v_w; si Φ < 1e-300, v = −t)
ganador: μ ← μ + σ²/c · v        perdedor: μ ← μ − σ²/c · v
todos:   σ² ← σ² · max(10⁻³, 1 − σ²/c² · w)
```

`prob_gana_a` da Φ((Σ_A μ − Σ_B μ)/√(10β² + Σσ²)). Con calibración, `_observar_duelo` aplica a cada
duelo una actualización de Kalman [17] sobre las dos cuentas, sin guardar su covarianza: con h = B/β,
y = I − A₀ − C·w y S_tot = h²(σ_i² + σ_j²) + S², la ganancia de cada cuenta es k = σ_x² h_x / S_tot, con
h_x = h para la del equipo 100 y −h para su rival (literal c, sección 6.3).

`Elo` usa P(gana A) = 1/(1 + 10^((R̄_B − R̄_A)/400)) con el promedio de cada equipo, y cada jugador
recibe R ← R ± K(resultado − P), con K = 32, o `k_provisional` en sus primeras 10 partidas.

### 2.4 Duelos de línea (`estadisticas.py`)

`rasgos` da cinco rasgos por jugador: log1p de oro/min, cs/min, daño/min y visión/min, y
log((K + A + 1)/(D + 1)). `duelos_de_partida` forma, por rol, x = rasgos(equipo 100) − rasgos(equipo 200)
y w = +1 si ganó el equipo 100. `calibrar` ajusta por rol, con al menos `minimo` = 200 duelos:

1. Por rasgo k, x_k ≈ α_k + b_k (s_i − s_j)/β + c_k w; peso a_k = max(0, b_k)/var_k, normalizado a
   norma 1.
2. Con I = Σ a_k x_k, I ≈ A₀ + B (s_i − s_j)/β + C w, y S² = varianza residual. B/S dice cuánto informa
   un duelo sobre la habilidad y C/S cuánto informa sobre ganar.

`minimos_cuadrados` usa cresta 1e-6 y eliminación gaussiana con pivoteo parcial (`_resolver`). La
habilidad de referencia sale de `Bayesiano` solo con resultados (`calibrar_bd`) o del rango público
(`calibrar_con_rangos`): habilidad ≈ 300 + 400·tier + 100·división + LP (Oro IV = 1500).

### 2.5 Identidad (`identidad.py`)

`MuestreadorIdentidad` mantiene Dueño(c) por cuenta, Habilidad(p) por persona y Σ_A s − Σ_B s de cada
partida (`dif`), y arranca en universo cerrado. `barrer` hace dos movimientos.

**Habilidad(p)** (`_mover_habilidad`): Metropolis con caminata aleatoria de paso
min(250, max(25, σ inicial)), evaluada solo sobre las partidas y duelos de las cuentas de p:

```
log a = log N(s'; μ, σ²) − log N(s; μ, σ²) + Σ_partidas [log Φ(±dif'/(√10β)) − log Φ(±dif/(√10β))]
        + Σ_duelos (r² − r'²)/2,      r = (I − A₀ − B(s_i − s_j)/β − C·w) / S
```

**Dueño(c)** (`_mover_dueno`): Gibbs restringido para cada candidata (nivel < 60), con P personas y n_sec
secundarias sin contar a c. Las opciones y sus log pesos son:

- Ser su propia persona, con m = 3 habilidades auxiliares de la previa (algoritmo 8 de Neal [11]):
  `log(1 − π) − n_sec·log(P + 1) − log m + ΔDM(∅) + ℓ(c | x)`.
- Ser secundaria de una de hasta K = 10 personas, tomadas de las 20 cuentas con campeones más parecidos
  por coseno (bloqueo tipo *canopy* [12], `_canopy`) y sin cuentas que coincidieran con c en una
  partida: `log π − (n_sec + 1)·log P + ΔDM(grupo de q) + ℓ(c | s_q)`.

ΔDM es el cambio de `log_dirichlet_multinomial` al sumar los campeones de c al grupo, y ℓ(c | x) la
log-verosimilitud de las partidas y duelos de c con habilidad x (`_ll_cuenta_con`). `correr(quemado,
muestras)` devuelve P(secundaria), el dueño más frecuente y la habilidad posterior del dueño de cada
cuenta. `BayesianoConIdentidad` corre ese MCMC (20 + 30 barridos) en `fin_de_dia`, cada 2 días desde
`dia_smurfs`; cada cuenta con P(secundaria) ≥ 0,5 recibe la media posterior de su dueño y una varianza de
al menos 40².

## 3. Cómo escribir un modelo nuevo en `ppl.py`

Este modelo pregunta si una cuenta nueva que ganó 9 de 10 partidas 1 contra 1, contra rivales de 1500,
es un smurf, si el 30 % de las cuentas nuevas lo son y los smurfs tienen habilidad media 2000. Guárdelo
como `codigo/ejemplo_ppl.py`:

```python
import math
import random

from smurfs import ppl
from smurfs.modelo import log_phi

RESULTADOS = [True] * 9 + [False]
RIVAL, BETA = 1500.0, 200.0


def cuenta_nueva(m):
    smurf = m.sample("smurf", ppl.Bernoulli(0.3))
    media = 2000.0 if smurf else 1500.0
    s = m.sample("habilidad", ppl.Normal(media, 350.0))
    for gano in RESULTADOS:
        z = (s - RIVAL) / (math.sqrt(2) * BETA)
        m.factor(log_phi(z if gano else -z))
    return smurf


rng = random.Random(1)
pares = ppl.ponderacion_por_verosimilitud(cuenta_nueva, 20_000, rng)
print("ponderación: P(smurf) =", round(ppl.distribucion_ponderada(pares).get(True, 0.0), 3))
print("tamaño efectivo:", round(ppl.tamano_efectivo([lw for _, lw in pares])))

r = ppl.metropolis_hastings(cuenta_nueva, 20_000, rng, quemado=2_000, paso_continuo=100.0)
print("MH: P(smurf) =", round(ppl.frecuencias(r.muestras).get(True, 0.0), 3),
      "aceptación", round(r.tasa_aceptacion, 2))
```

```text
$ python3 ejemplo_ppl.py
ponderación: P(smurf) = 0.413
tamaño efectivo: 7983
MH: P(smurf) = 0.412 aceptación 0.82
```

La respuesta exacta, por integración numérica sobre la habilidad, es 0,407. Reglas:

- Cada `sample` necesita una dirección única por ejecución; repetirla lanza `ValueError`. Use tuplas como
  `("habilidad", c)`.
- Si la estructura cambia, póngala en la dirección: `modelo.py` usa `("dueno", c, len(personas))` para no
  reutilizar un índice de persona que dejó de existir.
- Use `observe` para datos con distribución conocida y `factor` para pesos arbitrarios (log Φ, la
  Dirichlet-multinomial integrada).
- Para variables continuas en MH, pase `paso_continuo`. Para otra consulta que no sea el valor de retorno,
  pase `consulta=lambda t: t["habilidad"]`.
- El motor vuelve a correr el programa entero por cada propuesta: sirve para mundos pequeños. Para miles
  de cuentas, escriba un muestreador específico, como `identidad.py`.

## 4. Cómo extender la aplicación

### 4.1 Un sistema de calificación nuevo

Un sistema cumple la interfaz `Sistema` de `calificacion.py`: un atributo `nombre` y los métodos
`estimar`, `prob_gana_a` y `actualizar`. Este ejemplo corre con el simulador:

```python
import math


class TasaDeVictorias:
    nombre = "tasa"

    def __init__(self):
        self.victorias, self.partidas = {}, {}

    def estimar(self, cuenta):
        v, n = self.victorias.get(cuenta, 0), self.partidas.get(cuenta, 0)
        return 1500 + 1000 * ((v + 1) / (n + 2) - 0.5)

    def prob_gana_a(self, equipo_a, equipo_b):
        dif = sum(map(self.estimar, equipo_a)) - sum(map(self.estimar, equipo_b))
        return 0.5 * math.erfc(-dif / (math.sqrt(10) * 200) / math.sqrt(2))

    def actualizar(self, equipo_a, equipo_b, gana_a, filas=None, partida=""):
        for equipo, gano in ((equipo_a, gana_a), (equipo_b, not gana_a)):
            for c in equipo:
                self.partidas[c] = self.partidas.get(c, 0) + 1
                self.victorias[c] = self.victorias.get(c, 0) + int(gano)
```

1. Póngalo en un módulo de `smurfs/`, por ejemplo `smurfs/tasa.py`.
2. Regístrelo en `SISTEMAS` de `simular.py`: `"tasa": lambda c: TasaDeVictorias()`. `--sistema` toma sus
   valores de ese diccionario.
3. Para los escenarios, agréguelo a las tuplas de sistemas de `escenario_1` o `escenario_2`.

`estimar` debe devolver valores en la escala de la habilidad, porque la ventana del emparejador está en
esas unidades. `filas` trae las columnas de `participantes` de los 10 jugadores, más `duracion_s`. Para
actuar al final de cada día, defina `fin_de_dia(self, dia)`. El sistema nunca debe leer `cuenta.persona`
ni las tablas `verdad_*`.

### 4.2 Un escenario nuevo

1. Escriba `escenario_5(semillas)` en `escenarios.py`: por semilla, un `Config` con los cambios, una
   llamada a `simular` por sistema con un prefijo nuevo (`DATOS / f"e5-{nombre}-s{s}.db"`) y una fila por
   corrida con `_plano(resumen(ruta))`.
2. En `main`, agregue `if 5 in a.escenarios:`, guarde `escenario-5.csv` con `guardar_csv` y añada a
   `partes` un texto `"## 5. <título>\n\n"` seguido de su `tabla`. `escribir_resumen` usa ese número
   para reemplazar solo esa sección de `resumen.md`.
3. Descríbalo en el docstring del archivo y en `codigo/README.md`.

### 4.3 Una distribución nueva

Herede de `Distribucion` en `ppl.py` e implemente
`muestrear(rng)` y `log_p(x)`. Marque `continua = True` si la variable es continua, para que MH pueda usar
la caminata aleatoria. `log_p` debe devolver `MENOS_INF` fuera del soporte: así sabe el motor que un valor
reutilizado dejó de ser válido. Agregue a `pruebas/test_ppl.py` una prueba que compare su densidad o su
media con el valor exacto, como `test_densidades`.

### 4.4 Otra región de la API

Para un servidor de `REGION_DE` (`riot.py`) basta `--plataforma`, por ejemplo `--plataforma kr`; para uno
que no esté, añádalo a `REGION_DE` o use `--plataforma <servidor> --region <ruta>`. Use una base por región
con `--bd`, porque la previa y el placebo de `identidad_real.py` se calculan por base. Para otra cola,
cambie `COLA_CLASIFICATORIA` en `riot.py` (420 = Solo/Dúo); `habilidad_por_rango` lee la cola
`RANKED_SOLO_5x5`.

## 5. Esquema de datos

El esquema común está en `datos.ESQUEMA`; las tablas de la simulación, en `simulador.ESQUEMA_VERDAD`.

```sql
partidas(id TEXT PK, inicio_ms INTEGER, duracion_s INTEGER, cola INTEGER, parche TEXT, remake INTEGER)
participantes(partida TEXT → partidas(id), cuenta TEXT, equipo INTEGER, gano INTEGER, rol TEXT,
              campeon TEXT, nivel_cuenta INTEGER, asesinatos INTEGER, muertes INTEGER,
              asistencias INTEGER, oro INTEGER, cs INTEGER, vision INTEGER, dano INTEGER,
              PK (partida, cuenta));  índice participantes_cuenta(cuenta)
rangos(cuenta TEXT, cola TEXT, tier TEXT, division TEXT, lp INTEGER, victorias INTEGER,
       derrotas INTEGER, consultado TEXT, PK (cuenta, cola))
verdad_cuentas(cuenta TEXT PK, persona INTEGER, habilidad REAL, secundaria INTEGER, creada_dia INTEGER)
verdad_partidas(partida TEXT PK, dia INTEGER, prob_a_real REAL, prob_a_sistema REAL, hay_smurf INTEGER)
calificaciones(partida TEXT, cuenta TEXT, antes REAL, PK (partida, cuenta))
config(clave TEXT PK, valor TEXT)
```

`remake` vale 1 si la partida duró menos de 300 s. En `rangos`, `cola = 'SIN_RANGO'` marca una cuenta
consultada sin rango. En las bases simuladas las cuentas se llaman `c00001`, `c00002`… y las secundarias
tienen los números más altos; en las reales, `cuenta` es el hash de 12 caracteres.

`datos.ingerir` toma de Match-V5: `cuenta` = hash de `puuid`; `rol` = `teamPosition` (o
`individualPosition`); `campeon` = `championName`; `nivel_cuenta` = `summonerLevel`; `cs` =
`totalMinionsKilled` + `neutralMinionsKilled`; `vision` = `visionScore`; `dano` =
`totalDamageDealtToChampions`. `duracion_segundos` pasa `gameDuration` a segundos si viene en
milisegundos. `bayes.filas_por_partida` es el lector común: recorre las partidas sin remakes en orden de
`inicio_ms` y descarta las que no tienen 10 participantes.

## 6. Pruebas

```bash
python3 -m unittest discover -s pruebas
python3 -m unittest pruebas.test_ppl -v          # un archivo, con el nombre de cada prueba
```

Las 54 pruebas no usan red: el cliente de Riot se prueba con `unittest.mock` y la descarga con un cliente
falso. Tardan unos 30 s. Salida, recortada:

```text
................…/codigo/smurfs/modelo.py:64: ResourceWarning: unclosed database ...
----------------------------------------------------------------------
Ran 54 tests in 29.766s

OK
```

Los `ResourceWarning` y las líneas de la descarga con el cliente falso (`Escalera apex de na1…`) son
normales.

| Archivo | Pruebas | Qué cubre |
|---|---|---|
| `test_ppl.py` | 8 | Ponderación y MH contra la solución exacta de dos jugadores de 18.1.2 (P(A mejor \| A ganó) = 3/4) y de un mundo abierto de juguete; densidades; Poisson |
| `test_modelo.py` | 4 | `modelo.py` en un mundo de 6 cuentas: vincula la cuenta nueva con su dueño por los campeones; `log_phi` en la cola |
| `test_bayes_identidad.py` | 9 | Mínimos cuadrados; ADF; en un mundo de 400 personas: calibración, invariantes del MCMC, detección de smurfs, transferencia en línea; AUC |
| `test_simulador.py` | 13 | Partidas válidas, smurfs, reproducibilidad, métricas, Elo, emparejador, Spearman |
| `test_datos.py`, `test_riot.py`, `test_descargar.py`, `test_reales.py` | 4, 11, 3, 2 | Ingesta anonimizada; cliente de la API (reintentos, clave vencida, Cloudflare, certificados, límite de tasa); recorrido apex; rango a habilidad |

Una prueba nueva va en el archivo del módulo que cubre, como subclase de `unittest.TestCase`, con datos o
semillas fijas y sin red.

## 7. Reproducibilidad

- **Semillas.** El simulador saca todo su azar de un `random.Random(config.semilla)` propio de `Mundo`, y
  el MCMC del suyo (`MuestreadorIdentidad(semilla=…)`). Misma semilla y misma configuración dan la misma
  base (`test_reproducible_con_la_misma_semilla`). `escenarios.py` usa las semillas 1 a 5, y el MCMC del
  escenario 3 la misma semilla del mundo. `identidad_real.py` usa 1, 2, 3… para las cadenas, 100 + sorteo
  para elegir placebos y 50 + sorteo para su MCMC.
- **Calibración.** `simular.calibracion_sim` calibra en un mundo con semilla + 1000 y sin smurfs, para no
  ajustar y evaluar con los mismos datos, y guarda un archivo por configuración (Parte I, sección 9.1).
- **Configuración guardada.** Cada base simulada guarda en `config` todos los parámetros y el sistema.
- **Datos reales.** Con los JSON de `datos/crudos/partidas/` y la misma sal, `--importar` reconstruye la
  misma base sin llamar a la API.

## 8. Seguridad y privacidad

- **Clave.** `cargar_clave` lee `RIOT_API_KEY` del entorno o de `codigo/.env`, que está en `.gitignore`.
  La clave va solo en el encabezado `X-Riot-Token`; no se imprime ni se escribe en bases o reportes. El
  valor de relleno de `.env.example` se rechaza.
- **Anonimización.** `datos.anonimizar` guarda `sha256(sal + puuid)[:12]`, con una sal aleatoria de 16
  bytes (`secrets.token_hex`) en `datos/sal.txt`. `test_no_guarda_puuid_ni_nombres` lo comprueba.
- **TLS.** `contexto_tls` siempre verifica el certificado. Si Python no trae certificados raíz, carga los
  del sistema (`/etc/ssl/cert.pem`, `/etc/ssl/certs/ca-certificates.crt`,
  `/etc/pki/tls/certs/ca-bundle.crt`); si no los hay, falla con instrucciones.
- **Fuera de git.** `codigo/datos/` y `*.db` están en `.gitignore`; el CSV de la figura 5 no trae hashes.
- **Uso de la API.** El límite propio queda bajo el de la clave y su registro va en `datos/.tasa.json`,
  porque la cuota es por clave y no por proceso. Ante un 429, el cliente espera lo que indique
  `Retry-After` y sigue.

## 9. Limitaciones conocidas

- **La restricción dura** (una persona no juega dos cuentas en la misma partida) la aplica `identidad.py`;
  `modelo.py` no la incluye, porque sus pruebas usan partidas 1 contra 1 entre cuentas distintas.
- **El rango no es el MMR.** Es una medida ruidosa de la habilidad, así que la calibración con datos
  reales subestima B.
- **Costo del MCMC en línea.** `bayes+id` y `bayes+est+id` rehacen el MCMC sobre todo el historial cada 2
  días; su tiempo crece con el número de partidas.

## Referencias

[1] S. J. Russell y P. Norvig, *Artificial Intelligence: A Modern Approach*, 4.ª ed., Global ed. Harlow, Reino Unido: Pearson, 2022. ISBN 978-1-292-40113-3.

[3] A. E. Elo, *The Rating of Chessplayers, Past and Present*. Nueva York, NY, EE. UU.: Arco, 1978.

[4] R. Herbrich, T. Minka y T. Graepel, "TrueSkill™: A Bayesian skill rating system", en *Advances in Neural Information Processing Systems 19 (NIPS 2006)*, Cambridge, MA, EE. UU.: MIT Press, 2007, pp. 569–576.

[5] T. Minka, R. Cleven y Y. Zaykov, "TrueSkill 2: An improved Bayesian skill rating system", Microsoft Research, Tech. Rep. MSR-TR-2018-8, mar. 2018.

[10] D. Wingate, A. Stuhlmüller y N. D. Goodman, "Lightweight implementations of probabilistic programming languages via transformational compilation", en *Proc. 14th Int. Conf. on Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 15, 2011, pp. 770–778.

[11] R. M. Neal, "Markov chain sampling methods for Dirichlet process mixture models", *Journal of Computational and Graphical Statistics*, vol. 9, n.º 2, pp. 249–265, 2000.

[12] A. McCallum, K. Nigam y L. H. Ungar, "Efficient clustering of high-dimensional data sets with application to reference matching", en *Proc. 6th ACM SIGKDD Int. Conf. on Knowledge Discovery and Data Mining (KDD '00)*, Boston, MA, EE. UU., 2000, pp. 169–178, doi: 10.1145/347090.347123.

[14] T. P. Minka, "A family of algorithms for approximate Bayesian inference", tesis doctoral, Massachusetts Institute of Technology, Cambridge, MA, EE. UU., 2001.

[15] N. Metropolis, A. W. Rosenbluth, M. N. Rosenbluth, A. H. Teller y E. Teller, "Equation of state calculations by fast computing machines", *The Journal of Chemical Physics*, vol. 21, n.º 6, pp. 1087–1092, 1953.

[16] W. K. Hastings, "Monte Carlo sampling methods using Markov chains and their applications", *Biometrika*, vol. 57, n.º 1, pp. 97–109, 1970.

[17] R. E. Kalman, "A new approach to linear filtering and prediction problems", *Journal of Basic Engineering*, vol. 82, n.º 1, pp. 35–45, 1960.

[18] C. Spearman, "The proof and measurement of association between two things", *The American Journal of Psychology*, vol. 15, n.º 1, pp. 72–101, 1904.

[19] G. W. Brier, "Verification of forecasts expressed in terms of probability", *Monthly Weather Review*, vol. 78, n.º 1, pp. 1–3, 1950.

[20] J. A. Hanley y B. J. McNeil, "The meaning and use of the area under a receiver operating characteristic (ROC) curve", *Radiology*, vol. 143, n.º 1, pp. 29–36, 1982.

[24] Riot Games, "Riot Developer Portal: APIs (Account-V1, Match-V5, League-V4)". [En línea]. Disponible: https://developer.riotgames.com/apis

[25] Python Software Foundation, "The Python Standard Library", Python 3 documentation. [En línea]. Disponible: https://docs.python.org/3/library/

[26] SQLite Consortium, "SQLite". [En línea]. Disponible: https://www.sqlite.org/

[27] J. D. Hunter, "Matplotlib: A 2D graphics environment", *Computing in Science & Engineering*, vol. 9, n.º 3, pp. 90–95, 2007.

[29] Astral Software, "uv: An extremely fast Python package and project manager", documentación. [En línea]. Disponible: https://docs.astral.sh/uv/
