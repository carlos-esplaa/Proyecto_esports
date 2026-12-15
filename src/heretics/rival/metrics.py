"""Perfil de un rival a partir de partidas oficiales: draft, ritmo, objetivos y jugadores clave."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .. import db
from ..common.stats import shrunk_rate
from ..config import POSITIONS, Settings


@dataclass
class Data:
    games: pd.DataFrame    # fact_game + patch_order
    teams: pd.DataFrame    # fact_team_game + fecha, liga, parche, Elo
    players: pd.DataFrame  # fact_player_game + fecha
    draft: pd.DataFrame
    names: dict


def load(settings: Settings, engine=None) -> Data:
    games = db.read_sql("SELECT g.*, p.patch_order FROM fact_game g JOIN dim_patch p ON p.patch = g.patch",
                        engine=engine, parse_dates=["date"])
    teams = db.read_sql(
        "SELECT t.*, g.date, g.league, g.year, g.split, g.patch, g.gamelength, e.elo_pre, e.opp_elo_pre, e.expected "
        "FROM fact_team_game t JOIN fact_game g ON g.gameid = t.gameid "
        "LEFT JOIN feat_team_elo e ON e.gameid = t.gameid AND e.teamid = t.teamid", engine=engine, parse_dates=["date"])
    opp = teams[["gameid", "side", "teamid"]].rename(columns={"teamid": "opp_teamid"})
    opp["side"] = np.where(opp["side"] == "Blue", "Red", "Blue")
    teams = teams.merge(opp, on=["gameid", "side"], how="left")
    players = db.read_sql(
        "SELECT p.*, g.date, g.league FROM fact_player_game p JOIN fact_game g ON g.gameid = p.gameid",
        engine=engine, parse_dates=["date"])
    draft = db.read_sql("SELECT * FROM fact_draft", engine=engine)
    tn = db.read_sql("SELECT teamid, teamname FROM dim_team", engine=engine)
    pn = db.read_sql("SELECT playerid, playername FROM dim_player", engine=engine)
    names = {"team": dict(zip(tn["teamid"], tn["teamname"], strict=True)),
             "player": dict(zip(pn["playerid"], pn["playername"], strict=True))}
    return Data(games, teams, players, draft, names)


def find_team(data: Data, query: str) -> str:
    """Acepta teamid o nombre (sin distinguir mayúsculas); devuelve el teamid."""
    if query in data.names["team"]:
        return query
    q = query.casefold().strip()
    exact = [t for t, n in data.names["team"].items() if str(n).casefold() == q]
    if exact:
        return exact[0]
    partial = [t for t, n in data.names["team"].items() if q in str(n).casefold()]
    if len(partial) == 1:
        return partial[0]
    raise ValueError(f"Equipo no encontrado o ambiguo: {query!r} -> {[data.names['team'][t] for t in partial][:8]}")


def select_games(data: Data, teamid: str, until: pd.Timestamp, since: pd.Timestamp | None, last_patches: int,
                 roster_overlap: int, min_games: int) -> dict:
    """Partidas del rival que entran en el informe y cómo se han filtrado."""
    tg = data.teams[(data.teams["teamid"] == teamid) & (data.teams["date"] < until)]
    if since is not None:
        tg = tg[tg["date"] >= since]
    if tg.empty:
        raise ValueError("El equipo no tiene partidas en el rango indicado")
    last = tg.sort_values("date").iloc[-1]
    roster_pg = data.players[(data.players["gameid"] == last["gameid"]) & (data.players["teamid"] == teamid)]
    roster = dict(zip(roster_pg["position"], roster_pg["playerid"], strict=False))
    # Ventana de parches: los últimos N parches jugados por la liga del equipo antes del corte
    league = last["league"]
    lg_games = data.games[(data.games["league"] == league) & (data.games["date"] < until)]
    orders = sorted(lg_games["patch_order"].unique())
    notes = []
    for n_p in (last_patches, last_patches * 2, len(orders)):
        keep = set(orders[-n_p:]) if n_p else set()
        ids = set(data.games.loc[data.games["patch_order"].isin(keep), "gameid"])
        cand = tg[tg["gameid"].isin(ids)]
        # Filtro de plantilla actual
        pg = data.players[data.players["gameid"].isin(cand["gameid"]) & (data.players["teamid"] == teamid)]
        overlap = pg[pg["playerid"].isin(set(roster.values()))].groupby("gameid").size()
        cand = cand[cand["gameid"].isin(overlap[overlap >= roster_overlap].index)]
        if len(cand) >= min_games or n_p == len(orders):
            if n_p != last_patches:
                notes.append(f"Pocas partidas en los últimos {last_patches} parches: ventana ampliada a {n_p}.")
            break
    patches = data.games.loc[data.games["gameid"].isin(cand["gameid"]), "patch"]
    return {"games": cand.sort_values("date"), "roster": roster, "league": league, "notes": notes,
            "patches": sorted(patches.unique(), key=lambda p: [int(x) for x in p.split(".") if x.isdigit()]),
            "window_start": cand["date"].min(), "until": until}


def _rate(s: pd.Series) -> float:
    s = s.dropna()
    return float(s.mean()) if len(s) else np.nan


def team_stats(tg: pd.DataFrame) -> dict:
    n = len(tg)
    win = tg["result"] == 1
    return {
        "n": n, "wins": int(win.sum()), "winrate": _rate(tg["result"]),
        "wr_blue": _rate(tg.loc[tg["side"] == "Blue", "result"]), "n_blue": int((tg["side"] == "Blue").sum()),
        "wr_red": _rate(tg.loc[tg["side"] == "Red", "result"]), "n_red": int((tg["side"] == "Red").sum()),
        "len_all": tg["gamelength"].mean() / 60, "len_win": tg.loc[win, "gamelength"].mean() / 60,
        "len_loss": tg.loc[~win, "gamelength"].mean() / 60,
        "gd10": tg["golddiffat10"].mean(), "gd15": tg["golddiffat15"].mean(),
        "ahead15": _rate((tg["golddiffat15"] > 0).where(tg["golddiffat15"].notna())),
        "ckpm": tg["ckpm"].mean(), "first_blood": _rate(tg["firstblood"]),
        "first_dragon": _rate(tg["firstdragon"]),
        "dragon_share": tg["dragons"].sum() / max(1, (tg["dragons"] + tg["opp_dragons"]).sum()),
        "grub_share": tg["void_grubs"].sum() / max(1, (tg["void_grubs"] + tg["opp_void_grubs"]).sum()),
        "first_herald": _rate(tg["firstherald"]), "first_tower": _rate(tg["firsttower"]),
        "first_three": _rate(tg["firsttothreetowers"]), "barons_pg": tg["barons"].mean(),
        "baron_share": tg["barons"].sum() / max(1, (tg["barons"] + tg["opp_barons"]).sum()),
        "comeback_rate": _rate(win[tg["golddiffat15"] < -1000]) if (tg["golddiffat15"] < -1000).any() else np.nan,
        "throw_rate": _rate(~win[tg["golddiffat15"] > 1000]) if (tg["golddiffat15"] > 1000).any() else np.nan,
        "wins_above_elo": float((tg["result"] - tg["expected"]).sum()) if tg["expected"].notna().all() else np.nan,
        "opp_elo": tg["opp_elo_pre"].mean(),
    }


def league_stats(data: Data, league: str, start, until) -> dict:
    lg = data.teams[(data.teams["league"] == league) & (data.teams["date"] >= start) & (data.teams["date"] < until)]
    return team_stats(lg)


def draft_profile(data: Data, teamid: str, gids: set[str]) -> dict:
    d = data.draft[data.draft["gameid"].isin(gids)]
    own = d[d["teamid"] == teamid]
    opp = d[(d["teamid"] != teamid)]
    res = data.teams[(data.teams["teamid"] == teamid) & data.teams["gameid"].isin(gids)].set_index("gameid")["result"]
    picks = own[own["action"] == "pick"].copy()
    picks["win"] = picks["gameid"].map(res)
    by_role = {}
    for pos in POSITIONS:
        p = picks[picks["position"] == pos].groupby("champion").agg(n=("gameid", "count"), w=("win", "sum"))
        by_role[pos] = p.sort_values(["n", "w"], ascending=False).head(4).reset_index()
    bans_by = own[own["action"] == "ban"].groupby("champion").size().sort_values(ascending=False).head(6)
    bans_vs = opp[opp["action"] == "ban"].groupby("champion").size().sort_values(ascending=False).head(6)
    fp = own[(own["action"] == "pick") & (own["seq"] == 1) & (own["side"] == "Blue")]
    first_picks = fp.groupby("champion").size().sort_values(ascending=False).head(4)
    return {"by_role": by_role, "bans_by": bans_by, "bans_vs": bans_vs, "first_picks": first_picks,
            "n_blue": int(fp["gameid"].nunique())}


def player_profile(data: Data, teamid: str, gids: set[str], roster: dict) -> pd.DataFrame:
    pg = data.players[data.players["gameid"].isin(gids) & (data.players["teamid"] == teamid)]
    rows = []
    for pos in POSITIONS:
        pid = roster.get(pos)
        d = pg[(pg["position"] == pos) & (pg["playerid"] == pid)]
        if d.empty:
            continue
        champs = d["champion"].value_counts().head(3)
        tk = d["teamkills"].sum()
        rows.append({
            "position": pos, "playerid": pid, "player": data.names["player"].get(pid, pid), "n": len(d),
            "kda": (d["kills"].sum() + d["assists"].sum()) / max(1, d["deaths"].sum()),
            "kp": (d["kills"].sum() + d["assists"].sum()) / tk if tk else np.nan,
            "dmg_share": d["damageshare"].mean(), "gd15": d["golddiffat15"].mean(), "csd15": d["csdiffat15"].mean(),
            "champs": ", ".join(f"{c} ({n})" for c, n in champs.items()),
        })
    return pd.DataFrame(rows)


def lane_percentiles(data: Data, league: str, start, until, players: pd.DataFrame, min_games: int = 3) -> pd.Series:
    """Percentil de la dif. de oro @15 de cada jugador clave frente a su rol en la liga."""
    pg = data.players[(data.players["league"] == league) & (data.players["date"] >= start) & (data.players["date"] < until)]
    agg = pg.groupby(["position", "playerid"]).agg(gd15=("golddiffat15", "mean"), n=("gameid", "count"))
    agg = agg[agg["n"] >= min_games].reset_index()
    agg["pct"] = agg.groupby("position")["gd15"].rank(pct=True) * 100
    return players["playerid"].map(dict(zip(agg["playerid"], agg["pct"], strict=True)))


def insights(st: dict, lg: dict, draft: dict, players: pd.DataFrame, min_n: int) -> list[str]:
    """Claves para el staff: reglas simples, siempre con el n y solo si la diferencia es material."""
    out = []
    n = st["n"]
    if n < min_n:
        return [f"Solo {n} partidas en la ventana: tómalo como contexto, no como tendencia."]

    def diff(key, thr):
        a, b = st.get(key), lg.get(key)
        return (a - b) if a is not None and b is not None and not np.isnan(a) and not np.isnan(b) and abs(a - b) >= thr else None

    if (d := diff("ahead15", 0.15)) is not None:
        out.append(f"{'Gana' if d > 0 else 'Pierde'} el early: va por delante a los 15 en el {st['ahead15']:.0%} de "
                   f"partidas (liga {lg['ahead15']:.0%}, n={n}).")
    if (d := diff("first_dragon", 0.15)) is not None:
        out.append(f"{'Prioriza' if d > 0 else 'Cede'} el primer dragón: {st['first_dragon']:.0%} (liga "
                   f"{lg['first_dragon']:.0%}).")
    if (d := diff("grub_share", 0.10)) is not None:
        out.append(f"{'Juega' if d > 0 else 'No juega'} por las larvas: se lleva el {st['grub_share']:.0%} "
                   f"(liga {lg['grub_share']:.0%}).")
    if (d := diff("len_all", 2.5)) is not None:
        out.append(f"Partidas {'largas' if d > 0 else 'cortas'}: {st['len_all']:.1f} min de media "
                   f"(liga {lg['len_all']:.1f}).")
    if st["n_blue"] >= 3 and st["n_red"] >= 3 and abs((st["wr_blue"] or 0) - (st["wr_red"] or 0)) >= 0.25:
        better = "azul" if st["wr_blue"] > st["wr_red"] else "rojo"
        out.append(f"Mucho mejor en lado {better}: {st['wr_blue']:.0%} azul (n={st['n_blue']}) vs "
                   f"{st['wr_red']:.0%} rojo (n={st['n_red']}).")
    if not np.isnan(st.get("throw_rate", np.nan)) and st["throw_rate"] >= 0.35:
        out.append(f"Suelta ventajas: pierde el {st['throw_rate']:.0%} de las partidas en las que va +1k a los 15.")
    if len(draft["bans_vs"]):
        top = draft["bans_vs"].index[0]
        out.append(f"Los rivales le banean {top} en {draft['bans_vs'].iloc[0]} de {n} partidas: es su pick "
                   f"más respetado.")
    if len(players):
        best = players.sort_values("gd15", ascending=False).iloc[0]
        out.append(f"Línea más fuerte: {best['player']} ({best['position']}), {best['gd15']:+.0f} de oro a los 15 "
                   f"en {best['n']} partidas.")
    return out[:6]


def first_dragon_prob(st: dict, lg: dict, prior: float = 10.0) -> float:
    n = st["n"]
    return float(shrunk_rate(st["first_dragon"] * n, n, lg["first_dragon"], prior))
