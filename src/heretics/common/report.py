"""Salidas compartidas: tablas Markdown, dashboards HTML (Jinja + Plotly) y PDF (ReportLab)."""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
_env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))


def fmt(v, nd: int = 2) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "–"
    if isinstance(v, (int, np.integer)):
        return f"{int(v)}"
    if isinstance(v, (float, np.floating)):
        return f"{v:,.{nd}f}".replace(",", " ")
    return str(v)


def md_table(df: pd.DataFrame, nd: int = 2) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for row in df.itertuples(index=False):  # itertuples conserva el tipo de cada columna (iterrows lo convierte a float)
        lines.append("| " + " | ".join(fmt(v, nd) for v in row) + " |")
    return "\n".join(lines)


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, (pd.Timestamp, date)):
        return o.isoformat()[:10]
    return str(o)


def to_json(obj) -> str:
    def clean(x):
        if isinstance(x, float) and math.isnan(x):
            return None
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items()}
        if isinstance(x, list):
            return [clean(v) for v in x]
        return x

    if isinstance(obj, pd.DataFrame):
        obj = obj.replace({np.nan: None}).to_dict(orient="records")
    return json.dumps(clean(obj), default=_json_default, ensure_ascii=False).replace("</", "<\\/")


def render_html(template: str, out: Path, **ctx) -> Path:
    html = _env.get_template(template).render(**ctx)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8", newline="\n")
    return out


def demo_banner(demo: bool) -> str:
    return ("> ⚠️ **Datos sintéticos de demostración.** Estas cifras salen del generador del repositorio y sirven "
            "para comprobar que el pipeline funciona de principio a fin; no describen jugadores ni equipos "
            "reales. Para resultados reales: `python run_all.py --mode real`.\n" if demo else "")


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def pdf_styles():
    from reportlab import rl_config
    from reportlab.lib import colors

    rl_config.invariant = 1  # PDF sin fecha de creación: misma entrada, mismo fichero
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

    ss = getSampleStyleSheet()
    ink = colors.HexColor("#191919")
    ink2 = colors.HexColor("#666666")
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontSize=17, leading=20, alignment=0, textColor=ink,
                                spaceAfter=2),
        "sub": ParagraphStyle("s", parent=ss["Normal"], fontSize=8.5, leading=11, textColor=ink2),
        "h": ParagraphStyle("h", parent=ss["Heading3"], fontSize=10.5, leading=13, textColor=ink, spaceBefore=4,
                            spaceAfter=2),
        "body": ParagraphStyle("b", parent=ss["Normal"], fontSize=8.5, leading=11, textColor=ink),
        "small": ParagraphStyle("sm", parent=ss["Normal"], fontSize=7, leading=9, textColor=ink2),
        "warn": ParagraphStyle("w", parent=ss["Normal"], fontSize=7.5, leading=9.5,
                               textColor=colors.HexColor("#b4501c")),
    }


def pdf_table(data: list[list], col_widths, font_size: float = 7.5, header_bg: str = "#eef3fb"):
    from reportlab.lib import colors
    from reportlab.platypus import Table, TableStyle

    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", font_size),
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", font_size),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_bg)),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#191919")),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#c9d6ea")),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#e6e6e6")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t
