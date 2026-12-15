"""Leaguepedia (lol.fandom.com) como apoyo: fichas de jugador y fechas de fichajes.

Usa la API Cargo pública. Contenido bajo CC BY-SA 3.0: cita Leaguepedia si publicas estos datos.
Todo se cachea en data/raw/leaguepedia/ para no repetir peticiones.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import pandas as pd
import requests

log = logging.getLogger(__name__)
API = "https://lol.fandom.com/api.php"
UA = {"User-Agent": "heretics-portfolio/1.0 (analisis de LoL; uso no comercial)"}


def _cargo(params: dict, retries: int = 3) -> list[dict]:
    base = {"action": "cargoquery", "format": "json", "limit": 500}
    for attempt in range(retries):
        r = requests.get(API, params={**base, **params}, headers=UA, timeout=30)
        data = r.json() if r.ok else {}
        if "cargoquery" in data:
            return [row["title"] for row in data["cargoquery"]]
        time.sleep(3 * (attempt + 1))  # límite de peticiones de la wiki
    raise RuntimeError(f"Leaguepedia no responde: {data.get('error', r.status_code)}")


def _quote(names: list[str]) -> str:
    return ", ".join('"' + n.replace('"', "") + '"' for n in names)


def player_info(names: list[str], cache_dir: Path) -> pd.DataFrame:
    """País, fecha de nacimiento, residencia, equipo y rol por nombre (resuelve alias con PlayerRedirects)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache = cache_dir / "players.json"
    known = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    todo = [n for n in dict.fromkeys(names) if n and n not in known]
    for i in range(0, len(todo), 40):
        batch = todo[i:i + 40]
        rows = _cargo({
            "tables": "PlayerRedirects=PR,Players=P", "join_on": "PR.OverviewPage=P.OverviewPage",
            "fields": "PR.AllName=alias,P.ID=id,P.Country=country,P.Birthdate=birthdate,P.Residency=residency,"
                      "P.Team=team,P.Role=role",
            "where": f"PR.AllName IN ({_quote(batch)})",
        })
        for n in batch:
            known[n] = next((r for r in rows if r.get("alias", "").casefold() == n.casefold()), None)
        cache.write_text(json.dumps(known, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        time.sleep(1.0)
    out = [{"name": n, **(known.get(n) or {})} for n in names]
    return pd.DataFrame(out)


def roster_changes(player_ids: list[str], cache_dir: Path) -> pd.DataFrame:
    """Altas y bajas (fecha, equipo, dirección) para fechar traspasos."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache = cache_dir / "roster_changes.json"
    known = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    todo = [p for p in dict.fromkeys(player_ids) if p and p not in known]
    for i in range(0, len(todo), 30):
        batch = todo[i:i + 30]
        rows = _cargo({"tables": "RosterChanges", "fields": "Date_Sort=date,Player=player,Team=team,Direction=direction,Role=role",
                       "where": f"Player IN ({_quote(batch)})", "order_by": "Date_Sort DESC"})
        for p in batch:
            known[p] = [r for r in rows if r.get("player") == p]
        cache.write_text(json.dumps(known, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        time.sleep(1.0)
    return pd.DataFrame([r for p in player_ids for r in known.get(p, [])])
