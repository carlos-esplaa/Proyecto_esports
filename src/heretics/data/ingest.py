"""Ingesta: CSV de Oracle's Elixir (reales o de demo) -> esquema en estrella en SQL.

Es relanzable: cada fichero se identifica por su hash; si no ha cambiado se salta, y si ha cambiado se
borran sus partidas y se vuelven a cargar. Después se reconstruyen dimensiones, equivalencias y Elo.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import text

from .. import db
from ..common.elo import compute_elo
from ..config import DATA_DIR, OE_DIR, RAW_DIR, REFERENCE_DIR, Settings, get_settings
from . import cleaning
from .oe_schema import RENAME
from .oracles_elixir import FILE_RE, download, file_sha1, read_oe_csv

log = logging.getLogger(__name__)
DEMO_DIR = Path(os.getenv("HERETICS_DEMO_DIR") or RAW_DIR / "demo")


def source_dir(settings: Settings) -> Path:
    return DEMO_DIR if settings.is_demo else OE_DIR


def leagues_to_load(settings: Settings) -> list[str] | None:
    if settings.is_demo:
        return None
    lg = settings.top_leagues + settings.erl_leagues + settings.cross_leagues
    if settings["real_data"].get("include_draft_extra"):
        lg += list(settings["leagues"].get("draft_extra", []))
    return sorted(set(lg))


# ---------------------------------------------------------------------------
# Obtener los ficheros
# ---------------------------------------------------------------------------


def ensure_source_files(settings: Settings, force: bool = False) -> list[Path]:
    if settings.is_demo:
        from .synthetic import write_demo_dataset

        years = tuple(settings["demo"]["years"])
        expected = [DEMO_DIR / f"{y}_LoL_esports_match_data_from_OraclesElixir.csv" for y in years]
        if force or not all(p.exists() for p in expected) or not (DEMO_DIR / "ranked_frames.csv.gz").exists():
            log.info("Generando datos de demostración (semilla %s)...", settings.seed)
            write_demo_dataset(DEMO_DIR, seed=settings.seed, years=years,
                               ranked_matches=int(settings["demo"]["ranked_matches"]))
        return expected
    years = list(settings["real_data"]["years"])
    files = download(years, settings["real_data"]["gdrive_folder_id"], OE_DIR, force=force,
                     refresh_days=settings["real_data"].get("refresh_days"))
    if not files:
        raise FileNotFoundError(
            "No hay CSV de Oracle's Elixir en data/raw/oracles_elixir/. Descárgalos de "
            "https://oracleselixir.com/tools/downloads (carpeta de Google Drive) y vuelve a lanzar."
        )
    return files


# ---------------------------------------------------------------------------
# Transformación
# ---------------------------------------------------------------------------


def _num(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for c in cols:
        out[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    return out


def transform(raw: pd.DataFrame, source_file: str) -> tuple[dict[str, pd.DataFrame], dict]:
    df = raw.rename(columns=RENAME)
    df = df[df["gameid"].notna() & df["date"].notna()]
    teams = df[df["position"] == "team"]
    # Solo partidas con las dos filas de equipo y resultado
    ok = teams.groupby("gameid")["side"].nunique()
    ok = set(ok[ok == 2].index)
    df = df[df["gameid"].isin(ok)]

    df, _, rep_team = cleaning.resolve_ids(df, "team")
    players_mask = df["position"] != "team"
    pdf, _, rep_player = cleaning.resolve_ids(df[players_mask], "player")
    teams = df[~players_mask].copy()

    # fact_game
    blue = teams[teams["side"] == "Blue"].set_index("gameid")
    red = teams[teams["side"] == "Red"].set_index("gameid")
    games = pd.DataFrame({
        "gameid": blue.index,
        "source_file": source_file,
        "league": blue["league"], "year": pd.to_numeric(blue["year"], errors="coerce").astype("Int64"),
        "split": blue["split"], "playoffs": pd.to_numeric(blue["playoffs"], errors="coerce").fillna(0).astype(int),
        "date": blue["date"], "game": pd.to_numeric(blue["game"], errors="coerce"),
        "patch": blue["patch"], "gamelength": pd.to_numeric(blue["gamelength"], errors="coerce"),
        "datacompleteness": blue["datacompleteness"],
        "blue_teamid": blue["teamid"], "red_teamid": red["teamid"].reindex(blue.index),
        "blue_win": pd.to_numeric(blue["result"], errors="coerce"),
    }).reset_index(drop=True)
    games = games.dropna(subset=["blue_win", "red_teamid"])
    games["blue_win"] = games["blue_win"].astype(int)
    keep = set(games["gameid"])

    # fact_team_game
    teams = teams[teams["gameid"].isin(keep)]
    tg = pd.concat([teams[["gameid", "side", "teamid", "teamname"]], _num(teams, db.TEAM_STATS + db.TEAM_SNAP)],
                   axis=1)

    # fact_player_game
    pdf = pdf[pdf["gameid"].isin(keep)]
    pg = pd.concat([pdf[["gameid", "side", "position", "playerid", "playername", "teamid", "champion"]],
                    _num(pdf, db.PLAYER_STATS + db.PLAYER_SNAP)], axis=1)
    pg = pg.drop_duplicates(["gameid", "side", "position"])

    # fact_draft (picks en orden si existen; si no, los campeones de los jugadores sin orden)
    champ_pos = pg.set_index(["gameid", "side", "champion"])["position"]
    rows = []
    for r in teams.itertuples(index=False):
        rd = r._asdict()
        for k in range(1, 6):
            b = rd.get(f"ban{k}")
            if isinstance(b, str) and b:
                rows.append((r.gameid, r.side, r.teamid, "ban", k, b, None))
        picks = [rd.get(f"pick{k}") for k in range(1, 6)]
        if all(isinstance(p, str) and p for p in picks):
            for k, p in enumerate(picks, start=1):
                rows.append((r.gameid, r.side, r.teamid, "pick", k, p, champ_pos.get((r.gameid, r.side, p))))
    draft = pd.DataFrame(rows, columns=["gameid", "side", "teamid", "action", "seq", "champion", "position"])
    have_picks = set(zip(draft.loc[draft["action"] == "pick", "gameid"], draft.loc[draft["action"] == "pick", "side"], strict=False))
    extra = pg[[(g, s) not in have_picks for g, s in zip(pg["gameid"], pg["side"], strict=True)]]
    if len(extra):
        draft = pd.concat([draft, pd.DataFrame({
            "gameid": extra["gameid"], "side": extra["side"], "teamid": extra["teamid"], "action": "pick",
            "seq": pd.NA, "champion": extra["champion"], "position": extra["position"]})], ignore_index=True)

    report = {"file": source_file, "games": len(games), "player_rows": len(pg),
              "players": rep_player, "teams": rep_team}
    return {"fact_game": games, "fact_team_game": tg, "fact_player_game": pg, "fact_draft": draft}, report


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------


def _delete_source(conn, source_file: str) -> None:
    sub = "SELECT gameid FROM fact_game WHERE source_file = :s"
    for t in ("fact_draft", "fact_player_game", "fact_team_game"):
        conn.execute(text(f"DELETE FROM {t} WHERE gameid IN ({sub})"), {"s": source_file})
    conn.execute(text("DELETE FROM fact_game WHERE source_file = :s"), {"s": source_file})
    conn.execute(text("DELETE FROM ingest_log WHERE source_file = :s"), {"s": source_file})


def load_file(path: Path, settings: Settings, engine, force: bool = False) -> dict | None:
    sha = file_sha1(path)
    with engine.connect() as conn:
        prev = conn.execute(text("SELECT sha1 FROM ingest_log WHERE source_file = :s"), {"s": path.name}).scalar()
    if prev == sha and not force:
        log.info("%s sin cambios: se omite", path.name)
        return None
    raw = read_oe_csv(path, leagues_to_load(settings))
    tables, report = transform(raw, path.name)
    with engine.begin() as conn:
        _delete_source(conn, path.name)
        # Si una partida ya estaba cargada desde otro fichero, gana la versión nueva
        ids = list(tables["fact_game"]["gameid"])
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            params = {f"g{j}": g for j, g in enumerate(chunk)}
            ph = ", ".join(f":g{j}" for j in range(len(chunk)))
            for t in ("fact_draft", "fact_player_game", "fact_team_game", "fact_game"):
                conn.execute(text(f"DELETE FROM {t} WHERE gameid IN ({ph})"), params)
        for name in ("fact_game", "fact_team_game", "fact_player_game", "fact_draft"):
            tables[name].to_sql(name, conn, if_exists="append", index=False, chunksize=2000)
        pd.DataFrame([{"source_file": path.name, "sha1": sha, "n_games": len(tables["fact_game"]),
                       "loaded_at": datetime.now()}]).to_sql("ingest_log", conn, if_exists="append", index=False)
    log.info("%s: %s partidas cargadas", path.name, report["games"])
    return report


def rebuild_derived(settings: Settings, engine) -> dict:
    """Dimensiones, tablas de equivalencias y Elo a partir de los hechos ya cargados."""
    games = db.read_sql("SELECT * FROM fact_game", engine=engine, parse_dates=["date"])
    pg = db.read_sql(
        "SELECT p.gameid, p.side, p.position, p.playerid, p.playername, p.teamid, p.champion, g.date, g.year, g.league "
        "FROM fact_player_game p JOIN fact_game g ON g.gameid = p.gameid", engine=engine, parse_dates=["date"])
    tg = db.read_sql(
        "SELECT t.gameid, t.teamid, t.teamname, g.date, g.year, g.league FROM fact_team_game t "
        "JOIN fact_game g ON g.gameid = t.gameid", engine=engine, parse_dates=["date"])

    # dim_league
    level = {lg: "top" for lg in settings.top_leagues}
    level.update({lg: "erl" for lg in settings.erl_leagues})
    level.update({lg: "cross" for lg in settings.cross_leagues})
    dl = games.groupby("league").size().rename("n_games").reset_index()
    dl["level"] = dl["league"].map(level).fillna("other")
    db.replace_table(dl, "dim_league", engine)

    # dim_patch (el orden se toma por fecha: robusto a formatos de parche raros)
    dp = games.groupby("patch").agg(first_date=("date", "min"), last_date=("date", "max"),
                                    n_games=("gameid", "count")).reset_index()
    dp = dp.sort_values("first_date").reset_index(drop=True)
    dp["patch_order"] = np.arange(len(dp))
    parts = dp["patch"].str.extract(r"^(\d+)\.(\d+)")
    dp["major"] = pd.to_numeric(parts[0], errors="coerce")
    dp["minor"] = pd.to_numeric(parts[1], errors="coerce")
    db.replace_table(dp, "dim_patch", engine)

    # dim_champion
    tags = pd.read_csv(REFERENCE_DIR / "champion_tags.csv").rename(columns={"class": "champ_class"})
    seen = pd.DataFrame({"champion": sorted(set(pg["champion"].dropna()) - set(tags["champion"]))})
    dc = pd.concat([tags, seen], ignore_index=True)
    db.replace_table(dc, "dim_champion", engine)

    # dim_team / dim_player con nombre canónico
    tnames = cleaning.canonical_names(tg, "team")
    dt = tg.sort_values("date").groupby("teamid").agg(last_league=("league", "last"), first_date=("date", "min"),
                                                      last_date=("date", "max"), n_games=("gameid", "nunique"))
    dt["teamname"] = tnames.reindex(dt.index)
    db.replace_table(dt.reset_index(), "dim_team", engine)

    pnames = cleaning.canonical_names(pg, "player")
    pgs = pg.sort_values("date")
    dplayer = pgs.groupby("playerid").agg(last_teamid=("teamid", "last"), last_league=("league", "last"),
                                          first_date=("date", "min"), last_date=("date", "max"),
                                          n_games=("gameid", "nunique"),
                                          main_position=("position", lambda s: s.mode().iat[0]))
    dplayer["playername"] = pnames.reindex(dplayer.index)
    db.replace_table(dplayer.reset_index(), "dim_player", engine)

    # Tablas de equivalencias
    pa = pg.assign(alias_norm=pg["playername"].map(cleaning.normalize_name))
    pa = (pa.groupby(["alias_norm", "playername", "playerid", "teamid", "year"]).size().rename("n_rows")
          .reset_index().rename(columns={"playername": "alias_raw"}))
    pa["source"] = np.where(pa["playerid"].str.startswith("unresolved:"), "unresolved", "observed")
    db.replace_table(pa, "player_alias", engine)
    ta = tg.assign(alias_norm=tg["teamname"].map(cleaning.normalize_name))
    ta = (ta.groupby(["alias_norm", "teamname", "teamid", "year"]).size().rename("n_rows").reset_index()
          .rename(columns={"teamname": "alias_raw"}))
    ta["source"] = "observed"
    db.replace_table(ta, "team_alias", engine)

    # Elo previo a cada partida
    elo = compute_elo(games)
    db.replace_table(elo, "feat_team_elo", engine)
    return {"games": len(games), "players": len(dplayer), "teams": len(dt), "patches": len(dp)}


def coverage_report(engine) -> pd.DataFrame:
    """Qué ligas y temporadas hay (para decidir el alcance antes de analizar)."""
    q = """
    SELECT g.league, g.year, COUNT(*) AS games,
           SUM(CASE WHEN g.datacompleteness = 'complete' THEN 1 ELSE 0 END) AS complete_games,
           MIN(g.date) AS first_date, MAX(g.date) AS last_date
    FROM fact_game g GROUP BY g.league, g.year ORDER BY g.league, g.year
    """
    cov = db.read_sql(q, engine=engine)
    ids = db.read_sql("""
        SELECT g.league, g.year,
               AVG(CASE WHEN p.playerid LIKE 'unresolved:%' THEN 1.0 ELSE 0.0 END) AS pct_unresolved_players,
               AVG(CASE WHEN p.golddiffat15 IS NULL THEN 1.0 ELSE 0.0 END) AS pct_missing_gd15
        FROM fact_player_game p JOIN fact_game g ON g.gameid = p.gameid GROUP BY g.league, g.year""", engine=engine)
    return cov.merge(ids, on=["league", "year"], how="left")


def run(settings: Settings | None = None, force: bool = False) -> dict:
    settings = settings or get_settings()
    engine = db.get_engine(settings.database_url)
    db.create_schema(engine)
    files = ensure_source_files(settings, force=force)
    reports = [r for p in files if (r := load_file(p, settings, engine, force=force))]
    # Ficheros que ya no existen -> se eliminan sus partidas
    present = {p.name for p in files}
    stale = db.read_sql("SELECT source_file FROM ingest_log", engine=engine)["source_file"]
    with engine.begin() as conn:
        for s in stale:
            if s not in present and FILE_RE.search(s):
                _delete_source(conn, s)
    summary = rebuild_derived(settings, engine)
    out = settings.reports_dir("base_comun")
    cov = coverage_report(engine)
    cov.to_csv(out / "cobertura_ligas.csv", index=False, lineterminator="\n")
    if reports:
        (out / "limpieza_nombres.json").write_text(json.dumps(reports, indent=2, ensure_ascii=False, default=str),
                                                   encoding="utf-8", newline="\n")
    (DATA_DIR / "schema.sql").write_text(db.schema_ddl("postgresql"), encoding="utf-8", newline="\n")
    summary["files"] = [p.name for p in files]
    summary["loaded"] = len(reports)
    return summary
