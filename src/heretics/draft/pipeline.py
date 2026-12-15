"""Proyecto 3 — Análisis de draft.

Pregunta: ¿qué picks, bans y combinaciones funcionan de verdad en el meta actual, y cuáles parecen buenos
solo porque los juegan los mejores equipos?
"""
from __future__ import annotations

import logging

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .. import db
from ..common import plotting as P
from ..common.report import demo_banner, md_table, render_html, to_json
from ..config import POSITION_LABELS, POSITIONS, Settings, get_settings
from ..data.ingest import DEMO_DIR
from . import analysis as A
from . import model as DM

log = logging.getLogger(__name__)


def role_pool(d: pd.DataFrame, min_share: float = 0.1) -> dict[str, set[str]]:
    long = d.melt(value_vars=POSITIONS, var_name="position", value_name="champion")
    share = long.groupby(["champion", "position"]).size() / long.groupby("champion").size()
    share = share[share >= min_share].reset_index()
    return {pos: set(share.loc[share["position"] == pos, "champion"]) for pos in POSITIONS}


def patch_label(d: pd.DataFrame, orders) -> str:
    p = d.drop_duplicates("patch_order").set_index("patch_order")["patch"]
    orders = sorted(orders)
    return f"{p.get(orders[0])}–{p.get(orders[-1])}" if len(orders) > 1 else str(p.get(orders[0]))


def fig_raw_vs_adjusted(st: pd.DataFrame, over: pd.DataFrame, under: pd.DataFrame, path, demo: bool):
    ok = st[st["reliable"]]
    fig, ax = plt.subplots(figsize=(8, 6))
    rest = ok[~ok["champion"].isin(over["champion"]) & ~ok["champion"].isin(under["champion"])]
    s = lambda df: 12 + df["picks"] * 1.2  # noqa: E731
    ax.scatter(rest["wr_shrunk"], rest["adj_wr"], s=s(rest), color=P.NEUTRAL, alpha=0.5, edgecolor="white", lw=1,
               label="Resto")
    ax.scatter(over["wr_shrunk"], over["adj_wr"], s=s(over), color=P.ORANGE, edgecolor="white", lw=1.5,
               label="Sobrevalorados (winrate explicado por el nivel)")
    ax.scatter(under["wr_shrunk"], under["adj_wr"], s=s(under), color=P.AQUA, edgecolor="white", lw=1.5,
               label="Infravalorados (ganan más de lo esperado)")
    lo = min(ok["wr_shrunk"].min(), ok["adj_wr"].min()) - 0.01
    hi = max(ok["wr_shrunk"].max(), ok["adj_wr"].max()) + 0.01
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    fig.canvas.draw()
    # Etiquetas sin solapes: se colocan en píxeles y se bajan mientras choquen con otra ya puesta
    placed: list[tuple[float, float, float, float]] = []
    labels = pd.concat([over, under]).sort_values("adj_wr", ascending=False)
    for _, r in labels.iterrows():
        text = f"{r['champion']} (n={int(r['picks'])})"
        px, py = ax.transData.transform((r["wr_shrunk"], r["adj_wr"]))
        w, h = 6.2 * len(text), 13.0
        x0, y0 = px + 7, py + 2
        while any(x0 < bx1 and x0 + w > bx0 and y0 < by1 and y0 + h > by0 for bx0, by0, bx1, by1 in placed):
            y0 -= h
        placed.append((x0, y0, x0 + w, y0 + h))
        ax.annotate(text, (r["wr_shrunk"], r["adj_wr"]), xytext=(x0 - px, y0 - py), textcoords="offset pixels",
                    fontsize=8, color=P.TEXT, va="bottom",
                    arrowprops={"arrowstyle": "-", "color": P.NEUTRAL, "lw": 0.6} if y0 < py - 1 else None)
    ax.plot([lo, hi], [lo, hi], color=P.TEXT_2, lw=1, ls="--")
    ax.text(hi, hi, " misma cifra", fontsize=8, color=P.TEXT_2, va="bottom", ha="right")
    ax.axhline(0.5, color=P.GRID, lw=1)
    ax.set_xlabel("Winrate bruto (suavizado)")
    ax.set_ylabel("Winrate ajustado por el nivel de quien lo juega")
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.set_title("¿Buen campeón o campeón de buenos equipos?")
    ax.legend(loc="upper left", fontsize=8, markerscale=0.6)
    return P.save(fig, path, demo)


def fig_synergies(syn: pd.DataFrame, path, demo: bool, k: int = 10):
    d = syn.head(k).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    labels = [f"{a} + {b} ({p}, n={n})" for a, b, p, n in zip(d["champ_a"], d["champ_b"], d["pair"], d["n"], strict=True)]
    ax.barh(labels, d["synergy"] * 100, color=P.BLUE, height=0.6)
    ax.set_xlabel("Puntos de winrate ajustado por encima de lo esperado por separado")
    ax.set_title("Parejas con más sinergia (suavizado para pocas muestras)")
    ax.grid(axis="y", visible=False)
    return P.save(fig, path, demo)


def fig_model(ev: pd.DataFrame, d: pd.DataFrame, path, demo: bool):
    fig, ax = plt.subplots(figsize=(8, 4))
    names = ["Campeones + Elo + lado", "Solo Elo + lado", "Solo lado (referencia)"]
    colors = [P.BLUE, P.ORANGE, P.NEUTRAL]
    pmap = d.drop_duplicates("patch_order").set_index("patch_order")["patch"]
    for name, c in zip(names, colors, strict=True):
        e = ev[ev["model"] == name].sort_values("test_patch_order")
        x = [pmap.get(o) for o in e["test_patch_order"]]
        ax.plot(range(len(x)), e["log_loss"], marker="o", color=c, label=name)
        ax.set_xticks(range(len(x)), x)
    ax.set_xlabel("Parche de prueba (no visto al entrenar)")
    ax.set_ylabel("Log loss (más bajo es mejor)")
    ax.set_title("Evaluación walk-forward del modelo de draft")
    ax.legend(fontsize=8)
    return P.save(fig, path, demo)


def demo_truth_check(over: pd.DataFrame, under: pd.DataFrame) -> str:
    f = DEMO_DIR / "demo_truth_champions.csv"
    if not f.exists():
        return ""
    t = pd.read_csv(f)
    planted_over = set(t.loc[t["planted"] == "overrated", "champion"])
    planted_under = set(t.loc[t["planted"] == "underrated", "champion"])
    ho = len(set(over["champion"]) & planted_over)
    hu = len(set(under["champion"]) & planted_under)
    return (f"**Comprobación contra la verdad simulada (solo demo):** el generador «plantó» "
            f"{len(planted_over)} campeones sobrevalorados y {len(planted_under)} infravalorados. De los "
            f"{len(over)} señalados como sobrevalorados, {ho} son plantados; de los {len(under)} infravalorados, "
            f"{hu} lo son. (No todos los plantados tienen partidas suficientes en la ventana actual.)")


def run(settings: Settings | None = None) -> dict:
    settings = settings or get_settings()
    cfg = settings["draft"]
    out = settings.reports_dir("draft")
    demo = settings.is_demo
    d = A.load_draft(settings)
    W = int(cfg["window_patches"])
    prior = float(cfg["prior_strength"])
    cur = A.window(d, W)
    cur_orders = sorted(cur["patch_order"].unique())
    label = patch_label(d, cur_orders)
    st = A.champion_stats(cur, prior, int(cfg["min_champ_games"]))
    over, under = A.classify(st)
    syn = A.synergies(cur, st, prior, int(cfg["min_pair_games"]))
    arch = A.archetypes(cur)
    arch_summ, arch_mat = A.archetype_tables(arch, prior)

    g = DM.to_games(d)
    ev, preds = DM.walk_forward(g, W, int(cfg["test_patches"]))
    agg = (ev.assign(w_ll=ev["log_loss"] * ev["n"], w_br=ev["brier"] * ev["n"], w_auc=ev["auc"] * ev["n"])
           .groupby("model")[["w_ll", "w_br", "w_auc", "n"]].sum())
    agg = pd.DataFrame({"log_loss": agg["w_ll"] / agg["n"], "brier": agg["w_br"] / agg["n"],
                        "auc": agg["w_auc"] / agg["n"], "partidas": agg["n"]}).sort_values("log_loss").reset_index()

    # Modelo final con el meta actual + ejemplo de recomendación
    gw = g[g["patch_order"].isin(cur_orders)]
    final = DM.DraftModel.fit(gw, C=DM.choose_C(gw))
    pools = role_pool(cur)
    presence = st.set_index("champion")["presence"]
    top_lg = settings.top_leagues[0]
    last = cur[cur["league"] == top_lg] if (cur["league"] == top_lg).any() else cur
    last_game = last[last["date"] == last["date"].max()]
    blue = last_game[last_game["side"] == "Blue"].iloc[0]
    red = last_game[last_game["side"] == "Red"].iloc[0]
    ally = {p: blue[p] for p in POSITIONS if p != "mid"}
    enemy = {p: red[p] for p in POSITIONS}
    bans = [blue[c] for c in blue.index if c.startswith("ban") and isinstance(blue[c], str)] + \
           [red[c] for c in red.index if c.startswith("ban") and isinstance(red[c], str)]
    rec = DM.recommend(final, "Blue", ally, enemy, bans, "mid", pools, presence,
                       elo_diff=float((blue["elo_pre"] - blue["opp_elo_pre"]) / 400))
    team_names = db.read_sql("SELECT teamid, teamname FROM dim_team")
    tn = dict(zip(team_names["teamid"], team_names["teamname"], strict=True))
    red_pool = cur[cur["teamid"] == red["teamid"]].melt(value_vars=POSITIONS)["value"].value_counts(normalize=True)
    ban_sug = DM.suggest_bans(final, red_pool)

    # Hallazgos accionables
    findings = []
    if len(under):
        u = under.iloc[0]
        findings.append(f"**Priorizar {u['champion']}** ({POSITION_LABELS.get(u['main_position'], u['main_position'])}): "
                        f"gana {100 * (u['adj_wr'] - 0.5):+.1f} pp por encima de lo esperado por el nivel de quien lo "
                        f"juega (n={int(u['picks'])}) con solo un {u['presence']:.0%} de presencia. Con esa muestra "
                        f"es un candidato para probar en scrims, no una certeza.")
    if len(over):
        o = over.iloc[0]
        findings.append(f"**No copiar {o['champion']} por su winrate**: bruto {o['winrate']:.0%} pero ajustado "
                        f"{o['adj_wr']:.0%}; lo eligen equipos con Elo medio {o['elo_pickers']:.0f}.")
    if len(syn):
        # Ruido de un winrate con n partidas: ±1.96·sqrt(0.25/n). Solo se recomienda practicar una pareja
        # cuya sinergia supera ese margen; si no, se avisa de que no se distingue del azar.
        syn_ci = 1.96 * np.sqrt(0.25 / syn["n"].astype(float))
        solid = syn[syn["synergy"] > syn_ci]
        if len(solid):
            s = solid.iloc[0]
            findings.append(f"**Pareja {s['champ_a']} + {s['champ_b']}** ({s['pair']}): {100 * s['synergy']:+.1f} pp sobre "
                            f"lo esperable por separado (n={int(s['n'])}, por encima del ruido); vale la pena "
                            f"practicarla como combinación.")
        else:
            s = syn.iloc[0]
            margin = 1.96 * np.sqrt(0.25 / float(s["n"]))
            findings.append(f"**No forzar parejas**: la mejor ({s['champ_a']} + {s['champ_b']}, n={int(s['n'])}) suma "
                            f"{100 * s['synergy']:+.1f} pp sobre lo esperable por separado, dentro del margen de ruido "
                            f"(±{100 * margin:.0f} pp con esa muestra); las parejas fuertes lo son por cada campeón, "
                            f"no por la combinación.")
    full = agg.set_index("model")
    gain = full.loc["Solo Elo + lado", "log_loss"] - full.loc["Campeones + Elo + lado", "log_loss"]
    ll_full, ll_elo = full.loc["Campeones + Elo + lado", "log_loss"], full.loc["Solo Elo + lado", "log_loss"]
    cmp_txt = f"(log loss {ll_full:.4f} vs {ll_elo:.4f})"
    if gain >= 0.002:
        model_txt = (f"Añadir los campeones al Elo mejora la predicción en parches no vistos {cmp_txt}: el draft aporta "
                     f"información, aunque el nivel del equipo pesa mucho más.")
    elif gain > -0.002:
        model_txt = (f"Añadir los campeones al Elo apenas cambia la predicción en parches no vistos {cmp_txt}: el "
                     f"draft aporta como mucho una señal pequeña; el nivel del equipo explica casi todo lo predecible.")
    else:
        model_txt = (f"Añadir los campeones al Elo empeora la predicción en parches no vistos {cmp_txt}: con estos "
                     f"datos el draft no aporta señal estable más allá del nivel del equipo.")

    # Salidas
    demo_note = demo_truth_check(over, under) if demo else ""
    fig_raw_vs_adjusted(st, over, under, out / "fig_bruto_vs_ajustado.png", demo)
    if len(syn):
        fig_synergies(syn, out / "fig_sinergias.png", demo)
    fig_model(ev, d, out / "fig_modelo.png", demo)
    st.to_csv(out / "campeones_meta_actual.csv", index=False, lineterminator="\n")
    syn.to_csv(out / "sinergias.csv", index=False, lineterminator="\n")
    arch_summ.to_csv(out / "arquetipos.csv", index=False, lineterminator="\n")
    arch_mat.to_csv(out / "arquetipos_enfrentamientos.csv", index=False, lineterminator="\n")
    ev.to_csv(out / "modelo_walk_forward.csv", index=False, lineterminator="\n")

    cols = {"champion": "Campeón", "main_position": "Rol", "picks": "Picks", "presence": "Presencia",
            "winrate": "WR bruto", "adj_wr": "WR ajustado", "elo_pickers": "Elo medio de quien lo elige"}

    def pretty(df: pd.DataFrame) -> pd.DataFrame:
        x = df[list(cols)].copy()
        x["main_position"] = x["main_position"].map(POSITION_LABELS)
        for c in ("presence", "winrate", "adj_wr"):
            x[c] = x[c].map(lambda v: f"{v:.0%}")
        x["elo_pickers"] = x["elo_pickers"].round(0).astype(int)
        return x.rename(columns=cols)

    resumen = [f"# Draft — meta actual (parches {label})", "", demo_banner(demo),
               "## Picks infravalorados", "", "Ganan más de lo que se espera por el nivel de quien los elige y no "
               "están entre los más presentes.", "", md_table(pretty(under)), "",
               "## Picks sobrevalorados", "", "Buen winrate bruto que se explica sobre todo por el nivel de los equipos "
               "que los eligen.", "", md_table(pretty(over)), "",
               "## Tres hallazgos accionables", ""] + [f"{i}. {f}" for i, f in enumerate(findings, 1)] + [
               "", f"_Modelo:_ {model_txt}", "", demo_note]
    (out / "resumen_draft.md").write_text("\n".join(resumen), encoding="utf-8", newline="\n")

    arch_t = arch_summ.assign(archetype=arch_summ["archetype"].map(A.ARCH_LABEL))
    results = ["# Resultados — Análisis de draft", "", demo_banner(demo),
               f"*Generado automáticamente (modo `{settings.mode}`). Ventana: últimos {W} parches ({label}), "
               f"{cur['gameid'].nunique()} partidas.*", "",
               "Resumen para el staff: [resumen_draft.md](resumen_draft.md) · Dashboard: [dashboard.html](dashboard.html)", "",
               "![Bruto vs ajustado](fig_bruto_vs_ajustado.png)", "",
               "## Sinergias", "", md_table(syn.head(10)[["pair", "champ_a", "champ_b", "n", "winrate", "adj_wr", "synergy"]], 3)
               if len(syn) else "_Sin parejas con suficientes partidas._", "", "![Sinergias](fig_sinergias.png)", "",
               "## Arquetipos de composición", "", md_table(arch_t, 3), "",
               "## Modelo de recomendación (walk-forward)", "", md_table(agg, 4), "", model_txt, "",
               "![Modelo](fig_modelo.png)", "",
               f"### Ejemplo: última partida de {top_lg} ({tn.get(blue['teamid'], '?')} vs {tn.get(red['teamid'], '?')}), "
               "ocultando el mid azul", "",
               f"Pick real: **{blue['mid']}**. Sugerencias del modelo:", "",
               md_table(rec.assign(win_prob=rec["win_prob"], delta=rec["delta"] * 100)
                        .rename(columns={"champion": "Campeón", "win_prob": "P(victoria)", "delta": "Δ pp",
                                         "presence": "Presencia"}), 3), "",
               f"Bans sugeridos contra {tn.get(red['teamid'], '?')} (efecto del campeón × lo que lo juegan):", "",
               md_table(ban_sug.rename(columns={"champion": "Campeón", "enemy_pick_share": "% de sus picks",
                                                "effect": "Efecto (logit)", "threat": "Amenaza"}), 3), "",
               demo_note, "",
               "## Limitaciones", "",
               "- Muchos campeones y pocas partidas: se usan suavizado, intervalos y validación en parches posteriores.",
               "- El ajuste por Elo reduce el sesgo de «lo juegan los buenos», pero no es causal: el Elo no recoge "
               "todo (cambios de plantilla, preparación específica, scrims).",
               "- El meta cambia cada parche: el modelo se reentrena por ventanas y envejece rápido.",
               "- Los arquetipos salen de etiquetas manuales por campeón (data/reference/champion_tags.csv)."]
    (out / "RESULTADOS.md").write_text("\n".join(results), encoding="utf-8", newline="\n")

    # Dashboard: vista por parche y por equipo
    views = {f"Últimos {W} parches ({label})": cur}
    for o in cur_orders[::-1]:
        views[f"Parche {patch_label(d, [o])}"] = d[d["patch_order"] == o]
    view_data = {}
    for name, dv in views.items():
        s = A.champion_stats(dv, prior, int(cfg["min_champ_games"]))
        view_data[name] = s[["champion", "main_position", "picks", "bans", "presence", "winrate", "wr_lo", "wr_hi",
                             "adj_wr", "elo_pickers"]]
    team_view = {}
    for tid, part in cur[cur["league"] == top_lg].groupby("teamid"):
        s = A.champion_stats(part, prior, 1)
        team_view[tn.get(tid, tid)] = s[s["picks"] > 0][["champion", "main_position", "picks", "winrate", "adj_wr"]] \
            .sort_values("picks", ascending=False).head(25)
    render_html("draft.html.j2", out / "dashboard.html", title="Draft: meta actual", demo=demo,
                subtitle="Winrate bruto frente a winrate ajustado por el nivel de quien elige el campeón",
                data_json=to_json({"views": {k: v.to_dict(orient="records") for k, v in view_data.items()},
                                   "teams": {k: v.to_dict(orient="records") for k, v in team_view.items()},
                                   "role_labels": POSITION_LABELS, "findings": findings}),
                footer="Fuente: Oracle's Elixir. Intervalos de Wilson al 95%; ajuste por Elo previo a cada partida.")
    log.info("Draft: %s campeones, %s parejas, modelo evaluado en %s parches", len(st), len(syn),
             ev["test_patch_order"].nunique() if len(ev) else 0)
    return {"window": label, "overrated": over["champion"].tolist(), "underrated": under["champion"].tolist(),
            "model": agg.to_dict(orient="records"), "findings": findings}
