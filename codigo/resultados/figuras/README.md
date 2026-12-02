# Datos de las figuras

Una tabla CSV por figura del documento de experimentación (literal f), lista para graficar con matplotlib
(si el profesor lo autoriza) o con una hoja de cálculo. Se regeneran con:

```bash
python3 escenarios.py          # primero: deja las bases en datos/escenarios/
python3 exportar_figuras.py    # figuras 1–4 y 6–8, unos 3 min
python3 identidad_real.py      # figura 5 (necesita datos/na1-apex.db)
```

Todas las simulaciones usan 1000 personas y 40 días; las cifras con «semillas» son de las semillas 1 a 5.

| # | Archivo | Qué muestra | Gráfica sugerida |
|---|---|---|---|
| 1 | `1-ubicacion-smurfs.csv` | Cuánto le falta a la calificación de un smurf para alcanzar su habilidad real, partida a partida | Líneas: x = `partida`, y = `brecha_percentil_media` (o `frac_ubicados`), una por `sistema`; un panel por `escenario` |
| 2 | `2-sistemas-escenarios-2-y-4.csv` | Partidas hasta ubicar, smurfs nunca ubicados y partidas desbalanceadas, por sistema | Barras agrupadas con barra de error (`media` ± `de`); un panel por `metrica`, colores por `escenario` |
| 3 | `3-calibracion-simulador-vs-real.csv` | Cuánto dice un duelo de línea de la habilidad (B/S) y de ganar (C/S) | Dispersión: x = `b_sobre_s`, y = `c_sobre_s`, color por `fuente`, un punto por rol (y semilla) |
| 4 | `4-roc-identidad.csv` | Qué tan bien separa P(secundaria) a las cuentas smurf de las demás | Curvas ROC: x = `tasa_falsos_positivos`, y = `tasa_verdaderos_positivos`, una por `caso`, con `auc_del_caso` en la leyenda |
| 4b | `4-p-secundaria-por-cuenta.csv` | P(secundaria) de cada cuenta con su verdad | Histogramas de `p_secundaria` separados por `secundaria_real` (opcional) |
| 5 | `5-identidad-na1-apex-vs-placebo.csv` | P(secundaria) de las 44 cuentas reales de nivel bajo contra 3 × 44 placebos | Histogramas o diagrama de cajas de `p_secundaria` por `grupo`, con una línea en 0,30 (la previa) |
| 6 | `6-convergencia-motor.csv` | El motor probabilístico propio converge a la respuesta exacta de §18.1.2 (P = 3/4) | Líneas: x = `muestras` (escala log), y = `estimacion_mh` y `estimacion_ponderacion` por `cadena`; línea horizontal en `exacta` |
| 7 | `7-trayectoria-una-cuenta-smurf.csv` | Una cuenta smurf vista por Elo, bayes y bayes+est sobre las mismas partidas | Líneas: x = `partida_de_la_cuenta`, y = `elo_percentil`, `bayes_percentil`, `bayes+est_percentil`; línea horizontal en `percentil_habilidad_real`. Panel opcional: `bayes+est_media` ± `bayes+est_de` contra `habilidad_real` |
| 8 | `8-probabilidad-real-de-ganar.csv` | Qué tan parejas arma las partidas cada sistema (escenario 1, sin smurfs) | Histograma: x = intervalo `desde`–`hasta`, y = `fraccion`, uno por `sistema`; sombrear `desbalanceada` = 1 |

Notas por figura:

- **1.** La brecha es el percentil de habilidad real menos el percentil de la calificación, medido sobre
  las calificaciones finales (la misma regla de `metricas.resumen`). Un smurf queda «ubicado» la primera vez
  que la brecha baja de 0,10. `smurfs_con_esta_partida` cae con `partida` porque no todos juegan 30
  partidas.
- **3.** Los puntos reales usan el rango público como habilidad. Como esa medida tiene ruido, sus B/S
  son una cota inferior.
- **4.** Repite el MCMC de identidad de los escenarios 3 y 4 con las mismas semillas, así que reproduce sus
  AUC. Las cuentas de nivel ≥ 60 tienen P(secundaria) = 0 por la previa y caen al final de la curva.
- **5.** No tiene hashes ni rangos: solo el grupo, la P y el número de partidas de la cuenta.
- **7.** Las partidas son las que armó Elo en el escenario 2, semilla 1 (el statu quo), y la cuenta es la
  secundaria con más partidas. Los tres sistemas ven exactamente la misma evidencia. Elo (escala logística
  de 400) y la habilidad (N(1500, 350²)) no comparten escala, por eso la comparación va en percentiles
  (entre las cuentas que el sistema ya calificó). Las columnas `_media` y `_de` son la creencia bayesiana
  en la escala de la habilidad.
