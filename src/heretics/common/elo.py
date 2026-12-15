"""Elo de equipos, calculado en orden cronológico (cada partida solo usa información anterior).

Se usa en los cuatro proyectos: fuerza de la competición en scouting, contexto del rival, control del
nivel de los equipos en el análisis de draft y probabilidad previa a la partida.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

K = 28.0
BLUE_BONUS = 20.0       # ventaja del lado azul en puntos Elo
SEASON_REGRESSION = 0.75
BASE = 1500.0


def expected(r_a: float, r_b: float) -> float:
    return 1.0 / (1.0 + 10 ** ((r_b - r_a) / 400.0))


def compute_elo(games: pd.DataFrame) -> pd.DataFrame:
    """games: gameid, date, year, blue_teamid, red_teamid, blue_win. Devuelve filas por equipo y partida."""
    g = games.sort_values(["date", "gameid"]).reset_index(drop=True)
    ratings: dict[str, float] = {}
    last_year: dict[str, int] = {}
    out = []
    for row in g.itertuples(index=False):
        b, r, y = row.blue_teamid, row.red_teamid, int(row.year)
        for t in (b, r):
            if t not in ratings:
                ratings[t] = BASE
            elif last_year.get(t, y) != y:
                ratings[t] = BASE + SEASON_REGRESSION * (ratings[t] - BASE)
            last_year[t] = y
        rb, rr = ratings[b], ratings[r]
        e_b = expected(rb + BLUE_BONUS, rr)
        s_b = float(row.blue_win)
        delta = K * (s_b - e_b)
        ratings[b], ratings[r] = rb + delta, rr - delta
        out.append((row.gameid, b, "Blue", rb, rr, e_b, ratings[b]))
        out.append((row.gameid, r, "Red", rr, rb, 1 - e_b, ratings[r]))
    return pd.DataFrame(out, columns=["gameid", "teamid", "side", "elo_pre", "opp_elo_pre", "expected", "elo_post"])


def league_strength(elo: pd.DataFrame, games: pd.DataFrame, cross_leagues: list[str],
                    min_cross_games: int = 20) -> pd.DataFrame:
    """Fuerza relativa de cada liga a partir de sus equipos en torneos entre ligas (EMEA Masters).

    En las ligas regionales los equipos solo juegan entre sí, así que la media de Elo de una liga solo
    cambia cuando sus equipos se cruzan con otras ligas. Se estima con un modelo Bradley-Terry sencillo
    sobre esas partidas cruzadas: logit P(gana A) = s_liga(A) - s_liga(B).
    """
    team_league = (games[~games["league"].isin(cross_leagues)]
                   .melt(id_vars=["league", "date"], value_vars=["blue_teamid", "red_teamid"], value_name="teamid")
                   .sort_values("date").drop_duplicates("teamid", keep="last").set_index("teamid")["league"])
    cross = games[games["league"].isin(cross_leagues)].copy()
    cross["lb"] = cross["blue_teamid"].map(team_league)
    cross["lr"] = cross["red_teamid"].map(team_league)
    cross = cross.dropna(subset=["lb", "lr"])
    cross = cross[cross["lb"] != cross["lr"]]
    leagues = sorted(set(cross["lb"]) | set(cross["lr"]))
    counts = pd.concat([cross["lb"], cross["lr"]]).value_counts()
    if len(cross) < min_cross_games or len(leagues) < 2:
        return pd.DataFrame(columns=["league", "strength", "n_cross_games", "coef"])
    from .ml import logistic

    idx = {lg: i for i, lg in enumerate(leagues)}
    X = np.zeros((len(cross), len(leagues)))
    for i, (a, b) in enumerate(zip(cross["lb"], cross["lr"], strict=True)):
        X[i, idx[a]] += 1
        X[i, idx[b]] -= 1
    y = cross["blue_win"].astype(int).to_numpy()
    model = logistic(C=2.0).fit(X, y)
    s = model.coef_[0]
    s = s - s.max()
    # coeficiente = 2 * P(un equipo medio de la liga gana a uno medio de la mejor liga)  (mejor liga = 1)
    coef = 2.0 / (1.0 + np.exp(-s))
    return pd.DataFrame({"league": leagues, "strength": s.round(3),
                         "n_cross_games": [int(counts.get(lg, 0)) for lg in leagues], "coef": coef.round(3)})
