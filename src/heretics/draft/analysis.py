"""Métricas de draft por campeón, sinergias y arquetipos de composición.

Idea central: un pick puede tener buen winrate solo porque lo juegan equipos fuertes. Por eso, además del
winrate bruto, se calcula el **winrate ajustado por nivel**: 0.5 + media de (resultado - probabilidad
esperada por Elo antes de la partida). Si un campeón gana lo que ya se esperaba de quien lo elige, su
winrate ajustado es ~50% aunque el bruto sea alto. No es causal (el Elo no captura todo), pero separa
"buen campeón" de "campeón de buenos equipos" mucho mejor que el winrate bruto.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import db
from ..common.stats import wilson_ci
from ..config import POSITIONS, Settings

ARCHETYPES = ["engage", "teamfight", "poke", "pick", "scaling", "early", "split", "protect"]
ARCH_LABEL = {"engage": "Engage", "teamfight": "Teamfight", "poke": "Poke", "pick": "Pick-off", "scaling": "Escalado",
              "early": "Early game", "split": "Split push", "protect": "Proteger al carry", "mixto": "Mixta"}


def load_draft(settings: Settings, engine=None) -> pd.DataFrame:
    """Una fila por equipo y partida: campeones por rol, bans, lado, parche, resultado y Elo previo."""
    if settings.is_demo:
        where = ""
    else:
        lg = settings.top_leagues + settings.erl_leagues + settings.cross_leagues + list(
            settings["leagues"].get("draft_extra", []))
        where = "WHERE g.league IN (" + ", ".join(f"'{x}'" for x in lg) + ")"
    tg = db.read_sql(f"""
        SELECT t.gameid, t.side, t.teamid, t.result, g.league, g.year, g.date, g.patch, p.patch_order,
               e.elo_pre, e.opp_elo_pre, e.expected
        FROM fact_team_game t JOIN fact_game g ON g.gameid = t.gameid
        JOIN dim_patch p ON p.patch = g.patch
        LEFT JOIN feat_team_elo e ON e.gameid = t.gameid AND e.teamid = t.teamid {where}""",
                     engine=engine, parse_dates=["date"])
    picks = db.read_sql("SELECT gameid, side, position, champion FROM fact_player_game", engine=engine)
    wide = picks.pivot_table(index=["gameid", "side"], columns="position", values="champion", aggfunc="first")
    wide = wide.reindex(columns=POSITIONS)
    bans = db.read_sql("SELECT gameid, side, seq, champion FROM fact_draft WHERE action = 'ban'", engine=engine)
    bw = bans.pivot_table(index=["gameid", "side"], columns="seq", values="champion", aggfunc="first")
    bw.columns = [f"ban{int(c)}" for c in bw.columns]
    d = tg.merge(wide.reset_index(), on=["gameid", "side"], how="inner").merge(bw.reset_index(), on=["gameid", "side"], how="left")
    d = d.dropna(subset=POSITIONS)
    return d.sort_values(["date", "gameid", "side"]).reset_index(drop=True)


def window(d: pd.DataFrame, last_n: int, upto: int | None = None) -> pd.DataFrame:
    orders = sorted(d["patch_order"].unique())
    if upto is not None:
        orders = [o for o in orders if o <= upto]
    keep = orders[-last_n:]
    return d[d["patch_order"].isin(keep)]


def champion_stats(d: pd.DataFrame, prior: float = 20.0, min_games: int = 10) -> pd.DataFrame:
    n_games = d["gameid"].nunique()
    long = d.melt(id_vars=["gameid", "side", "teamid", "result", "expected", "elo_pre"], value_vars=POSITIONS,
                  var_name="position", value_name="champion")
    long["resid"] = long["result"] - long["expected"]
    g = long.groupby("champion")
    st = g.agg(picks=("gameid", "count"), wins=("result", "sum"), resid=("resid", "sum"),
               elo_pickers=("elo_pre", "mean"),
               main_position=("position", lambda s: s.mode().iat[0]))
    ban_cols = [c for c in d.columns if c.startswith("ban")]
    bans = d[ban_cols].stack().value_counts() if ban_cols else pd.Series(dtype=float)
    idx = st.index.union(bans.index)  # campeones que solo se banean también cuentan para la presencia
    st = st.reindex(idx)
    st[["picks", "wins", "resid"]] = st[["picks", "wins", "resid"]].fillna(0)
    st["bans"] = bans.reindex(idx).fillna(0).astype(int)
    st[["picks", "wins"]] = st[["picks", "wins"]].astype(int)
    st.index.name = "champion"
    st["n_games"] = n_games
    st["presence"] = (st["picks"] + st["bans"]) / n_games
    st["pick_rate"] = st["picks"] / n_games
    st["ban_rate"] = st["bans"] / n_games
    with np.errstate(invalid="ignore", divide="ignore"):
        st["winrate"] = st["wins"] / st["picks"]
    lo, hi = wilson_ci(st["wins"], st["picks"])
    st["wr_lo"], st["wr_hi"] = lo, hi
    st["wr_shrunk"] = (st["wins"] + 0.5 * prior) / (st["picks"] + prior)
    st["adj_wr"] = 0.5 + st["resid"] / (st["picks"] + prior)   # winrate ajustado por nivel, suavizado
    st["adj_wr_raw"] = 0.5 + st["resid"] / st["picks"].replace(0, np.nan)
    st["level_effect"] = st["wr_shrunk"] - st["adj_wr"]         # cuánto del winrate se explica por quién lo juega
    st["reliable"] = st["picks"] >= min_games
    return st.reset_index().rename(columns={"index": "champion"}).sort_values("presence", ascending=False)


def classify(st: pd.DataFrame, k: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sobrevalorados: buen winrate bruto que se explica por el nivel de quien lo juega.
    Infravalorados: ganan más de lo esperado por nivel y no son de los más presentes."""
    ok = st[st["reliable"]].copy()
    over = ok[(ok["wr_shrunk"] > 0.5)].sort_values("level_effect", ascending=False).head(k)
    med = ok["presence"].median()
    under = ok[(ok["presence"] <= ok["presence"].quantile(0.75)) | (ok["presence"] <= med)]
    under = under[under["adj_wr"] > 0.5].sort_values("adj_wr", ascending=False).head(k)
    return over, under


PAIRS = [("jng", "mid"), ("bot", "sup"), ("top", "jng")]


def synergies(d: pd.DataFrame, champ: pd.DataFrame, prior: float = 20.0, min_games: int = 8) -> pd.DataFrame:
    """Winrate ajustado de parejas frente a lo esperable sumando cada campeón por separado."""
    resid_ind = dict(zip(champ["champion"], champ["adj_wr"] - 0.5, strict=True))
    rows = []
    d = d.assign(resid=d["result"] - d["expected"])
    for a, b in PAIRS:
        g = d.groupby([a, b]).agg(n=("gameid", "count"), wins=("result", "sum"), resid=("resid", "sum")).reset_index()
        g = g[g["n"] >= min_games]
        for r in g.itertuples(index=False):
            pair_adj = 0.5 + r.resid / (r.n + prior)
            expected = 0.5 + resid_ind.get(getattr(r, a), 0) + resid_ind.get(getattr(r, b), 0)
            rows.append({"pair": f"{a}-{b}", "champ_a": getattr(r, a), "champ_b": getattr(r, b), "n": r.n,
                         "winrate": r.wins / r.n, "adj_wr": pair_adj, "expected_from_individuals": expected,
                         "synergy": pair_adj - expected})
    return pd.DataFrame(rows).sort_values("synergy", ascending=False) if rows else pd.DataFrame(
        columns=["pair", "champ_a", "champ_b", "n", "winrate", "adj_wr", "expected_from_individuals", "synergy"])


def archetypes(d: pd.DataFrame, engine=None) -> pd.DataFrame:
    tags = db.read_sql("SELECT champion, tags FROM dim_champion", engine=engine)
    tag_map = {c: set(str(t).split("|")) if isinstance(t, str) else set() for c, t in zip(tags["champion"], tags["tags"], strict=True)}

    def label(row) -> str:
        counts = {a: sum(a in tag_map.get(row[p], set()) for p in POSITIONS) for a in ARCHETYPES}
        # engage y teamfight van juntos
        counts["engage"] += counts.pop("teamfight")
        best = max(counts, key=counts.get)
        return best if counts[best] >= 2 else "mixto"

    out = d[["gameid", "side", "result", "expected"]].copy()
    out["archetype"] = d.apply(label, axis=1)
    return out


def archetype_tables(arch: pd.DataFrame, prior: float = 20.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    a = arch.assign(resid=arch["result"] - arch["expected"])
    summ = a.groupby("archetype").agg(n=("gameid", "count"), winrate=("result", "mean"), resid=("resid", "sum"))
    summ["adj_wr"] = 0.5 + summ["resid"] / (summ["n"] + prior)
    summ["share"] = summ["n"] / summ["n"].sum()
    opp = a[["gameid", "side", "archetype"]].copy()
    opp["side"] = np.where(opp["side"] == "Blue", "Red", "Blue")
    m = a.merge(opp.rename(columns={"archetype": "opp_archetype"}), on=["gameid", "side"])
    mat = m.groupby(["archetype", "opp_archetype"]).agg(n=("gameid", "count"), resid=("resid", "sum")).reset_index()
    mat["adj_wr"] = 0.5 + mat["resid"] / (mat["n"] + prior)
    return summ.drop(columns="resid").reset_index().sort_values("n", ascending=False), mat
