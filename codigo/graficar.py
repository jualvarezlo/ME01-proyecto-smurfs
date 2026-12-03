#!/usr/bin/env python3
"""Dibuja las figuras del documento de experimentación a partir de resultados/figuras/*.csv.

    uv run --group graficas graficar.py              # todas
    uv run --group graficas graficar.py --figuras 1 7
    python3 -m pip install matplotlib && python3 graficar.py   # sin uv

matplotlib (autorizado por el profesor el 2 de diciembre de 2026) solo dibuja: los números
los calcula la aplicación, con la biblioteca estándar, en `exportar_figuras.py` e
`identidad_real.py`. Ningún otro módulo importa matplotlib, así que el resto del proyecto
sigue corriendo sin instalarlo.

Salida: resultados/figuras/N-nombre.png (200 ppp, para revisar y para Word) y .pdf
(vectorial, para LaTeX o impresión).
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter, PercentFormatter
except ImportError:
    sys.exit("✖ Falta matplotlib: uv run --group graficas graficar.py  (o python3 -m pip install matplotlib)")

FIGURAS = Path("resultados") / "figuras"

# Paleta categórica en orden fijo (validada para daltonismo en pares adyacentes). Cada
# sistema tiene SIEMPRE el mismo color y el mismo trazo en todas las figuras: Elo con
# línea discontinua, bayesianos con línea continua, los que usan identidad con marcador.
AZUL, NARANJA, AGUA, AMARILLO, MAGENTA, VERDE = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"
TINTA, TINTA_2, REJILLA, EJE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SISTEMAS = {
    #                color      trazo  marcador  nombre en leyendas
    "elo":          (AZUL,     "--",  None,     "Elo"),
    "elo-k64":      (NARANJA,  "--",  None,     "Elo, K provisional 64"),
    "bayes":        (AGUA,     "-",   None,     "Bayes"),
    "bayes+id":     (AMARILLO, "-",   "o",      "Bayes + identidad"),
    "bayes+est":    (MAGENTA,  "-",   None,     "Bayes + estadísticas"),
    "bayes+est+id": (VERDE,    "-",   "o",      "Bayes + estadísticas + identidad"),
}


def estilo() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
        "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.labelsize": 10, "axes.labelcolor": TINTA_2, "axes.edgecolor": EJE, "axes.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": REJILLA, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "xtick.color": TINTA_2, "ytick.color": TINTA_2, "xtick.labelsize": 9, "ytick.labelsize": 9,
        "legend.frameon": False, "legend.fontsize": 9,
        "lines.linewidth": 2.0, "lines.markersize": 4,
        "figure.dpi": 100, "savefig.dpi": 200, "savefig.bbox": "tight", "savefig.facecolor": "white",
        "text.color": TINTA,
    })


def coma(decimales: int = 1):
    """Formato de eje con coma decimal, como en el resto de los documentos."""
    return FuncFormatter(lambda v, _: f"{v:.{decimales}f}".replace(".", ","))


def porcentaje():
    return FuncFormatter(lambda v, _: f"{v * 100:.0f} %")


def leer(nombre: str) -> list[dict]:
    ruta = FIGURAS / nombre
    if not ruta.exists():
        sys.exit(f"✖ Falta {ruta}: corra primero exportar_figuras.py (o identidad_real.py para la 5)")
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def guardar(fig, nombre: str) -> None:
    for ext in ("png", "pdf"):
        fig.savefig(FIGURAS / f"{nombre}.{ext}")
    plt.close(fig)
    print(f"  {FIGURAS / nombre}.png y .pdf")


def encabezado(fig, titulo: str, subtitulo: str = "") -> None:
    """Título y subtítulo alineados a la izquierda, con un alto fijo en pulgadas sobre los paneles."""
    fig.tight_layout()
    alto = fig.get_figheight()
    fig.suptitle(titulo, x=0.01, y=1 - 0.10 / alto, ha="left", va="top", fontsize=13, fontweight="bold")
    if subtitulo:
        fig.text(0.01, 1 - 0.40 / alto, subtitulo, ha="left", va="top", color=TINTA_2, fontsize=9)
    lineas = subtitulo.count("\n") + 1 if subtitulo else 0
    fig.subplots_adjust(top=1 - (0.62 + 0.18 + 0.15 * lineas) / alto if lineas else 1 - 0.62 / alto)


def linea_sistema(ax, sistema: str, x, y, **kw):
    color, trazo, marcador, nombre = SISTEMAS[sistema]
    return ax.plot(x, y, color=color, linestyle=trazo, marker=marcador, markevery=5 if marcador else None,
                   label=nombre, **kw)


# --- 1 ---------------------------------------------------------------------------------

def figura_1() -> None:
    datos = leer("1-ubicacion-smurfs.csv")
    fig, ejes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    titulos = {"2": "Escenario 2: estadísticas como en el simulador",
               "4": "Escenario 4: estadísticas tan débiles como las reales"}
    for ax, escenario in zip(ejes, ("2", "4")):
        for sistema in SISTEMAS:
            filas = sorted((d for d in datos if d["escenario"] == escenario and d["sistema"] == sistema),
                           key=lambda d: int(d["partida"]))
            linea_sistema(ax, sistema, [int(d["partida"]) for d in filas], [float(d["frac_ubicados"]) for d in filas])
        ax.set_title(titulos[escenario])
        ax.set_xlabel("Partidas jugadas por la cuenta smurf")
        ax.set_xlim(0, 30)
        ax.set_ylim(0, 1)
        ax.yaxis.set_major_formatter(porcentaje())
    ejes[0].set_ylabel("Smurfs ya ubicados en su nivel real")
    ejes[1].legend(loc="lower right")
    encabezado(fig, "¿Cuántas partidas tarda cada sistema en ubicar a un smurf?",
               "Ubicado: el percentil de su calificación llega a 0,10 del de su habilidad real. "
               "5 semillas, 1000 personas, 60 smurfs por semilla.")
    guardar(fig, "1-ubicacion-smurfs")


# --- 2 ---------------------------------------------------------------------------------

def figura_2() -> None:
    datos = leer("2-sistemas-escenarios-2-y-4.csv")
    metricas = [("partidas_hasta_ubicar_media", "Partidas hasta ubicar un smurf (media)"),
                ("nunca_ubicadas", "Smurfs nunca ubicados (de 60)"),
                ("desbalanceadas_antes_de_ubicar", "Partidas desbalanceadas antes de ubicarlos")]
    sistemas = list(SISTEMAS)
    fig, ejes = plt.subplots(3, 1, figsize=(9, 9.5), sharex=True)
    ancho = 0.38
    for ax, (clave, titulo) in zip(ejes, metricas):
        for i, (escenario, color, nombre) in enumerate((("2", AZUL, "Escenario 2: estadísticas del simulador"),
                                                       ("4", NARANJA, "Escenario 4: estadísticas débiles"))):
            valores = {d["sistema"]: d for d in datos if d["escenario"] == escenario and d["metrica"] == clave}
            xs = [j + (i - 0.5) * ancho for j in range(len(sistemas))]
            medias = [float(valores[s]["media"]) for s in sistemas]
            de = [float(valores[s]["de"]) for s in sistemas]
            ax.bar(xs, medias, width=ancho - 0.04, color=color, label=nombre, edgecolor="white", linewidth=1)
            ax.errorbar(xs, medias, yerr=de, fmt="none", ecolor=TINTA, elinewidth=1, capsize=2.5)
            for x, m, d in zip(xs, medias, de):
                ax.annotate(f"{m:.1f}".replace(".", ",") if m < 20 else f"{m:.0f}", (x, m + d), xytext=(0, 3),
                            textcoords="offset points", ha="center", va="bottom", fontsize=7.5, color=TINTA_2)
        ax.set_title(titulo)
        ax.grid(axis="x", visible=False)
        ax.margins(y=0.22)
    ejes[0].legend(loc="upper right")
    ejes[-1].set_xticks(range(len(sistemas)), [SISTEMAS[s][3].replace(" + ", "\n+ ") for s in sistemas])
    encabezado(fig, "Cada sistema contra los smurfs, con estadísticas fuertes y débiles",
               "Media ± desviación estándar entre 5 semillas. Menos es mejor en los tres paneles.")
    guardar(fig, "2-sistemas-escenarios-2-y-4")


# --- 3 ---------------------------------------------------------------------------------

def figura_3() -> None:
    datos = leer("3-calibracion-simulador-vs-real.csv")
    fuentes = [
        ("simulador, peso_habilidad = 1", AZUL, "o", "none", "Simulador, escenarios 1–3"),
        ("simulador, peso_habilidad = 0,15", AZUL, "o", AZUL, "Simulador, escenario 4 (peso 0,15)"),
        ("LAN real", NARANJA, "^", NARANJA, "LAN real (rango público)"),
        ("NA apex real", AGUA, "s", AGUA, "NA real, Challenger y GM (rango público)"),
    ]
    fig, ax = plt.subplots(figsize=(7.5, 5.2))
    for fuente, color, marcador, relleno, nombre in fuentes:
        fs = [d for d in datos if d["fuente"] == fuente]
        ax.scatter([float(d["b_sobre_s"]) for d in fs], [float(d["c_sobre_s"]) for d in fs], s=42,
                   marker=marcador, facecolors=relleno, edgecolors=color, linewidths=1.5, label=nombre, zorder=3)
    ax.set_xlabel("B/S: cuánto dice un duelo de línea sobre la HABILIDAD")
    ax.set_ylabel("C/S: cuánto dice sobre GANAR")
    ax.set_xlim(0, 0.42)
    ax.set_ylim(0, 1)
    ax.xaxis.set_major_formatter(coma(2))
    ax.yaxis.set_major_formatter(coma(1))
    ax.legend(loc="upper right")
    encabezado(fig, "El simulador ajustado a los datos reales",
               "Un punto por rol (y semilla). Con peso_habilidad = 0,15 el simulador cae donde caen LAN y NA.")
    guardar(fig, "3-calibracion-simulador-vs-real")


# --- 4 ---------------------------------------------------------------------------------

def figura_4() -> None:
    datos = leer("4-roc-identidad.csv")
    casos = [("disfraz 0", AZUL, "-", "Sin disfraz"), ("disfraz 0,5", NARANJA, "-", "Disfraz 0,5"),
             ("disfraz 0,9", AGUA, "-", "Disfraz 0,9"),
             ("disfraz 0, estadísticas débiles", AZUL, ":", "Sin disfraz, estadísticas débiles")]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    azar = [10 ** (k / 20) for k in range(-80, 1)]
    ax.plot(azar, azar, color=EJE, linewidth=1, linestyle="--", label="Al azar (AUC 0,5)")
    for caso, color, trazo, nombre in casos:
        fs = [d for d in datos if d["caso"] == caso]
        fs.sort(key=lambda d: (float(d["tasa_falsos_positivos"]), float(d["tasa_verdaderos_positivos"])))
        auc = float(fs[0]["auc_del_caso"])
        ax.plot([float(d["tasa_falsos_positivos"]) for d in fs], [float(d["tasa_verdaderos_positivos"]) for d in fs],
                color=color, linestyle=trazo, label=f"{nombre} (AUC {auc:.2f})".replace(".", ","))
    ax.set_xscale("log")
    ax.set_xlim(1e-4, 1)
    ax.set_ylim(0, 1.01)
    ax.set_xlabel("Cuentas principales marcadas por error (tasa de falsos positivos, escala log)")
    ax.set_ylabel("Smurfs encontrados (tasa de verdaderos positivos)")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:g} %".replace(".", ",")))
    ax.yaxis.set_major_formatter(porcentaje())
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5))
    encabezado(fig, "Identidad: ¿qué cuentas son smurfs?",
               "Escenarios 3 y 4, 5 semillas, ~5300 cuentas por caso. Disfraz: prob. de que el smurf juegue "
               "un campeón al azar.\nLas cuentas de nivel ≥ 60 tienen P = 0 por la previa: el tramo recto final "
               "son los smurfs que el modelo nunca sospechó.")
    guardar(fig, "4-roc-identidad")


# --- 5 ---------------------------------------------------------------------------------

def figura_5() -> None:
    archivos = sorted(FIGURAS.glob("5-identidad-*-vs-placebo.csv"))
    if not archivos:
        sys.exit("✖ Falta resultados/figuras/5-identidad-*-vs-placebo.csv: corra identidad_real.py")
    with open(archivos[0], encoding="utf-8") as f:
        datos = list(csv.DictReader(f))
    reales = [float(d["p_secundaria"]) for d in datos if d["grupo"] == "candidata real"]
    placebo = [float(d["p_secundaria"]) for d in datos if d["grupo"] == "placebo"]
    bordes = [i / 20 for i in range(21)]
    fig, ax = plt.subplots(figsize=(8, 4.4))
    ax.hist(placebo, bins=bordes, weights=[1 / len(placebo)] * len(placebo), color=NARANJA, alpha=0.55,
            edgecolor="white", linewidth=1, label=f"Placebo: {len(placebo)} cuentas principales marcadas como nuevas")
    ax.hist(reales, bins=bordes, weights=[1 / len(reales)] * len(reales), histtype="step", color=AZUL,
            linewidth=2.2, label=f"{len(reales)} cuentas reales de nivel < 60")
    ax.axvline(0.30, color=TINTA_2, linestyle="--", linewidth=1)
    ax.annotate("previa: 0,30", (0.30, ax.get_ylim()[1] * 0.92), xytext=(4, 0), textcoords="offset points",
                color=TINTA_2, fontsize=8.5)
    ax.axvline(0.5, color=TINTA_2, linestyle=":", linewidth=1)
    ax.annotate("umbral de marca: 0,5", (0.5, ax.get_ylim()[1] * 0.55), xytext=(4, 0), textcoords="offset points",
                color=TINTA_2, fontsize=8.5)
    ax.set_xlim(0, 1)
    ax.set_xlabel("P(la cuenta es secundaria | partidas observadas)")
    ax.set_ylabel("Fracción de las cuentas del grupo")
    ax.xaxis.set_major_formatter(coma(1))
    ax.yaxis.set_major_formatter(porcentaje())
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper right")
    marcadas_r = sum(p >= 0.5 for p in reales) / len(reales)
    por_sorteo = defaultdict(list)
    for d in datos:
        if d["grupo"] == "placebo":
            por_sorteo[d["sorteo"]].append(float(d["p_secundaria"]) >= 0.5)
    tasas = [sum(v) / len(v) for v in por_sorteo.values()]
    encabezado(fig, "Datos reales de NA: apenas por encima de las falsas alarmas",
               f"Marcadas (P ≥ 0,5): {marcadas_r * 100:.0f} % de las cuentas reales; en los placebos, entre "
               f"{min(tasas) * 100:.0f} % y {max(tasas) * 100:.0f} % según el sorteo, y alguno llega a P = 0,99.\n"
               "Sin verdad de terreno, el placebo (cuentas principales marcadas como nuevas) estima las falsas alarmas.")
    guardar(fig, "5-identidad-real-vs-placebo")


# --- 6 ---------------------------------------------------------------------------------

def figura_6() -> None:
    datos = leer("6-convergencia-motor.csv")
    exacta = float(datos[0]["exacta"])
    fig, ax = plt.subplots(figsize=(8, 4.4))
    por_cadena = defaultdict(list)
    for d in datos:
        por_cadena[d["cadena"]].append(d)
    for i, (cadena, fs) in enumerate(sorted(por_cadena.items())):
        xs = [int(d["muestras"]) for d in fs]
        ax.plot(xs, [float(d["estimacion_mh"]) for d in fs], color=AZUL, linewidth=1.3, alpha=0.9,
                label="Metropolis-Hastings sobre trazas (4 cadenas)" if i == 0 else None)
        ax.plot(xs, [float(d["estimacion_ponderacion"]) for d in fs], color=NARANJA, linewidth=1.3, alpha=0.9,
                linestyle="--", label="Ponderación por verosimilitud (4 corridas)" if i == 0 else None)
    ax.axhline(exacta, color=TINTA, linewidth=1, label="Respuesta exacta: 3/4")
    ax.set_xscale("log")
    ax.set_ylim(0.55, 0.95)
    ax.set_xlabel("Muestras (escala logarítmica)")
    ax.set_ylabel("P(A es mejor | A ganó)")
    ax.yaxis.set_major_formatter(coma(2))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", " ")))
    ax.legend(loc="upper right")
    encabezado(fig, "El motor probabilístico propio llega a la respuesta exacta",
               "Ejemplo de dos jugadores de AIMA §18.1.2: habilidades N(0, 1), desempeño N(habilidad, 1), A ganó.")
    guardar(fig, "6-convergencia-motor")


# --- 7 ---------------------------------------------------------------------------------

def figura_7() -> None:
    datos = leer("7-trayectoria-una-cuenta-smurf.csv")
    k = [int(d["partida_de_la_cuenta"]) for d in datos]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.4))
    objetivo = float(datos[0]["percentil_habilidad_real"])
    ax1.axhline(objetivo, color=TINTA, linewidth=1, linestyle="--")
    ax1.annotate(f"habilidad real: percentil {objetivo * 100:.0f}", (k[-1], objetivo), xytext=(0, 5),
                 textcoords="offset points", ha="right", color=TINTA, fontsize=8.5)
    for sistema in ("elo", "bayes", "bayes+est"):
        linea_sistema(ax1, sistema, k, [float(d[f"{sistema}_percentil"]) for d in datos])
    ax1.set_ylim(0, 1)
    ax1.yaxis.set_major_formatter(porcentaje())
    ax1.set_xlabel("Partida de la cuenta")
    ax1.set_ylabel("Percentil de su calificación")
    ax1.set_title("Percentil según cada sistema")
    ax1.legend(loc="lower right")

    habilidad = float(datos[0]["habilidad_real"])
    for sistema in ("bayes", "bayes+est"):
        color = SISTEMAS[sistema][0]
        media = [float(d[f"{sistema}_media"]) for d in datos]
        de = [float(d[f"{sistema}_de"]) for d in datos]
        ax2.fill_between(k, [m - s for m, s in zip(media, de)], [m + s for m, s in zip(media, de)],
                         color=color, alpha=0.18, linewidth=0)
        linea_sistema(ax2, sistema, k, media)
    ax2.axhline(habilidad, color=TINTA, linewidth=1, linestyle="--")
    ax2.annotate(f"habilidad real: {habilidad:.0f}", (k[-1], habilidad), xytext=(0, 5), textcoords="offset points",
                 ha="right", color=TINTA, fontsize=8.5)
    ax2.set_xlabel("Partida de la cuenta")
    ax2.set_ylabel("Creencia: media ± desviación")
    ax2.set_title("La creencia bayesiana y su incertidumbre")
    ax2.legend(loc="lower right")
    encabezado(fig, "Una cuenta smurf vista por tres sistemas, con las mismas partidas",
               "Partidas que armó Elo (escenario 2, semilla 1); la secundaria con más partidas. "
               "Elo no tiene incertidumbre propia, por eso el panel derecho solo muestra los bayesianos.")
    guardar(fig, "7-trayectoria-una-cuenta-smurf")


# --- 8 ---------------------------------------------------------------------------------

def figura_8() -> None:
    datos = leer("8-probabilidad-real-de-ganar.csv")
    sistemas = ["elo", "elo-k64", "bayes", "bayes+est"]
    fig, ejes = plt.subplots(2, 2, figsize=(9.5, 6.4), sharex=True, sharey=True)
    for ax, sistema in zip(ejes.flat, sistemas):
        fs = [d for d in datos if d["sistema"] == sistema]
        color = SISTEMAS[sistema][0]
        ax.axvspan(0, 0.25, color="#f2f2f2", zorder=0)
        ax.axvspan(0.75, 1, color="#f2f2f2", zorder=0)
        ax.bar([float(d["desde"]) for d in fs], [float(d["fraccion"]) for d in fs], width=0.05, align="edge",
               color=color, edgecolor="white", linewidth=1)
        desb = sum(float(d["fraccion"]) for d in fs if d["desbalanceada"] == "1")
        ax.set_title(f"{SISTEMAS[sistema][3]}: {desb * 100:.0f} % desbalanceadas", fontsize=10)
        ax.grid(axis="x", visible=False)
        ax.yaxis.set_major_formatter(porcentaje())
        ax.xaxis.set_major_formatter(coma(2))
        ax.set_xlim(0, 1)
    for ax in ejes[1]:
        ax.set_xlabel("P(gana el equipo A) real, según las habilidades verdaderas")
    for ax in ejes[:, 0]:
        ax.set_ylabel("Fracción de las partidas")
    encabezado(fig, "¿Qué tan parejas arma las partidas cada sistema?",
               "Escenario 1 (sin smurfs), 5 semillas. En gris: partidas desbalanceadas, "
               "P real fuera de [0,25; 0,75]. Lo ideal es todo cerca de 0,5.")
    guardar(fig, "8-probabilidad-real-de-ganar")


TODAS = {1: figura_1, 2: figura_2, 3: figura_3, 4: figura_4, 5: figura_5, 6: figura_6, 7: figura_7, 8: figura_8}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--figuras", nargs="+", type=int, default=sorted(TODAS))
    a = p.parse_args()
    estilo()
    for n in a.figuras:
        if n not in TODAS:
            print(f"✖ No hay figura {n}", file=sys.stderr)
            return 1
        print(f"Figura {n}")
        TODAS[n]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
