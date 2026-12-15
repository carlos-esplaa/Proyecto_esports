"""Métricas por rol normalizadas por liga y parche, y agregadas por jugador y temporada."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import db
from ..common.elo import league_strength
from ..common.stats import reliability_label, shrink_mean
from ..config import Settings

# Métricas que se calculan para cada partida (calidad + estilo)
GAME_METRICS = ["csdiffat15", "golddiffat15", "xpdiffat15", "dpm", "damageshare", "kp", "deaths", "vspm",
                "wcpm", "wpm", "earnedgoldshare", "dtpm_share", "early_involvement", "cspm", "kda"]
LABELS = {
    "csdiffat15": "Dif. CS @15", "golddiffat15": "Dif. oro @15", "xpdiffat15": "Dif. XP @15",
    "dpm": "Daño/min", "damageshare": "% daño del equipo", "kp": "Participación en kills",
    "deaths": "Muertes/partida", "vspm": "Visión/min", "wcpm": "Guardianes limpiados/min",
    "wpm": "Guardianes/min", "earnedgoldshare": "% oro del equipo", "dtpm_share": "% daño recibido",
    "early_involvement": "K+A antes del 15", "cspm": "CS/min", "kda": "KDA",
}


def load_player_games(settings: Settings, engine=None) -> pd.DataFrame:
    """Partidas de jugadores de LEC y ERL (sin torneos cruzados) con métricas derivadas."""
    q = """
    SELECT p.*, g.league, g.year, g.split, g.date, g.patch, g.gamelength, l.level
    FROM fact_player_game p
    JOIN fact_game g ON g.gameid = p.gameid
    JOIN dim_league l ON l.league = g.league
    WHERE l.level IN ('top', 'erl')
    """
    df = db.read_sql(q, engine=engine, parse_dates=["date"])
    df = df[~df["playerid"].str.startswith("unresolved:")]
    tk = df["teamkills"].replace(0, np.nan)
    df["kp"] = (df["kills"] + df["assists"]) / tk
    df["kda"] = (df["kills"] + df["assists"]) / df["deaths"].clip(lower=1)
    team_dt = df.groupby(["gameid", "side"])["damagetakenperminute"].transform("sum")
    df["dtpm_share"] = df["damagetakenperminute"] / team_dt.replace(0, np.nan)
    df["early_involvement"] = df["killsat15"] + df["assistsat15"]
    return df


def normalize(df: pd.DataFrame, min_group: int = 30) -> pd.DataFrame:
    """z-score por (liga, año, rol) tras quitar el efecto del parche dentro de cada liga.

    1. Se resta la media del grupo (liga, parche, rol) si tiene al menos `min_group` partidas; si no, la del
       (liga, año, split, rol). Así un parche de early game no infla a quien lo jugó.
    2. Se divide por la desviación típica de (liga, año, rol): cada jugador se mide contra su competición.
    """
    out = df.copy()
    pk = ["league", "patch", "position"]
    sk = ["league", "year", "split", "position"]
    yk = ["league", "year", "position"]
    n_patch = out.groupby(pk)["gameid"].transform("count")
    for m in GAME_METRICS:
        mp = out.groupby(pk)[m].transform("mean")
        ms = out.groupby(sk)[m].transform("mean")
        adj = out[m] - np.where(n_patch >= min_group, mp, ms)
        sd = adj.groupby([out[c] for c in yk]).transform("std")
        out[f"z_{m}"] = adj / sd.replace(0, np.nan)
    return out


def player_seasons(z: pd.DataFrame, settings: Settings, coefs: pd.DataFrame | None = None) -> pd.DataFrame:
    """Una fila por jugador, año, rol y nivel (LEC / ERL): métricas brutas, z encogidas, score y fiabilidad.

    LEC y ERL van en filas separadas: un jugador que ese año jugó en las dos (p. ej. con la academia y con el
    primer equipo) tiene una temporada de cada nivel, y la de LEC lo saca de la lista de candidatos.
    """
    sc = settings["scouting"]
    k = float(sc["shrinkage_k"])
    cross = set(settings.cross_leagues)
    # Liga y equipo de la temporada: los de su liga doméstica (los torneos cruzados como EMEA Masters no cuentan)
    z = z.assign(_dom=~z["league"].isin(cross))
    keys = ["playerid", "year", "position", "level"]
    home = (z[z["_dom"]].groupby(keys)
            .agg(league=("league", lambda s: s.mode().iat[0]), teamid=("teamid", lambda s: s.mode().iat[0])))
    g = z.groupby(keys)
    agg = g.agg(
        games=("gameid", "nunique"), wins=("result", "sum"),
        league_any=("league", lambda s: s.mode().iat[0]), teamid_any=("teamid", lambda s: s.mode().iat[0]),
        champions=("champion", "nunique"), last_date=("date", "max"),
    ).join(home)
    agg["league"] = agg["league"].fillna(agg["league_any"])
    agg["teamid"] = agg["teamid"].fillna(agg["teamid_any"])
    agg = agg.drop(columns=["league_any", "teamid_any"])
    raw = g[GAME_METRICS].mean().add_prefix("raw_")
    zz = g[[f"z_{m}" for m in GAME_METRICS]].mean()
    out = agg.join(raw).join(zz).reset_index()
    out["winrate"] = out["wins"] / out["games"]
    for m in GAME_METRICS:
        out[f"zs_{m}"] = shrink_mean(out[f"z_{m}"].fillna(0), out["games"], k=k)
    # Score compuesto por rol
    out["composite"] = np.nan
    for pos, weights in sc["weights"].items():
        mask = out["position"] == pos
        tot = sum(abs(w) for w in weights.values())
        val = sum(w * out.loc[mask, f"zs_{m}"] for m, w in weights.items()) / tot
        out.loc[mask, "composite"] = val
    # Ajuste por nivel de liga (las ERL más flojas pesan menos)
    coef_map = {} if coefs is None or coefs.empty else dict(zip(coefs["league"], coefs["coef"], strict=True))
    out["league_coef"] = out["league"].map(coef_map).fillna(1.0)
    out.loc[out["level"] == "top", "league_coef"] = 1.0
    out["score"] = out["composite"] * out["league_coef"]
    out["reliability"] = reliability_label(out["games"], int(sc["reliable_games"]), int(sc["min_games"]))
    names = db.read_sql("SELECT playerid, playername FROM dim_player")
    teams = db.read_sql("SELECT teamid, teamname FROM dim_team")
    out = out.merge(names, on="playerid", how="left").merge(teams, on="teamid", how="left")
    return out


def league_coefficients(settings: Settings, engine=None) -> pd.DataFrame:
    games = db.read_sql("SELECT * FROM fact_game", engine=engine, parse_dates=["date"])
    elo = db.read_sql("SELECT * FROM feat_team_elo", engine=engine)
    coefs = league_strength(elo, games, settings.cross_leagues)
    return coefs[coefs["league"].isin(settings.erl_leagues)].reset_index(drop=True)
