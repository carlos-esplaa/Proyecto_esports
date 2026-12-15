"""Ejecuta todo el portfolio con un solo comando, sin instalar el paquete.

    python run_all.py                 # modo demo: genera datos sintéticos y corre los 4 proyectos (~5 min)
    python run_all.py --mode real     # con los CSV reales de Oracle's Elixir (data/raw/oracles_elixir/)
    python run_all.py --force         # regenera y recarga los datos desde cero
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from heretics.cli import main  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:]
    mode = []
    if "--mode" in args:
        i = args.index("--mode")
        mode = args[i:i + 2]
        del args[i:i + 2]
    raise SystemExit(main(mode + ["all"] + args))
