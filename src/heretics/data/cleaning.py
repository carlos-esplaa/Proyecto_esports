"""Limpieza de nombres de jugadores y equipos con tablas de equivalencias.

Problemas reales en Oracle's Elixir que esto resuelve:
* Un jugador cambia de nick (el `playerid` se mantiene): el nombre canónico es el más reciente.
* Ligas con datos "partial" sin `playerid`, o con el nombre con mayúsculas/espacios/caracteres invisibles
  distintos: se resuelven contra la tabla de equivalencias por (nombre normalizado, equipo, año).
* Equipos que cambian de nombre o de organización.

Las correcciones manuales van en data/reference/player_aliases.csv y team_aliases.csv y tienen prioridad.
"""
from __future__ import annotations

import re
import unicodedata

import pandas as pd

from ..config import REFERENCE_DIR

_INVISIBLE = re.compile(r"[​-‏⁠﻿]")


def normalize_name(name) -> str | None:
    if name is None or (isinstance(name, float) and pd.isna(name)):
        return None
    s = unicodedata.normalize("NFKC", str(name))
    s = _INVISIBLE.sub("", s)
    s = re.sub(r"\s+", " ", s).strip().casefold()
    return s or None


def _manual(path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=["alias", "id"])
    df = pd.read_csv(path, dtype=str).dropna(subset=["alias", "id"])
    df["alias_norm"] = df["alias"].map(normalize_name)
    return df


def resolve_ids(df: pd.DataFrame, kind: str) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Rellena `playerid`/`teamid` que falten y devuelve (df, tabla_de_alias, informe).

    kind: "player" o "team".
    """
    id_col, name_col = (("playerid", "playername") if kind == "player" else ("teamid", "teamname"))
    df = df.copy()
    df["_norm"] = df[name_col].map(normalize_name)
    has_id = df[id_col].notna() & (df[id_col].astype(str).str.len() > 0)

    # 1) Tabla de equivalencias observada: nombre normalizado -> id, por equipo y año
    keys = ["_norm", "year"] + (["teamid"] if kind == "player" else [])
    seen = (df[has_id & df["_norm"].notna()]
            .groupby(keys + [id_col], dropna=False).size().rename("n_rows").reset_index())

    report = {"rows_without_id": int((~has_id).sum()), "resolved_manual": 0, "resolved_team_year": 0,
              "resolved_year": 0, "resolved_global": 0, "unresolved": 0}

    # 2) Correcciones manuales
    manual = _manual(REFERENCE_DIR / f"{kind}_aliases.csv")
    if len(manual):
        mmap = dict(zip(manual["alias_norm"], manual["id"], strict=False))
        fix = ~has_id & df["_norm"].isin(mmap)
        df.loc[fix, id_col] = df.loc[fix, "_norm"].map(mmap)
        report["resolved_manual"] = int(fix.sum())
        has_id = df[id_col].notna()

    def unique_map(by: list[str]) -> pd.Series:
        g = seen.groupby(by)[id_col].nunique()
        ok = g[g == 1].index
        m = seen.set_index(by).loc[ok][id_col] if len(ok) else pd.Series(dtype=str)
        return m[~m.index.duplicated()]

    # 3) Resolución en cascada: (nombre, equipo, año) -> (nombre, año) -> (nombre)
    levels = []
    if kind == "player":
        levels.append(("resolved_team_year", ["_norm", "year", "teamid"]))
    levels += [("resolved_year", ["_norm", "year"]), ("resolved_global", ["_norm"])]
    for label, by in levels:
        todo = ~has_id & df["_norm"].notna()
        if not todo.any():
            break
        mp = unique_map(by)
        if not len(mp):
            continue
        idx = pd.MultiIndex.from_frame(df.loc[todo, by]) if len(by) > 1 else df.loc[todo, by[0]]
        found = pd.Series(mp.reindex(idx).to_numpy(), index=df.index[todo])
        found = found.dropna()
        df.loc[found.index, id_col] = found
        report[label] = int(len(found))
        has_id = df[id_col].notna()

    # 4) Lo que no se puede resolver recibe un id estable derivado del nombre
    todo = ~has_id
    df.loc[todo, id_col] = "unresolved:" + df.loc[todo, "_norm"].fillna("unknown")
    report["unresolved"] = int(todo.sum())

    # Tabla de equivalencias final (alias observados -> id)
    alias = (df.groupby(["_norm", name_col, id_col, "year"] + (["teamid"] if kind == "player" else []),
                        dropna=False).size().rename("n_rows").reset_index()
             .rename(columns={"_norm": "alias_norm", name_col: "alias_raw"}))
    alias["source"] = "observed"
    if kind == "team":
        alias["teamid"] = alias[id_col]
    df = df.drop(columns="_norm")
    return df, alias, report


def canonical_names(df: pd.DataFrame, kind: str) -> pd.Series:
    """Nombre canónico = el último usado (limpio) para cada id."""
    id_col, name_col = (("playerid", "playername") if kind == "player" else ("teamid", "teamname"))
    d = df[[id_col, name_col, "date"]].dropna(subset=[name_col]).copy()
    d[name_col] = (d[name_col].astype(str).map(lambda s: _INVISIBLE.sub("", unicodedata.normalize("NFKC", s)))
                   .str.strip())
    # Preferimos la grafía más frecuente del último año en que aparece
    d["year"] = d["date"].dt.year
    last_year = d.groupby(id_col)["year"].transform("max")
    d = d[d["year"] == last_year]
    return (d.groupby([id_col, name_col]).size().rename("n").reset_index()
            .sort_values(["n"], ascending=False).drop_duplicates(id_col).set_index(id_col)[name_col])
