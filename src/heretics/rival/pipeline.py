"""Proyecto 2 — Informe de rival automatizado.

Pregunta: ¿qué necesita saber un entrenador sobre el próximo rival en una sola página, y puede generarse
solo cada semana?

Uso:
    python -m heretics rival                       # todos los rivales de la liga objetivo + backtest
    python -m heretics rival --team "G2 Esports" --until 2026-07-01 --since 2026-03-01
"""
from __future__ import annotations

import logging
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..common import plotting as P
from ..common.report import demo_banner, md_table, render_html, to_json
from ..config import POSITION_LABELS, Settings, get_settings
from . import backtest as B
from . import metrics as M
from .report import build_profile, profile_json, render_pdf


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def rivals_of_league(data: M.Data, league: str, focus: str | None) -> list[str]:
    g = data.games[data.games["league"] == league]
    last_year = g["year"].max()
    g = g[g["year"] == last_year]
    teams = sorted(set(g["blue_teamid"]) | set(g["red_teamid"]))
    if focus:
        try:
            teams = [t for t in teams if t != M.find_team(data, focus)]
        except ValueError:
            pass
    return teams


def generate_one(data: M.Data, settings: Settings, team: str, until=None, since=None, out_dir=None):
    out_dir = out_dir or settings.reports_dir("rival") / "informes"
    prof = build_profile(data, team, settings, until=until, since=since)
    path = out_dir / f"{slug(prof['team'])}.pdf"
    render_pdf(prof, path, settings.is_demo)
    return prof, path


def fig_backtest(summary: pd.DataFrame, path, demo: bool):
    fig, axes = plt.subplots(1, len(summary), figsize=(15, 3.6))
    for ax, (_, r) in zip(axes, summary.iterrows(), strict=True):
        vals = [r["informe"], r["referencia_liga"]]
        ax.bar(["Informe", "Liga"], vals, color=[P.BLUE, P.NEUTRAL], width=0.55)
        for i, v in enumerate(vals):
            ax.text(i, v, f"{v:.2f}", ha="center", va="bottom", fontsize=9)
        import textwrap

        ax.set_title(textwrap.fill(r["patrón"], 24) + f"\n({r['mejor_es']} es mejor)", fontsize=9, loc="center")
        ax.grid(axis="x", visible=False)
        ax.set_ylim(0, max(vals) * 1.25)
    fig.suptitle("Backtest: el informe frente a la media de la liga, semana a semana", x=0.01, ha="left",
                 fontsize=12, fontweight="bold")
    fig.tight_layout()
    return P.save(fig, path, demo)


def case_study(data: M.Data, settings: Settings, league: str, out) -> dict:
    """Caso real: informe de un rival generado antes de su última jornada y comparación con lo ocurrido."""
    g = data.games[(data.games["league"] == league) & (data.games["playoffs"] == 0)]
    g = g[g["year"] == g["year"].max()].copy()
    g["week"] = g["date"].dt.to_period("W-SUN")
    # La última semana de liga regular en la que el equipo con más Elo jugó al menos 2 partidas
    tg = data.teams[data.teams["gameid"].isin(g["gameid"])].merge(g[["gameid", "week"]], on="gameid")
    best = tg.sort_values("date").groupby("teamid")["elo_pre"].last().idxmax()
    per_week = tg[tg["teamid"] == best].groupby("week").size()
    last_week = per_week[per_week >= 2].index.max() if (per_week >= 2).any() else per_week.index.max()
    wk_games = g[g["week"] == last_week]
    teamid = best
    cut = last_week.start_time
    prof = build_profile(data, teamid, settings, until=cut)
    pdf = out / "caso_real_informe_previo.pdf"
    render_pdf(prof, pdf, settings.is_demo,
               extra_note=f"Generado con datos hasta el {cut:%d/%m/%Y} (antes de la jornada analizada).")
    obs = data.teams[(data.teams["teamid"] == teamid) & data.teams["gameid"].isin(wk_games["gameid"])]
    od = data.draft[data.draft["gameid"].isin(obs["gameid"])]
    st = prof["stats"]
    top_picks = {pos: list(prof["draft"]["by_role"][pos]["champion"].head(3)) for pos in POSITION_LABELS}
    rows = [
        ("Primer dragón", f"{st['first_dragon']:.0%} de sus partidas", f"{obs['firstdragon'].mean():.0%} ({int(obs['firstdragon'].sum())}/{len(obs)})"),
        ("Por delante a los 15", f"{st['ahead15']:.0%}", f"{(obs['golddiffat15'] > 0).mean():.0%}"),
        ("Duración media", f"{st['len_all']:.1f} min", f"{obs['gamelength'].mean() / 60:.1f} min"),
        ("Winrate", f"{st['winrate']:.0%}", f"{obs['result'].mean():.0%} ({int(obs['result'].sum())}-{int(len(obs) - obs['result'].sum())})"),
    ]
    picks = od[(od["teamid"] == teamid) & (od["action"] == "pick")]
    hits = [f"{c} ({POSITION_LABELS.get(p, p)}){' ✓' if c in top_picks.get(p, []) else ''}"
            for c, p in zip(picks["champion"], picks["position"], strict=True)]
    bans = od[(od["teamid"] != teamid) & (od["action"] == "ban")]["champion"]
    rep_bans = list(prof["draft"]["bans_vs"].head(5).index)
    md = [f"# Caso real: {prof['team']} antes de la semana {last_week}", "", demo_banner(settings.is_demo),
          f"Informe generado con datos **hasta el {cut:%d/%m/%Y}** ([PDF](caso_real_informe_previo.pdf)); "
          f"después se comparó con sus {len(obs)} partidas de esa semana.", "",
          "| Patrón | Lo que decía el informe | Lo que pasó |", "|---|---|---|"]
    md += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    md += ["", f"**Picks de esa semana** (✓ = estaba en su top-3 del rol según el informe): {', '.join(hits)}.",
           f"Acierto: {np.mean([h.endswith('✓') for h in hits]):.0%} de los picks.", "",
           f"**Bans que recibió:** {', '.join(bans)}. En el top-5 «le banean» del informe ({', '.join(rep_bans)}): "
           f"{bans.isin(rep_bans).mean():.0%}.", "",
           "Lectura: con pocas partidas por semana un caso aislado no valida nada; la validación seria es el "
           "backtest de todas las semanas (RESULTADOS.md)."]
    (out / "caso_real.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    return {"team": prof["team"], "week": str(last_week), "n_obs": len(obs)}


def run(settings: Settings | None = None, team: str | None = None, until=None, since=None,
        skip_backtest: bool = False) -> dict:
    settings = settings or get_settings()
    out = settings.reports_dir("rival")
    data = M.load(settings)
    league = settings.top_leagues[0]
    if league not in set(data.games["league"]):
        league = data.games["league"].value_counts().index[0]
    if team:
        prof, path = generate_one(data, settings, team, until, since)
        logging.getLogger(__name__).info("Informe generado: %s", path)
        return {"team": prof["team"], "pdf": str(path), "n": prof["stats"]["n"]}

    teams = rivals_of_league(data, league, settings["rival"].get("focus_team"))
    profiles = []
    for t in teams:
        prof, _ = generate_one(data, settings, t, until, since)
        profiles.append(prof)
    # Informe de ejemplo: el rival más fuerte por Elo
    elo_last = data.teams[data.teams["teamid"].isin(teams)].sort_values("date").groupby("teamid")["elo_pre"].last()
    best = elo_last.idxmax()
    ex = next(p for p in profiles if p["teamid"] == best)
    render_pdf(ex, out / "informe_ejemplo.pdf", settings.is_demo)
    render_html("rival.html.j2", out / "dashboard.html", title="Informe de rival", demo=settings.is_demo,
                subtitle=f"{league} · últimos {settings['rival']['last_patches']} parches · plantilla actual",
                data_json=to_json({"teams": [profile_json(p) for p in profiles], "role_labels": POSITION_LABELS}),
                footer="Fuente: Oracle's Elixir. Regenerado automáticamente (python -m heretics rival).")
    # Tabla larga para Power BI: una fila por rival y métrica, con la media de la liga al lado
    pbi = []
    for p in profiles:
        for k in profile_json(p)["kpis"]:
            pbi.append({"team": p["team"], "league": p["league"], "n_games": p["stats"]["n"], "metric": k["label"],
                        "kind": k["kind"], "team_value": k["team"], "league_value": k["league"]})
    (out / "powerbi").mkdir(exist_ok=True)
    pd.DataFrame(pbi).to_csv(out / "powerbi" / "rival_kpis.csv", index=False, lineterminator="\n")
    result = {"league": league, "reports": len(profiles), "example": ex["team"]}
    if skip_backtest:
        return result
    bt = B.run_backtest(data, settings, league)
    bt.to_csv(out / "backtest_detalle.csv", index=False, lineterminator="\n")
    summ = B.summarize(bt)
    summ.to_csv(out / "backtest_resumen.csv", index=False, lineterminator="\n")
    fig_backtest(summ, out / "fig_backtest.png", settings.is_demo)
    case = case_study(data, settings, league, out)
    lines = ["# Resultados — Informe de rival automatizado", "", demo_banner(settings.is_demo),
             f"*Generado automáticamente (modo `{settings.mode}`).*", "",
             f"- Informes generados: **{len(profiles)}** rivales de {league} ([carpeta](informes/)); ejemplo: "
             f"[{ex['team']}](informe_ejemplo.pdf); dashboard: [dashboard.html](dashboard.html).",
             f"- Backtest: **{len(bt)}** combinaciones equipo-semana de la última temporada.", "",
             "## Backtest frente a la media de la liga", "", md_table(summ, 3), "",
             "![Backtest](fig_backtest.png)", "",
             f"## Caso real\n\nInforme de **{case['team']}** generado antes de la semana {case['week']} "
             f"({case['n_obs']} partidas): ver [caso_real.md](caso_real.md)."]
    (out / "RESULTADOS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    result.update({"backtest_rows": len(bt), "summary": summ.to_dict(orient="records"), "case": case})
    return result
