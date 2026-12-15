"""Descarga y lectura de los CSV de Oracle's Elixir.

Fuente: https://oracleselixir.com/tools/downloads (Tim Sevenhuysen). Los ficheros están en una carpeta
pública de Google Drive. Cítalos siempre que publiques resultados y no subas los CSV al repositorio.

Google Drive limita las descargas de ficheros muy populares ("Quota exceeded"). Si pasa, el script lo
detecta y explica cómo descargarlos a mano: basta con dejar los CSV en data/raw/oracles_elixir/.
"""
from __future__ import annotations

import hashlib
import logging
import re
import time
from pathlib import Path

import pandas as pd
import requests

from .oe_schema import REQUIRED_COLUMNS

log = logging.getLogger(__name__)

FILE_RE = re.compile(r"(20\d\d)_LoL_esports_match_data_from_OraclesElixir\.csv")
UA = {"User-Agent": "Mozilla/5.0 (compatible; heretics-portfolio/1.0)"}


class DownloadBlocked(RuntimeError):
    """Google Drive no sirve el fichero (cuota excedida o enlace cambiado)."""


def list_drive_files(folder_id: str, timeout: int = 30) -> dict[int, str]:
    """Devuelve {año: file_id} leyendo el listado público de la carpeta de Drive."""
    url = f"https://drive.google.com/drive/folders/{folder_id}"
    html = requests.get(url, headers=UA, timeout=timeout).text
    pat = re.compile(r'\\x22([A-Za-z0-9_-]{25,45})\\x22,\\x5b\\x22' + re.escape(folder_id)
                     + r'\\x22\\x5d,\\x22(20\d\d)_LoL_esports_match_data_from_OraclesElixir\.csv')
    files = {int(year): fid for fid, year in pat.findall(html)}
    if not files:
        raise DownloadBlocked("No se ha podido leer el listado de la carpeta de Google Drive.")
    return files


def download_year(year: int, file_id: str, out_dir: Path, timeout: int = 600) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{year}_LoL_esports_match_data_from_OraclesElixir.csv"
    url = f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"
    tmp = dest.with_suffix(".part")
    with requests.get(url, headers=UA, timeout=timeout, stream=True) as resp:
        resp.raise_for_status()
        with open(tmp, "wb") as fh:
            for chunk in resp.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
    head = tmp.read_bytes()[:200].lower()
    if head.startswith(b"<!doctype html") or b"<html" in head:
        tmp.unlink(missing_ok=True)
        raise DownloadBlocked(
            f"Google Drive no ha servido el CSV de {year} (normalmente 'Quota exceeded'; se libera en unas "
            f"horas). Descárgalo a mano desde https://drive.google.com/file/d/{file_id} "
            f"y guárdalo en {out_dir}"
        )
    tmp.replace(dest)
    return dest


def download(years: list[int], folder_id: str, out_dir: Path, force: bool = False,
             refresh_days: float | None = None) -> list[Path]:
    """Descarga los años que falten. Devuelve los ficheros disponibles (descargados o ya presentes).

    Con refresh_days, el último año (temporada en curso, que Oracle's Elixir actualiza a diario) se vuelve a
    descargar si el fichero local tiene más de esos días. Si la descarga falla se sigue con el que ya había.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    have = {int(m.group(1)): p for p in out_dir.glob("*.csv") if (m := FILE_RE.search(p.name))}
    missing = [y for y in years if force or y not in have]
    current = max(years) if years else None
    if refresh_days is not None and current in have and current not in missing:
        age_days = (time.time() - have[current].stat().st_mtime) / 86400
        if age_days > refresh_days:
            log.info("Actualizando %s (el fichero local tiene %.0f días)", current, age_days)
            missing.append(current)
    errors = []
    if missing:
        try:
            ids = list_drive_files(folder_id)
        except (requests.RequestException, DownloadBlocked) as exc:
            ids = {}
            errors.append(str(exc))
        for y in missing:
            if y not in ids:
                errors.append(f"{y}: no aparece en la carpeta de Drive")
                continue
            try:
                log.info("Descargando Oracle's Elixir %s ...", y)
                have[y] = download_year(y, ids[y], out_dir)
            except (requests.RequestException, DownloadBlocked) as exc:
                errors.append(str(exc))
    for e in errors:
        log.warning(e)
    return [have[y] for y in sorted(have) if y in years]


def file_sha1(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_oe_csv(path: Path, leagues: list[str] | None = None) -> pd.DataFrame:
    """Lee un CSV de OE con tipos seguros (el parche como texto: '14.10' no es '14.1')."""
    df = pd.read_csv(
        path, low_memory=False,
        dtype={"gameid": str, "patch": str, "playerid": str, "teamid": str, "playername": str,
               "teamname": str, "url": str, "split": str, "league": str, "champion": str},
    )
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{path.name}: faltan columnas de Oracle's Elixir: {missing}")
    if leagues:
        df = df[df["league"].isin(leagues)]
    df = df.copy()
    df["patch"] = df["patch"].map(normalize_patch)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["position"] = df["position"].str.lower()
    df["side"] = df["side"].str.title()
    return df


def normalize_patch(value) -> str | None:
    """'14.1' / 14.01 / '14.01' -> '14.01'. Los parches de 2025 en OE ya vienen como '15.01'."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    s = str(value).strip()
    m = re.match(r"^(\d+)\.(\d+)", s)
    if not m:
        return s
    major, minor = m.groups()
    return f"{int(major)}.{int(minor):02d}"
