"""La herramienta en directo calcula en el navegador con los coeficientes exportados: aquí se reproduce esa
misma fórmula en Python y se compara con el modelo original, para que la página no se desvíe del modelo."""
import numpy as np
import pandas as pd

from heretics.live import LIVE_FEATURES
from heretics.winprob.modeling import LogitByMinute


def _browser_formula(payload, minute, gold, kills, elo_logit):
    m = minute / payload["minute_div"]
    x = [gold, kills, elo_logit]
    z = x + [v * m for v in x] + [m]
    s = payload["intercept"] + sum(c * (v - mu) / sd for c, v, mu, sd in
                                   zip(payload["coef"], z, payload["mean"], payload["scale"], strict=True))
    return 1 / (1 + np.exp(-s))


def test_live_formula_matches_model():
    rng = np.random.default_rng(0)
    n = 4000
    df = pd.DataFrame({"minute": rng.choice([10, 15, 20, 25], n), "gold_diff": rng.normal(0, 3000, n),
                       "kill_diff": rng.normal(0, 4, n).round(), "elo_logit": rng.normal(0.1, 0.5, n)})
    z = 0.0006 * df["gold_diff"] * (1 + df["minute"] / 40) + 0.05 * df["kill_diff"] + 0.8 * df["elo_logit"]
    df["y"] = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)
    mdl = LogitByMinute(LIVE_FEATURES).fit(df)
    sc, lr = mdl.model.steps[0][1], mdl.model.steps[-1][1]
    payload = {"mean": list(sc.mean_), "scale": list(sc.scale_), "coef": list(lr.coef_[0]),
               "intercept": float(lr.intercept_[0]), "minute_div": 30.0}
    test = pd.DataFrame({"minute": [12.5, 18, 27], "gold_diff": [1500, -2500, 4000], "kill_diff": [2, -3, 5],
                         "elo_logit": [0.3, -0.2, 0.0]})
    expected = mdl.predict(test)
    got = [_browser_formula(payload, *row) for row in test[["minute", "gold_diff", "kill_diff", "elo_logit"]].to_numpy()]
    assert np.allclose(expected, got, atol=1e-9)
