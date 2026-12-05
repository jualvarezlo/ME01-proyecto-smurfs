# c. Diseño de la aplicación

PDF con los diagramas, más sus fuentes en esta carpeta. El enunciado pide un lenguaje de diseño: UML,
diagramas de flujo o de bloques.

- Documento: [`diseno.md`](diseno.md) (se exporta a `Proyecto_G5_c_diseno.pdf`).
- Diagramas: [`diagramas/`](diagramas/), una fuente Mermaid (`.mmd`) y su PNG por figura.

| Figura | Archivo | Tipo | Qué muestra |
|---|---|---|---|
| 1 | `01-arquitectura` | bloques | Dos fuentes de partidas → esquema SQLite común → inferencia → métricas y figuras |
| 2 | `02-modelo-generativo` | red de variables | Secundaria, Dueño, Habilidad, Desempeño, Gana, Campeones, Duelo |
| 3 | `03-clases-calificacion` | clases (UML) | `Sistema`, `Elo`, `Bayesiano`, `BayesianoConIdentidad`, `Emparejador`, `Entrada`, `Calibracion`, `ParametrosRol`, `Duelo` |
| 4 | `04-clases-ppl` | clases (UML) | `Distribucion` y subclases, `_Contexto`, `Traza`, `Eleccion`, `ResultadoMH` |
| 5 | `05-secuencia-ronda` | secuencia (UML) | Un día simulado: mundo → emparejador → sistema → SQLite, e identidad en `fin_de_dia` |
| 6 | `06-flujo-mh-trazas` | actividad (UML) | `ppl.metropolis_hastings` |
| 7 | `07-flujo-barrido-identidad` | actividad (UML) | `MuestreadorIdentidad.barrer` |
| 8 | `08-modelo-datos` | entidad-relación | Esquema SQLite |

## Regenerar los PNG

Con Node.js y mermaid-cli (se descarga con `npx`). Si Chromium ya está instalado por Playwright, se
apunta a él para no bajar otro:

```
cd entregables/c-diseno/diagramas
printf '{"executablePath":"%s","args":["--no-sandbox"]}' "$(ls -d ~/.cache/ms-playwright/chromium-*/chrome-linux64/chrome | head -1)" > /tmp/puppeteer.json
for f in *.mmd; do
  PUPPETEER_SKIP_DOWNLOAD=1 npx -y @mermaid-js/mermaid-cli -p /tmp/puppeteer.json -i "$f" -o "${f%.mmd}.png" -b white -s 2
done
```

Sin Chromium de Playwright, se omiten `-p /tmp/puppeteer.json` y `PUPPETEER_SKIP_DOWNLOAD=1`, y
mermaid-cli descarga el suyo. Las fuentes también se pueden pegar en https://mermaid.live.

El encabezado lleva los nombres de [`../autores.md`](../autores.md).
