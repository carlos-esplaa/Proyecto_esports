"""Modelo de recomendación de draft: regresión logística con campeones, lado y nivel de los equipos.

Cada partida se representa desde el lado azul: +1 por cada campeón azul, -1 por cada rojo, más la
diferencia de Elo previa (para que el modelo no atribuya al campeón lo que es mérito del equipo) y el
intercepto (ventaja de lado). Regularización L2 fuerte porque hay muchos campeones y pocas partidas.

Se evalúa walk-forward: se entrena con los `window` parches anteriores y se prueba en el siguiente, que
el modelo no ha visto. Así se mide también cuánto envejece el modelo cuando cambia el meta.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

from ..common.ml import logistic
from ..config import POSITIONS


def to_games(d: pd.DataFrame) -> pd.DataFrame:
    """Una fila por partida (perspectiva azul) a partir de la tabla equipo-partida."""
    b = d[d["side"] == "Blue"].set_index("gameid")
    r = d[d["side"] == "Red"].set_index("gameid")
    idx = b.index.intersection(r.index)
    b, r = b.loc[idx], r.loc[idx]
    g = pd.DataFrame({"patch_order": b["patch_order"], "date": b["date"], "y": b["result"].astype(int),
                      "elo_diff": (b["elo_pre"] - b["opp_elo_pre"]).fillna(0) / 400.0})
    for pos in POSITIONS:
        g[f"b_{pos}"] = b[pos]
        g[f"r_{pos}"] = r[pos]
    return g.reset_index()


@dataclass
class DraftModel:
    champions: list[str]
    model: object
    use_elo: bool = True

    def _X(self, g: pd.DataFrame):
        idx = {c: i for i, c in enumerate(self.champions)}
        rows, cols, vals = [], [], []
        for i, row in enumerate(g.itertuples(index=False)):
            for pos in POSITIONS:
                for side, sign in (("b", 1.0), ("r", -1.0)):
                    c = getattr(row, f"{side}_{pos}")
                    if c in idx:
                        rows.append(i)
                        cols.append(idx[c])
                        vals.append(sign)
        X = sparse.csr_matrix((vals, (rows, cols)), shape=(len(g), len(self.champions)))
        if self.use_elo:
            # x10: el coeficiente del Elo queda 10 veces más pequeño y la penalización L2 (cuadrática) casi no
            # le afecta. Solo se regulariza a los campeones, que son los que tienen pocas partidas.
            X = sparse.hstack([X, sparse.csr_matrix(10.0 * g[["elo_diff"]].to_numpy())]).tocsr()
        return X

    @classmethod
    def fit(cls, g: pd.DataFrame, C: float = 0.3, use_elo: bool = True) -> DraftModel:
        champs = sorted(set(np.concatenate([g[f"{s}_{p}"].to_numpy() for s in "br" for p in POSITIONS])))
        m = cls(champs, logistic(C=C), use_elo)
        m.model.fit(m._X(g), g["y"])
        return m

    def predict(self, g: pd.DataFrame) -> np.ndarray:
        return self.model.predict_proba(self._X(g))[:, 1]

    def champion_effects(self) -> pd.Series:
        return pd.Series(self.model.coef_[0][: len(self.champions)], index=self.champions)


def _metrics(y, p) -> dict:
    return {"log_loss": log_loss(y, np.clip(p, 1e-6, 1 - 1e-6), labels=[0, 1]), "brier": brier_score_loss(y, p),
            "auc": roc_auc_score(y, p) if len(set(y)) > 1 else np.nan, "n": len(y)}


C_GRID = (0.01, 0.03, 0.1, 0.3, 1.0)


def choose_C(tr: pd.DataFrame, use_elo: bool = True) -> float:
    """Elige la regularización validando en el último parche de la ventana de entrenamiento."""
    last = tr["patch_order"].max()
    fit, val = tr[tr["patch_order"] < last], tr[tr["patch_order"] == last]
    if len(val) < 10 or len(fit) < 50:
        return 0.1
    scores = {}
    for c in C_GRID:
        p = DraftModel.fit(fit, C=c, use_elo=use_elo).predict(val)
        scores[c] = log_loss(val["y"], np.clip(p, 1e-6, 1 - 1e-6), labels=[0, 1])
    return min(scores, key=scores.get)


def walk_forward(g: pd.DataFrame, window: int, test_patches: int, C: float | None = None
                 ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Entrena con `window` parches y evalúa en el siguiente, para los últimos `test_patches` parches.

    Si `C` es None se elige en cada paso con `choose_C` (sin mirar el parche de prueba).
    """
    orders = sorted(g["patch_order"].unique())
    tests = orders[-test_patches:]
    rows, preds = [], []
    for t in tests:
        prev = [o for o in orders if o < t][-window:]
        tr, te = g[g["patch_order"].isin(prev)], g[g["patch_order"] == t]
        if len(te) < 10 or len(tr) < 50:
            continue
        c_full = C or choose_C(tr, True)
        c_ch = C or choose_C(tr, False)
        full = DraftModel.fit(tr, C=c_full, use_elo=True).predict(te)
        champs_only = DraftModel.fit(tr, C=c_ch, use_elo=False).predict(te)
        elo_only = logistic(C=10.0).fit(tr[["elo_diff"]], tr["y"]).predict_proba(te[["elo_diff"]])[:, 1]
        side_only = np.full(len(te), tr["y"].mean())
        for name, p in (("Campeones + Elo + lado", full), ("Solo campeones + lado", champs_only),
                        ("Solo Elo + lado", elo_only), ("Solo lado (referencia)", side_only)):
            rows.append({"test_patch_order": t, "model": name, "C": c_full if name.startswith("Campeones +") else
                         c_ch if name.startswith("Solo campeones") else np.nan, **_metrics(te["y"], p)})
        preds.append(pd.DataFrame({"gameid": te["gameid"], "patch_order": t, "y": te["y"], "p_full": full,
                                   "p_elo": elo_only}))
    res = pd.DataFrame(rows)
    allp = pd.concat(preds) if preds else pd.DataFrame()
    return res, allp


def recommend(model: DraftModel, side: str, ally: dict[str, str], enemy: dict[str, str], bans: list[str],
              role: str, role_pool: dict[str, set[str]], presence: pd.Series, elo_diff: float = 0.0,
              top_k: int = 5, min_presence: float = 0.02) -> pd.DataFrame:
    """Sugiere picks para `role` dado un draft parcial. `ally`/`enemy` son {rol: campeón} ya elegidos."""
    used = set(ally.values()) | set(enemy.values()) | set(bans)
    cands = [c for c in role_pool.get(role, set()) if c not in used and presence.get(c, 0) >= min_presence
             and c in model.champions]

    def row(extra: dict[str, str | None]) -> dict:
        blue, red = (ally, enemy) if side == "Blue" else (enemy, ally)
        r = {"elo_diff": elo_diff if side == "Blue" else -elo_diff}
        for pos in POSITIONS:
            r[f"b_{pos}"] = (extra if side == "Blue" else {}).get(pos) or blue.get(pos)
            r[f"r_{pos}"] = (extra if side == "Red" else {}).get(pos) or red.get(pos)
        return r

    base = pd.DataFrame([row({})])
    p0 = model.predict(base)[0]
    grid = pd.DataFrame([row({role: c}) for c in cands])
    if grid.empty:
        return pd.DataFrame(columns=["champion", "win_prob", "delta", "presence"])
    p = model.predict(grid)
    if side == "Red":
        p, p0 = 1 - p, 1 - p0
    out = pd.DataFrame({"champion": cands, "win_prob": p, "delta": p - p0,
                        "presence": [presence.get(c, 0) for c in cands]})
    return out.sort_values("win_prob", ascending=False).head(top_k).reset_index(drop=True)


def suggest_bans(model: DraftModel, enemy_pool: pd.Series, top_k: int = 5) -> pd.DataFrame:
    """Bans: campeones que más ayudan al rival, ponderados por la frecuencia con que el rival los elige.

    El efecto de un campeón es simétrico (coeficiente > 0 = ayuda a quien lo elija, sea azul o rojo), así
    que la amenaza no depende del lado: efecto x cuota de picks del rival.
    """
    eff = model.champion_effects()
    rows = [{"champion": c, "enemy_pick_share": s, "effect": eff[c], "threat": eff[c] * s}
            for c, s in enemy_pool.items() if c in eff.index]
    df = pd.DataFrame(rows, columns=["champion", "enemy_pick_share", "effect", "threat"])
    return df.sort_values("threat", ascending=False).head(top_k).reset_index(drop=True)
