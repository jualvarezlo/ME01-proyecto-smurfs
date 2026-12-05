#!/usr/bin/env python3
"""Simula una escalera clasificatoria con smurfs y mide al sistema de calificación.

    python3 simular.py                              # 1000 personas, 40 días, Elo
    python3 simular.py --sistema elo-k64            # Elo con partidas provisionales
    python3 simular.py --personas 300 --dias 20 --semilla 3 --salida datos/prueba.db
    python3 simular.py --sistema bayes+est --peso-habilidad 0.15  # estadísticas tan débiles como las reales
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from dataclasses import fields, replace

from smurfs.bayes import Bayesiano, calibrar_bd
from smurfs.calificacion import Elo
from smurfs.estadisticas import Calibracion
from smurfs.identidad import BayesianoConIdentidad
from smurfs.metricas import resumen
from smurfs.mundo import Config
from smurfs.simulador import simular


# Parámetros que no cambian el mundo de calibración (no tiene smurfs) o que se reemplazan en él.
_SIN_EFECTO_EN_CALIBRACION = {"semilla", "frac_smurfs", "inclinacion_smurf", "dia_smurfs",
                              "prob_jugar_smurf", "prob_disfraz_smurf", "nivel_smurf"}


def _sufijo_calibracion(config: Config) -> str:
    """Sufijo del archivo de calibración: vacío con los valores por defecto, para que una
    calibración guardada no se reutilice en un mundo con otros parámetros."""
    base = Config()
    sufijo = "" if config.peso_habilidad == base.peso_habilidad else f"-p{config.peso_habilidad:g}"
    otros = [(f.name, getattr(config, f.name)) for f in fields(Config)
             if f.name not in _SIN_EFECTO_EN_CALIBRACION | {"peso_habilidad"}
             and getattr(config, f.name) != getattr(base, f.name)]
    if otros:
        sufijo += "-" + hashlib.sha1(repr(otros).encode()).hexdigest()[:8]
    return sufijo


def calibracion_sim(config: Config) -> Calibracion:
    """Calibra el modelo de duelos en un mundo APARTE (otra semilla, sin smurfs), para no
    ajustar y evaluar con los mismos datos. Se guarda en datos/ y se reutiliza."""
    sufijo = _sufijo_calibracion(config)
    ruta = Path("datos") / f"calibracion-sim-s{config.semilla}{sufijo}.json"
    if ruta.exists():
        return Calibracion.cargar(ruta)
    print("Calibrando el modelo de duelos en un mundo aparte…")
    otro = replace(config, semilla=config.semilla + 1000, frac_smurfs=0.0)
    bd = simular(otro, Bayesiano(beta=config.beta), Path("datos") / f"calibracion-sim-s{config.semilla}{sufijo}.db",
                 progreso=False)
    cal = calibrar_bd(bd, beta=config.beta)
    cal.guardar(ruta)
    return cal


SISTEMAS = {
    "elo": lambda c: Elo(k=32),
    "elo-k64": lambda c: Elo(k=32, k_provisional=64),
    "bayes": lambda c: Bayesiano(c.mu, c.sigma, c.beta),
    "bayes+est": lambda c: Bayesiano(c.mu, c.sigma, c.beta, calibracion=calibracion_sim(c)),
    "bayes+id": lambda c: BayesianoConIdentidad(Bayesiano(c.mu, c.sigma, c.beta), desde_dia=c.dia_smurfs),
    "bayes+est+id": lambda c: BayesianoConIdentidad(
        Bayesiano(c.mu, c.sigma, c.beta, calibracion=calibracion_sim(c)), desde_dia=c.dia_smurfs),
}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sistema", choices=sorted(SISTEMAS), default="elo")
    p.add_argument("--personas", type=int, default=Config.personas)
    p.add_argument("--dias", type=int, default=Config.dias)
    p.add_argument("--dia-smurfs", type=int, default=Config.dia_smurfs)
    p.add_argument("--frac-smurfs", type=float, default=Config.frac_smurfs)
    p.add_argument("--semilla", type=int, default=Config.semilla)
    p.add_argument("--peso-habilidad", type=float, default=Config.peso_habilidad,
                   help="peso de la habilidad en las estadísticas (1; 0.15 imita los datos reales)")
    p.add_argument("--salida", type=Path, help="base SQLite de salida (por defecto datos/sim-<sistema>-s<semilla>.db)")
    a = p.parse_args()

    config = Config(semilla=a.semilla, personas=a.personas, dias=a.dias,
                    dia_smurfs=a.dia_smurfs, frac_smurfs=a.frac_smurfs, peso_habilidad=a.peso_habilidad)
    salida = a.salida or Path("datos") / f"sim-{a.sistema}-s{a.semilla}.db"
    t0 = time.time()
    print(f"Simulando {config.personas} personas, {config.dias} días, sistema {a.sistema}…")
    simular(config, SISTEMAS[a.sistema](config), salida)
    print(f"Listo en {time.time() - t0:.1f} s → {salida}\n")
    print(json.dumps(resumen(salida), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
