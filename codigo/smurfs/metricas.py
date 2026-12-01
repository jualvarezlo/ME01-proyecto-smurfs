"""Métricas sobre una base simulada (necesitan la verdad de terreno).

- Calidad del emparejamiento: qué tan lejos de 0,5 está la P(gana A) REAL de cada partida.
  Una partida «desbalanceada» tiene P real fuera de [0,25; 0,75].
- Precisión de la calificación: correlación de rangos (Spearman) entre la calificación
  final y la habilidad real, en cuentas principales con suficientes partidas.
- Smurfs: cuántas partidas tarda una cuenta secundaria en quedar «ubicada», es decir, en
  que su percentil de calificación alcance su percentil de habilidad real (con 0,10 de
  tolerancia), y cuántas partidas desbalanceadas causa mientras tanto.

Las escalas de Elo y de la habilidad real no coinciden, por eso se comparan percentiles.
"""

from __future__ import annotations

import bisect
import sqlite3
from statistics import mean, median


def _rangos(valores: list[float]) -> list[float]:
    orden = sorted(range(len(valores)), key=lambda i: valores[i])
    r = [0.0] * len(valores)
    i = 0
    while i < len(orden):
        j = i
        while j + 1 < len(orden) and valores[orden[j + 1]] == valores[orden[i]]:
            j += 1
        for k in range(i, j + 1):
            r[orden[k]] = (i + j) / 2
        i = j + 1
    return r


def spearman(x: list[float], y: list[float]) -> float:
    rx, ry = _rangos(x), _rangos(y)
    mx, my = mean(rx), mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


def _percentil(ordenados: list[float], v: float) -> float:
    return bisect.bisect_left(ordenados, v) / max(1, len(ordenados))


def resumen(ruta, tolerancia: float = 0.10, min_partidas: int = 10) -> dict:
    bd = sqlite3.connect(ruta)
    dia_smurfs = int(dict(bd.execute("SELECT clave, valor FROM config"))["dia_smurfs"])

    # --- Calidad del emparejamiento ---
    filas = bd.execute("SELECT dia, prob_a_real, hay_smurf FROM verdad_partidas").fetchall()
    # Calibración de lo que predice el sistema: Brier contra el resultado observado
    predichas = bd.execute(
        """SELECT v.prob_a_sistema, p.gano FROM verdad_partidas v
           JOIN participantes p ON p.partida = v.partida AND p.equipo = 100
           GROUP BY v.partida""").fetchall()
    desb = lambda p: abs(p - 0.5) > 0.25  # noqa: E731
    despues = [f for f in filas if f[0] >= dia_smurfs]
    con = [f for f in despues if f[2]]
    sin = [f for f in despues if not f[2]]
    calidad = {
        "partidas": len(filas),
        "desbalance_medio": mean(abs(p - 0.5) for _, p, _ in filas),
        "frac_desbalanceadas": mean(desb(p) for _, p, _ in filas),
        "frac_desbalanceadas_con_smurf": mean(desb(p) for _, p, _ in con) if con else None,
        "frac_desbalanceadas_sin_smurf": mean(desb(p) for _, p, _ in sin) if sin else None,
        "partidas_con_smurf": len(con),
        "brier_sistema": mean((q - g) ** 2 for q, g in predichas),
    }

    # --- Calificación final contra habilidad real ---
    finales = dict(bd.execute(
        """SELECT c.cuenta, c.antes FROM calificaciones c
           JOIN (SELECT cuenta, max(partida) ultima FROM calificaciones GROUP BY cuenta) u
             ON c.cuenta = u.cuenta AND c.partida = u.ultima"""))
    n_partidas = dict(bd.execute("SELECT cuenta, count(*) FROM participantes GROUP BY cuenta"))
    verdad = {c: (h, s) for c, h, s in bd.execute(
        "SELECT cuenta, habilidad, secundaria FROM verdad_cuentas")}
    principales = [c for c, (h, s) in verdad.items()
                   if not s and n_partidas.get(c, 0) >= min_partidas and c in finales]
    precision = {
        "cuentas_evaluadas": len(principales),
        "spearman_principales": spearman([finales[c] for c in principales],
                                         [verdad[c][0] for c in principales]),
    }

    # --- Smurfs ---
    habilidades = sorted(h for h, _ in verdad.values())
    historia: dict[str, list[tuple[str, float]]] = {}
    for partida, cuenta, antes in bd.execute(
            """SELECT k.partida, k.cuenta, k.antes FROM calificaciones k
               JOIN verdad_cuentas v ON v.cuenta = k.cuenta WHERE v.secundaria = 1
               ORDER BY k.partida"""):
        historia.setdefault(cuenta, []).append((partida, antes))
    prob_real = {p: pr for p, _, pr in bd.execute("SELECT partida, dia, prob_a_real FROM verdad_partidas")}

    # Distribución de calificaciones de todas las cuentas por partida sería costosa;
    # se usa la distribución final de calificaciones como referencia de percentiles.
    calif_ordenadas = sorted(finales.values())
    hasta_ubicar, desbalance_previo, nunca = [], [], 0
    for cuenta, serie in historia.items():
        objetivo = _percentil(habilidades, verdad[cuenta][0])
        ubicada_en = None
        for i, (_, antes) in enumerate(serie):
            if _percentil(calif_ordenadas, antes) >= objetivo - tolerancia:
                ubicada_en = i
                break
        if ubicada_en is None:
            nunca += 1
            ubicada_en = len(serie)
        hasta_ubicar.append(ubicada_en)
        desbalance_previo.append(sum(desb(prob_real[p]) for p, _ in serie[:ubicada_en]))

    smurfs = {
        "secundarias_que_jugaron": len(historia),
        "partidas_hasta_ubicar_mediana": median(hasta_ubicar) if hasta_ubicar else None,
        "partidas_hasta_ubicar_media": mean(hasta_ubicar) if hasta_ubicar else None,
        "nunca_ubicadas": nunca,
        "desbalanceadas_antes_de_ubicar": sum(desbalance_previo),
    }
    bd.close()
    return {"calidad": calidad, "precision": precision, "smurfs": smurfs}


# --- Identidad ------------------------------------------------------------------


def auc(puntajes: list[float], etiquetas: list[bool]) -> float:
    """Área bajo la curva ROC (Mann-Whitney), con empates a la mitad."""
    pos = [s for s, e in zip(puntajes, etiquetas) if e]
    neg = [s for s, e in zip(puntajes, etiquetas) if not e]
    if not pos or not neg:
        return float("nan")
    rangos = _rangos(pos + neg)
    suma_pos = sum(rangos[: len(pos)]) + len(pos)  # rangos desde 1
    return (suma_pos - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def evaluar_identidad(ruta, resultado, umbral: float = 0.5) -> dict:
    """Compara la inferencia de identidad contra la verdad del simulador."""
    bd = sqlite3.connect(ruta)
    verdad = {c: (p, s) for c, p, s in bd.execute("SELECT cuenta, persona, secundaria FROM verdad_cuentas")}
    bd.close()
    principal_de = {}
    for c, (p, s) in verdad.items():
        if not s:
            principal_de[p] = c
    cuentas = [c for c in resultado.p_secundaria if c in verdad]
    es_sec = [bool(verdad[c][1]) for c in cuentas]
    marcadas = [c for c in cuentas if resultado.p_secundaria[c] >= umbral]
    vp = sum(verdad[c][1] for c in marcadas)
    total_sec = sum(es_sec)
    dueno_ok = sum(1 for c in marcadas if verdad[c][1]
                   and resultado.dueno_moda[c] == principal_de.get(verdad[c][0]))
    return {
        "auc_secundaria": auc([resultado.p_secundaria[c] for c in cuentas], es_sec),
        "secundarias_reales": total_sec,
        "marcadas": len(marcadas),
        "precision": vp / len(marcadas) if marcadas else None,
        "exhaustividad": vp / total_sec if total_sec else None,
        "dueno_correcto_entre_aciertos": dueno_ok / vp if vp else None,
    }
