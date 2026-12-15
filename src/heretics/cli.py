"""Línea de comandos única para la base común y los cuatro proyectos.

    python -m heretics all                 # todo, en el modo configurado (demo por defecto)
    python -m heretics --mode real all     # con los CSV reales de Oracle's Elixir
    python -m heretics ingest | scouting | rival | draft | winprob
    python -m heretics rival --team "Nombre" --until 2026-07-01
    python -m heretics draft-recommend --side Blue --ally "top=Aatrox,jng=Vi" --enemy "mid=Ahri" --role mid
    python -m heretics riot-download --max-matches 500     # necesita RIOT_API_KEY
    python -m heretics leaguepedia                         # fichas de la lista corta (modo real)
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import warnings
from pathlib import Path

from .config import LEAGUEPEDIA_DIR, RIOT_DIR, get_settings, set_mode

log = logging.getLogger("heretics")


def _kv(s: str | None) -> dict[str, str]:
    if not s:
        return {}
    return {k.strip(): v.strip() for k, v in (x.split("=", 1) for x in s.split(",") if "=" in x)}


def cmd_ingest(settings, args):
    from .data import ingest
    return ingest.run(settings, force=args.force)


def cmd_scouting(settings, args):
    from .scouting import pipeline
    return pipeline.run(settings)


def cmd_rival(settings, args):
    from .rival import pipeline
    return pipeline.run(settings, team=args.team, until=args.until, since=args.since, skip_backtest=args.no_backtest)


def cmd_draft(settings, args):
    from .draft import pipeline
    return pipeline.run(settings)


def cmd_winprob(settings, args):
    from .winprob import pipeline
    return pipeline.run(settings)


def cmd_live(settings, args):
    from . import live
    return live.run(settings)


def cmd_all(settings, args):
    """Base común y después cada proyecto; si uno falla se sigue con los demás y se informa al final."""
    log.info("=== base_comun ===")
    out = {"base_comun": cmd_ingest(settings, args)}
    for name, fn in (("scouting", cmd_scouting), ("rival", cmd_rival), ("draft", cmd_draft),
                     ("winprob", cmd_winprob), ("directo", cmd_live)):
        t = time.time()
        log.info("=== %s ===", name)
        try:
            fn(settings, args)
            out[name] = "ok"
            log.info("%s listo en %.0f s", name, time.time() - t)
        except Exception as exc:  # noqa: BLE001 - un proyecto roto no debe impedir los demás
            log.exception("%s ha fallado", name)
            out[name] = f"error: {exc}"
    return out


def cmd_draft_recommend(settings, args):
    import pandas as pd

    from .draft import analysis as A
    from .draft import model as DM
    from .draft.pipeline import role_pool

    d = A.load_draft(settings)
    cur = A.window(d, int(settings["draft"]["window_patches"]))
    g = DM.to_games(d)
    gw = g[g["patch_order"].isin(set(cur["patch_order"]))]
    model = DM.DraftModel.fit(gw, C=DM.choose_C(gw))
    st = A.champion_stats(cur)
    rec = DM.recommend(model, args.side, _kv(args.ally), _kv(args.enemy),
                       [b.strip() for b in (args.bans or "").split(",") if b.strip()], args.role, role_pool(cur),
                       st.set_index("champion")["presence"], elo_diff=args.elo_diff / 400)
    with pd.option_context("display.float_format", "{:.3f}".format):
        print(rec.to_string(index=False))
    return {"recommendations": rec["champion"].tolist()}


def cmd_riot_download(settings, args):
    from .data.riot_api import RiotClient, download_batch

    cfg = settings["winprob"]["riot"]
    client = RiotClient(settings.riot_api_key or "", cfg["platform"], cfg["region"], RIOT_DIR)
    path = download_batch(client, RIOT_DIR, max_matches=args.max_matches or int(cfg["max_matches"]),
                          queue=int(cfg["queue"]))
    return {"frames": str(path)}


def cmd_leaguepedia(settings, args):
    import pandas as pd

    from .data.leaguepedia import player_info, roster_changes

    path = settings.reports_dir("scouting") / "ranking_erl.csv"
    if not path.exists():
        raise SystemExit("Primero ejecuta: python -m heretics scouting")
    short = pd.read_csv(path)
    short = short[short["shortlist"]]
    info = player_info(short["playername"].tolist(), LEAGUEPEDIA_DIR)
    changes = roster_changes([i for i in info.get("id", pd.Series(dtype=str)).dropna()], LEAGUEPEDIA_DIR)
    out = settings.reports_dir("scouting") / "leaguepedia_lista_corta.csv"
    info.to_csv(out, index=False, lineterminator="\n")
    if len(changes):
        changes.to_csv(settings.reports_dir("scouting") / "leaguepedia_fichajes.csv", index=False, lineterminator="\n")
    return {"players": len(info), "found": int(info.get("id", pd.Series(dtype=str)).notna().sum()), "file": str(out)}


def cmd_schema(settings, args):
    from . import db
    from .config import DATA_DIR

    (DATA_DIR / "schema.sql").write_text(db.schema_ddl(args.dialect), encoding="utf-8", newline="\n")
    return {"schema": str(DATA_DIR / "schema.sql")}


def cmd_site(settings, args):
    from . import site

    return site.run(settings, Path(args.out) if args.out else site.SITE_DIR)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="heretics", description="Portfolio de análisis de LoL competitivo")
    p.add_argument("--mode", choices=["demo", "real"], help="demo (datos sintéticos) o real (Oracle's Elixir)")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("all", help="base común + los cuatro proyectos")
    s.add_argument("--force", action="store_true", help="regenera/recarga los datos aunque no hayan cambiado")
    s.add_argument("--team")
    s.add_argument("--until")
    s.add_argument("--since")
    s.add_argument("--no-backtest", action="store_true")
    s.set_defaults(fn=cmd_all)
    s = sub.add_parser("ingest", help="descarga/genera los datos y los carga en SQL")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_ingest)
    sub.add_parser("scouting", help="proyecto 1").set_defaults(fn=cmd_scouting)
    s = sub.add_parser("rival", help="proyecto 2")
    s.add_argument("--team", help="nombre o teamid; sin él se generan todos los rivales de la liga")
    s.add_argument("--until", help="fecha de corte (exclusiva), p. ej. 2026-07-01")
    s.add_argument("--since", help="fecha inicial")
    s.add_argument("--no-backtest", action="store_true")
    s.set_defaults(fn=cmd_rival)
    sub.add_parser("draft", help="proyecto 3").set_defaults(fn=cmd_draft)
    s = sub.add_parser("draft-recommend", help="sugiere picks para un draft parcial")
    s.add_argument("--side", choices=["Blue", "Red"], required=True)
    s.add_argument("--ally", help='picks propios: "top=Aatrox,jng=Vi"')
    s.add_argument("--enemy", help='picks rivales: "mid=Ahri,bot=Jinx"')
    s.add_argument("--bans", help='"Rumble,Azir"')
    s.add_argument("--role", choices=["top", "jng", "mid", "bot", "sup"], required=True)
    s.add_argument("--elo-diff", type=float, default=0.0, help="Elo propio menos Elo rival")
    s.set_defaults(fn=cmd_draft_recommend)
    sub.add_parser("winprob", help="proyecto 4").set_defaults(fn=cmd_winprob)
    sub.add_parser("live", help="datos de la herramienta en directo (draft y probabilidad)").set_defaults(fn=cmd_live)
    s = sub.add_parser("riot-download", help="descarga timelines de ranked (API de Riot)")
    s.add_argument("--max-matches", type=int)
    s.set_defaults(fn=cmd_riot_download)
    sub.add_parser("leaguepedia", help="fichas de Leaguepedia para la lista corta").set_defaults(fn=cmd_leaguepedia)
    s = sub.add_parser("schema", help="escribe data/schema.sql")
    s.add_argument("--dialect", default="postgresql", choices=["postgresql", "mysql", "sqlite"])
    s.set_defaults(fn=cmd_schema)
    s = sub.add_parser("site", help="web estática con todas las salidas (site/, para GitHub Pages)")
    s.add_argument("--out", help="carpeta de salida (por defecto site/)")
    s.set_defaults(fn=cmd_site)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # consola de Windows: evita caracteres rotos en los logs
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    if not args.verbose:
        warnings.filterwarnings("ignore", category=FutureWarning)
        warnings.filterwarnings("ignore", category=UserWarning)
    # Prioridad: --mode > HERETICS_MODE (.env) > config/settings.yaml
    settings = set_mode(args.mode) if args.mode else get_settings()
    log.info("Modo: %s · base de datos: %s", settings.mode, settings.database_url.split("@")[-1])
    result = args.fn(settings, args)
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    failed = [k for k, v in result.items() if isinstance(v, str) and v.startswith("error")] \
        if isinstance(result, dict) else []
    return 1 if failed else 0
