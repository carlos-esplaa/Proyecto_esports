"""Validación histórica: ¿las métricas en ERL anticipaban el rendimiento de quienes saltaron a LEC?"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from ..common.stats import bootstrap_corr


def promotion_cases(seasons: pd.DataFrame, min_erl_games: int, min_lec_games: int = 10) -> pd.DataFrame:
    """Jugadores con temporada en ERL inmediatamente anterior a su primera temporada en LEC."""
    s = seasons.copy()
    erl = s[s["level"] == "erl"].copy()
    lec = s[s["level"] == "top"].copy()
    # Percentiles dentro de su año y rol (contra el resto de su nivel)
    erl_ok = erl[erl["games"] >= min_erl_games].copy()
    erl_ok["pre_pct"] = erl_ok.groupby(["year", "position"])["score"].rank(pct=True) * 100
    erl_ok["pre_kda_pct"] = erl_ok.groupby(["year", "position"])["raw_kda"].rank(pct=True) * 100
    erl_ok["pre_wr_pct"] = erl_ok.groupby(["year", "position"])["winrate"].rank(pct=True) * 100
    lec_ok = lec[lec["games"] >= min_lec_games].copy()
    lec_ok["lec_pct"] = lec_ok.groupby(["year", "position"])["composite"].rank(pct=True) * 100
    first_lec = lec.groupby("playerid")["year"].min()
    rows = []
    for pid, y in first_lec.items():
        pre = erl_ok[(erl_ok["playerid"] == pid) & (erl_ok["year"] < y)]
        post = lec_ok[(lec_ok["playerid"] == pid) & (lec_ok["year"] == y)]
        if pre.empty or post.empty:
            continue
        pre = pre.sort_values("year").iloc[-1]
        post = post.iloc[0]
        rows.append({
            "playerid": pid, "playername": post["playername"], "position": post["position"],
            "erl_year": int(pre["year"]), "erl_league": pre["league"], "erl_games": int(pre["games"]),
            "pre_score": pre["score"], "pre_pct": pre["pre_pct"], "pre_kda_pct": pre["pre_kda_pct"],
            "pre_wr_pct": pre["pre_wr_pct"], "lec_year": int(y), "lec_team": post["teamname"],
            "lec_games": int(post["games"]), "lec_composite": post["composite"], "lec_pct": post["lec_pct"],
        })
    cols = ["playerid", "playername", "position", "erl_year", "erl_league", "erl_games", "pre_score", "pre_pct",
            "pre_kda_pct", "pre_wr_pct", "lec_year", "lec_team", "lec_games", "lec_composite", "lec_pct"]
    return pd.DataFrame(rows, columns=cols)  # con columnas aunque no haya casos (p. ej. una sola temporada)


def validate(cases: pd.DataFrame, seasons: pd.DataFrame, min_erl_games: int, seed: int = 42) -> dict:
    """Correlaciones con intervalo bootstrap, comparadas con dos atajos ingenuos (KDA y winrate)."""
    res = {"n_cases": int(len(cases))}
    if len(cases) >= 4:
        res["score"] = bootstrap_corr(cases["pre_pct"], cases["lec_pct"], seed=seed)
        res["baseline_kda"] = bootstrap_corr(cases["pre_kda_pct"], cases["lec_pct"], seed=seed)
        res["baseline_winrate"] = bootstrap_corr(cases["pre_wr_pct"], cases["lec_pct"], seed=seed)
        top = cases["pre_pct"] >= cases["pre_pct"].median()
        good = cases["lec_pct"] >= 50
        res["hit_rate_top_half"] = float(good[top].mean())
        res["hit_rate_bottom_half"] = float(good[~top].mean()) if (~top).any() else np.nan
    # ¿Los que ascendieron ya tenían mejor score que el resto de ERL ese año?
    erl = seasons[(seasons["level"] == "erl") & (seasons["games"] >= min_erl_games)].copy()
    erl["pct"] = erl.groupby(["year", "position"])["score"].rank(pct=True)
    promoted = set(zip(cases["playerid"], cases["erl_year"], strict=False))
    erl["promoted"] = [(p, y) in promoted for p, y in zip(erl["playerid"], erl["year"], strict=True)]
    if erl["promoted"].nunique() == 2:
        res["auc_score_vs_promotion"] = float(roc_auc_score(erl["promoted"], erl["pct"]))
    return res
