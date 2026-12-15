"""Web estática del portfolio (GitHub Pages): portada con las cifras clave y todas las salidas navegables.

    python -m heretics site            # usa los resultados del modo activo
    python -m heretics --mode real site

Copia reports/ (o reports_real/) a site/, convierte cada .md en .html y genera index.html. Las cifras de la
portada se leen de los ficheros que producen los proyectos: si cambian los datos, cambia la portada.
"""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import markdown
import pandas as pd

from . import db
from .common.report import _env
from .config import ROOT, Settings

SITE_DIR = ROOT / "site"
REPO_URL = "https://github.com/carlos-esplaa/Proyecto_esports"
PROJECTS = ["base_comun", "scouting", "rival", "draft", "winprob"]


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def _num(x: float, nd: int = 2) -> str:
    return f"{x:.{nd}f}".replace(".", ",")


def _read_csv(path: Path) -> pd.DataFrame | None:
    return pd.read_csv(path) if path.exists() else None


def _md_to_html(md_text: str) -> str:
    html = markdown.markdown(md_text, extensions=["tables", "fenced_code", "sane_lists"])
    # Enlaces entre documentos: x.md -> x.html (también con ancla)
    return re.sub(r'href="([^":]+?)\.md(#[^"]*)?"', lambda m: f'href="{m.group(1)}.html{m.group(2) or ""}"', html)


# ---------------------------------------------------------------------------
# Cifras clave de cada proyecto (todas se leen de las salidas)
# ---------------------------------------------------------------------------

def scouting_card(d: Path) -> dict | None:
    val_path, rank = d / "validacion.json", _read_csv(d / "ranking_erl.csv")
    if not val_path.exists() or rank is None:
        return None
    val = json.loads(val_path.read_text(encoding="utf-8"))
    s = val.get("score") or {}
    short = rank[rank["shortlist"].astype(str) == "True"].sort_values("score_pct", ascending=False)
    kpis = [{"v": str(len(rank)), "l": "candidatos de ERL evaluados"}]
    if s.get("r") is not None:
        small = " · muestra muy pequeña, solo orientativo" if val.get("n_cases", 0) < 15 else ""
        kpis.append({"v": f"ρ = {_num(s['r'])}", "l": f"score ERL vs rendimiento en LEC (n={val.get('n_cases', 0)}; "
                                                         f"IC 95% {_num(s['lo'])} a {_num(s['hi'])}){small}"})
    if val.get("hit_rate_top_half") is not None:
        kpis.append({"v": _pct(val["hit_rate_top_half"]),
                     "l": f"de la mitad alta rindió bien en LEC (mitad baja: {_pct(val['hit_rate_bottom_half'])})"})
    names = ", ".join(f"{r.playername} ({r.position})" for r in short.head(5).itertuples())
    return {
        "key": "scouting", "n": 1, "title": "Scouting de ERL",
        "question": "¿Qué jugadores de las ligas regionales europeas rinden como los que luego funcionan en LEC?",
        "kpis": kpis, "img": "scouting/fig_validacion.png",
        "highlight": f"Lista corta: {names}…" if names else "",
        "links": [("Resumen de una página (PDF)", "scouting/resumen_una_pagina.pdf"),
                  ("Ficha de jugador", "scouting/dashboard.html"), ("Resultados y validación", "scouting/RESULTADOS.html"),
                  ("Método y limitaciones", f"{REPO_URL}/blob/main/docs/1_scouting.md")],
    }


def rival_card(d: Path) -> dict | None:
    bt = _read_csv(d / "backtest_resumen.csv")
    pdfs = sorted((d / "informes").glob("*.pdf")) if (d / "informes").exists() else []
    if bt is None and not pdfs:
        return None
    kpis = [{"v": str(len(pdfs)), "l": "informes de rival generados"}]
    if bt is not None and len(bt):
        better = ((bt["mejor_es"] == "más alto") & (bt["informe"] > bt["referencia_liga"])) | (
            (bt["mejor_es"] == "más bajo") & (bt["informe"] < bt["referencia_liga"]))
        kpis.append({"v": f"{int(better.sum())} de {len(bt)}",
                     "l": "patrones en que el informe acierta más que la media de la liga"})
        kpis.append({"v": str(int(bt["equipo-semanas"].max())), "l": "equipo-semanas en el backtest"})
    return {
        "key": "rival", "n": 2, "title": "Informe de rival automatizado",
        "question": "¿Qué necesita saber un entrenador del próximo rival en una página, generada sola cada semana?",
        "kpis": kpis, "img": "rival/fig_backtest.png", "highlight": "",
        "links": [("Informe de ejemplo (PDF)", "rival/informe_ejemplo.pdf"), ("Dashboard", "rival/dashboard.html"),
                  ("Backtest y caso real", "rival/RESULTADOS.html"),
                  ("Método y limitaciones", f"{REPO_URL}/blob/main/docs/2_informe_rival.md")],
        "files": [(p.stem.replace("_", " ").title(), f"rival/informes/{p.name}") for p in pdfs],
    }


def draft_card(d: Path) -> dict | None:
    st, ev = _read_csv(d / "campeones_meta_actual.csv"), _read_csv(d / "modelo_walk_forward.csv")
    if st is None:
        return None
    kpis = [{"v": str(int(st["n_games"].max())), "l": "partidas en la ventana de parches actual"},
            {"v": str(int(st["reliable"].sum())), "l": "campeones con muestra suficiente"}]
    if ev is not None and len(ev):
        w = ev.assign(w=ev["log_loss"] * ev["n"]).groupby("model")[["w", "n"]].sum()
        ll = w["w"] / w["n"]  # media ponderada por partidas, igual que en RESULTADOS.md
        if {"Campeones + Elo + lado", "Solo Elo + lado"} <= set(ll.index):
            gain = ll["Solo Elo + lado"] - ll["Campeones + Elo + lado"]
            kpis.append({"v": "sí" if gain >= 0.002 else ("apenas" if gain > -0.002 else "no"),
                         "l": "¿el draft mejora al Elo en parches no vistos? (log loss "
                              f"{_num(ll['Campeones + Elo + lado'], 3)} vs {_num(ll['Solo Elo + lado'], 3)})"})
    from .draft.analysis import classify

    over_df, under_df = classify(st.assign(reliable=st["reliable"].astype(bool)), k=3)
    over, under = over_df["champion"].tolist(), under_df["champion"].tolist()
    return {
        "key": "draft", "n": 3, "title": "Análisis de draft",
        "question": "¿Qué picks funcionan de verdad y cuáles parecen buenos solo porque los eligen los mejores equipos?",
        "kpis": kpis, "img": "draft/fig_bruto_vs_ajustado.png",
        "highlight": " ".join(t for t in (
            f"Sobrevalorados (su winrate se explica por quien los elige): {', '.join(over)}." if over else "",
            f"Infravalorados: {', '.join(under)}." if under else "") if t),
        "links": [("Resumen para el staff", "draft/resumen_draft.html"), ("Dashboard", "draft/dashboard.html"),
                  ("Resultados", "draft/RESULTADOS.html"),
                  ("Método y limitaciones", f"{REPO_URL}/blob/main/docs/3_draft.md")],
    }


def winprob_card(d: Path) -> dict | None:
    ev, gold = _read_csv(d / "evaluacion_competitivo.csv"), _read_csv(d / "valor_oro.csv")
    if ev is None:
        return None
    allm = ev[ev["minute"].astype(str) == "todas"].sort_values("brier")
    kpis = []
    if gold is not None:
        g = gold[(gold["minuto"] == 15) & (gold["ventaja_oro"] == 2000)]
        if len(g):
            kpis.append({"v": _pct(g["p_victoria"].iloc[0]), "l": "probabilidad de ganar con +2.000 de oro al minuto 15"})
    if len(allm):
        best = allm.iloc[0]
        kpis.append({"v": _num(best["auc"]), "l": f"AUC en partidas posteriores al entrenamiento ({best['model']})"})
        kpis.append({"v": _num(best["ece"], 3), "l": "error de calibración (0 = perfecto)"})
    return {
        "key": "winprob", "n": 4, "title": "Probabilidad de victoria",
        "question": "¿Cuánto vale una ventaja de oro, un dragón o un barón según el minuto, y cuándo se decide una partida?",
        "kpis": kpis, "img": "winprob/fig_partidas.png", "highlight": "",
        "links": [("¿Qué minuto decide una partida?", "winprob/que_minuto_decide.html"),
                  ("Resultados y calibración", "winprob/RESULTADOS.html"),
                  ("Método y limitaciones", f"{REPO_URL}/blob/main/docs/4_probabilidad_victoria.md")],
    }


# ---------------------------------------------------------------------------
# Construcción
# ---------------------------------------------------------------------------

def _data_info(settings: Settings) -> dict:
    try:
        info = db.read_sql("SELECT MIN(date) AS first, MAX(date) AS last, COUNT(*) AS games FROM fact_game")
        r = info.iloc[0]
        leagues = db.read_sql("SELECT COUNT(DISTINCT league) AS n FROM fact_game").iloc[0]["n"]
        return {"first": str(r["first"])[:10], "last": str(r["last"])[:10], "games": int(r["games"]),
                "leagues": int(leagues)}
    except Exception:  # sin base de datos: la web se construye igual, sin la línea de cobertura
        return {}


def build(settings: Settings, out: Path = SITE_DIR, stamp: str | None = None) -> Path:
    src = settings.reports_root
    if not src.exists():
        raise FileNotFoundError(f"No hay resultados en {src}: ejecuta antes python run_all.py")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    pages = 0
    for project in PROJECTS:
        if (src / project).exists():
            shutil.copytree(src / project, out / project)
    for md in sorted(out.rglob("*.md")):
        title = next((ln.lstrip("# ").strip() for ln in md.read_text(encoding="utf-8").splitlines()
                      if ln.startswith("#")), md.stem)
        body = _md_to_html(md.read_text(encoding="utf-8"))
        depth = len(md.relative_to(out).parts) - 1
        html = _env.get_template("site_page.html.j2").render(title=title, body=body, home="../" * depth + "index.html",
                                                             demo=settings.is_demo, repo=REPO_URL)
        md.with_suffix(".html").write_text(html, encoding="utf-8", newline="\n")
        md.unlink()
        pages += 1

    cards = [c for c in (f(src / k) for f, k in ((scouting_card, "scouting"), (rival_card, "rival"),
                                                   (draft_card, "draft"), (winprob_card, "winprob"))) if c]
    stamp = stamp or datetime.now(timezone.utc).strftime("%d/%m/%Y")
    html = _env.get_template("site_index.html.j2").render(
        title="Portfolio de análisis de LoL competitivo", cards=cards, demo=settings.is_demo, data=_data_info(settings), built=stamp, repo=REPO_URL)
    (out / "index.html").write_text(html, encoding="utf-8", newline="\n")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return out


def run(settings: Settings, out: Path = SITE_DIR) -> dict:
    path = build(settings, out)
    return {"site": str(path), "mode": settings.mode}
