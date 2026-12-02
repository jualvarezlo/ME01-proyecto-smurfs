#!/usr/bin/env python3
"""Exporta a CSV los datos de cada figura del documento de experimentación (literal f).

    python3 exportar_figuras.py               # todas, unos 3 min (necesita haber corrido escenarios.py)
    python3 exportar_figuras.py --figuras 2 6

Solo calcula y escribe tablas, con la biblioteca estándar: graficar queda para otro script
(o para una hoja de cálculo). Lee las bases de datos/escenarios/ que deja `escenarios.py`;
la figura 3 necesita además las bases reales (datos/partidas.db, datos/na1-apex.db) y la
figura 5 la escribe `identidad_real.py`. Salida en resultados/figuras/, descrita en el
README de esa carpeta.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import math
import random
import sqlite3
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from simular import calibracion_sim
from smurfs import ppl
from smurfs.bayes import Bayesiano, filas_por_partida, recalificar
from smurfs.calificacion import Elo
from smurfs.estadisticas import Calibracion
from smurfs.identidad import MuestreadorIdentidad, datos_de_bd
from smurfs.metricas import auc
from smurfs.mundo import Config
from smurfs.reales import calibrar_con_rangos

ESCENARIOS = Path("datos") / "escenarios"
SALIDA = Path("resultados") / "figuras"
SEMILLAS = (1, 2, 3, 4, 5)
SISTEMAS_2 = ("elo", "elo-k64", "bayes", "bayes+id", "bayes+est", "bayes+est+id")
TOLERANCIA = 0.10   # la misma que metricas.resumen para «ubicada»
MAX_PARTIDAS = 30


def escribir(nombre: str, filas: list[dict]) -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    with open(SALIDA / nombre, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        for fila in filas:
            w.writerow({k: round(v, 5) if isinstance(v, float) else v for k, v in fila.items()})
    print(f"  {SALIDA / nombre}: {len(filas)} filas")


def _bd(nombre: str) -> sqlite3.Connection:
    ruta = ESCENARIOS / nombre
    if not ruta.exists():
        sys.exit(f"✖ Falta {ruta}: corra primero python3 escenarios.py")
    return sqlite3.connect(ruta)


def _percentil(ordenados: list[float], v: float) -> float:
    return bisect.bisect_left(ordenados, v) / max(1, len(ordenados))


# --- 1. Cómo se ubica un smurf, partida a partida ---------------------------------------

def figura_1() -> None:
    """Brecha entre el percentil de habilidad real de cada smurf y el de su calificación, en
    su k-ésima partida, y fracción de smurfs ya ubicados (misma regla que metricas.resumen)."""
    filas = []
    for escenario, prefijo in ((2, "e2"), (4, "e4")):
        for sistema in SISTEMAS_2:
            brechas = defaultdict(list)
            ubicada_en = []
            for s in SEMILLAS:
                bd = _bd(f"{prefijo}-{sistema}-s{s}.db")
                verdad = {c: h for c, h in bd.execute("SELECT cuenta, habilidad FROM verdad_cuentas")}
                secundarias = {c for (c,) in bd.execute("SELECT cuenta FROM verdad_cuentas WHERE secundaria = 1")}
                finales = dict(bd.execute(
                    """SELECT c.cuenta, c.antes FROM calificaciones c
                       JOIN (SELECT cuenta, max(partida) ultima FROM calificaciones GROUP BY cuenta) u
                         ON c.cuenta = u.cuenta AND c.partida = u.ultima"""))
                serie = defaultdict(list)
                for cuenta, antes in bd.execute("SELECT cuenta, antes FROM calificaciones ORDER BY partida"):
                    if cuenta in secundarias:
                        serie[cuenta].append(antes)
                bd.close()
                habilidades = sorted(verdad.values())
                calif = sorted(finales.values())
                for cuenta, valores in serie.items():
                    objetivo = _percentil(habilidades, verdad[cuenta])
                    primera = None
                    for k, antes in enumerate(valores):
                        brecha = objetivo - _percentil(calif, antes)
                        if k <= MAX_PARTIDAS:
                            brechas[k].append(brecha)
                        if primera is None and brecha <= TOLERANCIA:
                            primera = k
                    ubicada_en.append(primera if primera is not None else math.inf)
            for k in range(MAX_PARTIDAS + 1):
                if not brechas[k]:
                    continue
                filas.append({
                    "escenario": escenario, "sistema": sistema, "partida": k,
                    "brecha_percentil_media": statistics.mean(brechas[k]),
                    "brecha_percentil_de": statistics.pstdev(brechas[k]),
                    "smurfs_con_esta_partida": len(brechas[k]),
                    "frac_ubicados": sum(u <= k for u in ubicada_en) / len(ubicada_en),
                })
    escribir("1-ubicacion-smurfs.csv", filas)


# --- 2. Barras por sistema: escenario 2 contra 4 -----------------------------------------

def figura_2() -> None:
    filas = []
    for escenario in (2, 4):
        with open(Path("resultados") / f"escenario-{escenario}.csv", encoding="utf-8") as f:
            datos = list(csv.DictReader(f))
        for sistema in SISTEMAS_2:
            fs = [d for d in datos if d["sistema"] == sistema]
            for metrica in ("partidas_hasta_ubicar_media", "nunca_ubicadas", "desbalanceadas_antes_de_ubicar"):
                v = [float(d[metrica]) for d in fs]
                filas.append({"escenario": escenario, "sistema": sistema, "metrica": metrica,
                              "media": statistics.mean(v), "de": statistics.stdev(v), "semillas": len(v)})
    escribir("2-sistemas-escenarios-2-y-4.csv", filas)


# --- 3. Qué dicen las estadísticas: simulador contra datos reales --------------------------

def figura_3() -> None:
    filas = []
    for etiqueta, peso in (("simulador, peso_habilidad = 1", 1.0), ("simulador, peso_habilidad = 0,15", 0.15)):
        for s in SEMILLAS:
            cal = calibracion_sim(Config(semilla=s, peso_habilidad=peso))
            for rol, p in cal.por_rol.items():
                filas.append({"fuente": etiqueta, "semilla": s, "rol": rol, "b_sobre_s": p.b / p.s,
                              "c_sobre_s": p.c / p.s})
    for etiqueta, ruta in (("LAN real", Path("datos/partidas.db")), ("NA apex real", Path("datos/na1-apex.db"))):
        if not ruta.exists():
            print(f"  (sin {ruta}: la figura 3 queda sin {etiqueta})")
            continue
        cal, _ = calibrar_con_rangos(ruta)
        for rol, p in cal.por_rol.items():
            filas.append({"fuente": etiqueta, "semilla": "", "rol": rol, "b_sobre_s": p.b / p.s,
                          "c_sobre_s": p.c / p.s})
    escribir("3-calibracion-simulador-vs-real.csv", filas)


# --- 4. Curvas ROC de la identidad ---------------------------------------------------------

def _roc(puntajes: list[float], etiquetas: list[bool]) -> list[tuple[float, float, float]]:
    pos = sum(etiquetas)
    neg = len(etiquetas) - pos
    pares = sorted(zip(puntajes, etiquetas), key=lambda x: -x[0])
    puntos, vp, fp, i = [(1.0, 0.0, 0.0)], 0, 0, 0
    while i < len(pares):
        umbral = pares[i][0]
        while i < len(pares) and pares[i][0] == umbral:
            vp += pares[i][1]
            fp += not pares[i][1]
            i += 1
        puntos.append((umbral, fp / neg, vp / pos))
    return puntos


def figura_4() -> None:
    """Repite el MCMC de identidad de los escenarios 3 y 4 (mismas semillas, mismo resultado)
    y guarda P(secundaria) de cada cuenta junto con la verdad, más la curva ROC."""
    filas_roc, filas_cuentas = [], []
    casos = [("disfraz 0", 0.0, 1.0, "e3"), ("disfraz 0,5", 0.5, 1.0, "e3"),
             ("disfraz 0,9", 0.9, 1.0, "e3"), ("disfraz 0, estadísticas débiles", 0.0, 0.15, "e4")]
    for etiqueta, disfraz, peso, prefijo in casos:
        puntajes, etiquetas = [], []
        for s in SEMILLAS:
            config = Config(semilla=s, prob_disfraz_smurf=disfraz, peso_habilidad=peso)
            cal = calibracion_sim(config)
            ruta = ESCENARIOS / f"{prefijo}-d{disfraz}-s{s}.db"
            datos = datos_de_bd(ruta, cal)
            linea = Bayesiano(calibracion=cal)
            recalificar(ruta, linea)
            r = MuestreadorIdentidad(datos, semilla=s, habilidad_inicial=linea.mu,
                                     sd_inicial={c: v ** 0.5 for c, v in linea.var.items()}
                                     ).correr(quemado=30, muestras=60)
            bd = sqlite3.connect(ruta)
            verdad = dict(bd.execute("SELECT cuenta, secundaria FROM verdad_cuentas"))
            bd.close()
            for c, p in r.p_secundaria.items():
                if c in verdad:
                    puntajes.append(p)
                    etiquetas.append(bool(verdad[c]))
                    filas_cuentas.append({"caso": etiqueta, "semilla": s, "nivel": datos.nivel[c],
                                          "secundaria_real": verdad[c], "p_secundaria": p})
            print(f"    {etiqueta}, semilla {s}")
        for umbral, fpr, tpr in _roc(puntajes, etiquetas):
            filas_roc.append({"caso": etiqueta, "umbral": umbral, "tasa_falsos_positivos": fpr,
                              "tasa_verdaderos_positivos": tpr, "auc_del_caso": auc(puntajes, etiquetas)})
    escribir("4-roc-identidad.csv", filas_roc)
    escribir("4-p-secundaria-por-cuenta.csv", filas_cuentas)


# --- 6. El motor probabilístico contra la respuesta exacta ---------------------------------

def _dos_jugadores(m):
    # §18.1.2: Habilidad ~ N(0, 1), Desempeño ~ N(Habilidad, 1), A ganó. P(A mejor | A ganó) = 3/4.
    a = m.sample("habilidad_a", ppl.Normal(0, 1))
    b = m.sample("habilidad_b", ppl.Normal(0, 1))
    pa = m.sample("desempeno_a", ppl.Normal(a, 1))
    pb = m.sample("desempeno_b", ppl.Normal(b, 1))
    m.factor(0.0 if pa > pb else ppl.MENOS_INF)
    return a > b


def figura_6(pasos: int = 20_000, cada: int = 100) -> None:
    exacta = 0.5 + math.asin(1 / math.sqrt(2)) / math.pi
    filas = []
    for cadena in range(4):
        rng = random.Random(cadena)
        mh = ppl.metropolis_hastings(_dos_jugadores, pasos, rng, paso_continuo=0.8).muestras
        lw = ppl.ponderacion_por_verosimilitud(_dos_jugadores, pasos, random.Random(100 + cadena))
        aciertos, peso_si, peso_total = 0, 0.0, 0.0
        for i in range(pasos):
            aciertos += mh[i]
            w = math.exp(lw[i][1]) if lw[i][1] > ppl.MENOS_INF else 0.0
            peso_total += w
            peso_si += w * lw[i][0]
            if (i + 1) % cada == 0:
                filas.append({"cadena": cadena + 1, "muestras": i + 1,
                              "estimacion_mh": aciertos / (i + 1),
                              "estimacion_ponderacion": peso_si / peso_total if peso_total else "",
                              "exacta": exacta})
    escribir("6-convergencia-motor.csv", filas)


# --- 7. Una cuenta smurf: Elo contra la creencia bayesiana ----------------------------------

def figura_7(semilla: int = 1) -> None:
    """Las partidas que armó Elo en el escenario 2 (el statu quo) pasadas por Elo, bayes y
    bayes+est; se sigue a la cuenta secundaria con más partidas. Además del valor de cada
    sistema se da su percentil entre todas las cuentas ya calificadas, porque Elo y la
    habilidad real no están en la misma escala."""
    bd = _bd(f"e2-elo-s{semilla}.db")
    smurf, habilidad = bd.execute(
        """SELECT v.cuenta, v.habilidad FROM verdad_cuentas v JOIN participantes p ON p.cuenta = v.cuenta
           WHERE v.secundaria = 1 GROUP BY v.cuenta ORDER BY count(*) DESC, v.cuenta LIMIT 1""").fetchone()
    habilidades = sorted(h for (h,) in bd.execute("SELECT habilidad FROM verdad_cuentas"))
    config = Config(semilla=semilla)
    sistemas = {"elo": Elo(k=32), "bayes": Bayesiano(config.mu, config.sigma, config.beta),
                "bayes+est": Bayesiano(config.mu, config.sigma, config.beta, calibracion=calibracion_sim(config))}
    filas, k = [], 0
    for pid, fs in filas_por_partida(bd):
        a = [f["cuenta"] for f in fs if f["equipo"] == 100]
        b = [f["cuenta"] for f in fs if f["equipo"] == 200]
        gana_a = bool(next(f["gano"] for f in fs if f["equipo"] == 100))
        for s in sistemas.values():
            s.actualizar(a, b, gana_a, fs, partida=pid)
        if smurf in a or smurf in b:
            k += 1
            fila = {"partida_de_la_cuenta": k, "gano": int((smurf in a) == gana_a), "habilidad_real": habilidad,
                    "percentil_habilidad_real": _percentil(habilidades, habilidad),
                    "elo": sistemas["elo"].estimar(smurf)}
            for n in ("bayes", "bayes+est"):
                fila[f"{n}_media"] = sistemas[n].estimar(smurf)
                fila[f"{n}_de"] = math.sqrt(sistemas[n].varianza(smurf))
            for n, sis in sistemas.items():
                todas = sorted((sis.calificacion if n == "elo" else sis.mu).values())
                fila[f"{n}_percentil"] = _percentil(todas, sis.estimar(smurf))
            filas.append(fila)
    bd.close()
    escribir("7-trayectoria-una-cuenta-smurf.csv", filas)


# --- 8. Qué tan parejas salen las partidas ---------------------------------------------------

def figura_8(ancho: float = 0.05) -> None:
    filas = []
    for sistema in ("elo", "elo-k64", "bayes", "bayes+est"):
        conteo = defaultdict(int)
        total = 0
        for s in SEMILLAS:
            bd = _bd(f"e1-{sistema}-s{s}.db")
            for (p,) in bd.execute("SELECT prob_a_real FROM verdad_partidas"):
                conteo[min(int(p / ancho), int(1 / ancho) - 1)] += 1
                total += 1
            bd.close()
        for i in range(int(1 / ancho)):
            filas.append({"sistema": sistema, "desde": i * ancho, "hasta": (i + 1) * ancho,
                          "partidas": conteo[i], "fraccion": conteo[i] / total,
                          "desbalanceada": int(i * ancho < 0.25 or (i + 1) * ancho > 0.75)})
    escribir("8-probabilidad-real-de-ganar.csv", filas)


FIGURAS = {1: figura_1, 2: figura_2, 3: figura_3, 4: figura_4, 6: figura_6, 7: figura_7, 8: figura_8}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--figuras", nargs="+", type=int, default=sorted(FIGURAS),
                   help="cuáles exportar (la 5 la escribe identidad_real.py)")
    a = p.parse_args()
    for n in a.figuras:
        if n not in FIGURAS:
            print(f"✖ Figura {n}: " + ("la escribe identidad_real.py" if n == 5 else "no existe"), file=sys.stderr)
            return 1
        print(f"Figura {n}")
        FIGURAS[n]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
