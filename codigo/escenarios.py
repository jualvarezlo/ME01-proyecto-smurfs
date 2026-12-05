#!/usr/bin/env python3
"""Corre los escenarios de prueba con varias semillas y resume media ± desviación.

    python3 escenarios.py                     # escenarios 1 a 4 con semillas 1–5
    python3 escenarios.py --escenarios 1 --semillas 1 2

1. Escalera sin smurfs. ¿Qué tan bien recupera cada sistema la habilidad real, y qué
   tan parejas salen las partidas? (Spearman, partidas desbalanceadas, Brier)
2. Escalera con smurfs (6 % de las personas, desde el día 15). ¿Cuánto tarda cada sistema
   en ubicarlos y cuántas partidas desbalanceadas causan mientras tanto?
3. Identidad. Sobre una escalera con smurfs, el MCMC de identidad fuera de línea, con
   smurfs que se disfrazan cada vez más (eligen campeones al azar con prob. 0; 0,5; 0,9).
4. Estadísticas débiles. Los escenarios 2 y 3 (sin disfraz) en un mundo cuyas
   estadísticas dicen tan poco de la habilidad como las reales (peso_habilidad = 0,15,
   calibrado contra partidas de LAN y NA). ¿Cuánto de la ventaja de bayes+est sobrevive,
   y cuánto aporta entonces la identidad?

Resultados en resultados/escenario-N.csv (una fila por semilla y sistema) y
resultados/resumen.md. El escenario 4 escribe escenario-4.csv (calificación) y
escenario-4-identidad.csv.
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
import time
from dataclasses import replace
from pathlib import Path

from simular import SISTEMAS, calibracion_sim
from smurfs.bayes import Bayesiano, recalificar
from smurfs.identidad import MuestreadorIdentidad, datos_de_bd
from smurfs.metricas import evaluar_identidad, resumen
from smurfs.mundo import Config
from smurfs.simulador import simular

RESULTADOS = Path("resultados")
DATOS = Path("datos") / "escenarios"


def _plano(d: dict) -> dict:
    return {k: v for grupo in d.values() for k, v in grupo.items()}


def escenario_1(semillas):
    filas = []
    for s in semillas:
        config = Config(semilla=s, frac_smurfs=0.0)
        for nombre in ("elo", "elo-k64", "bayes", "bayes+est"):
            t = time.time()
            ruta = simular(config, SISTEMAS[nombre](config), DATOS / f"e1-{nombre}-s{s}.db", progreso=False)
            m = _plano(resumen(ruta))
            filas.append({"semilla": s, "sistema": nombre, "segundos": round(time.time() - t, 1),
                          **{k: m[k] for k in ("spearman_principales", "frac_desbalanceadas",
                                               "desbalance_medio", "brier_sistema")}})
            print(f"  e1 s{s} {nombre}: Spearman {m['spearman_principales']:.3f}")
    return filas


PESO_REAL = 0.15  # peso_habilidad que reproduce b/s y c/s de LAN y NA (ver mundo.Config)


def escenario_2(semillas, peso=1.0, prefijo="e2"):
    filas = []
    for s in semillas:
        config = Config(semilla=s, peso_habilidad=peso)
        for nombre in ("elo", "elo-k64", "bayes", "bayes+id", "bayes+est", "bayes+est+id"):
            t = time.time()
            ruta = simular(config, SISTEMAS[nombre](config), DATOS / f"{prefijo}-{nombre}-s{s}.db", progreso=False)
            m = _plano(resumen(ruta))
            filas.append({"semilla": s, "sistema": nombre, "segundos": round(time.time() - t, 1),
                          **{k: m[k] for k in ("partidas_hasta_ubicar_media", "partidas_hasta_ubicar_mediana",
                                               "nunca_ubicadas", "desbalanceadas_antes_de_ubicar",
                                               "frac_desbalanceadas_con_smurf", "frac_desbalanceadas",
                                               "spearman_principales", "brier_sistema")}})
            print(f"  {prefijo} s{s} {nombre}: hasta ubicar {m['partidas_hasta_ubicar_media']:.2f}")
    return filas


def escenario_3(semillas, disfraces=(0.0, 0.5, 0.9), peso=1.0, prefijo="e3"):
    filas = []
    for s in semillas:
        for disfraz in disfraces:
            config = Config(semilla=s, prob_disfraz_smurf=disfraz, peso_habilidad=peso)
            cal = calibracion_sim(config)
            ruta = simular(config, Bayesiano(config.mu, config.sigma, config.beta, calibracion=cal),
                           DATOS / f"{prefijo}-d{disfraz}-s{s}.db", progreso=False)
            t = time.time()
            datos = datos_de_bd(ruta, cal)
            linea = Bayesiano(calibracion=cal)
            recalificar(ruta, linea)
            r = MuestreadorIdentidad(datos, semilla=s, habilidad_inicial=linea.mu,
                                     sd_inicial={c: v ** 0.5 for c, v in linea.var.items()}
                                     ).correr(quemado=30, muestras=60)
            ev = evaluar_identidad(ruta, r)
            filas.append({"semilla": s, "disfraz": disfraz, "segundos": round(time.time() - t, 1), **ev})
            print(f"  {prefijo} s{s} disfraz {disfraz}: AUC {ev['auc_secundaria']:.3f}, "
                  f"exhaustividad {ev['exhaustividad']:.2f}")
    return filas


def guardar_csv(nombre: str, filas: list[dict]) -> None:
    RESULTADOS.mkdir(exist_ok=True)
    with open(RESULTADOS / nombre, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def tabla(filas: list[dict], clave: str, columnas: list[str]) -> str:
    grupos: dict = {}
    for f in filas:
        grupos.setdefault(f[clave], []).append(f)
    lineas = [f"| {clave} | " + " | ".join(columnas) + " |", "|---" * (len(columnas) + 1) + "|"]
    for g, fs in grupos.items():
        celdas = []
        for c in columnas:
            vals = [f[c] for f in fs if f[c] is not None]
            if not vals:
                celdas.append("—")
            elif len(vals) == 1:
                celdas.append(f"{vals[0]:.3g}")
            else:
                celdas.append(f"{statistics.mean(vals):.3g} ± {statistics.stdev(vals):.2g}")
        lineas.append(f"| {g} | " + " | ".join(celdas) + " |")
    return "\n".join(lineas)


ENCABEZADO_RESUMEN = ("# Resultados de los escenarios\n\nMedia ± desviación estándar entre semillas. "
                      "Generado por `escenarios.py`.")


def escribir_resumen(partes: list[str], semillas: list[int]) -> None:
    """Actualiza en resultados/resumen.md solo las secciones de los escenarios que se corrieron;
    las de los demás escenarios se conservan."""
    ruta = RESULTADOS / "resumen.md"
    secciones: dict[str, str] = {}
    if ruta.exists():
        for bloque in ruta.read_text(encoding="utf-8").split("\n## ")[1:]:
            secciones[bloque.split(".", 1)[0]] = "## " + bloque.strip()
    for parte in partes:
        titulo, cuerpo = parte.split("\n\n", 1)
        secciones[titulo[3:].split(".", 1)[0]] = f"{titulo}\n\nSemillas: {semillas}.\n\n{cuerpo}"
    texto = "\n\n".join([ENCABEZADO_RESUMEN] + [secciones[k] for k in sorted(secciones)])
    RESULTADOS.mkdir(exist_ok=True)
    ruta.write_text(texto + "\n", encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--escenarios", nargs="+", type=int, default=[1, 2, 3, 4])
    p.add_argument("--semillas", nargs="+", type=int, default=[1, 2, 3, 4, 5])
    a = p.parse_args()
    DATOS.mkdir(parents=True, exist_ok=True)
    partes = []
    if 1 in a.escenarios:
        print("Escenario 1: escalera sin smurfs")
        f1 = escenario_1(a.semillas)
        guardar_csv("escenario-1.csv", f1)
        partes.append("## 1. Escalera sin smurfs\n\n" + tabla(
            f1, "sistema", ["spearman_principales", "frac_desbalanceadas", "brier_sistema", "segundos"]))
    if 2 in a.escenarios:
        print("Escenario 2: escalera con smurfs")
        f2 = escenario_2(a.semillas)
        guardar_csv("escenario-2.csv", f2)
        partes.append("## 2. Escalera con smurfs\n\n" + tabla(
            f2, "sistema", ["partidas_hasta_ubicar_media", "nunca_ubicadas", "desbalanceadas_antes_de_ubicar",
                            "frac_desbalanceadas_con_smurf", "spearman_principales", "segundos"]))
    if 3 in a.escenarios:
        print("Escenario 3: identidad con smurfs disfrazados")
        f3 = escenario_3(a.semillas)
        guardar_csv("escenario-3.csv", f3)
        partes.append("## 3. Identidad\n\n" + tabla(
            f3, "disfraz", ["auc_secundaria", "precision", "exhaustividad",
                            "dueno_correcto_entre_aciertos", "segundos"]))
    if 4 in a.escenarios:
        print(f"Escenario 4: estadísticas débiles (peso_habilidad = {PESO_REAL})")
        f4 = escenario_2(a.semillas, peso=PESO_REAL, prefijo="e4")
        guardar_csv("escenario-4.csv", f4)
        f4i = escenario_3(a.semillas, disfraces=(0.0,), peso=PESO_REAL, prefijo="e4")
        guardar_csv("escenario-4-identidad.csv", f4i)
        partes.append(f"## 4. Estadísticas débiles (peso_habilidad = {PESO_REAL})\n\n" + tabla(
            f4, "sistema", ["partidas_hasta_ubicar_media", "nunca_ubicadas", "desbalanceadas_antes_de_ubicar",
                            "frac_desbalanceadas_con_smurf", "spearman_principales", "segundos"])
            + "\n\nIdentidad fuera de línea, sin disfraz:\n\n" + tabla(
            f4i, "disfraz", ["auc_secundaria", "precision", "exhaustividad",
                             "dueno_correcto_entre_aciertos", "segundos"]))
    escribir_resumen(partes, a.semillas)
    print(f"\nResumen en {RESULTADOS / 'resumen.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
