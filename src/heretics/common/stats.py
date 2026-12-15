"""Estadística compartida: intervalos, suavizado para muestras pequeñas y validación."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def wilson_ci(wins, n, z: float = 1.96) -> tuple[np.ndarray, np.ndarray]:
    """Intervalo de Wilson para una proporción (mejor que el normal con n pequeño)."""
    wins = np.asarray(wins, dtype=float)
    n = np.asarray(n, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.where(n > 0, wins / n, np.nan)
        denom = 1 + z**2 / n
        centre = (p + z**2 / (2 * n)) / denom
        half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return centre - half, centre + half


def shrunk_rate(wins, n, prior_mean: float = 0.5, prior_strength: float = 20.0) -> np.ndarray:
    """Media Beta-Binomial: (wins + m*k) / (n + k). Con pocas partidas se queda cerca de la media."""
    wins = np.asarray(wins, dtype=float)
    n = np.asarray(n, dtype=float)
    return (wins + prior_mean * prior_strength) / (n + prior_strength)


def shrink_mean(mean, n, k: float = 10.0, prior: float = 0.0) -> np.ndarray:
    """Encoge una media hacia `prior` según n/(n+k)."""
    mean = np.asarray(mean, dtype=float)
    n = np.asarray(n, dtype=float)
    w = n / (n + k)
    return w * mean + (1 - w) * prior


def reliability_label(n, reliable: int, minimum: int) -> np.ndarray:
    n = np.asarray(n)
    return np.where(n >= reliable, "alta", np.where(n >= minimum, "media", "baja"))


def bootstrap_corr(x, y, method: str = "spearman", n_boot: int = 2000, seed: int = 0) -> dict:
    """Correlación con intervalo bootstrap al 95%."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y = x[ok], y[ok]
    n = len(x)
    if n < 4:
        return {"r": np.nan, "lo": np.nan, "hi": np.nan, "p": np.nan, "n": n}
    f = stats.spearmanr if method == "spearman" else stats.pearsonr
    r, p = f(x, y)
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        if np.unique(x[idx]).size > 1 and np.unique(y[idx]).size > 1:
            boots.append(f(x[idx], y[idx])[0])
    lo, hi = np.nanpercentile(boots, [2.5, 97.5]) if boots else (np.nan, np.nan)
    return {"r": float(r), "lo": float(lo), "hi": float(hi), "p": float(p), "n": int(n)}


def pct_rank(s: pd.Series) -> pd.Series:
    """Percentil 0-100 dentro de la serie."""
    return s.rank(pct=True) * 100


def brier(y, p) -> float:
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return float(np.mean((p - y) ** 2))


def expected_calibration_error(y, p, bins: int = 10) -> float:
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    ece = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            ece += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(ece)


def calibration_table(y, p, bins: int = 10) -> pd.DataFrame:
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    rows = []
    for b in range(bins):
        m = idx == b
        if m.sum():
            lo, hi = wilson_ci(y[m].sum(), m.sum())
            rows.append({"bin": b, "p_mean": p[m].mean(), "y_mean": y[m].mean(), "n": int(m.sum()),
                         "lo": float(lo), "hi": float(hi)})
    return pd.DataFrame(rows)
