"""Proyecto 1 — Scouting de jugadores de ERL.

Pregunta: ¿qué jugadores de ligas inferiores europeas rinden como los que acaban triunfando en LEC, y a
cuáles debería seguir un equipo de LEC?
"""
from __future__ import annotations

import json
import logging

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..common import plotting as P
from ..common.report import demo_banner, md_table, pdf_styles, pdf_table, render_html, to_json
from ..config import POSITION_LABELS, POSITIONS, Settings, get_settings
from . import metrics as M
from .styles import STYLE_WORDS, fit_styles, similar_players
from .validation import promotion_cases, validate

log = logging.getLogger(__name__)

DISPLAY_METRICS = ["csdiffat15", "golddiffat15", "xpdiffat15", "dpm", "damageshare", "kp", "deaths", "vspm",
                   "wcpm", "earnedgoldshare", "dtpm_share", "early_involvement", "cspm", "kda"]


def build(settings: Settings) -> dict:
    sc = settings["scouting"]
    min_games = int(sc["min_games"])
    coefs = M.league_coefficients(settings)
    games = M.load_player_games(settings)
    z = M.normalize(games, int(sc["min_group_games"]))
    seasons = M.player_seasons(z, settings, coefs)
    styles = fit_styles(seasons, sc["style_features"], min_games, settings.seed)
    seasons = seasons.merge(styles, on=["playerid", "year", "position", "level"], how="left")

    cases = promotion_cases(seasons, min_games)
    val = validate(cases, seasons, min_games, settings.seed)

    if not (seasons["level"] == "erl").any():
        raise RuntimeError("No hay partidas de ligas ERL en los datos cargados (revisa leagues.erl en "
                           "config/settings.yaml y los años de real_data.years).")
    # Temporada más reciente con muestra: Oracle's Elixir puede traer ya unas pocas partidas de la siguiente
    # (clasificatorias), y elegir esa dejaría el ranking casi vacío.
    erl_ok = seasons[(seasons["level"] == "erl") & (seasons["games"] >= min_games)]
    per_year = erl_ok.groupby("year")["playerid"].nunique()
    enough = per_year[per_year >= int(sc.get("min_candidates", 40))]
    year = int(enough.index.max() if len(enough) else seasons.loc[seasons["level"] == "erl", "year"].max())
    in_lec = set(seasons.loc[(seasons["level"] == "top") & (seasons["year"] == year), "playerid"])
    cand = seasons[(seasons["level"] == "erl") & (seasons["year"] == year) & (seasons["games"] >= min_games)
                   & ~seasons["playerid"].isin(in_lec)].copy()
    cand["score_pct"] = cand.groupby("position")["score"].rank(pct=True) * 100
    for m in DISPLAY_METRICS:
        sign = -1 if m == "deaths" else 1  # en muertes, percentil alto = muere poco
        cand[f"pct_{m}"] = (sign * cand[f"zs_{m}"]).groupby(cand["position"]).rank(pct=True) * 100
    refs = seasons[(seasons["level"] == "top") & (seasons["year"] == year) & (seasons["games"] >= min_games)]
    feat = [f"zs_{m}" for m in sc["style_features"]] + ["zs_csdiffat15", "zs_golddiffat15", "zs_dpm"]
    sim = similar_players(cand, refs, feat)

    # Lista corta: los mejores de cada rol con fiabilidad suficiente
    per_role = max(1, int(sc["shortlist_size"]) // len(POSITIONS))
    short = (cand[cand["reliability"] != "baja"].sort_values("score", ascending=False)
             .groupby("position").head(per_role).sort_values(["position", "score"], ascending=[True, False]))
    cand["shortlist"] = cand["playerid"].isin(short["playerid"])
    return {"seasons": seasons, "cand": cand, "short": short, "refs": refs, "sim": sim, "cases": cases,
            "validation": val, "coefs": coefs, "year": year}


def _reasons(row: pd.Series, weights: dict, sim: pd.DataFrame) -> str:
    contrib = sorted(((w * row[f"zs_{m}"], m) for m, w in weights.items()), reverse=True)[:2]
    parts = [f"{M.LABELS[m]} (pct. {row[f'pct_{m}']:.0f})" for _, m in contrib]
    s = sim[(sim["playerid"] == row["playerid"]) & (sim["rank"] == 1)]
    ref = f"; perfil parecido a {s['ref_playername'].iat[0]} ({s['ref_teamname'].iat[0]})" if len(s) else ""
    style = f"; estilo «{row['style']}»" if isinstance(row.get("style"), str) else ""
    return f"Destaca en {', '.join(parts)}{style}{ref}. n={int(row['games'])} partidas ({row['reliability']})."


# ---------------------------------------------------------------------------
# Figuras
# ---------------------------------------------------------------------------

def fig_ranking(cand: pd.DataFrame, top_n: int, path, demo: bool):
    fig, axes = plt.subplots(1, 5, figsize=(16, 4.2), sharex=True)
    for ax, pos in zip(axes, POSITIONS, strict=True):
        d = cand[cand["position"] == pos].nlargest(top_n, "score").iloc[::-1]
        ax.barh(d["playername"], d["score"], color=P.BLUE, height=0.6)
        for y, (v, lg, n) in enumerate(zip(d["score"], d["league"], d["games"], strict=True)):
            ax.text(v, y, f"  {lg} · n={n}", va="center", fontsize=8, color=P.TEXT_2)
        ax.set_title(POSITION_LABELS[pos])
        ax.grid(axis="y", visible=False)
        ax.set_xlabel("score ajustado (σ)")
    fig.suptitle(f"Top {top_n} de ERL por rol", x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.tight_layout()
    return P.save(fig, path, demo)


def fig_validation(cases: pd.DataFrame, val: dict, path, demo: bool):
    fig, ax = plt.subplots(figsize=(7, 5.2))
    ax.scatter(cases["pre_pct"], cases["lec_pct"], s=46, color=P.BLUE, edgecolor="white", linewidth=1.5, zorder=3)
    for _, r in cases.iterrows():
        ax.annotate(r["playername"], (r["pre_pct"], r["lec_pct"]), fontsize=7, color=P.TEXT_2,
                    xytext=(4, 3), textcoords="offset points")
    if len(cases) >= 2:
        b = np.polyfit(cases["pre_pct"], cases["lec_pct"], 1)
        xs = np.linspace(0, 100, 50)
        ax.plot(xs, np.polyval(b, xs), color=P.NEUTRAL, lw=1.5, ls="--")
    ax.axhline(50, color=P.GRID, lw=1)
    ax.set_xlim(0, 103)
    ax.set_ylim(0, 103)
    ax.set_xlabel("Percentil del score en su última temporada de ERL")
    ax.set_ylabel("Percentil de rendimiento en su primer año de LEC")
    s = val.get("score", {})
    ax.set_title(f"¿El score en ERL anticipaba el rendimiento en LEC?  ρ = {s.get('r', np.nan):.2f} "
                 f"[{s.get('lo', np.nan):.2f}, {s.get('hi', np.nan):.2f}], n = {val['n_cases']}", fontsize=11)
    return P.save(fig, path, demo)


def fig_styles(seasons: pd.DataFrame, features: list[str], path, demo: bool):
    d = seasons.dropna(subset=["style"])
    fig, axes = plt.subplots(5, 1, figsize=(10, 11.5), constrained_layout=True)
    from matplotlib.colors import LinearSegmentedColormap

    cmap = LinearSegmentedColormap.from_list("div", [P.DIV_NEG, P.DIV_MID, P.DIV_POS])
    for ax, pos in zip(axes, POSITIONS, strict=True):
        part = d[d["position"] == pos]
        cen = part.groupby("style")[[f"zs_{f}" for f in features]].mean()
        cnt = part.groupby("style").size()
        im = ax.imshow(cen.to_numpy(), cmap=cmap, vmin=-0.8, vmax=0.8, aspect="auto")
        ax.set_yticks(range(len(cen)), [f"{s} (n={cnt[s]})" for s in cen.index], fontsize=8)
        ax.set_xticks(range(len(features)), [M.LABELS[f] for f in features] if pos == POSITIONS[0] else [],
                      fontsize=8, rotation=20, ha="left")
        ax.xaxis.tick_top()
        ax.grid(False)
        ax.set_ylabel(POSITION_LABELS[pos], fontsize=10, fontweight="bold", color=P.TEXT)
        for i in range(cen.shape[0]):
            for j in range(cen.shape[1]):
                ax.text(j, i, f"{cen.iat[i, j]:+.2f}", ha="center", va="center", fontsize=7, color=P.TEXT)
    fig.colorbar(im, ax=axes, shrink=0.3, label="z medio (encogido)")
    fig.suptitle("Perfiles de estilo por rol (centroides de cada cluster)", x=0.01, ha="left", fontsize=13,
                 fontweight="bold")
    fig.get_layout_engine().set(h_pad=0.08)
    return P.save(fig, path, demo)


# ---------------------------------------------------------------------------
# Dashboard, Power BI y resúmenes
# ---------------------------------------------------------------------------

def write_dashboard(res: dict, settings: Settings, path):
    cand, refs, sim = res["cand"], res["refs"], res["sim"]
    weights = settings["scouting"]["weights"]
    players = []
    for _, r in cand.iterrows():
        s = sim[sim["playerid"] == r["playerid"]].sort_values("rank")
        players.append({
            "id": r["playerid"], "name": r["playername"], "team": r["teamname"], "league": r["league"],
            "position": r["position"], "year": int(r["year"]), "games": int(r["games"]),
            "reliability": r["reliability"], "score": r["score"], "score_pct": r["score_pct"],
            "winrate": r["winrate"], "style": r.get("style"), "shortlist": bool(r["shortlist"]),
            "pct": {m: r[f"pct_{m}"] for m in DISPLAY_METRICS},
            "raw": {m: r[f"raw_{m}"] for m in DISPLAY_METRICS},
            "similar": [{"name": a, "team": b, "sim": c} for a, b, c in
                        zip(s["ref_playername"], s["ref_teamname"], s["similarity"], strict=True)],
        })
    medians = {pos: {"erl": cand[cand["position"] == pos][[f"raw_{m}" for m in DISPLAY_METRICS]].median()
                     .rename(lambda c: c[4:]).to_dict(),
                     "lec": refs[refs["position"] == pos][[f"raw_{m}" for m in DISPLAY_METRICS]].median()
                     .rename(lambda c: c[4:]).to_dict()} for pos in POSITIONS}
    data = {"players": players, "metrics_by_role": {p: list(w) for p, w in weights.items()},
            "all_metrics": DISPLAY_METRICS, "labels": M.LABELS, "role_labels": POSITION_LABELS, "medians": medians}
    return render_html("scouting.html.j2", path, title="Scouting ERL — ficha de jugador",
                       subtitle=f"Temporada {res['year']} · jugadores de ligas regionales europeas con al menos "
                                f"{settings['scouting']['min_games']} partidas",
                       demo=settings.is_demo, data_json=to_json(data),
                       footer="Fuente: Oracle's Elixir (oracleselixir.com). Métricas normalizadas por liga y parche.")


def write_powerbi(res: dict, out):
    """Tablas planas listas para el modelo de Power BI (ver reports/scouting/powerbi/README.md)."""
    out.mkdir(parents=True, exist_ok=True)
    s = res["seasons"]
    keep = ["playerid", "playername", "teamname", "league", "level", "position", "year", "games", "winrate",
            "reliability", "composite", "league_coef", "score", "style"]
    s[keep].to_csv(out / "player_season.csv", index=False, lineterminator="\n")
    ids = ["playerid", "year", "position", "level"]
    long = s.melt(id_vars=ids, value_vars=[f"raw_{m}" for m in DISPLAY_METRICS],
                  var_name="metric", value_name="value")
    long["metric"] = long["metric"].str[4:]
    zl = s.melt(id_vars=ids, value_vars=[f"zs_{m}" for m in DISPLAY_METRICS],
                var_name="metric", value_name="z")
    zl["metric"] = zl["metric"].str[3:]
    long = long.merge(zl, on=ids + ["metric"])
    long["metric_label"] = long["metric"].map(M.LABELS)
    long.to_csv(out / "player_season_metrics.csv", index=False, lineterminator="\n")
    cols = ["playerid", "playername", "teamname", "league", "position", "games", "reliability", "score",
            "score_pct", "style", "shortlist"] + [f"pct_{m}" for m in DISPLAY_METRICS]
    res["cand"][cols].to_csv(out / "ranking_candidates.csv", index=False, lineterminator="\n")
    res["sim"].to_csv(out / "similar_lec_players.csv", index=False, lineterminator="\n")
    res["cases"].to_csv(out / "validation_cases.csv", index=False, lineterminator="\n")


def write_one_pager(res: dict, settings: Settings, out_md, out_pdf):
    short = res["short"].copy()
    weights = settings["scouting"]["weights"]
    short["por_que"] = [_reasons(r, weights[r["position"]], res["sim"]) for _, r in short.iterrows()]
    val = res["validation"]
    s = val.get("score", {})
    lines = [
        f"# Scouting ERL {res['year']}: {len(short)} jugadores a seguir",
        "",
        demo_banner(settings.is_demo),
        f"**Método en una línea:** métricas por rol normalizadas por liga y parche, encogidas hacia la media con "
        f"pocas partidas (mínimo {settings['scouting']['min_games']}) y ajustadas por el nivel de cada ERL "
        f"estimado en los cruces de EMEA Masters.",
        "",
        "| Jugador | Rol | Equipo (liga) | Score pct. | Por qué |",
        "|---|---|---|---|---|",
    ]
    for _, r in short.iterrows():
        lines.append(f"| **{r['playername']}** | {POSITION_LABELS[r['position']]} | {r['teamname']} ({r['league']}) | "
                     f"{r['score_pct']:.0f} | {r['por_que']} |")
    lines += [
        "",
        f"**Validación (indicativa):** en {val['n_cases']} jugadores que saltaron de ERL a LEC, el percentil del "
        f"score en su última ERL se correlaciona con su rendimiento en LEC con ρ = {s.get('r', float('nan')):.2f} "
        f"(IC95% {s.get('lo', float('nan')):.2f} a {s.get('hi', float('nan')):.2f}).",
        "",
        "**Recomendación:** seguir a estos jugadores en partidas oficiales y VOD durante el próximo split; priorizar "
        "a quienes tienen fiabilidad alta y un perfil parecido al de la plantilla actual. El score es un filtro "
        "para decidir a quién mirar, no un sustituto del VOD ni de entrevistas.",
        "",
        "**Limitaciones:** pocas partidas por jugador en algunas ligas; el ajuste entre ligas depende de pocos "
        "cruces internacionales; las métricas mezclan rendimiento individual y del equipo; no hay datos de "
        "comunicación, actitud ni scrims.",
    ]
    out_md.write_text("\n".join(lines), encoding="utf-8", newline="\n")

    # PDF de una página
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    st = pdf_styles()
    doc = SimpleDocTemplate(str(out_pdf), pagesize=landscape(A4), leftMargin=1.2 * cm, rightMargin=1.2 * cm,
                            topMargin=1 * cm, bottomMargin=0.9 * cm, title="Scouting ERL")
    story = [Paragraph(f"Scouting ERL {res['year']}: {len(short)} jugadores a seguir", st["title"])]
    if settings.is_demo:
        story.append(Paragraph("DATOS SINTÉTICOS DE DEMOSTRACIÓN — no describen jugadores reales.", st["warn"]))
    story.append(Paragraph(
        "Métricas por rol normalizadas por liga y parche, encogidas con pocas partidas y ajustadas por el nivel "
        "de cada liga. Percentil dentro del rol entre jugadores de ERL con muestra suficiente.", st["sub"]))
    story.append(Spacer(1, 6))
    data = [["Jugador", "Rol", "Equipo", "Liga", "Pct.", "Por qué"]]
    for _, r in short.iterrows():
        data.append([r["playername"], POSITION_LABELS[r["position"]], r["teamname"], r["league"],
                     f"{r['score_pct']:.0f}", Paragraph(r["por_que"], st["small"])])
    story.append(pdf_table(data, [3 * cm, 1.8 * cm, 4 * cm, 1.6 * cm, 1.1 * cm, 15.5 * cm], font_size=8))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        f"<b>Validación (indicativa):</b> {val['n_cases']} saltos ERL→LEC; ρ = {s.get('r', float('nan')):.2f} "
        f"(IC95% {s.get('lo', float('nan')):.2f} a {s.get('hi', float('nan')):.2f}) entre el percentil en ERL y el "
        "rendimiento el primer año en LEC.", st["body"]))
    story.append(Paragraph(
        "<b>Recomendación:</b> seguimiento en VOD y partidas oficiales durante el próximo split, empezando por los "
        "de fiabilidad alta. <b>Limitaciones:</b> muestras pequeñas, ajuste entre ligas con pocos cruces, métricas "
        "influidas por el equipo, sin datos de scrims ni actitud.", st["body"]))
    story.append(Spacer(1, 4))
    story.append(Paragraph("Fuente: Oracle's Elixir. Generado automáticamente por heretics.scouting.", st["small"]))
    doc.build(story)
    return short


def write_results(res: dict, settings: Settings, out, short: pd.DataFrame):
    val = res["validation"]

    def corr(d):
        return f"{d.get('r', float('nan')):.2f} [{d.get('lo', float('nan')):.2f}, {d.get('hi', float('nan')):.2f}]"

    cand = res["cand"]
    rel = cand["reliability"].value_counts()
    lines = [
        "# Resultados — Scouting de ERL", "",
        demo_banner(settings.is_demo),
        f"*Generado automáticamente por `python run_all.py` (modo `{settings.mode}`).*", "",
        "## Cobertura", "",
        f"- Temporada analizada: **{res['year']}**; candidatos de ERL con ≥ {settings['scouting']['min_games']} partidas: "
        f"**{len(cand)}** (fiabilidad alta: {rel.get('alta', 0)}, media: {rel.get('media', 0)}).",
        f"- Referentes de LEC con muestra suficiente: **{len(res['refs'])}**.", "",
        "## Ajuste por nivel de liga (cruces en EMEA Masters)", "",
        md_table(res["coefs"].rename(columns={"league": "Liga", "strength": "Fuerza (logit)",
                                              "n_cross_games": "Partidas cruzadas", "coef": "Coeficiente"})) if len(res["coefs"]) else
        "_No hay suficientes partidas entre ligas: no se aplica ajuste (coeficiente 1)._",
        "", "## Validación histórica", "",
        f"- Casos ERL → LEC: **{val['n_cases']}**",
        f"- Correlación de Spearman (score en ERL vs rendimiento en LEC): **{corr(val.get('score', {}))}**",
        f"- Atajo 1, KDA en ERL: {corr(val.get('baseline_kda', {}))}",
        f"- Atajo 2, winrate del equipo en ERL: {corr(val.get('baseline_winrate', {}))}",
        f"- De los que estaban en la mitad alta del score, rindieron por encima de la mediana de LEC: "
        f"**{val.get('hit_rate_top_half', float('nan')):.0%}** (mitad baja: {val.get('hit_rate_bottom_half', float('nan')):.0%})",
        f"- AUC del score para distinguir a quien ascendió del resto de ERL ese año: "
        f"{val.get('auc_score_vs_promotion', float('nan')):.2f}",
        "", "![Validación](fig_validacion.png)", "",
        "## Lista corta", "", md_table(short[["playername", "position", "teamname", "league", "games", "score_pct"]]
                                       .rename(columns={"playername": "Jugador", "position": "Rol", "teamname": "Equipo",
                                                        "league": "Liga", "games": "n", "score_pct": "Score pct."}), 0),
        "", "![Ranking](fig_ranking.png)", "", "![Estilos](fig_perfiles_estilo.png)", "",
        "Ficha interactiva: [dashboard.html](dashboard.html) · Resumen de una página: "
        "[resumen_una_pagina.pdf](resumen_una_pagina.pdf) · Tablas para Power BI: [powerbi/](powerbi/)",
    ]
    (out / "RESULTADOS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run(settings: Settings | None = None) -> dict:
    settings = settings or get_settings()
    out = settings.reports_dir("scouting")
    res = build(settings)
    demo = settings.is_demo
    fig_ranking(res["cand"], int(settings["scouting"]["top_n_per_role"]), out / "fig_ranking.png", demo)
    fig_validation(res["cases"], res["validation"], out / "fig_validacion.png", demo)
    fig_styles(res["seasons"], settings["scouting"]["style_features"], out / "fig_perfiles_estilo.png", demo)
    write_dashboard(res, settings, out / "dashboard.html")
    write_powerbi(res, out / "powerbi")
    short = write_one_pager(res, settings, out / "resumen_una_pagina.md", out / "resumen_una_pagina.pdf")
    res["cand"].sort_values(["position", "score"], ascending=[True, False]).to_csv(out / "ranking_erl.csv", index=False, lineterminator="\n")
    (out / "validacion.json").write_text(json.dumps(res["validation"], indent=2), encoding="utf-8", newline="\n")
    write_results(res, settings, out, short)
    log.info("Scouting: %s candidatos, %s en lista corta, validación n=%s", len(res["cand"]), len(short),
             res["validation"]["n_cases"])
    return {"candidates": len(res["cand"]), "shortlist": short["playername"].tolist(),
            "validation": res["validation"]}


__all__ = ["run", "build", "STYLE_WORDS"]
