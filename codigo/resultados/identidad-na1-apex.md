# Identidad sobre datos reales: `na1-apex.db`

Generado por `identidad_real.py` (3 cadenas de 200 + 400 barridos).

## Datos y supuestos

- 596 partidas sin remakes, 1075 cuentas; 44 de nivel < 60 (las únicas que pueden ser secundarias).
- Calibración de duelos contra el rango público: 2756 duelos con ambos rangos, 2980 usados.
- Previa de habilidad centrada en la escalera: μ = 4837, σ = 455 (habilidad ≈ 300 + puntos de liga). β = 200, π = 0.3.
- Sin verdad de campo. P(secundaria) se lee contra la previa: 0,30 es «los datos no dicen nada».

## Resumen

- P(secundaria) ≥ 0,5: 9 de 44 cuentas; en 5 todas las cadenas eligen el mismo dueño.
- P(secundaria) media entre candidatas: 0.25 (previa 0,30).

## Control placebo

3 sorteos de 44 cuentas de nivel ≥ 100 (casi seguro principales), con el mismo número de partidas que las candidatas, marcadas como nivel 1:

| sorteo | marcadas (P ≥ 0,5) | P(secundaria) media | P máxima |
|---|---|---|---|
| 1 | 5 de 44 | 0.22 | 0.99 |
| 2 | 7 de 44 | 0.24 | 0.94 |
| 3 | 3 de 44 | 0.19 | 0.77 |
| candidatas reales | 9 de 44 | 0.25 | 0.98 |

Falsas alarmas esperadas: 5.0 de 44. Las candidatas reales con P por encima de la P máxima de todos los placebos (0.99): 0.

## Cuentas candidatas

Hash salado de 12 caracteres. «Coseno» = parecido de los conteos de campeones de la cuenta y su dueño propuesto (1 = mismos campeones en la misma proporción).

| cuenta | nivel | partidas | rango | P(sec) | rango entre cadenas | dueño propuesto | cadenas | rango del dueño | partidas del dueño | coseno | habilidad posterior |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `e98c2ca1f3fc` | 50 | 61 | Challenger | 0.98 | 0.96–1.00 | `21aa8a4a5f34` | 3 | Grandmaster | 8 | 1.00 | 5384 |
| `524d780c7ee2` | 50 | 9 | Challenger | 0.84 | 0.79–0.87 | `3db4754b66be` | 3 | Grandmaster | 27 | 0.97 | 4955 |
| `73d3c2474aae` | 53 | 67 | Challenger | 0.77 | 0.65–0.88 | `5cffad9cbb8c` | 3 | Challenger | 4 | 0.73 | 5552 |
| `9d7fc870da63` | 56 | 53 | Challenger | 0.66 | 0.61–0.70 | `5f1bb06cf894` | 2 | Grandmaster | 5 | 0.81 | 5338 |
| `2222e4cd60d7` | 48 | 2 | Grandmaster | 0.66 | 0.61–0.72 | `401b48333c94` | 3 | Challenger | 14 | 0.73 | 5580 |
| `ff566d57c7cb` | 54 | 3 | Grandmaster | 0.65 | 0.62–0.67 | `45b28d77f3b2` | 3 | Challenger | 11 | 0.63 | 4806 |
| `d2d45798a722` | 57 | 5 | Grandmaster | 0.61 | 0.56–0.68 | `39f449fd4051` | 2 | Grandmaster | 11 | 0.99 | 4822 |
| `b30757e53d02` | 41 | 9 | Master | 0.54 | 0.52–0.55 | `aeb832759747` | 2 | Challenger | 3 | 0.93 | 4951 |
| `91cd3a9ca99d` | 45 | 17 | Grandmaster | 0.54 | 0.52–0.55 | — | 0 | — | — | — | 5042 |
| `ed89787e47be` | 46 | 3 | Master | 0.49 | 0.47–0.51 | — | 0 | — | — | — | 5174 |
| `00001b9a53ce` | 43 | 5 | Grandmaster | 0.48 | 0.45–0.54 | — | 0 | — | — | — | 4936 |
| `95fc8056f43e` | 53 | 20 | Challenger | 0.40 | 0.35–0.44 | — | 0 | — | — | — | 5000 |
| `c3c598fc3eae` | 56 | 71 | Challenger | 0.31 | 0.28–0.34 | — | 0 | — | — | — | 4946 |
| `119ab79ac874` | 58 | 3 | Grandmaster | 0.26 | 0.25–0.27 | — | 0 | — | — | — | 4636 |
| `4622bc0b5419` | 52 | 6 | Master | 0.21 | 0.20–0.22 | — | 0 | — | — | — | 5054 |
| `92ace02f4b9e` | 45 | 8 | Grandmaster | 0.17 | 0.16–0.20 | — | 0 | — | — | — | 4801 |
| `8652b67956d1` | 58 | 2 | Master | 0.17 | 0.15–0.20 | — | 0 | — | — | — | 4854 |
| `9836e91050b7` | 51 | 1 | — | 0.16 | 0.15–0.17 | — | 0 | — | — | — | 5006 |
| `285ff0c787a0` | 54 | 8 | Grandmaster | 0.16 | 0.15–0.17 | — | 0 | — | — | — | 4770 |
| `78f7da69b6dd` | 44 | 1 | — | 0.15 | 0.12–0.19 | — | 0 | — | — | — | 4949 |
| `d9ea483a841e` | 51 | 1 | — | 0.15 | 0.14–0.17 | — | 0 | — | — | — | 4979 |
| `c3fd005341ab` | 42 | 1 | — | 0.11 | 0.10–0.13 | — | 0 | — | — | — | 4849 |
| `fcdadd2d7cf8` | 49 | 4 | Grandmaster | 0.11 | 0.10–0.13 | — | 0 | — | — | — | 4958 |
| `37a7a3a714c7` | 46 | 1 | — | 0.11 | 0.08–0.16 | — | 0 | — | — | — | 4734 |
| `32aa17f4fa09` | 47 | 2 | Master | 0.11 | 0.09–0.12 | — | 0 | — | — | — | 4669 |
| `98b8d349ad83` | 39 | 1 | — | 0.10 | 0.10–0.11 | — | 0 | — | — | — | 4836 |
| `27148f8a50ed` | 59 | 1 | Grandmaster | 0.10 | 0.07–0.12 | — | 0 | — | — | — | 4689 |
| `0aa3b0391f30` | 56 | 2 | Master | 0.09 | 0.09–0.09 | — | 0 | — | — | — | 5133 |
| `66bae28407b5` | 38 | 1 | — | 0.09 | 0.08–0.10 | — | 0 | — | — | — | 4999 |
| `417b79b27b31` | 58 | 7 | Challenger | 0.09 | 0.08–0.09 | — | 0 | — | — | — | 4692 |
| `313d5bb89247` | 39 | 1 | — | 0.08 | 0.07–0.09 | — | 0 | — | — | — | 4637 |
| `5a13d2486e1f` | 41 | 1 | — | 0.08 | 0.06–0.10 | — | 0 | — | — | — | 5186 |
| `6942017a1159` | 55 | 2 | Challenger | 0.08 | 0.07–0.08 | — | 0 | — | — | — | 4887 |
| `4de0dcc37f87` | 49 | 8 | Grandmaster | 0.07 | 0.07–0.07 | — | 0 | — | — | — | 4760 |
| `8e0e5f604c83` | 54 | 2 | Master | 0.07 | 0.05–0.08 | — | 0 | — | — | — | 4630 |
| `11250854f4b3` | 48 | 2 | Master | 0.07 | 0.06–0.08 | — | 0 | — | — | — | 5042 |
| `0bf38bf0566a` | 51 | 2 | Challenger | 0.07 | 0.06–0.07 | — | 0 | — | — | — | 5247 |
| `f38a1017947c` | 54 | 2 | Challenger | 0.06 | 0.04–0.09 | — | 0 | — | — | — | 4667 |
| `52b793aac3e0` | 48 | 56 | Challenger | 0.06 | 0.05–0.07 | — | 0 | — | — | — | 4632 |
| `8f05baa2b42e` | 50 | 10 | Grandmaster | 0.06 | 0.04–0.08 | — | 0 | — | — | — | 4416 |
| `5e4364be65a6` | 49 | 1 | — | 0.05 | 0.04–0.08 | — | 0 | — | — | — | 4951 |
| `b05d1f7f4d17` | 58 | 1 | — | 0.03 | 0.03–0.03 | — | 0 | — | — | — | 4820 |
| `32c40fb2f72e` | 52 | 3 | Master | 0.02 | 0.02–0.03 | — | 0 | — | — | — | 5023 |
| `e061d3131502` | 42 | 1 | — | 0.01 | 0.00–0.01 | — | 0 | — | — | — | 4726 |
