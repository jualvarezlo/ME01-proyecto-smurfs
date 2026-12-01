# Resultados de los escenarios

Semillas: [1, 2, 3, 4, 5]. Media ± desviación estándar entre semillas. Generado por `escenarios.py`.


## 1. Escalera sin smurfs

| sistema | spearman_principales | frac_desbalanceadas | brier_sistema | segundos |
|---|---|---|---|---|
| elo | 0.875 ± 0.0054 | 0.509 ± 0.033 | 0.249 ± 0.001 | 2.06 ± 0.055 |
| elo-k64 | 0.887 ± 0.012 | 0.493 ± 0.027 | 0.249 ± 0.001 | 2.06 ± 0.089 |
| bayes | 0.9 ± 0.0073 | 0.462 ± 0.025 | 0.249 ± 0.00058 | 2.04 ± 0.089 |
| bayes+est | 0.976 ± 0.0033 | 0.197 ± 0.024 | 0.248 ± 0.0017 | 4.52 ± 0.084 |

## 2. Escalera con smurfs

| sistema | partidas_hasta_ubicar_media | nunca_ubicadas | desbalanceadas_antes_de_ubicar | frac_desbalanceadas_con_smurf | spearman_principales | segundos |
|---|---|---|---|---|---|---|
| elo | 7.94 ± 0.74 | 15.2 ± 1.6 | 255 ± 5.9 | 0.473 ± 0.021 | 0.867 ± 0.013 | 2.04 ± 0.089 |
| elo-k64 | 6.56 ± 1 | 12 ± 4.9 | 204 ± 31 | 0.445 ± 0.028 | 0.883 ± 0.011 | 2 ± 0.071 |
| bayes | 5.24 ± 0.85 | 7 ± 2.5 | 165 ± 33 | 0.41 ± 0.037 | 0.897 ± 0.013 | 2.02 ± 0.084 |
| bayes+id | 4.18 ± 1.1 | 4.8 ± 1.6 | 138 ± 40 | 0.406 ± 0.043 | 0.896 ± 0.0096 | 22.9 ± 2.6 |
| bayes+est | 2.94 ± 0.87 | 3.4 ± 1.1 | 61.4 ± 17 | 0.138 ± 0.024 | 0.975 ± 0.0021 | 2.08 ± 0.045 |
| bayes+est+id | 2.64 ± 0.24 | 3.4 ± 1.1 | 58.8 ± 7.2 | 0.141 ± 0.019 | 0.976 ± 0.0026 | 42.1 ± 4.3 |

## 3. Identidad

| disfraz | auc_secundaria | precision | exhaustividad | dueno_correcto_entre_aciertos | segundos |
|---|---|---|---|---|---|
| 0.0 | 0.993 ± 0.0069 | 0.992 ± 0.011 | 0.816 ± 0.051 | 0.984 ± 0.016 | 9.6 ± 1.1 |
| 0.5 | 0.743 ± 0.033 | 0.936 ± 0.11 | 0.12 ± 0.06 | 0.719 ± 0.08 | 9.76 ± 1.1 |
| 0.9 | 0.78 ± 0.059 | 0.975 ± 0.056 | 0.283 ± 0.14 | 0.0087 ± 0.019 | 9.58 ± 1 |
