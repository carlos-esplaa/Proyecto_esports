"""Backtest del informe: se genera con los datos anteriores a una jornada y se compara con lo que pasó.

Para cada equipo y semana con partidas se calcula el informe con corte el lunes de esa semana y se mide
si sus "predicciones" implícitas acertaron mejor que una referencia ingenua (la media de la liga):

* picks:    % de los picks de esa semana que estaban en el top-3 por rol del informe (vs top-3 de la liga)
* bans:     % de los bans recibidos que estaban en el top-5 de "le banean" (vs top-5 de bans de la liga)
* 1er drag: Brier de la tasa del equipo encogida hacia la liga (vs tasa de la liga)
* @15:      Brier de "va por delante a los 15" (vs 50%)
* duración: error absoluto en minutos (vs media de la liga)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..common.stats import shrunk_rate
from ..config import POSITIONS, Settings
from . import metrics as M


def _league_top(data: M.Data, league: str, start, until, k_role: int = 3, k_bans: int = 5):
    gids = set(data.games.loc[(data.games["league"] == league) & (data.games["date"] >= start)
                              & (data.games["date"] < until), "gameid"])
    d = data.draft[data.draft["gameid"].isin(gids)]
    picks = d[d["action"] == "pick"]
    top_role = {pos: set(picks[picks["position"] == pos]["champion"].value_counts().head(k_role).index) for pos in POSITIONS}
    top_bans = set(d[d["action"] == "ban"]["champion"].value_counts().head(k_bans).index)
    return top_role, top_bans


def run_backtest(data: M.Data, settings: Settings, league: str, year: int | None = None) -> pd.DataFrame:
    cfg = settings["rival"]
    min_g = int(cfg["min_games_warning"])
    games = data.games[data.games["league"] == league]
    year = year or int(games["year"].max())
    games = games[games["year"] == year]
    weeks = sorted(games["date"].dt.to_period("W-SUN").unique())
    rows = []
    for wk in weeks:
        cut = wk.start_time
        end = wk.end_time
        week_games = games[(games["date"] >= cut) & (games["date"] <= end)]
        teams_in_week = set(week_games["blue_teamid"]) | set(week_games["red_teamid"])
        for teamid in sorted(teams_in_week):
            try:
                sel = M.select_games(data, teamid, cut, None, int(cfg["last_patches"]), int(cfg["roster_overlap"]), min_g)
            except ValueError:
                continue
            tg = sel["games"]
            if len(tg) < 3:
                continue
            st = M.team_stats(tg)
            lg = M.league_stats(data, league, sel["window_start"], cut)
            dr = M.draft_profile(data, teamid, set(tg["gameid"]))
            obs = data.teams[(data.teams["teamid"] == teamid) & data.teams["gameid"].isin(week_games["gameid"])]
            if obs.empty:
                continue
            ogids = set(obs["gameid"])
            od = data.draft[data.draft["gameid"].isin(ogids)]
            opicks = od[(od["teamid"] == teamid) & (od["action"] == "pick")]
            obans = od[(od["teamid"] != teamid) & (od["action"] == "ban")]
            lg_role, lg_bans = _league_top(data, league, sel["window_start"], cut)
            rep_role = {pos: set(dr["by_role"][pos]["champion"].head(3)) for pos in POSITIONS}
            rep_bans = set(dr["bans_vs"].head(5).index)
            hit_pick = np.mean([c in rep_role.get(p, set()) for c, p in zip(opicks["champion"], opicks["position"], strict=True)]) if len(opicks) else np.nan
            base_pick = np.mean([c in lg_role.get(p, set()) for c, p in zip(opicks["champion"], opicks["position"], strict=True)]) if len(opicks) else np.nan
            hit_ban = obans["champion"].isin(rep_bans).mean() if len(obans) else np.nan
            base_ban = obans["champion"].isin(lg_bans).mean() if len(obans) else np.nan
            p_fd = float(shrunk_rate(st["first_dragon"] * st["n"], st["n"], lg["first_dragon"], 10))
            p_ah = float(shrunk_rate(st["ahead15"] * st["n"], st["n"], 0.5, 10))
            y_fd = obs["firstdragon"].dropna()
            y_ah = (obs["golddiffat15"] > 0).astype(float)[obs["golddiffat15"].notna()]
            rows.append({
                "week": str(wk), "teamid": teamid, "team": data.names["team"].get(teamid, teamid),
                "n_report": len(tg), "n_week": len(obs),
                "pick_hit": hit_pick, "pick_base": base_pick, "ban_hit": hit_ban, "ban_base": base_ban,
                "fd_brier": float(((p_fd - y_fd) ** 2).mean()) if len(y_fd) else np.nan,
                "fd_brier_base": float(((lg["first_dragon"] - y_fd) ** 2).mean()) if len(y_fd) else np.nan,
                "ahead_brier": float(((p_ah - y_ah) ** 2).mean()) if len(y_ah) else np.nan,
                "ahead_brier_base": float(((0.5 - y_ah) ** 2).mean()) if len(y_ah) else np.nan,
                "len_err": float(abs(obs["gamelength"].mean() / 60 - st["len_all"])),
                "len_err_base": float(abs(obs["gamelength"].mean() / 60 - lg["len_all"])),
            })
    return pd.DataFrame(rows)


def summarize(bt: pd.DataFrame) -> pd.DataFrame:
    spec = [
        ("Picks de la semana en el top-3 por rol", "pick_hit", "pick_base", "higher"),
        ("Bans recibidos en el top-5 'le banean'", "ban_hit", "ban_base", "higher"),
        ("Brier primer dragón", "fd_brier", "fd_brier_base", "lower"),
        ("Brier 'por delante a los 15'", "ahead_brier", "ahead_brier_base", "lower"),
        ("Error en duración (min)", "len_err", "len_err_base", "lower"),
    ]
    rows = []
    for label, a, b, better in spec:
        d = bt[[a, b]].dropna()
        wins = (d[a] > d[b]).mean() if better == "higher" else (d[a] < d[b]).mean()
        rows.append({"patrón": label, "informe": d[a].mean(), "referencia_liga": d[b].mean(),
                     "mejor_es": "más alto" if better == "higher" else "más bajo",
                     "equipo-semanas": len(d), "% semanas en que el informe gana": wins})
    return pd.DataFrame(rows)
