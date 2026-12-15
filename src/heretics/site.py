"""Web estática del portfolio (GitHub Pages): portada interactiva y todas las salidas navegables.

    python -m heretics site            # usa los resultados del modo activo
    python -m heretics --mode real site

Copia reports/ (o reports_demo/ en modo demo) a site/, convierte cada .md en .html y genera index.html. La portada lleva
incrustados los datos que producen los proyectos (ranking de scouting, KPIs de rival, campeones, curva de
probabilidad) y los dibuja con JavaScript sin dependencias: si cambian los datos, cambia la portada.
"""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import markdown
import numpy as np
import pandas as pd

from . import db
from .common.report import _env
from .config import POSITION_LABELS, ROOT, Settings

SITE_DIR = ROOT / "site"
REPO_URL = "https://github.com/carlos-esplaa/Proyecto_esports"
PROJECTS = ["base_comun", "scouting", "rival", "draft", "winprob", "directo"]


def _miles(x) -> str:
    return f"{int(x):,}".replace(",", ".")


def _coma(x, nd: int = 1) -> str:
    return f"{float(x):.{nd}f}".replace(".", ",").replace("-", "−")


_env.filters["miles"] = _miles
_env.filters["coma"] = _coma

# Nombres de métricas pensados para quien no es analista (orden = orden en la ficha)
METRIC_LABELS = {
    "golddiffat15": "Ventaja de oro al 15", "csdiffat15": "Ventaja de farmeo al 15", "xpdiffat15": "Ventaja de XP al 15",
    "cspm": "Farmeo por minuto", "dpm": "Daño por minuto", "damageshare": "% del daño del equipo",
    "earnedgoldshare": "% del oro del equipo", "kp": "Participación en kills", "early_involvement": "Kills y asistencias antes del 15",
    "kda": "KDA", "deaths": "Muere poco", "vspm": "Visión por minuto", "wcpm": "Guardianes que limpia",
    "dtpm_share": "% del daño que recibe el equipo",
}
BACKTEST_LABELS = {
    "Picks de la semana en el top-3 por rol": "Acertar qué campeones elige",
    "Bans recibidos en el top-5 'le banean'": "Acertar qué le banean",
    "Brier primer dragón": "Prever si se lleva el primer dragón",
    "Brier 'por delante a los 15'": "Prever si va por delante al 15",
    "Error en duración (min)": "Prever cuánto dura la partida",
}


def _r(x, nd: int = 3):
    """Redondeo apto para JSON (NaN -> None)."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return None
    return round(float(x), nd)


def _read_csv(path: Path) -> pd.DataFrame | None:
    return pd.read_csv(path) if path.exists() else None


def _md_to_html(md_text: str) -> str:
    html = markdown.markdown(md_text, extensions=["tables", "fenced_code", "sane_lists"])
    # Enlaces entre documentos: x.md -> x.html (también con ancla)
    return re.sub(r'href="([^":]+?)\.md(#[^"]*)?"', lambda m: f'href="{m.group(1)}.html{m.group(2) or ""}"', html)


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _es(x: float, nd: int = 2) -> str:
    return f"{x:.{nd}f}".replace(".", ",")


# ---------------------------------------------------------------------------
# Datos de cada proyecto para la portada (todos se leen de las salidas)
# ---------------------------------------------------------------------------

def scouting_data(d: Path) -> dict | None:
    rank = _read_csv(d / "ranking_erl.csv")
    if rank is None or not len(rank):
        return None
    val_path = d / "validacion.json"
    val = json.loads(val_path.read_text(encoding="utf-8")) if val_path.exists() else {}
    metrics = [m for m in METRIC_LABELS if f"pct_{m}" in rank.columns]
    rank = rank.sort_values(["score_pct", "games"], ascending=[False, False])
    players = []
    for r in rank.itertuples(index=False):
        players.append({
            "n": str(r.playername), "t": str(r.teamname), "l": str(r.league),
            "r": POSITION_LABELS.get(r.position, r.position), "g": int(r.games), "s": int(round(r.score_pct)),
            "st": "" if pd.isna(r.style) else str(r.style), "rel": str(r.reliability),
            "sl": str(r.shortlist) == "True",
            "p": [None if pd.isna(getattr(r, f"pct_{m}")) else int(round(getattr(r, f"pct_{m}"))) for m in metrics],
        })

    def ci(key):
        v = val.get(key) or {}
        return None if v.get("r") is None else {"r": _r(v["r"]), "lo": _r(v["lo"]), "hi": _r(v["hi"])}

    s, k, w = ci("score"), ci("baseline_kda"), ci("baseline_winrate")
    n = int(val.get("n_cases", 0))
    if s and k and w and s["lo"] > max(k["r"], w["r"]) and s["lo"] > 0:
        verdict = (f"El score anticipa quién rinde en LEC; el KDA y el winrate, no. En los {n} jugadores que subieron "
                   f"de una ERL a LEC, su score de antes se relaciona con su rendimiento después "
                   f"(correlación {_es(s['r'])}), mientras que el KDA ({_es(k['r'])}) y el winrate ({_es(w['r'])}) "
                   f"apenas dicen nada.")
    elif s:
        verdict = (f"Señal orientativa: con {n} casos, el score (correlación {_es(s['r'])}) no se distingue con claridad "
                   f"de mirar el KDA ({_es(k['r']) if k else '—'}) o el winrate ({_es(w['r']) if w else '—'}). La lista "
                   f"sirve para priorizar a quién ver, no para decidir.")
    else:
        verdict = "Todavía no hay suficientes saltos de ERL a LEC para validar el score."
    return {
        "year": int(rank["year"].max()), "metrics": [METRIC_LABELS[m] for m in metrics], "players": players,
        "val": {"n": n, "score": s, "kda": k, "wr": w, "top": _r(val.get("hit_rate_top_half")),
                "bottom": _r(val.get("hit_rate_bottom_half")), "auc": _r(val.get("auc_score_vs_promotion"))},
        "verdict": verdict,
    }


def rival_data(d: Path, site_root: str = "rival") -> dict | None:
    kp = _read_csv(d / "powerbi" / "rival_kpis.csv")
    bt = _read_csv(d / "backtest_resumen.csv")
    if kp is None and bt is None:
        return None
    teams = {}
    if kp is not None:
        for team, g in kp.groupby("team", sort=True):
            pdf = d / "informes" / f"{_slug(team)}.pdf"
            teams[team] = {
                "league": str(g["league"].iat[0]), "n": int(g["n_games"].iat[0]),
                "pdf": f"{site_root}/informes/{pdf.name}" if pdf.exists() else None,
                "m": [[str(r.metric), str(r.kind), _r(r.team_value, 4), _r(r.league_value, 4)]
                      for r in g.itertuples(index=False)],
            }
    rows, better = [], 0
    if bt is not None:
        for r in bt.itertuples(index=False):
            hi = r.mejor_es == "más alto"
            ok = (r.informe > r.referencia_liga) if hi else (r.informe < r.referencia_liga)
            better += int(ok)
            rows.append({"label": BACKTEST_LABELS.get(r.patrón, r.patrón), "raw": r.patrón, "rep": _r(r.informe, 4),
                         "lg": _r(r.referencia_liga, 4), "hi": bool(hi), "ok": bool(ok),
                         "unit": "min" if "min" in r.patrón else ("brier" if "Brier" in r.patrón else "pct")})
        weeks = int(bt["equipo-semanas"].max())
    else:
        weeks = 0
    total = len(rows)
    if total and better <= total / 2:
        verdict = (f"Describe bien al rival, pero no adivina su próxima partida. En {weeks} semanas de LEC, el informe "
                   f"solo supera a la media de la liga en {better} de {total} predicciones, y por márgenes mínimos: lo "
                   f"que hace un equipo depende más del meta de la semana que de su propio historial.")
    elif total:
        verdict = (f"El historial del rival ayuda a anticipar su próxima partida: en {weeks} semanas, el informe supera "
                   f"a la media de la liga en {better} de {total} predicciones.")
    else:
        verdict = ""
    return {"teams": teams, "backtest": rows, "weeks": weeks, "better": better, "total": total, "verdict": verdict}


def draft_data(d: Path) -> dict | None:
    st = _read_csv(d / "campeones_meta_actual.csv")
    if st is None or not len(st):
        return None
    from .draft.analysis import classify

    st = st.assign(reliable=st["reliable"].astype(str) == "True")
    over, under = classify(st, k=5)
    ok = st[st["reliable"]]
    champs = [{"c": r.champion, "r": POSITION_LABELS.get(r.main_position, r.main_position), "pk": int(r.picks),
               "pr": _r(r.presence), "wr": _r(r.wr_shrunk), "raw": _r(r.winrate), "adj": _r(r.adj_wr),
               "elo": int(round(r.elo_pickers))} for r in ok.itertuples(index=False)]
    window = ""
    resumen = d / "resumen_draft.md"
    if resumen.exists():
        m = re.search(r"parches ([\d.]+–[\d.]+)", resumen.read_text(encoding="utf-8"))
        window = m.group(1) if m else ""
    model_txt, model = "", []
    ev = _read_csv(d / "modelo_walk_forward.csv")
    if ev is not None and len(ev):
        w = ev.assign(w=ev["log_loss"] * ev["n"]).groupby("model")[["w", "n"]].sum()
        ll = (w["w"] / w["n"]).sort_values()
        model = [[k, _r(v, 4)] for k, v in ll.items()]
        if {"Campeones + Elo + lado", "Solo Elo + lado"} <= set(ll.index):
            gain = ll["Solo Elo + lado"] - ll["Campeones + Elo + lado"]
            model_txt = ("Saber qué campeones hay en cada lado mejora la predicción del ganador frente a usar solo el nivel "
                         "de los equipos." if gain >= 0.002 else
                         "Saber qué campeones hay en cada lado apenas cambia la predicción del ganador frente a usar solo "
                         "el nivel de los equipos (Elo): el draft importa, pero mucho menos que quién juega."
                         if gain > -0.002 else
                         "Saber qué campeones hay en cada lado no mejora la predicción del ganador frente a usar solo el "
                         "nivel de los equipos (Elo).")
    syn_txt = ""
    syn = _read_csv(d / "sinergias.csv")
    if syn is not None and len(syn):
        margin = 1.96 * np.sqrt(0.25 / syn["n"].astype(float))
        solid = syn[syn["synergy"] > margin]
        if len(solid):
            s = solid.iloc[0]
            syn_txt = (f"La pareja {s['champ_a']} + {s['champ_b']} gana {100 * s['synergy']:+.0f} puntos más de lo que "
                       f"suman por separado ({int(s['n'])} partidas), por encima del margen de ruido.")
        else:
            s = syn.iloc[0]
            syn_txt = (f"Ninguna pareja de campeones destaca de verdad: la mejor ({s['champ_a']} + {s['champ_b']}, "
                       f"{int(s['n'])} partidas) suma {100 * s['synergy']:+.0f} puntos, dentro del margen de ruido "
                       f"(±{100 * 1.96 * np.sqrt(0.25 / float(s['n'])):.0f}).")

    def lst(df):
        return [{"c": r.champion, "r": POSITION_LABELS.get(r.main_position, r.main_position), "pk": int(r.picks),
                 "wr": _r(r.winrate), "adj": _r(r.adj_wr), "elo": int(round(r.elo_pickers))}
                for r in df.itertuples(index=False)]

    return {"champs": champs, "under": lst(under), "over": lst(over), "games": int(st["n_games"].max()),
            "window": window, "model": model, "model_txt": model_txt, "syn_txt": syn_txt}


def winprob_data(d: Path) -> dict | None:
    curve = _read_csv(d / "curva_oro.csv")
    ev = _read_csv(d / "evaluacion_competitivo.csv")
    if curve is None or ev is None:
        return None
    dec = _read_csv(d / "decision_competitivo.csv")
    best = ev[ev["minute"].astype(str) == "todas"].sort_values("brier")["model"].iat[0]
    evb = ev[ev["model"] == best]
    per_min = evb[evb["minute"].astype(str) != "todas"]
    allm = evb[evb["minute"].astype(str) == "todas"].iloc[0]
    train_txt = ""
    res = d / "RESULTADOS.md"
    if res.exists():
        m = re.search(r"Train: (\d+) partidas antes del ([\d/]+); test: (\d+)", res.read_text(encoding="utf-8"))
        if m:
            train_txt = {"train": int(m.group(1)), "cut": m.group(2), "test": int(m.group(3))}
    return {
        "curve": {str(mi): [[int(g), _r(p, 4)] for g, p in zip(c["ventaja_oro"], c["p_victoria"], strict=True)]
                  for mi, c in curve.groupby("minuto")},
        "decided": [] if dec is None else [[int(r.minuto), _r(r.decididas)] for r in dec.itertuples(index=False)],
        "auc": [[int(r.minute), _r(r.auc)] for r in per_min.itertuples(index=False)],
        "ece": _r(allm["ece"]), "model": best, "split": train_txt,
    }


def _headlines(p: dict) -> list[dict]:
    out = []
    sc = p.get("scouting")
    if sc and sc["val"]["score"]:
        v = sc["val"]
        out.append({"key": "scouting", "n": 1, "big": _es(v["score"]["r"]),
                    "text": f"correlación entre el score en ERL y el rendimiento posterior en LEC "
                            f"({v['n']} saltos). El KDA se queda en {_es(v['kda']['r'])}."})
    rv = p.get("rival")
    if rv and rv["total"]:
        out.append({"key": "rival", "n": 2, "big": f"{rv['better']} de {rv['total']}",
                    "text": f"predicciones en las que el informe supera a la media de la liga ({rv['weeks']} semanas)."})
    dr = p.get("draft")
    if dr and dr["under"]:
        u = dr["under"][0]
        out.append({"key": "draft", "n": 3, "big": f"+{100 * (u['adj'] - 0.5):.0f} pp",
                    "text": f"de winrate extra de {u['c']} ({u['r']}) sobre lo que explica el nivel de quien lo elige."})
    wp = p.get("winprob")
    if wp:
        p15 = dict((g, pp) for g, pp in wp["curve"].get("15", [])).get(2000)
        if p15 is not None:
            out.append({"key": "winprob", "n": 4, "big": f"{100 * p15:.0f}%",
                        "text": "de victorias con 2.000 de oro de ventaja al minuto 15."})
    return out


def _data_info(settings: Settings) -> dict:
    """Cobertura de los datos: sale de base_comun/cobertura_ligas.csv para que la web se pueda construir sin la base."""
    cov = settings.reports_root / "base_comun" / "cobertura_ligas.csv"
    if cov.exists():
        c = pd.read_csv(cov)
        if len(c):
            first, last = pd.to_datetime(c["first_date"]).min(), pd.to_datetime(c["last_date"]).max()
            return {"first": first.strftime("%d/%m/%Y"), "last": last.strftime("%d/%m/%Y"),
                    "games": f"{int(c['games'].sum()):,}".replace(",", "."), "leagues": int(c["league"].nunique())}
    try:
        info = db.read_sql("SELECT MIN(date) AS first, MAX(date) AS last, COUNT(*) AS games FROM fact_game")
        r = info.iloc[0]
        leagues = db.read_sql("SELECT COUNT(DISTINCT league) AS n FROM fact_game").iloc[0]["n"]
        first, last = (pd.Timestamp(r[c]).strftime("%d/%m/%Y") for c in ("first", "last"))
        return {"first": first, "last": last, "games": f"{int(r['games']):,}".replace(",", "."), "leagues": int(leagues)}
    except Exception:  # sin base de datos: la web se construye igual, sin la línea de cobertura
        return {}


def payload(settings: Settings) -> dict:
    src = settings.reports_root
    p = {"scouting": scouting_data(src / "scouting"), "rival": rival_data(src / "rival"),
         "draft": draft_data(src / "draft"), "winprob": winprob_data(src / "winprob")}
    p["headlines"] = _headlines(p)
    return p


# ---------------------------------------------------------------------------
# Construcción
# ---------------------------------------------------------------------------

def build(settings: Settings, out: Path = SITE_DIR, stamp: str | None = None) -> Path:
    src = settings.reports_root
    if not src.exists():
        raise FileNotFoundError(f"No hay resultados en {src}: ejecuta antes python run_all.py")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for project in PROJECTS:
        if (src / project).exists():
            shutil.copytree(src / project, out / project)
    for md in sorted(out.rglob("*.md")):
        title = next((ln.lstrip("# ").strip() for ln in md.read_text(encoding="utf-8").splitlines()
                      if ln.startswith("#")), md.stem)
        body = _md_to_html(md.read_text(encoding="utf-8"))
        depth = len(md.relative_to(out).parts) - 1
        html = _env.get_template("site_page.html.j2").render(title=title, body=body, home="../" * depth + "index.html",
                                                             demo=settings.is_demo, repo=REPO_URL)
        md.with_suffix(".html").write_text(html, encoding="utf-8", newline="\n")
        md.unlink()

    live_json = src / "directo" / "datos_directo.json"
    live = live_json.exists()
    if live:
        raw = live_json.read_text(encoding="utf-8")
        html = _env.get_template("site_live.html.j2").render(
            title="Herramienta en directo · draft y probabilidad de victoria", d=json.loads(raw),
            blob=raw.replace("</", "<\\/"), demo=settings.is_demo)
        (out / "directo.html").write_text(html, encoding="utf-8", newline="\n")

    data = payload(settings)
    # </script> dentro del JSON cerraría la etiqueta: se escapa la barra
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    stamp = stamp or datetime.now(timezone.utc).strftime("%d/%m/%Y")
    html = _env.get_template("site_index.html.j2").render(
        title="Portfolio de análisis de LoL competitivo", p=data, blob=blob, demo=settings.is_demo,
        data=_data_info(settings), built=stamp, repo=REPO_URL, live=live)
    (out / "index.html").write_text(html, encoding="utf-8", newline="\n")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return out


def run(settings: Settings, out: Path = SITE_DIR) -> dict:
    path = build(settings, out)
    return {"site": str(path), "mode": settings.mode}
