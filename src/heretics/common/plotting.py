"""Estilo común de gráficos (matplotlib) para que los cuatro proyectos se vean como un sistema.

Paleta categórica en orden fijo (validada para daltonismo en pares adyacentes; las tres primeras
también en todos los pares), divergente azul <-> rojo con gris neutro, ejes y rejilla discretos.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

if "ipykernel" not in sys.modules:  # en Jupyter se deja el backend inline para ver las figuras
    matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
BLUE, ORANGE, AQUA = SERIES[0], SERIES[1], SERIES[2]
NEUTRAL = "#9c9c9c"
GRID = "#e6e6e6"
TEXT = "#191919"
TEXT_2 = "#666666"
DIV_NEG, DIV_MID, DIV_POS = "#ec4647", "#efefef", "#257de0"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


def apply_style() -> None:
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight",
        "font.size": 10, "font.family": "DejaVu Sans",
        "axes.edgecolor": GRID, "axes.labelcolor": TEXT_2, "axes.titlecolor": TEXT,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8,
        "axes.prop_cycle": matplotlib.cycler(color=SERIES),
        "xtick.color": TEXT_2, "ytick.color": TEXT_2, "xtick.major.size": 0, "ytick.major.size": 0,
        "legend.frameon": False, "lines.linewidth": 2.0, "lines.markersize": 6,
        "text.color": TEXT,
    })


def stamp(fig, demo: bool, source: str = "Fuente: Oracle's Elixir") -> None:
    """Pie de figura con la fuente y, en modo demo, aviso de datos sintéticos (viaja con la imagen)."""
    txt = "DATOS SINTÉTICOS DE DEMOSTRACIÓN — no son resultados reales" if demo else source
    fig.text(0.01, -0.02, txt, fontsize=8, color=ORANGE if demo else TEXT_2, ha="left", va="top")


def save(fig, path: Path, demo: bool, source: str = "Fuente: Oracle's Elixir") -> Path:
    stamp(fig, demo, source)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, metadata={"Software": None})  # sin metadatos variables: misma figura, mismo fichero
    plt.close(fig)
    return path


apply_style()
