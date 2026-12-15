"""Tests unitarios rápidos de la base común."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from heretics.common import stats
from heretics.common.elo import compute_elo, expected
from heretics.data import cleaning
from heretics.data.oe_schema import OE_COLUMNS
from heretics.data.oracles_elixir import normalize_patch, read_oe_csv
from heretics.data.riot_api import parse_timeline
from heretics.winprob.modeling import time_split

FIX = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("raw,expected_", [("14.1", "14.01"), ("14.10", "14.10"), (14.05, "14.05"),
                                           ("3.15", "3.15"), (None, None)])
def test_normalize_patch(raw, expected_):
    assert normalize_patch(raw) == expected_


def test_normalize_name_handles_case_spaces_and_invisible_chars():
    assert cleaning.normalize_name("  Caps​ ") == "caps"
    assert cleaning.normalize_name("CAPS") == cleaning.normalize_name("caps")
    assert cleaning.normalize_name(None) is None


def test_resolve_ids_fills_missing_player_ids_from_alias_table():
    df = pd.DataFrame({
        "playername": ["Kaiser", "kaiser ", "KAISER", "Other"],
        "playerid": ["oe:player:1", None, None, None],
        "teamid": ["t1", "t1", "t1", "t2"], "year": [2025] * 4,
    })
    out, alias, rep = cleaning.resolve_ids(df, "player")
    assert list(out["playerid"][:3]) == ["oe:player:1"] * 3
    assert out["playerid"].iat[3].startswith("unresolved:")
    assert rep["resolved_team_year"] == 2 and rep["unresolved"] == 1


def test_read_oe_csv_keeps_patch_as_text(tmp_path):
    row = {c: "" for c in OE_COLUMNS}
    row.update({"gameid": "G1", "league": "LEC", "year": 2025, "date": "2025-01-18 17:00:00", "patch": "15.10",
                "side": "Blue", "position": "team", "playername": "", "playerid": "", "teamname": "T",
                "teamid": "oe:team:1", "champion": "", "gamelength": 1800, "result": 1, "kills": 10,
                "deaths": 5, "assists": 20})
    p = tmp_path / "2025_LoL_esports_match_data_from_OraclesElixir.csv"
    pd.DataFrame([row]).to_csv(p, index=False)
    df = read_oe_csv(p)
    assert df["patch"].iat[0] == "15.10"
    assert pd.api.types.is_datetime64_any_dtype(df["date"])


def test_wilson_and_shrinkage():
    lo, hi = stats.wilson_ci(np.array([5]), np.array([10]))
    assert 0.2 < lo[0] < 0.5 < hi[0] < 0.8
    assert stats.shrunk_rate(3, 3, 0.5, 20)[()] < 0.6       # 3/3 con prior fuerte no es 100%
    assert stats.shrink_mean(2.0, 0, k=10)[()] == 0.0


def test_elo_uses_only_past_information():
    games = pd.DataFrame({"gameid": ["a", "b"], "date": pd.to_datetime(["2025-01-01", "2025-01-02"]),
                          "year": [2025, 2025], "blue_teamid": ["X", "X"], "red_teamid": ["Y", "Y"],
                          "blue_win": [1, 1]})
    e = compute_elo(games)
    first = e[(e.gameid == "a") & (e.teamid == "X")].iloc[0]
    second = e[(e.gameid == "b") & (e.teamid == "X")].iloc[0]
    assert first.elo_pre == 1500 and second.elo_pre > 1500
    assert abs(expected(1600, 1500) + expected(1500, 1600) - 1) < 1e-9


def test_parse_riot_timeline():
    tl = json.loads((FIX / "timeline_min.json").read_text())
    f = parse_timeline(tl)
    last = f.iloc[-1]
    assert list(f["minute"]) == [1, 2, 3]
    assert f["gold_diff"].tolist() == [0, 1000, 1000]
    assert last.blue_kills == 1 and last.red_kills == 1      # la ejecución cuenta para el rival de la víctima
    assert last.blue_towers == 1 and last.blue_dragons == 1 and last.red_barons == 1 and last.blue_grubs == 1
    assert last.red_baron_active == 1 and last.blue_win == 1


def test_time_split_has_no_game_in_both_sides():
    df = pd.DataFrame({"gameid": np.repeat([f"g{i}" for i in range(20)], 4),
                       "date": np.repeat(pd.date_range("2025-01-01", periods=20), 4),
                       "minute": np.tile([10, 15, 20, 25], 20), "y": 1})
    tr, te, cut = time_split(df)
    assert not set(tr.gameid) & set(te.gameid)
    assert tr["date"].max() < te["date"].min()
