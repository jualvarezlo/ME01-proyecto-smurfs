#!/usr/bin/env python3
"""Inferencia de identidad sobre partidas reales: ¿qué cuentas de nivel bajo parecen
secundarias, y de quién?

    python3 identidad_real.py                          # datos/na1-apex.db
    python3 identidad_real.py --bd datos/partidas.db --cadenas 3 --muestras 800

No hay verdad de campo: Riot no publica quién es dueño de qué cuenta. Lo que sí se
puede reportar es cuánto se mueve la creencia respecto de la previa (π = 0,30 para
toda cuenta de nivel < 60) y con qué evidencia: el grupo de campeones compartido con
el dueño propuesto, el rango de ambas cuentas y si las cadenas coinciden.

Ajustes para datos reales (todos documentados en el reporte):
- Calibración de los duelos contra el rango público (`reales.calibrar_con_rangos`).
- Previa de habilidad centrada en la escalera misma: μ y σ = media y desviación de la
  habilidad por rango de las cuentas con rango. En la cima de NA, μ ≈ 4800, no 1500.
- Habilidad inicial de cada cuenta = su rango (si lo tiene), con desviación β.

Placebo (control sin verdad de campo): se toman cuentas de nivel ≥ 100, casi seguro
principales, con el mismo número de partidas que las candidatas, se les asigna nivel 1
y se corre el mismo MCMC. La fracción de placebos marcados como secundarias estima la
tasa de falsas alarmas; si es parecida a la de las candidatas reales, la señal es ruido.

Las cuentas se muestran con su hash salado (12 caracteres), nunca con su Riot ID, y el rango solo
con su tier: el LP exacto de una cuenta Challenger la identifica en la escalera pública.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import sqlite3
import statistics
import sys
import time
from dataclasses import replace
from pathlib import Path

from smurfs.identidad import MuestreadorIdentidad, datos_de_bd
from smurfs.modelo import Previa
from smurfs.reales import calibrar_con_rangos, habilidad_por_rango


def coseno(a: dict[str, int], b: dict[str, int]) -> float:
    num = sum(v * b.get(k, 0) for k, v in a.items())
    den = math.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))
    return num / den if den else 0.0


def rango_texto(bd: sqlite3.Connection, cuenta: str) -> str:
    """Solo el tier, sin LP: en la cima de un servidor, tier + LP exactos señalan una sola entrada de
    la escalera pública, y el hash dejaría de anonimizar."""
    fila = bd.execute("SELECT tier FROM rangos WHERE cuenta = ? AND cola = 'RANKED_SOLO_5x5'"
                      " AND tier IS NOT NULL", (cuenta,)).fetchone()
    return fila[0].capitalize() if fila else "—"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bd", type=Path, default=Path("datos") / "na1-apex.db")
    p.add_argument("--cadenas", type=int, default=3)
    p.add_argument("--quemado", type=int, default=200)
    p.add_argument("--muestras", type=int, default=400)
    p.add_argument("--placebos", type=int, default=3, help="sorteos de cuentas placebo (3; 0 = sin control)")
    p.add_argument("--salida", type=Path, help="reporte Markdown (por defecto resultados/identidad-<bd>.md)")
    a = p.parse_args()
    if not a.bd.exists():
        print(f"✖ No existe {a.bd}. Descárguela con descargar.py (ver README).", file=sys.stderr)
        return 1
    salida = a.salida or Path("resultados") / f"identidad-{a.bd.stem}.md"

    bd = sqlite3.connect(a.bd)
    rango = habilidad_por_rango(bd)
    valores = list(rango.values())
    if len(valores) < 2:
        print(f"✖ {a.bd} no tiene rangos. Vuelva a descargar con --rangos (ver README).", file=sys.stderr)
        return 1
    cal, info = calibrar_con_rangos(a.bd)
    previa = replace(Previa(), mu=statistics.mean(valores), sigma=statistics.stdev(valores))
    datos = datos_de_bd(a.bd, cal)
    candidatas = [c for c in datos.cuentas if datos.nivel[c] < previa.umbral_nivel]
    partidas_de = {c: n for c, n in bd.execute("""
        SELECT p.cuenta, count(*) FROM participantes p JOIN partidas g ON g.id = p.partida
        WHERE g.remake = 0 GROUP BY p.cuenta""")}
    print(f"{len(datos.partidas)} partidas, {len(datos.cuentas)} cuentas, {len(candidatas)} de nivel "
          f"< {previa.umbral_nivel}; previa μ = {previa.mu:.0f}, σ = {previa.sigma:.0f}")

    inicial = {c: rango.get(c, previa.mu) for c in datos.cuentas}
    sd = {c: previa.beta if c in rango else previa.sigma for c in datos.cuentas}
    resultados = []
    for cadena in range(a.cadenas):
        t = time.time()
        r = MuestreadorIdentidad(datos, previa, semilla=cadena + 1, habilidad_inicial=inicial,
                                 sd_inicial=sd).correr(a.quemado, a.muestras)
        resultados.append(r)
        print(f"  cadena {cadena + 1}: {time.time() - t:.0f} s, aceptación habilidad "
              f"{r.aceptacion_habilidad:.2f}")

    filas = []
    for c in candidatas:
        ps = [r.p_secundaria[c] for r in resultados]
        duenos = [r.dueno_moda[c] for r in resultados if r.dueno_moda[c] != c]
        dueno = max(set(duenos), key=duenos.count) if duenos else None
        filas.append({
            "cuenta": c, "nivel": datos.nivel[c], "partidas": partidas_de.get(c, 0),
            "rango": rango_texto(bd, c), "p_sec": statistics.mean(ps),
            "p_sec_rango": (min(ps), max(ps)),
            "dueno": dueno, "cadenas_dueno": duenos.count(dueno) if dueno else 0,
            "rango_dueno": rango_texto(bd, dueno) if dueno else "",
            "partidas_dueno": partidas_de.get(dueno, 0) if dueno else 0,
            "coseno": coseno(datos.campeones.get(c, {}), datos.campeones.get(dueno, {})) if dueno else None,
            "habilidad": statistics.mean(r.habilidad_media[c] for r in resultados),
        })
    filas.sort(key=lambda f: -f["p_sec"])
    bd.close()

    # Placebo: principales emparejadas por número de partidas, marcadas como nivel 1.
    tasas_placebo, valores_placebo = [], []
    principales = [c for c in datos.cuentas if datos.nivel[c] >= 100]
    for sorteo in range(a.placebos):
        rng = random.Random(100 + sorteo)
        libres = principales[:]
        rng.shuffle(libres)
        placebo = []
        for c in candidatas:
            mejor = min(libres, key=lambda o: abs(partidas_de.get(o, 0) - partidas_de.get(c, 0)))
            libres.remove(mejor)
            placebo.append(mejor)
        datos_p = replace(datos, nivel={**datos.nivel, **{c: 1 for c in placebo}})
        r = MuestreadorIdentidad(datos_p, previa, semilla=50 + sorteo, habilidad_inicial=inicial,
                                 sd_inicial=sd).correr(a.quemado, a.muestras)
        marcadas = sum(r.p_secundaria[c] >= 0.5 for c in placebo)
        valores_placebo += [(sorteo + 1, r.p_secundaria[c], partidas_de.get(c, 0)) for c in placebo]
        tasas_placebo.append((marcadas, statistics.mean(r.p_secundaria[c] for c in placebo),
                              max(r.p_secundaria[c] for c in placebo)))
        print(f"  placebo {sorteo + 1}: {marcadas} de {len(placebo)} marcadas")

    altas = [f for f in filas if f["p_sec"] >= 0.5]
    estables = [f for f in altas if f["cadenas_dueno"] == a.cadenas]
    lineas = [
        f"# Identidad sobre datos reales: `{a.bd.name}`",
        "",
        f"Generado por `identidad_real.py` ({a.cadenas} cadenas de {a.quemado} + {a.muestras} barridos).",
        "",
        "## Datos y supuestos",
        "",
        f"- {len(datos.partidas)} partidas sin remakes, {len(datos.cuentas)} cuentas; "
        f"{len(candidatas)} de nivel < {previa.umbral_nivel} (las únicas que pueden ser secundarias).",
        f"- Calibración de duelos contra el rango público: {info['duelos_con_ambos_rangos']} duelos con "
        f"ambos rangos, {len(datos.duelos)} usados.",
        f"- Previa de habilidad centrada en la escalera: μ = {previa.mu:.0f}, σ = {previa.sigma:.0f} "
        f"(habilidad ≈ 300 + puntos de liga). β = {previa.beta:.0f}, π = {previa.pi_nivel_bajo}.",
        "- Sin verdad de campo. P(secundaria) se lee contra la previa: 0,30 es «los datos no dicen nada».",
        "",
        "## Resumen",
        "",
        f"- P(secundaria) ≥ 0,5: {len(altas)} de {len(candidatas)} cuentas; en {len(estables)} todas las "
        "cadenas eligen el mismo dueño.",
        f"- P(secundaria) media entre candidatas: {statistics.mean(f['p_sec'] for f in filas):.2f} "
        f"(previa 0,30).",
    ]
    if tasas_placebo:
        lineas += [
            "",
            "## Control placebo",
            "",
            f"{a.placebos} sorteos de {len(candidatas)} cuentas de nivel ≥ 100 (casi seguro principales), con el "
            "mismo número de partidas que las candidatas, marcadas como nivel 1:",
            "",
            "| sorteo | marcadas (P ≥ 0,5) | P(secundaria) media | P máxima |",
            "|---|---|---|---|",
            *[f"| {i + 1} | {m} de {len(candidatas)} | {pm:.2f} | {px:.2f} |"
              for i, (m, pm, px) in enumerate(tasas_placebo)],
            f"| candidatas reales | {len(altas)} de {len(candidatas)} | "
            f"{statistics.mean(f['p_sec'] for f in filas):.2f} | {filas[0]['p_sec']:.2f} |",
            "",
            f"Falsas alarmas esperadas: {statistics.mean(m for m, _, _ in tasas_placebo):.1f} de "
            f"{len(candidatas)}. Las candidatas reales con P por encima de la P máxima de todos los "
            f"placebos ({max(px for _, _, px in tasas_placebo):.2f}): "
            f"{sum(f['p_sec'] > max(px for _, _, px in tasas_placebo) for f in filas)}.",
        ]
    lineas += [
        "",
        "## Cuentas candidatas",
        "",
        "Hash salado de 12 caracteres. «Coseno» = parecido de los conteos de campeones de la cuenta y su "
        "dueño propuesto (1 = mismos campeones en la misma proporción).",
        "",
        "| cuenta | nivel | partidas | rango | P(sec) | rango entre cadenas | dueño propuesto | cadenas | "
        "rango del dueño | partidas del dueño | coseno | habilidad posterior |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for f in filas:
        lo, hi = f["p_sec_rango"]
        lineas.append(
            f"| `{f['cuenta']}` | {f['nivel']} | {f['partidas']} | {f['rango']} | {f['p_sec']:.2f} | "
            f"{lo:.2f}–{hi:.2f} | " + (f"`{f['dueno']}`" if f["dueno"] else "—") + f" | {f['cadenas_dueno']} | "
            f"{f['rango_dueno'] or '—'} | {f['partidas_dueno'] if f['dueno'] else '—'} | "
            + (f"{f['coseno']:.2f}" if f["coseno"] is not None else "—") + f" | {f['habilidad']:.0f} |")
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text("\n".join(lineas) + "\n", encoding="utf-8")

    # Datos de la figura 5 (candidatas reales contra placebos), sin hashes: no hacen falta.
    figura = Path("resultados") / "figuras" / f"5-identidad-{a.bd.stem}-vs-placebo.csv"
    figura.parent.mkdir(parents=True, exist_ok=True)
    with open(figura, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["grupo", "sorteo", "p_secundaria", "partidas"])
        for fila in filas:
            w.writerow(["candidata real", "", round(fila["p_sec"], 5), fila["partidas"]])
        for sorteo, p_sec, n in valores_placebo:
            w.writerow(["placebo", sorteo, round(p_sec, 5), n])
    print(f"\nP(secundaria) ≥ 0,5: {len(altas)} de {len(candidatas)} ({len(estables)} con el mismo dueño en "
          f"todas las cadenas). Reporte en {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
