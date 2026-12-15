"""Perfiles de estilo por rol con clustering (p. ej. top agresivo frente a top tanque)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

# Qué significa estar por encima (+) o por debajo (-) en cada variable de estilo
STYLE_WORDS = {
    "damageshare": ("carry de daño", "poco daño"),
    "earnedgoldshare": ("consume recursos", "juega con pocos recursos"),
    "dtpm_share": ("frontline / absorbe daño", "evita el daño"),
    "kp": ("presente en todo el mapa", "juega aislado"),
    "vspm": ("control de visión", "poca visión"),
    "early_involvement": ("agresivo en early", "early pasivo"),
    "deaths": ("arriesgado", "conservador"),
    "cspm": ("farmeador", "poco farmeo"),
}


def _name_cluster(center: pd.Series) -> str:
    top = center.abs().sort_values(ascending=False).index[:2]
    words = [STYLE_WORDS[f][0] if center[f] > 0 else STYLE_WORDS[f][1] for f in top if f in STYLE_WORDS]
    return " · ".join(words) if words else "perfil equilibrado"


def fit_styles(seasons: pd.DataFrame, features: list[str], min_games: int, seed: int = 42) -> pd.DataFrame:
    """Asigna un cluster de estilo a cada jugador-temporada con muestra suficiente, rol a rol.

    Se elige k entre 2 y 3 por silueta. LEC y ERL se agrupan juntas para poder comparar con referentes.
    """
    cols = [f"zs_{f}" for f in features]
    out = []
    for _pos, part in seasons[seasons["games"] >= min_games].groupby("position"):
        X = part[cols].fillna(0).to_numpy()
        Xs = StandardScaler().fit_transform(X)
        best = None
        for k in (2, 3):  # máx. 3: la paleta categórica solo es segura para daltonismo hasta 3
            if len(part) <= k * 5:
                continue
            km = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(Xs)
            s = silhouette_score(Xs, km.labels_)
            if best is None or s > best[0]:
                best = (s, km)
        if best is None:
            continue
        sil, km = best
        part = part.copy()
        part["style_cluster"] = km.labels_
        centers = part.groupby("style_cluster")[cols].mean()
        centers.columns = features
        names = {c: _name_cluster(centers.loc[c]) for c in centers.index}
        # Desempata nombres repetidos
        seen: dict[str, int] = {}
        for c in sorted(names):
            n = names[c]
            seen[n] = seen.get(n, 0) + 1
            if seen[n] > 1:
                names[c] = f"{n} ({seen[n]})"
        part["style"] = part["style_cluster"].map(names)
        part["style_silhouette"] = round(float(sil), 3)
        out.append(part[["playerid", "year", "position", "level", "style_cluster", "style", "style_silhouette"]])
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(
        columns=["playerid", "year", "position", "level", "style_cluster", "style", "style_silhouette"])


def similar_players(candidates: pd.DataFrame, references: pd.DataFrame, features: list[str],
                    top_k: int = 3) -> pd.DataFrame:
    """Para cada candidato, los `top_k` referentes del mismo rol con perfil más parecido (coseno)."""
    rows = []
    for pos, cand in candidates.groupby("position"):
        ref = references[references["position"] == pos]
        if ref.empty:
            continue
        A = cand[features].fillna(0).to_numpy()
        B = ref[features].fillna(0).to_numpy()
        A = A / (np.linalg.norm(A, axis=1, keepdims=True) + 1e-9)
        B = B / (np.linalg.norm(B, axis=1, keepdims=True) + 1e-9)
        sim = A @ B.T
        for i, pid in enumerate(cand["playerid"]):
            order = np.argsort(-sim[i])[:top_k]
            for rank, j in enumerate(order, start=1):
                rows.append({"playerid": pid, "rank": rank, "ref_playerid": ref["playerid"].iat[j],
                             "ref_playername": ref["playername"].iat[j], "ref_teamname": ref["teamname"].iat[j],
                             "similarity": round(float(sim[i, j]), 3)})
    return pd.DataFrame(rows)
