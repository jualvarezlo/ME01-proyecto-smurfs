# Resultados de los escenarios

Semillas: [1, 2, 3, 4, 5]. Media ± desviación estándar entre semillas. Generado por `escenarios.py`.


## 1. Escalera sin smurfs

| sistema | spearman_principales | frac_desbalanceadas | brier_sistema | segundos |
|---|---|---|---|---|
| elo | 0.87 ± 0.018 | 0.507 ± 0.029 | 0.249 ± 0.00092 | 2.06 ± 0.11 |
| elo-k64 | 0.89 ± 0.0083 | 0.494 ± 0.034 | 0.248 ± 0.0012 | 2.04 ± 0.089 |
| bayes | 0.896 ± 0.016 | 0.464 ± 0.032 | 0.249 ± 0.00091 | 2.02 ± 0.084 |
| bayes+est | 0.976 ± 0.002 | 0.197 ± 0.026 | 0.248 ± 0.0014 | 4.56 ± 0.055 |

## 2. Escalera con smurfs

| sistema | partidas_hasta_ubicar_media | nunca_ubicadas | desbalanceadas_antes_de_ubicar | frac_desbalanceadas_con_smurf | spearman_principales | segundos |
|---|---|---|---|---|---|---|
| elo | 7.54 ± 1.3 | 12.2 ± 4.8 | 240 ± 29 | 0.461 ± 0.025 | 0.871 ± 0.011 | 2.1 ± 0.071 |
| elo-k64 | 6.02 ± 1.2 | 9.8 ± 0.84 | 199 ± 37 | 0.44 ± 0.016 | 0.881 ± 0.01 | 2.04 ± 0.055 |
| bayes | 4.5 ± 0.59 | 7.6 ± 3.6 | 155 ± 29 | 0.429 ± 0.042 | 0.895 ± 0.0079 | 2.02 ± 0.084 |
| bayes+id | 4.11 ± 0.71 | 4.2 ± 1.3 | 136 ± 21 | 0.402 ± 0.032 | 0.899 ± 0.012 | 23.1 ± 2.6 |
| bayes+est | 2.78 ± 0.31 | 4 ± 1 | 56.6 ± 5.1 | 0.137 ± 0.021 | 0.975 ± 0.0017 | 2.06 ± 0.089 |
| bayes+est+id | 2.45 ± 0.42 | 1.6 ± 0.89 | 53.6 ± 6 | 0.134 ± 0.03 | 0.978 ± 0.0019 | 41 ± 4.4 |

## 3. Identidad

| disfraz | auc_secundaria | precision | exhaustividad | dueno_correcto_entre_aciertos | segundos |
|---|---|---|---|---|---|
| 0.0 | 0.976 ± 0.012 | 0.988 ± 0.011 | 0.816 ± 0.046 | 0.983 ± 0.018 | 8.76 ± 1.2 |
| 0.5 | 0.732 ± 0.036 | 1 ± 0 | 0.107 ± 0.073 | 0.806 ± 0.068 | 8.68 ± 1.1 |
| 0.9 | 0.798 ± 0.033 | 1 ± 0 | 0.308 ± 0.074 | 0 ± 0 | 8.5 ± 1 |

## 4. Estadísticas débiles (peso_habilidad = 0.15)

| sistema | partidas_hasta_ubicar_media | nunca_ubicadas | desbalanceadas_antes_de_ubicar | frac_desbalanceadas_con_smurf | spearman_principales | segundos |
|---|---|---|---|---|---|---|
| elo | 7.88 ± 0.52 | 17.2 ± 2 | 249 ± 11 | 0.478 ± 0.037 | 0.87 ± 0.0089 | 2.54 ± 1.1 |
| elo-k64 | 6.56 ± 0.97 | 9.8 ± 2.2 | 207 ± 28 | 0.451 ± 0.026 | 0.88 ± 0.012 | 2.32 ± 0.66 |
| bayes | 4.66 ± 0.28 | 6 ± 1.6 | 153 ± 17 | 0.413 ± 0.041 | 0.9 ± 0.016 | 2.4 ± 0.9 |
| bayes+id | 4.15 ± 0.59 | 4.4 ± 3.5 | 134 ± 24 | 0.403 ± 0.049 | 0.9 ± 0.011 | 22.3 ± 2.3 |
| bayes+est | 5.02 ± 0.7 | 8.2 ± 3.1 | 155 ± 21 | 0.396 ± 0.055 | 0.909 ± 0.0065 | 4.48 ± 0.11 |
| bayes+est+id | 4.08 ± 0.72 | 4.4 ± 1.8 | 129 ± 24 | 0.384 ± 0.039 | 0.909 ± 0.01 | 41.6 ± 1.4 |

Identidad fuera de línea, sin disfraz:

| disfraz | auc_secundaria | precision | exhaustividad | dueno_correcto_entre_aciertos | segundos |
|---|---|---|---|---|---|
| 0.0 | 0.982 ± 0.016 | 0.978 ± 0.031 | 0.756 ± 0.077 | 0.964 ± 0.027 | 7.98 ± 1.1 |
