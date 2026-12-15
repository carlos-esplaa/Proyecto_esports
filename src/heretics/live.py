"""Herramienta en directo: exporta los modelos y tablas que usa la página directo.html.

    python -m heretics live            # escribe <reports>/directo/datos_directo.json y RESULTADOS.md

La página funciona sin servidor: todo el cálculo (probabilidad del draft, sugerencias de picks y bans,
probabilidad de victoria durante la partida) se hace en el navegador con los coeficientes exportados aquí.

Dos modelos:
- **Draft** (el del proyecto 3): regresión logística con un efecto por campeón, la diferencia de Elo y el lado,
  entrenada con los últimos parches. Se añaden los enfrentamientos por línea (mismo rol, equipos rivales)
  con el resultado corregido por Elo y suavizado, y los pools de campeones de cada equipo.
- **Partida en directo**: regresión logística con interacción por minuto, como la del proyecto 4, pero solo
  con lo que se ve en la retransmisión (diferencia de oro y de kills) más el nivel previo de los equipos
  (logit del Elo esperado). Se evalúa con la misma separación por fecha y se exporta reentrenada con todo.
"""
from __future__ import annotations

import json
import logging

import numpy as np
import pandas as pd

from . import db
from .common.elo import BLUE_BONUS
from .common.report import md_table
from .config import POSITION_LABELS, POSITIONS, Settings, get_settings
from .draft import analysis as A
from .draft import model as DM
from .winprob import modeling as W

log = logging.getLogger(__name__)

LIVE_FEATURES = ["gold_diff", "kill_diff", "elo_logit"]
MATCHUP_PATCHES = 25      # los enfrentamientos necesitan más muestra que los efectos por campeón
MATCHUP_PRIOR = 150.0     # encogimiento fuerte: en profesional casi no hay señal de counter (ver matchup_signal)
SYNERGY_PRIOR = 100.0
MIN_MATCHUP_GAMES = 3


def _r(x, nd=4):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), nd)


# ---------------------------------------------------------------------------
# Draft
# ---------------------------------------------------------------------------

def matchup_rows(w: pd.DataFrame) -> pd.DataFrame:
    """Una fila por partida y posición en orientación canónica (a < o): residuo, residuo sin la fuerza de
    cada campeón (spec) y victoria de a."""
    b = w[w["side"] == "Blue"].set_index("gameid")
    r = w[w["side"] == "Red"].set_index("gameid")
    idx = b.index.intersection(r.index)
    b, r = b.loc[idx], r.loc[idx]
    res, y = (b["result"] - b["expected"]).to_numpy(), b["result"].to_numpy()
    mu = pd.concat([pd.DataFrame({"pos": p, "a": b[p].to_numpy(), "o": r[p].to_numpy(), "res": res, "y": y})
                    for p in POSITIONS]).dropna()
    flip = (mu["a"] > mu["o"]).to_numpy()
    mu.loc[flip, ["a", "o"]] = mu.loc[flip, ["o", "a"]].to_numpy()
    mu.loc[flip, "res"] = -mu.loc[flip, "res"]
    mu.loc[flip, "y"] = 1 - mu.loc[flip, "y"]
    long = pd.concat([mu.assign(c=mu["a"], x=mu["res"]), mu.assign(c=mu["o"], x=-mu["res"])])
    strength = long.groupby("c")["x"].mean()
    mu["spec"] = mu["res"] - mu["a"].map(strength) + mu["o"].map(strength)
    return mu


def matchup_signal(d: pd.DataFrame) -> pd.DataFrame:
    """¿Hay counters de verdad? Varianza observada de los enfrentamientos frente a la que daría el azar."""
    rows = []
    for npatch in (12, MATCHUP_PATCHES, 50):
        mu = matchup_rows(A.window(d, npatch))
        sig2 = mu["res"].var()
        for col, label in (("res", "resultado del cruce"), ("spec", "cruce sin la fuerza de cada campeón")):
            g = mu.groupby(["pos", "a", "o"])[col].agg(["mean", "count"])
            for nmin in (8, 15):
                gg = g[g["count"] >= nmin]
                if len(gg) < 5:
                    continue
                obs, noise = gg["mean"].var(), (sig2 / gg["count"]).mean()
                rows.append({"parches": npatch, "medida": label, "min_partidas": nmin, "enfrentamientos": len(gg),
                             "varianza_observada": obs, "varianza_por_azar": noise,
                             "señal_sd_pp": 100 * np.sqrt(max(obs - noise, 0))})
    return pd.DataFrame(rows)


def draft_payload(settings: Settings) -> tuple[dict, dict]:
    cfg = settings["draft"]
    prior = float(cfg["prior_strength"])
    d = A.load_draft(settings)
    W_ = int(cfg["window_patches"])
    cur = A.window(d, W_)
    orders = sorted(cur["patch_order"].unique())
    patches = d.drop_duplicates("patch_order").set_index("patch_order")["patch"]
    st = A.champion_stats(cur, prior, int(cfg["min_champ_games"]))

    g = DM.to_games(d)
    gw = g[g["patch_order"].isin(orders)]
    C = DM.choose_C(gw)
    model = DM.DraftModel.fit(gw, C=C)
    coef = model.model.coef_[0]
    eff = dict(zip(model.champions, coef[: len(model.champions)], strict=True))

    # Reparto de roles por campeón (para colocar cada pick en su rol)
    long = cur.melt(id_vars=["gameid", "side", "teamid", "result", "expected"], value_vars=POSITIONS,
                    var_name="position", value_name="champion")
    roles = long.groupby(["champion", "position"]).size().unstack(fill_value=0).reindex(columns=POSITIONS, fill_value=0)
    st = st.set_index("champion")
    champs = []
    for c in sorted(set(st.index) | set(eff)):
        r = roles.loc[c] if c in roles.index else pd.Series(0, index=POSITIONS)
        tot = r.sum()
        s = st.loc[c] if c in st.index else None
        champs.append({
            "c": c, "e": _r(eff.get(c, 0.0)), "n": int(s["picks"]) if s is not None else 0,
            "pr": _r(s["presence"], 3) if s is not None else 0, "b": _r(s["ban_rate"], 3) if s is not None else 0,
            "adj": _r(s["adj_wr"], 3) if s is not None else 0.5,
            "roles": [_r(r[p] / tot, 3) if tot else 0 for p in POSITIONS],
        })

    # Enfrentamientos por línea: misma posición, equipos rivales. Al resultado frente a lo esperado por Elo
    # se le quita la fuerza general de cada campeón (eso ya lo recoge el modelo): queda lo propio del cruce.
    mu = matchup_rows(A.window(d, MATCHUP_PATCHES))
    mg = mu.groupby(["pos", "a", "o"]).agg(n=("spec", "size"), s=("spec", "sum"), w=("y", "sum")).reset_index()
    mg = mg[mg["n"] >= MIN_MATCHUP_GAMES]
    mg["v"] = mg["s"] / (mg["n"] + MATCHUP_PRIOR)
    matchups = []
    for x in mg.itertuples(index=False):   # las dos orientaciones, para buscar sin dar la vuelta en el navegador
        matchups.append([POSITIONS.index(x.pos), x.a, x.o, int(x.n), _r(x.v, 4), int(x.w)])
        matchups.append([POSITIONS.index(x.pos), x.o, x.a, int(x.n), _r(-x.v, 4), int(x.n - x.w)])

    # Sinergias (las mismas que en el proyecto 3)
    syn = A.synergies(cur, st.reset_index(), prior, int(cfg["min_pair_games"]))
    # Las sinergias tampoco superan el ruido (proyecto 3): se encogen igual de fuerte
    synergies = [[x.pair, x.champ_a, x.champ_b, int(x.n), _r(x.synergy * (x.n + prior) / (x.n + SYNERGY_PRIOR), 4)]
                 for x in syn.itertuples(index=False)]

    # Equipos: Elo actual, liga y pool de campeones por rol en la ventana
    elo = db.read_sql("""SELECT e.teamid, e.elo_post, g.date, g.league FROM feat_team_elo e
                         JOIN fact_game g ON g.gameid = e.gameid""", parse_dates=["date"])
    last = elo.sort_values("date").drop_duplicates("teamid", keep="last").set_index("teamid")
    names = db.read_sql("SELECT teamid, teamname FROM dim_team").set_index("teamid")["teamname"]
    teams = {}
    lg_order = settings.top_leagues + [x for x in settings.erl_leagues if x not in settings.cross_leagues] + list(
        settings["leagues"].get("draft_extra", []))
    for tid, tg in long.groupby("teamid"):
        if tid not in last.index or tid not in names.index:
            continue
        league = last.loc[tid, "league"]
        if league in settings.cross_leagues:
            dom = cur.loc[(cur["teamid"] == tid) & ~cur["league"].isin(settings.cross_leagues), "league"]
            league = dom.mode().iat[0] if len(dom) else league
        pool = {}
        for p in POSITIONS:
            vc = tg.loc[tg["position"] == p, "champion"].value_counts()
            pool[p] = [[c, int(n)] for c, n in vc.head(8).items()]
        teams[str(names[tid])] = {"elo": round(float(last.loc[tid, "elo_post"]), 1), "league": str(league),
                                  "games": int(tg["gameid"].nunique()), "pool": pool}
    teams = dict(sorted(teams.items(), key=lambda kv: (lg_order.index(kv[1]["league"]) if kv[1]["league"] in lg_order
                                                       else 99, kv[0].lower())))
    info = {"patches": f"{patches.get(orders[0])}–{patches.get(orders[-1])}", "games": int(cur["gameid"].nunique()),
            "matchup_patches": MATCHUP_PATCHES, "C": C, "signal": matchup_signal(d)}
    return {
        "positions": POSITIONS, "position_labels": [POSITION_LABELS[p] for p in POSITIONS],
        "intercept": _r(model.model.intercept_[0]), "elo_coef": _r(coef[-1] * 10.0 / 400.0, 6),
        "champions": champs, "matchups": matchups, "synergies": synergies, "teams": teams, "info": info,
    }, info


# ---------------------------------------------------------------------------
# Probabilidad de victoria en directo
# ---------------------------------------------------------------------------

def _elo_logit(df: pd.DataFrame) -> pd.Series:
    p = df["elo_expected"].fillna(0.5).clip(0.01, 0.99)
    return np.log(p / (1 - p))


def live_model_payload(settings: Settings) -> tuple[dict, pd.DataFrame]:
    snaps = W.pro_snapshots(settings)
    snaps["elo_logit"] = _elo_logit(snaps)
    tr, te, cut = W.time_split(snaps, settings["winprob"].get("test_from"))
    rows = []
    for name, feats in (("Oro + kills + Elo (directo)", LIVE_FEATURES), ("Oro + kills", ["gold_diff", "kill_diff"]),
                        ("Oro + XP + CS + kills (proyecto 4)", W.PRO_FEATURES)):
        p = W.LogitByMinute(feats).fit(tr).predict(te)
        for m in (10, 15, 20, 25, "todas"):
            sel = np.ones(len(te), bool) if m == "todas" else (te["minute"] == m).to_numpy()
            rows.append({"modelo": name, "minuto": str(m), **W.metrics(te["y"].to_numpy()[sel], p[sel])})
    ev = pd.DataFrame(rows)
    final = W.LogitByMinute(LIVE_FEATURES).fit(snaps)
    scaler, lr = final.model.steps[0][1], final.model.steps[-1][1]
    payload = {
        "features": LIVE_FEATURES, "mean": [_r(x, 6) for x in scaler.mean_], "scale": [_r(x, 6) for x in scaler.scale_],
        "coef": [_r(x, 6) for x in lr.coef_[0]], "intercept": _r(lr.intercept_[0], 6),
        "minute_div": 30.0, "blue_bonus": BLUE_BONUS, "trained_minutes": [10, 25],
        "n_games": int(snaps["gameid"].nunique()), "cut": cut.strftime("%d/%m/%Y"),
        "test": {k: _r(v, 4) for k, v in ev[(ev["modelo"] == "Oro + kills + Elo (directo)") & (ev["minuto"] == "todas")]
                 .iloc[0][["brier", "log_loss", "auc", "ece"]].items()},
    }
    return payload, ev


# ---------------------------------------------------------------------------

def run(settings: Settings | None = None) -> dict:
    settings = settings or get_settings()
    out = settings.reports_dir("directo")
    draft, info = draft_payload(settings)
    signal = info.pop("signal")
    draft["info"] = {k: v for k, v in info.items()}
    live, ev = live_model_payload(settings)
    data = {"draft": draft, "live": live, "demo": settings.is_demo}
    (out / "datos_directo.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")),
                                            encoding="utf-8", newline="\n")
    ev.to_csv(out / "evaluacion_modelo_directo.csv", index=False, lineterminator="\n")
    allm = ev[ev["minuto"] == "todas"].set_index("modelo")
    md = ["# Herramienta en directo: modelos", "",
          "*Generado automáticamente" + (" (modo demo, datos sintéticos)." if settings.is_demo else ".") + "*", "",
          "## Draft", "",
          f"- Modelo del proyecto 3 entrenado con los parches {info['patches']} ({info['games']} partidas); "
          f"regularización C = {info['C']}.",
          f"- Enfrentamientos por línea con los últimos {MATCHUP_PATCHES} parches: resultado frente a lo esperado por Elo, "
          f"sin la fuerza general de cada campeón y encogido con {MATCHUP_PRIOR:.0f} partidas ficticias.",
          "", "### ¿Existen los counters de línea en profesional?", "",
          "Si los enfrentamientos tuvieran efecto propio, sus resultados variarían más de lo que explica el azar. "
          "La tabla compara las dos varianzas; la señal es la desviación típica del efecto real que queda (en pp).", "",
          md_table(signal, 4), "",
          "Quitando la fuerza general de cada campeón, la variación entre enfrentamientos no supera a la del azar: "
          "con los datos profesionales disponibles **no se distinguen counters de línea del ruido**. Por eso la "
          "herramienta los encoge mucho y enseña el historial real (victorias-derrotas) para que el staff lo valore. "
          "Las sinergias de parejas se encogen igual (el proyecto 3 ya mostró que ninguna supera el margen de ruido).",
          f"- {len(draft['champions'])} campeones, {len(draft['matchups'])} enfrentamientos, {len(draft['teams'])} equipos.",
          "", "## Probabilidad durante la partida", "",
          "Solo usa lo que se ve en la retransmisión (oro y kills) más el Elo previo de los equipos. Separación por "
          f"fecha: entrenamiento antes del {live['cut']}, evaluación después.", "",
          md_table(allm[["n", "brier", "log_loss", "auc", "ece"]].reset_index(), 3), "",
          "Por minuto:", "", md_table(ev, 3), "",
          "## Limitaciones", "",
          "- Oracle's Elixir solo da instantáneas a los 10, 15, 20 y 25 minutos: fuera de ese rango el modelo extrapola.",
          "- Dragones, barón y torres no entran en el modelo (no hay datos fechados de partidas profesionales); "
          "su efecto llega a través del oro.",
          "- El Elo de equipos de ligas distintas solo se conecta por los torneos internacionales y EMEA Masters.", ""]
    (out / "RESULTADOS.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    log.info("Directo: %d campeones, %d enfrentamientos, %d equipos", len(draft["champions"]),
             len(draft["matchups"]), len(draft["teams"]))
    return {"champions": len(draft["champions"]), "matchups": len(draft["matchups"]), "teams": len(draft["teams"]),
            "live_test": live["test"]}
