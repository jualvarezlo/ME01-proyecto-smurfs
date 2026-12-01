#!/usr/bin/env python3
"""Simula una escalera clasificatoria con smurfs y mide al sistema de calificación.

    python3 simular.py                              # 1000 personas, 40 días, Elo
    python3 simular.py --sistema elo-k64            # Elo con partidas provisionales
    python3 simular.py --personas 300 --dias 20 --semilla 3 --salida datos/prueba.db
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from smurfs.calificacion import Elo
from smurfs.metricas import resumen
from smurfs.mundo import Config
from smurfs.simulador import simular

SISTEMAS = {
    "elo": lambda: Elo(k=32),
    "elo-k64": lambda: Elo(k=32, k_provisional=64),
}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sistema", choices=sorted(SISTEMAS), default="elo")
    p.add_argument("--personas", type=int, default=Config.personas)
    p.add_argument("--dias", type=int, default=Config.dias)
    p.add_argument("--dia-smurfs", type=int, default=Config.dia_smurfs)
    p.add_argument("--frac-smurfs", type=float, default=Config.frac_smurfs)
    p.add_argument("--semilla", type=int, default=Config.semilla)
    p.add_argument("--salida", type=Path, help="base SQLite de salida (por defecto datos/sim-<sistema>-s<semilla>.db)")
    a = p.parse_args()

    config = Config(semilla=a.semilla, personas=a.personas, dias=a.dias,
                    dia_smurfs=a.dia_smurfs, frac_smurfs=a.frac_smurfs)
    salida = a.salida or Path("datos") / f"sim-{a.sistema}-s{a.semilla}.db"
    t0 = time.time()
    print(f"Simulando {config.personas} personas, {config.dias} días, sistema {a.sistema}…")
    simular(config, SISTEMAS[a.sistema](), salida)
    print(f"Listo en {time.time() - t0:.1f} s → {salida}\n")
    print(json.dumps(resumen(salida), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
