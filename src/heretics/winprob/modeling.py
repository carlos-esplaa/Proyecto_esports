"""Datos, modelos y evaluación de probabilidad de victoria.

Versión 1 — competitivo: instantáneas de Oracle's Elixir a los 10, 15, 20 y 25 minutos (oro, XP, CS y
kills). OJO: OE también trae totales de final de partida (dragones, barones, torres) y "primer dragón /
primera torre" sin minuto; usarlos como variables a los 15 sería fuga de información, así que NO se usan.

Versión 2 — ranked: timelines minuto a minuto (API de Riot, o el generador demo) con objetivos fechados.

Siempre se separa train/test por FECHA de partida (nunca por filas ni minutos de una misma partida).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .. import db
from ..common.ml import logistic
from ..common.stats import expected_calibration_error
from ..config import RIOT_DIR, Settings
from ..data.ingest import DEMO_DIR

PRO_FEATURES = ["gold_diff", "xp_diff", "cs_diff", "kill_diff"]
SHARED_FEATURES = ["gold_diff", "xp_diff", "kill_diff"]          # disponibles en pro y en ranked
RANKED_FEATURES = ["gold_diff", "xp_diff", "kill_diff", "tower_diff", "inhib_diff", "dragon_diff", "soul",
                   "herald_diff", "grub_diff", "baron_active", "elder_active"]


# ---------------------------------------------------------------------------
# Datos
# ---------------------------------------------------------------------------

def pro_snapshots(settings: Settings, engine=None) -> pd.DataFrame:
    """Una fila por partida y minuto (10/15/20/25), desde el lado azul."""
    lg = settings.top_leagues + settings.erl_leagues + settings.cross_leagues
    where = "" if settings.is_demo else "AND g.league IN (" + ", ".join(f"'{x}'" for x in lg) + ")"
    t = db.read_sql(f"""
        SELECT t.*, g.date, g.league, g.year, g.gamelength, e.expected AS elo_expected
        FROM fact_team_game t JOIN fact_game g ON g.gameid = t.gameid
        LEFT JOIN feat_team_elo e ON e.gameid = t.gameid AND e.teamid = t.teamid
        WHERE t.side = 'Blue' {where}""", engine=engine, parse_dates=["date"])
    rows = []
    for m in (10, 15, 20, 25):
        part = t[t[f"golddiffat{m}"].notna() & (t["gamelength"] >= m * 60)]
        rows.append(pd.DataFrame({
            "gameid": part["gameid"], "date": part["date"], "league": part["league"], "minute": m,
            "gold_diff": part[f"golddiffat{m}"], "xp_diff": part[f"xpdiffat{m}"], "cs_diff": part[f"csdiffat{m}"],
            "kill_diff": part[f"killsat{m}"] - part[f"deathsat{m}"], "y": part["result"].astype(int),
            "elo_expected": part["elo_expected"], "game_length": part["gamelength"] / 60,
        }))
    df = pd.concat(rows, ignore_index=True)
    return df.dropna(subset=PRO_FEATURES)


def ranked_frames(settings: Settings) -> pd.DataFrame | None:
    path = (DEMO_DIR / "ranked_frames.csv.gz") if settings.is_demo else (RIOT_DIR / "frames.csv.gz")
    if not path.exists():
        return None
    f = pd.read_csv(path, parse_dates=["game_date"])
    f = f.rename(columns={"match_id": "gameid", "game_date": "date", "blue_win": "y"})
    f["kill_diff"] = f["blue_kills"] - f["red_kills"]
    f["tower_diff"] = f["blue_towers"] - f["red_towers"]
    f["inhib_diff"] = f["blue_inhibs"] - f["red_inhibs"]
    f["dragon_diff"] = f["blue_dragons"] - f["red_dragons"]
    f["soul"] = f["blue_soul"] - f["red_soul"]
    f["herald_diff"] = f["blue_heralds"] - f["red_heralds"]
    f["grub_diff"] = f["blue_grubs"] - f["red_grubs"]
    f["baron_active"] = f["blue_baron_active"] - f["red_baron_active"]
    f["elder_active"] = f["blue_elder_active"] - f["red_elder_active"]
    f["kills_in_minute"] = f.groupby("gameid")["blue_kills"].diff().fillna(f["blue_kills"]) + \
        f.groupby("gameid")["red_kills"].diff().fillna(f["red_kills"])
    return f


def time_split(df: pd.DataFrame, test_from: str | None = None, frac: float = 0.25) -> tuple[pd.DataFrame, pd.DataFrame, pd.Timestamp]:
    """Corte por fecha de partida: todas las filas de una partida caen del mismo lado."""
    game_dates = df.groupby("gameid")["date"].first().sort_values()
    cut = pd.Timestamp(test_from) if test_from else game_dates.iloc[int(len(game_dates) * (1 - frac))]
    test_ids = set(game_dates[game_dates >= cut].index)
    tr, te = df[~df["gameid"].isin(test_ids)], df[df["gameid"].isin(test_ids)]
    assert not (set(tr["gameid"]) & set(te["gameid"])), "fuga: una partida en train y test"
    return tr, te, cut


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------

def _interact(df: pd.DataFrame, feats: list[str]) -> np.ndarray:
    """Variables + variables x minuto: el valor de una ventaja cambia con el tiempo."""
    m = df["minute"].to_numpy()[:, None] / 30.0
    X = df[feats].to_numpy(dtype=float)
    return np.hstack([X, X * m, m])


class LogitByMinute:
    """Regresión logística con interacciones con el minuto (referencia sencilla e interpretable)."""

    def __init__(self, feats: list[str], C: float = 1.0):
        self.feats = feats
        self.model = make_pipeline(StandardScaler(), logistic(C=C))

    def fit(self, df: pd.DataFrame):
        self.model.fit(_interact(df, self.feats), df["y"])
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return self.model.predict_proba(_interact(df, self.feats))[:, 1]


class Boosting:
    """Gradient boosting (histogramas) con el minuto como variable."""

    def __init__(self, feats: list[str], seed: int = 42):
        self.feats = feats
        self.model = HistGradientBoostingClassifier(max_depth=4, learning_rate=0.06, max_iter=400, l2_regularization=1.0,
                                                    early_stopping=True, validation_fraction=0.15, random_state=seed)

    def fit(self, df: pd.DataFrame):
        self.model.fit(df[self.feats + ["minute"]], df["y"])
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return self.model.predict_proba(df[self.feats + ["minute"]])[:, 1]


def metrics(y, p) -> dict:
    y = np.asarray(y)
    p = np.clip(np.asarray(p), 1e-6, 1 - 1e-6)
    return {"n": len(y), "brier": brier_score_loss(y, p), "log_loss": log_loss(y, p, labels=[0, 1]),
            "auc": roc_auc_score(y, p) if len(set(y)) > 1 else np.nan, "accuracy": float(((p > 0.5) == y).mean()),
            "ece": expected_calibration_error(y, p)}


def by_minute(te: pd.DataFrame, preds: dict[str, np.ndarray], minutes=None) -> pd.DataFrame:
    rows = []
    for name, p in preds.items():
        d = te.assign(p=p)
        ms = minutes or sorted(d["minute"].unique())
        for m in ms:
            part = d[d["minute"] == m]
            if len(part) > 20 and part["y"].nunique() == 2:
                rows.append({"model": name, "minute": m, **metrics(part["y"], part["p"])})
        rows.append({"model": name, "minute": "todas", **metrics(d["y"], d["p"])})
    return pd.DataFrame(rows)
