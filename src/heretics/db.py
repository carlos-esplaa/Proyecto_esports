"""Base de datos común: esquema en estrella y utilidades de lectura.

Por defecto SQLite (un fichero en data/); con DATABASE_URL apunta a PostgreSQL o MySQL sin cambiar código.

Tablas
------
dim_league, dim_patch, dim_champion, dim_team, dim_player     dimensiones
player_alias, team_alias                                     tablas de equivalencias (limpieza de nombres)
fact_game            una fila por partida
fact_team_game       una fila por equipo y partida (objetivos, instantáneas 10/15/20/25)
fact_player_game     una fila por jugador y partida
fact_draft           picks y bans ordenados
feat_team_elo        Elo previo a cada partida (derivado, sin fuga de información)
ingest_log           ficheros cargados y su hash (ingesta relanzable)
"""
from __future__ import annotations

from functools import lru_cache

import pandas as pd
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    text,
)
from sqlalchemy.engine import Engine

from .config import get_settings

SNAP = (10, 15, 20, 25)

metadata = MetaData()

Table(
    "dim_league", metadata,
    Column("league", String(32), primary_key=True),
    Column("level", String(16)),          # top | erl | cross | other
    Column("n_games", Integer),
)
Table(
    "dim_patch", metadata,
    Column("patch", String(16), primary_key=True),
    Column("major", Integer), Column("minor", Integer), Column("patch_order", Integer),
    Column("first_date", DateTime), Column("last_date", DateTime), Column("n_games", Integer),
)
Table(
    "dim_champion", metadata,
    Column("champion", String(40), primary_key=True),
    Column("positions", String(40)), Column("champ_class", String(16)), Column("tags", String(60)),
)
Table(
    "dim_team", metadata,
    Column("teamid", String(64), primary_key=True),
    Column("teamname", String(80)), Column("last_league", String(32)),
    Column("first_date", DateTime), Column("last_date", DateTime), Column("n_games", Integer),
)
Table(
    "dim_player", metadata,
    Column("playerid", String(64), primary_key=True),
    Column("playername", String(80)), Column("main_position", String(8)), Column("last_teamid", String(64)),
    Column("last_league", String(32)), Column("first_date", DateTime), Column("last_date", DateTime),
    Column("n_games", Integer),
)
Table(
    "player_alias", metadata,
    Column("alias_norm", String(80)), Column("alias_raw", String(80)), Column("playerid", String(64)),
    Column("teamid", String(64)), Column("year", Integer), Column("n_rows", Integer), Column("source", String(16)),
)
Table(
    "team_alias", metadata,
    Column("alias_norm", String(80)), Column("alias_raw", String(80)), Column("teamid", String(64)),
    Column("year", Integer), Column("n_rows", Integer), Column("source", String(16)),
)
Table(
    "fact_game", metadata,
    Column("gameid", String(64), primary_key=True),
    Column("source_file", String(120), index=True),
    Column("league", String(32), index=True), Column("year", Integer), Column("split", String(32)),
    Column("playoffs", Integer), Column("date", DateTime, index=True), Column("game", Integer),
    Column("patch", String(16)), Column("gamelength", Float), Column("datacompleteness", String(16)),
    Column("blue_teamid", String(64)), Column("red_teamid", String(64)), Column("blue_win", Integer),
)

TEAM_STATS = [
    "result", "first_pick", "kills", "deaths", "assists", "ckpm", "firstblood", "firstdragon", "dragons",
    "opp_dragons", "elders", "opp_elders", "firstherald", "heralds", "opp_heralds", "void_grubs",
    "opp_void_grubs", "firstbaron", "barons", "opp_barons", "firsttower", "towers", "opp_towers",
    "firstmidtower", "firsttothreetowers", "turretplates", "opp_turretplates", "inhibitors",
    "opp_inhibitors", "dpm", "vspm", "wpm", "wcpm", "earned_gpm", "cspm",
]
TEAM_SNAP = [f"{k}at{m}" for m in SNAP for k in
             ("gold", "xp", "cs", "golddiff", "xpdiff", "csdiff", "kills", "deaths", "opp_kills")]
Table(
    "fact_team_game", metadata,
    Column("gameid", String(64), primary_key=True), Column("side", String(4), primary_key=True),
    Column("teamid", String(64), index=True), Column("teamname", String(80)),
    *[Column(c, Float) for c in TEAM_STATS + TEAM_SNAP],
)

PLAYER_STATS = [
    "result", "kills", "deaths", "assists", "teamkills", "teamdeaths", "firstbloodkill", "firstbloodassist",
    "firstbloodvictim", "dpm", "damageshare", "damagetakenperminute", "damagemitigatedperminute", "wpm",
    "wcpm", "controlwardsbought", "vspm", "earned_gpm", "earnedgoldshare", "cspm", "total_cs",
]
PLAYER_SNAP = [f"{k}at{m}" for m in SNAP for k in
               ("gold", "xp", "cs", "golddiff", "xpdiff", "csdiff", "kills", "assists", "deaths")]
Table(
    "fact_player_game", metadata,
    Column("gameid", String(64), primary_key=True), Column("side", String(4), primary_key=True),
    Column("position", String(4), primary_key=True),
    Column("playerid", String(64), index=True), Column("playername", String(80)),
    Column("teamid", String(64), index=True), Column("champion", String(40), index=True),
    *[Column(c, Float) for c in PLAYER_STATS + PLAYER_SNAP],
)
Table(
    "fact_draft", metadata,
    Column("gameid", String(64), index=True), Column("side", String(4)), Column("teamid", String(64)),
    Column("action", String(4)), Column("seq", Integer), Column("champion", String(40)),
    Column("position", String(4)),
)
Table(
    "feat_team_elo", metadata,
    Column("gameid", String(64), primary_key=True), Column("teamid", String(64), primary_key=True),
    Column("side", String(4)), Column("elo_pre", Float), Column("opp_elo_pre", Float),
    Column("expected", Float), Column("elo_post", Float),
)
Table(
    "ingest_log", metadata,
    Column("source_file", String(120), primary_key=True), Column("sha1", String(40)),
    Column("n_games", Integer), Column("loaded_at", DateTime),
)


@lru_cache(maxsize=4)
def _engine(url: str) -> Engine:
    kwargs = {"future": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"timeout": 60}
    return create_engine(url, **kwargs)


def get_engine(url: str | None = None) -> Engine:
    return _engine(url or get_settings().database_url)


def create_schema(engine: Engine | None = None) -> None:
    metadata.create_all(engine or get_engine())


def read_sql(query: str, params: dict | None = None, engine: Engine | None = None,
             parse_dates: list[str] | None = None) -> pd.DataFrame:
    with (engine or get_engine()).connect() as conn:
        return pd.read_sql(text(query), conn, params=params or {}, parse_dates=parse_dates)


def table(name: str, engine: Engine | None = None) -> pd.DataFrame:
    dates = [c.name for c in metadata.tables[name].columns if isinstance(c.type, DateTime)]
    return read_sql(f"SELECT * FROM {name}", engine=engine, parse_dates=dates)


def replace_table(df: pd.DataFrame, name: str, engine: Engine | None = None) -> None:
    """Vacía una tabla del esquema y la vuelve a llenar (para dimensiones y tablas derivadas)."""
    eng = engine or get_engine()
    cols = [c.name for c in metadata.tables[name].columns]
    with eng.begin() as conn:
        conn.execute(metadata.tables[name].delete())
        if len(df):
            df[cols].to_sql(name, conn, if_exists="append", index=False, chunksize=5000)


def schema_ddl(dialect: str = "postgresql") -> str:
    """DDL del esquema (se guarda en data/schema.sql como documentación)."""
    from sqlalchemy.dialects import mysql, postgresql, sqlite
    from sqlalchemy.schema import CreateIndex, CreateTable

    dia = {"postgresql": postgresql.dialect(), "mysql": mysql.dialect(), "sqlite": sqlite.dialect()}[dialect]
    parts = []
    for tbl in metadata.sorted_tables:
        parts.append(str(CreateTable(tbl).compile(dialect=dia)).strip() + ";")
        for idx in sorted(tbl.indexes, key=lambda i: i.name):  # un set: sin ordenar cambia entre ejecuciones
            parts.append(str(CreateIndex(idx).compile(dialect=dia)).strip() + ";")
    return "\n\n".join(parts) + "\n"
