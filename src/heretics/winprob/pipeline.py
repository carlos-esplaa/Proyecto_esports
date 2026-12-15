"""Proyecto 4 — Probabilidad de victoria en vivo.

Pregunta: ¿cuánto vale una ventaja de oro, un dragón o una torre según el minuto, y en qué momentos se
decide realmente una partida?
"""
from __future__ import annotations

import logging

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .. import db
from ..common import plotting as P
from ..common.report import demo_banner, md_table
from ..common.stats import calibration_table
from ..config import MODELS_DIR, Settings, get_settings
from . import modeling as W

log = logging.getLogger(__name__)

EVENT_LABELS = {"dragon": "Dragón elemental", "soul": "Alma de dragón", "herald": "Heraldo", "grubs": "Larvas (cada una)",
                "tower": "Torre", "inhib": "Inhibidor", "baron": "Barón", "elder": "Dragón ancestral",
                "teamfight": "Teamfight ganada (≥3 kills, +2)"}


# ---------------------------------------------------------------------------
# Análisis
# ---------------------------------------------------------------------------

def event_impacts(te: pd.DataFrame, p: np.ndarray) -> pd.DataFrame:
    """Cambio medio de probabilidad (para quien consigue el evento) en el minuto en que ocurre."""
    d = te.assign(p=p).sort_values(["gameid", "minute"])
    g = d.groupby("gameid")
    dp = d["p"] - g["p"].shift(1)
    events = {
        "dragon": d["dragon_diff"] - g["dragon_diff"].shift(1),
        "soul": d["soul"] - g["soul"].shift(1),
        "herald": d["herald_diff"] - g["herald_diff"].shift(1),
        "grubs": d["grub_diff"] - g["grub_diff"].shift(1),
        "tower": d["tower_diff"] - g["tower_diff"].shift(1),
        "inhib": d["inhib_diff"] - g["inhib_diff"].shift(1),
        "baron": (d["blue_barons"] - g["blue_barons"].shift(1)) - (d["red_barons"] - g["red_barons"].shift(1)),
        "elder": (d["blue_elders"] - g["blue_elders"].shift(1)) - (d["red_elders"] - g["red_elders"].shift(1)),
    }
    kd = d["kill_diff"] - g["kill_diff"].shift(1)
    events["teamfight"] = np.where((d["kills_in_minute"] >= 3) & (kd.abs() >= 2), np.sign(kd), 0)
    phase = pd.cut(d["minute"], [0, 14, 25, 99], labels=["antes del 15", "15-25", "después del 25"])
    rows = []
    for name, delta in events.items():
        delta = pd.Series(delta, index=d.index).fillna(0)
        m = delta != 0
        if name == "dragon":
            m &= (events["soul"].fillna(0) == 0)
        signed = np.sign(delta[m]) * dp[m]
        if signed.notna().sum() < 10:
            continue
        rows.append({"evento": EVENT_LABELS[name], "fase": "todas", "n": int(signed.notna().sum()),
                     "delta_pp": 100 * signed.mean(), "mediana_pp": 100 * signed.median()})
        for ph in phase.cat.categories:
            s = signed[phase[m] == ph].dropna()
            if len(s) >= 10:
                rows.append({"evento": EVENT_LABELS[name], "fase": ph, "n": len(s), "delta_pp": 100 * s.mean(),
                             "mediana_pp": 100 * s.median()})
    return pd.DataFrame(rows)


def decision_minutes(te: pd.DataFrame, p: np.ndarray, threshold: float = 0.8) -> pd.Series:
    """Primer minuto a partir del cual el futuro ganador ya no baja de `threshold`."""
    d = te.assign(pw=np.where(te["y"] == 1, p, 1 - p)).sort_values(["gameid", "minute"])
    out = {}
    for gid, part in d.groupby("gameid"):
        ok = (part["pw"] >= threshold).to_numpy()[::-1]
        # longitud del tramo final en el que se cumple
        k = int(np.argmin(ok)) if not ok.all() else len(ok)
        out[gid] = part["minute"].to_numpy()[len(ok) - k] if k > 0 else np.nan
    return pd.Series(out)


def gold_value_table(tr: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """P(victoria) según la ventaja de oro y el minuto (logística solo con oro, una por minuto)."""
    from ..common.ml import logistic

    models, rows = {}, []
    for m in (10, 15, 20, 25):
        part = tr[tr["minute"] == m]
        mdl = logistic(C=10.0).fit(part[["gold_diff"]] / 1000, part["y"])
        models[m] = mdl
        for gd in (1000, 2000, 3000, 5000):
            p = mdl.predict_proba(pd.DataFrame({"gold_diff": [gd / 1000]}))[0, 1]
            p0 = mdl.predict_proba(pd.DataFrame({"gold_diff": [0.0]}))[0, 1]
            rows.append({"minuto": m, "ventaja_oro": gd, "p_victoria": p, "sobre_igualdad_pp": 100 * (p - p0)})
    return pd.DataFrame(rows), models


def objective_values(model: W.LogitByMinute, frames: pd.DataFrame | None = None) -> pd.DataFrame:
    """Valor de +1 en cada objetivo con el resto igualado, por minuto (modelo logístico ranked).

    Si se pasan las instantáneas de entrenamiento, se deja en blanco el valor de un objetivo en los
    minutos en que casi nunca existe (p. ej. barón antes del 20): ahí el modelo solo extrapolaría.
    """
    rows = []
    for m in (10, 15, 20, 25, 30):
        base = pd.DataFrame([{f: 0.0 for f in model.feats} | {"minute": m}])
        p0 = model.predict(base)[0]
        for f, label in (("dragon_diff", "Dragón"), ("tower_diff", "Torre"), ("baron_active", "Barón activo"),
                         ("herald_diff", "Heraldo"), ("grub_diff", "Larva"), ("inhib_diff", "Inhibidor"),
                         ("kill_diff", "Kill")):
            x = base.copy()
            x[f] = 1.0
            pp = 100 * (model.predict(x)[0] - p0)
            if frames is not None:
                at = frames.loc[frames["minute"] == m, f]
                if len(at) == 0 or (at != 0).mean() < 0.02:
                    pp = np.nan
            rows.append({"minuto": m, "objetivo": label, "pp": pp})
        x = base.copy()
        x["gold_diff"] = 1000.0
        x["xp_diff"] = 800.0
        rows.append({"minuto": m, "objetivo": "1.000 de oro (+800 XP)", "pp": 100 * (model.predict(x)[0] - p0)})
    return pd.DataFrame(rows).pivot(index="objetivo", columns="minuto", values="pp").round(1)


def showcase(te_pro: pd.DataFrame, p: np.ndarray, settings: Settings) -> list[str]:
    d = te_pro.assign(p=p)
    top = settings.top_leagues[0]
    lec = d[d["league"] == top] if (d["league"] == top).any() else d
    wanted = list(settings["winprob"].get("showcase_games") or [])
    wanted = [g for g in wanted if g in set(lec["gameid"])]
    if wanted:
        return wanted[:3]
    pw = lec.assign(pw=np.where(lec["y"] == 1, lec["p"], 1 - lec["p"]))
    g = pw.groupby("gameid").agg(min_pw=("pw", "min"), max_pw=("pw", "max"), n=("minute", "count"),
                                 last=("pw", "last"))
    g = g[g["n"] >= 4]
    comeback = g["min_pw"].idxmin()
    rest = g.drop(index=comeback)
    stomp = rest["min_pw"].idxmax()
    rest = rest.drop(index=stomp)
    close = (rest["last"] - 0.5).abs().idxmin()
    return [comeback, close, stomp]


# ---------------------------------------------------------------------------
# Figuras
# ---------------------------------------------------------------------------

def fig_calibration(panels: list[tuple[str, pd.DataFrame, np.ndarray]], path, demo):
    fig, axes = plt.subplots(1, len(panels), figsize=(5.2 * len(panels), 4.6), squeeze=False)
    for ax, (title, te, p) in zip(axes[0], panels, strict=True):
        ct = calibration_table(te["y"], p, bins=10)
        ax.plot([0, 1], [0, 1], color=P.TEXT_2, lw=1, ls="--")
        ax.errorbar(ct["p_mean"], ct["y_mean"], yerr=[ct["y_mean"] - ct["lo"], ct["hi"] - ct["y_mean"]], fmt="o",
                    color=P.BLUE, ecolor=P.NEUTRAL, ms=6, capsize=0, mec="white", mew=1.5)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_xlabel("Probabilidad predicha")
        ax.set_ylabel("Frecuencia real de victoria")
        ax.set_title(title, fontsize=11)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    fig.suptitle("Calibración en partidas no vistas: el 70% tiene que ganar el 70% de las veces", x=0.01, ha="left",
                 fontsize=12, fontweight="bold")
    fig.tight_layout()
    return P.save(fig, path, demo)


def fig_auc(curves: list[tuple[str, pd.DataFrame]], path, demo):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for (name, df), c in zip(curves, [P.BLUE, P.ORANGE, P.AQUA], strict=False):
        d = df[df["minute"] != "todas"].copy()
        d["minute"] = d["minute"].astype(int)
        ax.plot(d["minute"], d["auc"], marker="o", color=c, label=name)
        last = d.iloc[-1]
        ax.annotate(name, (last["minute"], last["auc"]), xytext=(6, 0), textcoords="offset points", fontsize=8,
                    color=P.TEXT, va="center")
    ax.set_xlabel("Minuto")
    ax.set_ylabel("AUC (capacidad de separar ganador y perdedor)")
    ax.set_ylim(0.5, 1.0)
    ax.set_title("¿Cuánto se sabe ya del resultado en cada minuto?")
    ax.legend(fontsize=8, loc="lower right")
    return P.save(fig, path, demo)


def fig_gold_value(models: dict, path, demo):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    xs = np.linspace(-6, 6, 121)
    for (m, mdl), c in zip(models.items(), [P.SERIES[0], P.SERIES[1], P.SERIES[2], P.SERIES[3]], strict=True):
        p = mdl.predict_proba(pd.DataFrame({"gold_diff": xs}))[:, 1]
        ax.plot(xs, p, color=c, label=f"minuto {m}")
        ax.annotate(f"min {m}", (xs[-1], p[-1]), xytext=(4, 0), textcoords="offset points", fontsize=8, va="center")
    ax.axhline(0.5, color=P.GRID, lw=1)
    ax.axvline(0, color=P.GRID, lw=1)
    ax.set_xlabel("Ventaja de oro del equipo (miles)")
    ax.set_ylabel("Probabilidad de victoria")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.set_title("Lo que vale una ventaja de oro depende del minuto (competitivo)")
    ax.legend(fontsize=8, loc="upper left")
    return P.save(fig, path, demo)


def fig_events(imp: pd.DataFrame, path, demo):
    d = imp[imp["fase"] == "todas"].sort_values("delta_pp")
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.barh(d["evento"], d["delta_pp"], color=P.BLUE, height=0.6)
    for y, (v, n) in enumerate(zip(d["delta_pp"], d["n"], strict=True)):
        ax.text(v, y, f"  +{v:.1f} pp (n={n})", va="center", fontsize=8, color=P.TEXT_2)
    ax.set_xlabel("Cambio medio de probabilidad de victoria en el minuto del evento (puntos)")
    ax.set_title("Qué eventos mueven más la probabilidad")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, d["delta_pp"].max() * 1.35)
    return P.save(fig, path, demo, source="Fuente: timelines de ranked (API de Riot)")


def fig_games(te: pd.DataFrame, p: np.ndarray, ids: list[str], names: dict, path, demo):
    d = te.assign(p=p)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    labels = ["Remontada", "Igualada", "Dominio"] if len(ids) == 3 else [f"Partida {i + 1}" for i in range(len(ids))]
    for gid, c, lab in zip(ids, [P.BLUE, P.ORANGE, P.AQUA], labels, strict=False):
        g = d[d["gameid"] == gid].sort_values("minute")
        if g.empty:
            continue
        p0 = g["elo_expected"].iloc[0] if g["elo_expected"].notna().any() else 0.5
        end = g["game_length"].iloc[0]
        xs = [0] + g["minute"].tolist() + [end]
        ys = [p0] + g["p"].tolist() + [float(g["y"].iloc[0])]
        ax.plot(xs, ys, marker="o", color=c, label=f"{lab}: {names.get(gid, gid)}")
    ax.axhline(0.5, color=P.GRID, lw=1)
    ax.set_ylim(-0.03, 1.03)
    ax.set_xlabel("Minuto (0 = previa por Elo; último punto = resultado)")
    ax.set_ylabel("Probabilidad de victoria del lado azul")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.set_title("Probabilidad de victoria a lo largo de partidas de la liga")
    ax.legend(fontsize=8, loc="best")
    return P.save(fig, path, demo)


# ---------------------------------------------------------------------------
# Orquestación
# ---------------------------------------------------------------------------

def run(settings: Settings | None = None) -> dict:
    settings = settings or get_settings()
    out = settings.reports_dir("winprob")
    demo = settings.is_demo
    cfg = settings["winprob"]
    MODELS_DIR.mkdir(exist_ok=True)

    # --- Versión 1: competitivo (instantáneas)
    pro = W.pro_snapshots(settings)
    tr, te, cut = W.time_split(pro, cfg.get("test_from"))
    lr = W.LogitByMinute(W.PRO_FEATURES).fit(tr)
    gb = W.Boosting(W.PRO_FEATURES, settings.seed).fit(tr)
    p_lr, p_gb = lr.predict(te), gb.predict(te)
    pro_eval = W.by_minute(te, {"Logística": p_lr, "Gradient boosting": p_gb})
    best_pro = "Logística" if pro_eval.query("minute == 'todas'").set_index("model").loc["Logística", "brier"] <= \
        pro_eval.query("minute == 'todas'").set_index("model").loc["Gradient boosting", "brier"] else "Gradient boosting"
    p_best = p_lr if best_pro == "Logística" else p_gb
    joblib.dump({"logit": lr, "boosting": gb}, MODELS_DIR / f"winprob_pro_{settings.mode}.joblib")
    gold_tab, gold_models = gold_value_table(tr)

    # --- Versión 2: minuto a minuto (ranked)
    frames = W.ranked_frames(settings)
    ranked = {}
    if frames is not None and len(frames):
        trR, teR, cutR = W.time_split(frames, None)
        lrR = W.LogitByMinute(W.RANKED_FEATURES).fit(trR)
        gbR = W.Boosting(W.RANKED_FEATURES, settings.seed).fit(trR)
        pR_lr, pR_gb = lrR.predict(teR), gbR.predict(teR)
        minutes = [m for m in range(5, 41, 5)]
        ranked_eval = W.by_minute(teR, {"Logística": pR_lr, "Gradient boosting": pR_gb}, minutes)
        imp = event_impacts(teR, pR_gb)
        dec = decision_minutes(teR, pR_gb, 0.8)
        objv = objective_values(lrR, trR)
        # Transferencia: modelo ranked (variables comunes) aplicado a partidas pro no vistas
        tr_shared = W.Boosting(W.SHARED_FEATURES, settings.seed).fit(trR)
        pro_shared = W.Boosting(W.SHARED_FEATURES, settings.seed).fit(tr)
        transfer = pd.DataFrame([
            {"modelo": "Entrenado con pro", **W.metrics(te["y"], pro_shared.predict(te))},
            {"modelo": "Entrenado con ranked", **W.metrics(te["y"], tr_shared.predict(te))},
        ])
        joblib.dump({"logit": lrR, "boosting": gbR}, MODELS_DIR / f"winprob_ranked_{settings.mode}.joblib")
        ranked = {"eval": ranked_eval, "impacts": imp, "decision": dec, "objectives": objv, "transfer": transfer,
                  "n_train": trR["gameid"].nunique(), "n_test": teR["gameid"].nunique(), "cut": cutR,
                  "te": teR, "p": pR_gb}

    # Decisión en pro (instantáneas): ¿en qué instantánea ya está decidido?
    dec_pro = decision_minutes(te, p_best, 0.8)

    # --- Figuras
    panels = [(f"Competitivo — {best_pro.lower()} (n={te['gameid'].nunique()} partidas)", te, p_best)]
    if ranked:
        panels.append((f"Ranked — gradient boosting (n={ranked['n_test']} partidas)", ranked["te"], ranked["p"]))
    fig_calibration(panels, out / "fig_calibracion.png", demo)
    curves = [("Competitivo (instantáneas)", pro_eval[pro_eval["model"] == best_pro])]
    if ranked:
        curves.append(("Ranked (minuto a minuto)", ranked["eval"][ranked["eval"]["model"] == "Gradient boosting"]))
    fig_auc(curves, out / "fig_auc_por_minuto.png", demo)
    fig_gold_value(gold_models, out / "fig_valor_oro.png", demo)
    if ranked and len(ranked["impacts"]):
        fig_events(ranked["impacts"], out / "fig_momentos_clave.png", demo)
    ids = showcase(te, p_best, settings)
    teams = db.read_sql("SELECT t.gameid, t.side, d.teamname FROM fact_team_game t JOIN dim_team d ON d.teamid = t.teamid")
    tw = teams.pivot(index="gameid", columns="side", values="teamname")
    games = db.read_sql("SELECT gameid, date FROM fact_game", parse_dates=["date"]).set_index("gameid")["date"]
    names = {g: f"{tw.loc[g, 'Blue']} vs {tw.loc[g, 'Red']} ({games[g]:%d/%m/%Y})" for g in ids if g in tw.index}
    fig_games(te, p_best, ids, names, out / "fig_partidas.png", demo)

    # --- Tablas y textos
    pro_eval.to_csv(out / "evaluacion_competitivo.csv", index=False, lineterminator="\n")
    gold_tab.to_csv(out / "valor_oro.csv", index=False, lineterminator="\n")
    # Para la web interactiva: curva completa P(victoria | ventaja de oro, minuto) y partidas ya decididas
    grid = np.arange(-8000, 8001, 250)
    pd.DataFrame([{"minuto": m, "ventaja_oro": int(g), "p_victoria": round(float(p), 4)}
                  for m, mdl in gold_models.items()
                  for g, p in zip(grid, mdl.predict_proba(pd.DataFrame({"gold_diff": grid / 1000}))[:, 1], strict=True)]
                 ).to_csv(out / "curva_oro.csv", index=False, lineterminator="\n")
    pd.DataFrame([{"minuto": m, "decididas": round(float((dec_pro.dropna() <= m).sum() / max(1, len(dec_pro))), 4)}
                  for m in (10, 15, 20, 25)]).to_csv(out / "decision_competitivo.csv", index=False, lineterminator="\n")
    if ranked:
        ranked["eval"].to_csv(out / "evaluacion_ranked.csv", index=False, lineterminator="\n")
        ranked["impacts"].to_csv(out / "momentos_clave.csv", index=False, lineterminator="\n")
        ranked["objectives"].to_csv(out / "valor_objetivos.csv", lineterminator="\n")
        ranked["transfer"].to_csv(out / "transferencia_ranked_a_pro.csv", index=False, lineterminator="\n")
    else:  # sin timelines de ranked: tabla vacía con cabecera para que Power BI actualice sin error
        pd.DataFrame(columns=["evento", "fase", "n", "delta_pp", "mediana_pp"]).to_csv(
            out / "momentos_clave.csv", index=False, lineterminator="\n")

    def tab_eval(df):
        d = df.copy()
        d["minute"] = d["minute"].astype(str)
        return md_table(d[["model", "minute", "n", "brier", "log_loss", "auc", "accuracy", "ece"]], 3)

    g15 = gold_tab[(gold_tab["minuto"] == 15) & (gold_tab["ventaja_oro"] == 2000)]["p_victoria"].iat[0]
    g25 = gold_tab[(gold_tab["minuto"] == 25) & (gold_tab["ventaja_oro"] == 2000)]["p_victoria"].iat[0]
    dec_line = ""
    if ranked:
        dd = ranked["decision"].dropna()
        dec_line = (f"En ranked, la partida queda «decidida» (el futuro ganador ya no baja del 80%) en el minuto "
                    f"**{dd.median():.0f}** de mediana (cuartiles {dd.quantile(0.25):.0f}–{dd.quantile(0.75):.0f}); "
                    f"el {(ranked['decision'].isna()).mean():.0%} de las partidas no se decide hasta el final.")
    pro_dec = dec_pro.dropna()
    pro_dec_txt = ", ".join(f"{(pro_dec <= m).sum() / len(dec_pro):.0%} al {m}" for m in (10, 15, 20, 25))
    top_event = ""
    if ranked and len(ranked["impacts"]):
        allp = ranked["impacts"][ranked["impacts"]["fase"] == "todas"].sort_values("delta_pp", ascending=False)
        top_event = (f"Los eventos que más mueven la probabilidad son **{allp['evento'].iat[0]}** "
                     f"(+{allp['delta_pp'].iat[0]:.1f} pp) y **{allp['evento'].iat[1]}** (+{allp['delta_pp'].iat[1]:.1f} pp).")
    decided15 = (pro_dec <= 15).sum() / max(1, len(dec_pro))
    lectura = (f"**Lectura para el staff:** ninguna ventaja temprana es definitiva: a los 15 solo el {decided15:.0%} "
               "de las partidas tiene ya al ganador por encima del 80%. ")
    if top_event:
        lectura += (f"{allp['evento'].iat[0]} y {allp['evento'].iat[1].lower()} son los momentos que más cambian la "
                    "probabilidad, así que preparar esas peleas (visión, prioridad de línea, tiempos de "
                    "reaparición) es donde más se gana o se pierde una partida.")
    minute_md = ["# ¿Qué minuto decide una partida?", "", demo_banner(demo),
                 f"- Una ventaja de **2.000 de oro** vale un {g15:.0%} de probabilidad de victoria a los 15 y un {g25:.0%} "
                 f"a los 25 (competitivo, modelo solo con oro).",
                 f"- En competitivo, a partir de qué instantánea el ganador ya no baja del 80%: {pro_dec_txt}.",
                 f"- {dec_line}" if dec_line else "", f"- {top_event}" if top_event else "",
                 "", lectura, "", "![Valor del oro](fig_valor_oro.png)"]
    (out / "que_minuto_decide.md").write_text("\n".join(x for x in minute_md if x is not None), encoding="utf-8", newline="\n")

    lines = ["# Resultados — Probabilidad de victoria", "", demo_banner(demo),
             f"*Generado automáticamente (modo `{settings.mode}`).*", "",
             "## Versión 1: competitivo (instantáneas 10/15/20/25)", "",
             f"Train: {tr['gameid'].nunique()} partidas antes del {cut:%d/%m/%Y}; test: {te['gameid'].nunique()} "
             "partidas posteriores (separación por fecha, sin compartir partidas).", "", tab_eval(pro_eval), "",
             f"Modelo elegido para las gráficas: **{best_pro}** (menor Brier).", "",
             "![Calibración](fig_calibracion.png)", "", "![AUC por minuto](fig_auc_por_minuto.png)", "",
             "### Lo que vale una ventaja de oro", "", md_table(gold_tab, 3), "", "![Valor del oro](fig_valor_oro.png)", "",
             "### Partidas de la liga", "", "![Partidas](fig_partidas.png)", ""]
    if ranked:
        lines += ["## Versión 2: minuto a minuto (ranked)", "",
                  f"Train: {ranked['n_train']} partidas; test: {ranked['n_test']} posteriores al "
                  f"{ranked['cut']:%d/%m/%Y}.", "", tab_eval(ranked["eval"]), "",
                  "### Momentos clave", "", md_table(ranked["impacts"], 2), "", "![Momentos](fig_momentos_clave.png)", "",
                  "### Valor de cada objetivo (puntos de probabilidad con el resto igualado, logística)", "",
                  md_table(ranked["objectives"].reset_index(), 1), "",
                  "Cada valor es lo que suma el objetivo *además* del oro y la experiencia que ya da (por eso una "
                  "kill o un dragón valen poco por sí solos); un valor cercano a cero o negativo significa que no añade nada más allá de ese oro (el modelo hace variar cada efecto de forma lineal con el minuto, así que los extremos son aproximados). «–»: el objetivo casi nunca existe en ese minuto.", "",
                  "### ¿Se transfiere un modelo de ranked al competitivo?", "",
                  md_table(ranked["transfer"][["modelo", "n", "brier", "log_loss", "auc", "ece"]], 3), "",
                  "Mismas variables (oro, XP, kills, minuto) evaluadas en las partidas pro de test. Si el de ranked "
                  "queda peor calibrado es porque en ranked las ventajas se convierten de otra forma (más caos, "
                  "menos control de objetivos)."]
    else:
        lines += ["## Versión 2: minuto a minuto (ranked)", "",
                  "_No hay timelines descargadas. Pon RIOT_API_KEY en .env y lanza `python -m heretics riot-download`._"]
    lines += ["", "Análisis breve: [que_minuto_decide.md](que_minuto_decide.md)", "", "## Limitaciones", "",
              "- Las instantáneas de Oracle's Elixir solo dan 4 puntos por partida y sin objetivos fechados.",
              "- Un modelo de ranked no se transfiere tal cual al competitivo (distinta forma de convertir ventajas).",
              "- El impacto de un evento se mide en el minuto en que ocurre: incluye lo que pasa a la vez (p. ej. la "
              "pelea que da el barón). No es un efecto causal aislado.",
              "- Precisión no basta: se reporta calibración (ECE y diagrama), porque el 70% tiene que ganar el 70%."]
    (out / "RESULTADOS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    res = {"pro_test_games": te["gameid"].nunique(), "best_pro": best_pro,
           "pro_all": pro_eval[pro_eval["minute"] == "todas"].to_dict(orient="records"), "showcase": ids}
    if ranked:
        res["ranked_all"] = ranked["eval"][ranked["eval"]["minute"] == "todas"].to_dict(orient="records")
        res["transfer"] = ranked["transfer"].to_dict(orient="records")
    log.info("Winprob: %s partidas pro de test; modelo %s", res["pro_test_games"], best_pro)
    return res
