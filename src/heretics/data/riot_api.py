"""Cliente mínimo de la API de Riot para timelines de ranked (match-v5), con caché y límites de peticiones.

La clave de desarrollo (https://developer.riotgames.com) permite 20 peticiones/s y 100 cada 2 minutos y
caduca a las 24 h. Por eso todo se guarda en data/raw/riot/ y se descarga en tandas: relanzar el comando
continúa donde se quedó y nunca repite una partida ya descargada.

Flujo: liga challenger/grandmaster (league-v4) -> puuids -> ids de partidas (match-v5) -> timeline.
"""
from __future__ import annotations

import json
import logging
import time
from collections import deque
from pathlib import Path

import pandas as pd
import requests

log = logging.getLogger(__name__)

TOWER = "TOWER_BUILDING"
INHIB = "INHIBITOR_BUILDING"


class RateLimiter:
    """Ventanas deslizantes: por defecto 20 en 1 s y 100 en 120 s (clave de desarrollo)."""

    def __init__(self, limits: tuple[tuple[int, float], ...] = ((20, 1.0), (100, 120.0))):
        self.limits = limits
        self.calls: deque[float] = deque()

    def wait(self) -> None:
        while True:
            now = time.monotonic()
            longest = max(w for _, w in self.limits)
            while self.calls and now - self.calls[0] > longest:
                self.calls.popleft()
            sleep = 0.0
            for n, w in self.limits:
                recent = [t for t in self.calls if now - t <= w]
                if len(recent) >= n:
                    sleep = max(sleep, w - (now - recent[0]) + 0.05)
            if sleep <= 0:
                self.calls.append(now)
                return
            time.sleep(sleep)


class RiotClient:
    def __init__(self, api_key: str, platform: str = "euw1", region: str = "europe", cache_dir: Path | None = None,
                 session: requests.Session | None = None):
        if not api_key:
            raise ValueError("Falta RIOT_API_KEY (ponla en .env)")
        self.platform, self.region = platform, region
        self.session = session or requests.Session()
        self.session.headers.update({"X-Riot-Token": api_key})
        self.limiter = RateLimiter()
        self.cache = cache_dir
        if cache_dir:
            (cache_dir / "timelines").mkdir(parents=True, exist_ok=True)

    def _get(self, url: str, params: dict | None = None, retries: int = 5):
        for attempt in range(retries):
            self.limiter.wait()
            r = self.session.get(url, params=params, timeout=30)
            if r.status_code == 429:
                wait = int(r.headers.get("Retry-After", "10"))
                log.info("429: esperando %ss", wait)
                time.sleep(wait)
                continue
            if r.status_code >= 500:
                time.sleep(2 ** attempt)
                continue
            if r.status_code in (401, 403):
                raise PermissionError("Clave de Riot no válida o caducada (las de desarrollo duran 24 h)")
            r.raise_for_status()
            return r.json()
        raise RuntimeError(f"Demasiados reintentos: {url}")

    def ladder_puuids(self, tiers=("challengerleagues", "grandmasterleagues"), queue: str = "RANKED_SOLO_5x5") -> list[str]:
        out = []
        for tier in tiers:
            data = self._get(f"https://{self.platform}.api.riotgames.com/lol/league/v4/{tier}/by-queue/{queue}")
            out += [e["puuid"] for e in data.get("entries", []) if e.get("puuid")]
        return out

    def match_ids(self, puuid: str, queue: int = 420, count: int = 20) -> list[str]:
        return self._get(f"https://{self.region}.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids",
                         params={"queue": queue, "count": count})

    def timeline(self, match_id: str) -> dict:
        path = self.cache / "timelines" / f"{match_id}.json" if self.cache else None
        if path and path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        data = self._get(f"https://{self.region}.api.riotgames.com/lol/match/v5/matches/{match_id}/timeline")
        if path:
            path.write_text(json.dumps(data), encoding="utf-8", newline="\n")
        return data


def parse_timeline(tl: dict) -> pd.DataFrame:
    """Timeline match-v5 -> una fila por minuto con el estado de la partida desde el lado azul (team 100)."""
    info = tl["info"]
    frames = info["frames"]
    match_id = tl["metadata"]["matchId"]
    winner = None
    start_ms = None
    s = {k: 0 for k in ("bk", "rk", "bt", "rt", "bi", "ri", "bd", "rd", "bh", "rh", "bg", "rg", "bb", "rb", "be", "re")}
    soul = 0
    baron_until = {100: -1.0, 200: -1.0}
    elder_until = {100: -1.0, 200: -1.0}
    rows = []
    for i, fr in enumerate(frames):
        for ev in fr.get("events", []):
            t = ev.get("type")
            minute = ev.get("timestamp", 0) / 60000
            if t == "GAME_END":
                winner = ev.get("winningTeam")
                start_ms = ev.get("realTimestamp")
            elif t == "CHAMPION_KILL":
                killer = ev.get("killerId", 0)
                if 1 <= killer <= 5:
                    s["bk"] += 1
                elif 6 <= killer <= 10:
                    s["rk"] += 1
                else:  # ejecutado por torre/súbdito: cuenta para el equipo contrario a la víctima
                    s["bk" if ev.get("victimId", 0) > 5 else "rk"] += 1
            elif t == "BUILDING_KILL":
                lost = ev.get("teamId")  # equipo que PIERDE el edificio
                gainer = "b" if lost == 200 else "r"
                if ev.get("buildingType") == TOWER:
                    s[f"{gainer}t"] += 1
                elif ev.get("buildingType") == INHIB:
                    s[f"{gainer}i"] += 1
            elif t == "ELITE_MONSTER_KILL":
                team = ev.get("killerTeamId")
                side = "b" if team == 100 else "r"
                mt, sub = ev.get("monsterType"), ev.get("monsterSubType", "")
                if mt == "DRAGON" and sub == "ELDER_DRAGON":
                    s[f"{side}e"] += 1
                    elder_until[team] = minute + 2.5
                elif mt == "DRAGON":
                    s[f"{side}d"] += 1
                elif mt == "BARON_NASHOR":
                    s[f"{side}b"] += 1
                    baron_until[team] = minute + 3.0
                elif mt == "RIFTHERALD":
                    s[f"{side}h"] += 1
                elif mt == "HORDE":
                    s[f"{side}g"] += 1
            elif t == "DRAGON_SOUL_GIVEN":
                soul = 1 if ev.get("teamId") == 100 else -1
        if i == 0:
            continue
        pf = fr["participantFrames"]
        gold_b = sum(pf[str(k)]["totalGold"] for k in range(1, 6))
        gold_r = sum(pf[str(k)]["totalGold"] for k in range(6, 11))
        xp_b = sum(pf[str(k)]["xp"] for k in range(1, 6))
        xp_r = sum(pf[str(k)]["xp"] for k in range(6, 11))
        m = round(fr["timestamp"] / 60000)
        rows.append({
            "match_id": match_id, "minute": m, "gold_diff": gold_b - gold_r, "xp_diff": xp_b - xp_r,
            "blue_kills": s["bk"], "red_kills": s["rk"], "blue_towers": s["bt"], "red_towers": s["rt"],
            "blue_inhibs": s["bi"], "red_inhibs": s["ri"], "blue_dragons": s["bd"], "red_dragons": s["rd"],
            "blue_soul": int(soul == 1), "red_soul": int(soul == -1), "blue_heralds": s["bh"], "red_heralds": s["rh"],
            "blue_grubs": s["bg"], "red_grubs": s["rg"], "blue_barons": s["bb"], "red_barons": s["rb"],
            "blue_baron_active": int(baron_until[100] >= m), "red_baron_active": int(baron_until[200] >= m),
            "blue_elders": s["be"], "red_elders": s["re"],
            "blue_elder_active": int(elder_until[100] >= m), "red_elder_active": int(elder_until[200] >= m),
        })
    df = pd.DataFrame(rows)
    if winner is None or df.empty:
        return pd.DataFrame()
    df["blue_win"] = int(winner == 100)
    df["game_length"] = int(df["minute"].max())
    # realTimestamp del evento GAME_END: fecha real de la partida (para separar train/test por fecha)
    df["game_date"] = pd.to_datetime(start_ms, unit="ms").strftime("%Y-%m-%d %H:%M:%S") if start_ms else None
    return df


def download_batch(client: RiotClient, out_dir: Path, max_matches: int = 2000, queue: int = 420) -> Path:
    """Descarga timelines hasta `max_matches` nuevas y reconstruye data/raw/riot/frames.csv.gz."""
    out_dir.mkdir(parents=True, exist_ok=True)
    ids_file = out_dir / "match_ids.json"
    ids = set(json.loads(ids_file.read_text())) if ids_file.exists() else set()
    if len(ids) < max_matches:
        for puuid in client.ladder_puuids():
            ids.update(client.match_ids(puuid, queue=queue))
            ids_file.write_text(json.dumps(sorted(ids)))
            if len(ids) >= max_matches * 1.2:
                break
    done = {p.stem for p in (out_dir / "timelines").glob("*.json")}
    todo = [m for m in sorted(ids) if m not in done][:max_matches]
    for k, mid in enumerate(todo, 1):
        try:
            client.timeline(mid)
        except requests.HTTPError as exc:
            log.warning("%s: %s", mid, exc)
        if k % 50 == 0:
            log.info("%s/%s timelines", k, len(todo))
    frames = []
    for p in sorted((out_dir / "timelines").glob("*.json")):
        df = parse_timeline(json.loads(p.read_text(encoding="utf-8")))
        if len(df):
            frames.append(df)
    out = out_dir / "frames.csv.gz"
    if frames:
        pd.concat(frames, ignore_index=True).to_csv(out, index=False, compression={"method": "gzip", "mtime": 0}, lineterminator="\n")
    return out
