#!/usr/bin/env python3
"""Corre los escenarios de prueba con varias semillas y resume media ± desviación.

    python3 escenarios.py                     # escenarios 1, 2 y 3 con semillas 1–5 (~12 min)
    python3 escenarios.py --escenarios 1 --semillas 1 2

1. Escalera sin smurfs. ¿Qué tan bien recupera cada sistema la habilidad real, y qué
   tan parejas salen las partidas? (Spearman, partidas desbalanceadas, Brier)
2. Escalera con smurfs (6 % de las personas, desde el día 15). ¿Cuánto tarda cada sistema
   en ubicarlos y cuántas partidas desbalanceadas causan mientras tanto?
3. Identidad. Sobre una escalera con smurfs, el MCMC de identidad fuera de línea, con
   smurfs que se disfrazan cada vez más (eligen campeones al azar con prob. 0; 0,5; 0,9).

Resultados en resultados/escenario-N.csv (una fila por semilla y sistema) y
resultados/resumen.md.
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


def escenario_2(semillas):
    filas = []
    for s in semillas:
        config = Config(semilla=s)
        for nombre in ("elo", "elo-k64", "bayes", "bayes+id", "bayes+est", "bayes+est+id"):
            t = time.time()
            ruta = simular(config, SISTEMAS[nombre](config), DATOS / f"e2-{nombre}-s{s}.db", progreso=False)
            m = _plano(resumen(ruta))
            filas.append({"semilla": s, "sistema": nombre, "segundos": round(time.time() - t, 1),
                          **{k: m[k] for k in ("partidas_hasta_ubicar_media", "partidas_hasta_ubicar_mediana",
                                               "nunca_ubicadas", "desbalanceadas_antes_de_ubicar",
                                               "frac_desbalanceadas_con_smurf", "frac_desbalanceadas",
                                               "spearman_principales", "brier_sistema")}})
            print(f"  e2 s{s} {nombre}: hasta ubicar {m['partidas_hasta_ubicar_media']:.2f}")
    return filas


def escenario_3(semillas, disfraces=(0.0, 0.5, 0.9)):
    filas = []
    for s in semillas:
        for disfraz in disfraces:
            config = Config(semilla=s, prob_disfraz_smurf=disfraz)
            cal = calibracion_sim(config)
            ruta = simular(config, Bayesiano(config.mu, config.sigma, config.beta, calibracion=cal),
                           DATOS / f"e3-d{disfraz}-s{s}.db", progreso=False)
            t = time.time()
            datos = datos_de_bd(ruta, cal)
            linea = Bayesiano(calibracion=cal)
            recalificar(ruta, linea)
            r = MuestreadorIdentidad(datos, semilla=s, habilidad_inicial=linea.mu,
                                     sd_inicial={c: v ** 0.5 for c, v in linea.var.items()}
                                     ).correr(quemado=30, muestras=60)
            ev = evaluar_identidad(ruta, r)
            filas.append({"semilla": s, "disfraz": disfraz, "segundos": round(time.time() - t, 1), **ev})
            print(f"  e3 s{s} disfraz {disfraz}: AUC {ev['auc_secundaria']:.3f}, "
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


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--escenarios", nargs="+", type=int, default=[1, 2, 3])
    p.add_argument("--semillas", nargs="+", type=int, default=[1, 2, 3, 4, 5])
    a = p.parse_args()
    DATOS.mkdir(parents=True, exist_ok=True)
    partes = [f"# Resultados de los escenarios\n\nSemillas: {a.semillas}. Media ± desviación estándar "
              f"entre semillas. Generado por `escenarios.py`.\n"]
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
    (RESULTADOS / "resumen.md").write_text("\n\n".join(partes) + "\n", encoding="utf-8")
    print(f"\nResumen en {RESULTADOS / 'resumen.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
