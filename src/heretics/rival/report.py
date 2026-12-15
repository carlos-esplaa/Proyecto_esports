"""Informe de rival de una página (PDF con ReportLab) y su versión de datos para el dashboard."""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..common import plotting as P
from ..common.report import pdf_styles, pdf_table
from ..config import POSITION_LABELS, POSITIONS, Settings
from . import metrics as M

KPI_ROWS = [
    ("Winrate", "winrate", "pct"), ("Winrate lado azul", "wr_blue", "pct"), ("Winrate lado rojo", "wr_red", "pct"),
    ("Duración media (min)", "len_all", "f1"), ("Duración si gana / pierde", ("len_win", "len_loss"), "pair"),
    ("Dif. oro @10", "gd10", "int"), ("Dif. oro @15", "gd15", "int"), ("Por delante a los 15", "ahead15", "pct"),
    ("Kills totales / min", "ckpm", "f2"), ("Primera sangre", "first_blood", "pct"),
    ("Primer dragón", "first_dragon", "pct"), ("% de dragones", "dragon_share", "pct"),
    ("% de larvas", "grub_share", "pct"), ("Primer heraldo", "first_herald", "pct"),
    ("Primera torre", "first_tower", "pct"), ("Primero a 3 torres", "first_three", "pct"),
    ("% de barones", "baron_share", "pct"),
]


def _f(v, kind):
    if isinstance(v, tuple):
        return " / ".join(_f(x, "f1") for x in v)
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    if kind == "int" and abs(v) < 0.5:
        return "0"
    return {"pct": f"{v:.0%}", "f1": f"{v:.1f}", "f2": f"{v:.2f}", "int": f"{v:+,.0f}".replace(",", " ")}[kind]


def build_profile(data: M.Data, team: str, settings: Settings, until=None, since=None) -> dict:
    cfg = settings["rival"]
    teamid = M.find_team(data, team)
    until = pd.Timestamp(until) if until is not None else data.games["date"].max() + pd.Timedelta(seconds=1)
    since = pd.Timestamp(since) if since is not None else None
    sel = M.select_games(data, teamid, until, since, int(cfg["last_patches"]), int(cfg["roster_overlap"]),
                         int(cfg["min_games_warning"]))
    tg = sel["games"]
    gids = set(tg["gameid"])
    st = M.team_stats(tg)
    lg = M.league_stats(data, sel["league"], sel["window_start"], until)
    draft = M.draft_profile(data, teamid, gids)
    players = M.player_profile(data, teamid, gids, sel["roster"])
    if len(players):
        players["gd15_pct"] = M.lane_percentiles(data, sel["league"], sel["window_start"], until, players).to_numpy()
    snaps = {m: (tg[f"golddiffat{m}"].mean(), tg[f"golddiffat{m}"].notna().sum()) for m in (10, 15, 20, 25)}
    return {
        "teamid": teamid, "team": data.names["team"].get(teamid, teamid), "league": sel["league"],
        "until": until, "start": sel["window_start"], "patches": sel["patches"], "notes": sel["notes"],
        "roster": {pos: data.names["player"].get(pid, pid) for pos, pid in sel["roster"].items()},
        "stats": st, "league_stats": lg, "draft": draft, "players": players, "snaps": snaps,
        "insights": M.insights(st, lg, draft, players, int(cfg["min_games_warning"])),
        "gameids": sorted(gids),
    }


def _fig_gold(profile: dict, path: Path):
    mins = [10, 15, 20, 25]
    vals = [profile["snaps"][m][0] for m in mins]
    ns = [profile["snaps"][m][1] for m in mins]
    fig, ax = plt.subplots(figsize=(3.6, 2.2))
    colors = [P.BLUE if (v or 0) >= 0 else P.DIV_NEG for v in vals]
    ax.bar(range(len(mins)), vals, color=colors, width=0.55)
    ax.set_xticks(range(len(mins)), [str(m) for m in mins])
    ax.axhline(0, color=P.TEXT_2, lw=0.8)
    for i, (v, n) in enumerate(zip(vals, ns, strict=True)):
        if v is not None and not np.isnan(v):
            ax.text(i, v, f"{v:+.0f}\nn={n}", ha="center", va="bottom" if v >= 0 else "top", fontsize=7, color=P.TEXT)
    ax.set_xlabel("minuto")
    ax.set_title("Dif. de oro media", fontsize=9)
    ax.grid(axis="x", visible=False)
    ax.tick_params(labelsize=7)
    lo = min(0, np.nanmin(vals)) * 1.4 - 100
    hi = max(0, np.nanmax(vals)) * 1.4 + 100
    ax.set_ylim(lo, hi)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def render_pdf(profile: dict, path: Path, demo: bool, extra_note: str | None = None) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    st, lg, dr = profile["stats"], profile["league_stats"], profile["draft"]
    S = pdf_styles()
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.1 * cm, rightMargin=1.1 * cm, topMargin=0.9 * cm,
                            bottomMargin=0.8 * cm, title=f"Informe de rival: {profile['team']}")
    W = A4[0] - 2.2 * cm
    p0, p1 = (profile["patches"][0], profile["patches"][-1]) if profile["patches"] else ("?", "?")
    story = [Paragraph(f"Informe de rival: {profile['team']}", S["title"]),
             Paragraph(f"{profile['league']} · {st['n']} partidas ({st['wins']}-{st['n'] - st['wins']}) · "
                       f"{profile['start']:%d/%m/%Y} – {(profile['until'] - pd.Timedelta(seconds=1)):%d/%m/%Y} · "
                       f"parches {p0}–{p1} · plantilla actual: "
                       + ", ".join(f"{profile['roster'].get(p, '?')}" for p in POSITIONS), S["sub"])]
    if demo:
        story.append(Paragraph("DATOS SINTÉTICOS DE DEMOSTRACIÓN — equipo y jugadores ficticios.", S["warn"]))
    for note in profile["notes"] + ([extra_note] if extra_note else []):
        story.append(Paragraph(note, S["warn"]))
    if st["n"] < 5:
        story.append(Paragraph(f"Atención: solo {st['n']} partidas. Los porcentajes no son fiables.", S["warn"]))
    story.append(Spacer(1, 4))

    # --- Claves
    story.append(Paragraph("Claves para el staff", S["h"]))
    for s in profile["insights"]:
        story.append(Paragraph(f"• {s}", S["body"]))

    # --- KPIs vs liga + gráfico
    kpi = [["Ritmo y objetivos", "Rival", "Liga"]]
    for label, key, kind in KPI_ROWS:
        if kind == "pair":
            kpi.append([label, _f((st[key[0]], st[key[1]]), kind), _f((lg[key[0]], lg[key[1]]), kind)])
        else:
            kpi.append([label, _f(st[key], kind), _f(lg[key], kind)])
    kpi_t = pdf_table(kpi, [4.2 * cm, 2.0 * cm, 2.0 * cm], font_size=7.2)
    img = _fig_gold(profile, path.with_suffix(".gold.png"))
    side = [[Image(str(img), width=7.6 * cm, height=4.6 * cm)]]
    wae = st.get("wins_above_elo")
    side.append([Paragraph(f"Rival medio (Elo) {st['opp_elo']:.0f}. Victorias por encima de lo esperado por Elo: "
                           f"<b>{wae:+.1f}</b>." if wae is not None and not np.isnan(wae) else "", S["small"])])
    fp = ", ".join(f"{c} ({n})" for c, n in dr["first_picks"].items()) or "–"
    side.append([Paragraph(f"<b>Primer pick en azul</b> (n={dr['n_blue']}): {fp}", S["small"])])
    side_t = Table(side, colWidths=[8 * cm])
    row = Table([[kpi_t, side_t]], colWidths=[8.6 * cm, W - 8.6 * cm])
    row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story += [Spacer(1, 4), row]

    # --- Draft
    story.append(Paragraph("Draft", S["h"]))
    dt = [["Rol", "Picks más jugados (n, victorias)"]]
    for pos in POSITIONS:
        p = dr["by_role"][pos]
        dt.append([POSITION_LABELS[pos], ", ".join(f"{r.champion} ({r.n}, {int(r.w)}V)" for r in p.itertuples()) or "–"])
    dt.append(["Banea", ", ".join(f"{c} ({n})" for c, n in dr["bans_by"].items()) or "–"])
    dt.append(["Le banean", ", ".join(f"{c} ({n})" for c, n in dr["bans_vs"].items()) or "–"])
    story.append(pdf_table(dt, [2.2 * cm, W - 2.2 * cm], font_size=7.2))

    # --- Jugadores
    story.append(Paragraph("Jugadores (plantilla actual)", S["h"]))
    pl = profile["players"]
    pt = [["Rol", "Jugador", "n", "KDA", "KP", "% daño", "Oro @15", "Pct. liga", "CS @15", "Campeones"]]
    for r in pl.itertuples():
        pt.append([POSITION_LABELS[r.position], r.player, r.n, f"{r.kda:.1f}", _f(r.kp, "pct"), _f(r.dmg_share, "pct"),
                   _f(r.gd15, "int"), "–" if np.isnan(r.gd15_pct) else f"{r.gd15_pct:.0f}", _f(r.csd15, "int"),
                   Paragraph(r.champs, S["small"])])
    story.append(pdf_table(pt, [1.6 * cm, 2.4 * cm, 0.8 * cm, 1.0 * cm, 1.1 * cm, 1.2 * cm, 1.4 * cm, 1.3 * cm,
                                1.3 * cm, W - 12.1 * cm], font_size=7.2))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        "<b>Limitaciones:</b> solo partidas oficiales (sin scrims, VOD ni rutas de jungla): el informe describe qué "
        "hizo el rival, no por qué. Con menos de 10 partidas los porcentajes bailan mucho; cada cifra debe leerse "
        "junto a su n. Ventana filtrada por parche y por plantilla actual. Fuente: Oracle's Elixir.", S["small"]))
    doc.build(story)
    path.with_suffix(".gold.png").unlink(missing_ok=True)
    return path


def profile_json(profile: dict) -> dict:
    """Versión serializable del perfil para el dashboard HTML."""
    st, lg, dr = profile["stats"], profile["league_stats"], profile["draft"]
    kpis = []
    for label, key, kind in KPI_ROWS:
        if kind == "pair":
            continue
        kpis.append({"label": label, "team": st[key], "league": lg[key], "kind": kind})
    return {
        "team": profile["team"], "league": profile["league"], "n": st["n"], "wins": st["wins"],
        "start": str(profile["start"])[:10], "until": str(profile["until"])[:10],
        "patches": profile["patches"], "roster": profile["roster"], "insights": profile["insights"],
        "kpis": kpis, "gold": {str(m): profile["snaps"][m][0] for m in (10, 15, 20, 25)},
        "picks": {pos: [{"champion": r.champion, "n": int(r.n), "w": int(r.w)} for r in dr["by_role"][pos].itertuples()]
                  for pos in POSITIONS},
        "bans_by": [{"champion": c, "n": int(n)} for c, n in dr["bans_by"].items()],
        "bans_vs": [{"champion": c, "n": int(n)} for c, n in dr["bans_vs"].items()],
        "players": profile["players"].drop(columns=["playerid"]).to_dict(orient="records"),
    }
