"""Configuración compartida: rutas, modo (demo/real) y settings.yaml."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

try:  # .env es opcional
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

ROOT = Path(__file__).resolve().parents[2]
CONFIG_FILE = ROOT / "config" / "settings.yaml"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
OE_DIR = RAW_DIR / "oracles_elixir"
RIOT_DIR = RAW_DIR / "riot"
LEAGUEPEDIA_DIR = RAW_DIR / "leaguepedia"
REFERENCE_DIR = DATA_DIR / "reference"
REPORTS_DIR = ROOT / "reports"
MODELS_DIR = ROOT / "models"

POSITIONS = ["top", "jng", "mid", "bot", "sup"]
POSITION_LABELS = {"top": "Top", "jng": "Jungla", "mid": "Mid", "bot": "ADC", "sup": "Soporte"}


@dataclass
class Settings:
    raw: dict[str, Any]
    mode: str
    database_url: str
    seed: int
    riot_api_key: str | None = None
    overrides: dict[str, Any] = field(default_factory=dict)

    def __getitem__(self, key: str) -> Any:
        return self.raw[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.raw.get(key, default)

    # Atajos de ligas
    @property
    def top_leagues(self) -> list[str]:
        return list(self.raw["leagues"]["top"])

    @property
    def erl_leagues(self) -> list[str]:
        return list(self.raw["leagues"]["erl"])

    @property
    def cross_leagues(self) -> list[str]:
        return list(self.raw["leagues"].get("cross_league", []))

    @property
    def is_demo(self) -> bool:
        return self.mode == "demo"

    @property
    def reports_root(self) -> Path:
        """reports/ guarda los resultados reales (versionados); el modo demo escribe en reports_demo/ (ignorado por git)."""
        if self.raw.get("reports_dir"):
            return ROOT / self.raw["reports_dir"]
        return ROOT / "reports_demo" if self.is_demo else REPORTS_DIR

    def reports_dir(self, project: str) -> Path:
        path = self.reports_root / project
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache(maxsize=4)
def _load(mode_override: str | None, config_file: str | None) -> Settings:
    if load_dotenv is not None:
        load_dotenv(ROOT / ".env", override=False)
    path = Path(config_file or os.getenv("HERETICS_CONFIG") or CONFIG_FILE)
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    mode = (mode_override or os.getenv("HERETICS_MODE") or raw.get("mode") or "real").lower()
    if mode not in {"demo", "real"}:
        raise ValueError(f"Modo desconocido: {mode!r} (usa demo o real)")
    db_default = f"sqlite:///{(DATA_DIR / f'heretics_{mode}.db').as_posix()}"
    database_url = os.getenv("DATABASE_URL") or db_default
    return Settings(
        raw=raw,
        mode=mode,
        database_url=database_url,
        seed=int(raw.get("seed", 42)),
        riot_api_key=os.getenv("RIOT_API_KEY") or None,
    )


def get_settings(mode: str | None = None, config_file: str | None = None) -> Settings:
    """Devuelve la configuración (cacheada). `mode` tiene prioridad sobre .env y el YAML."""
    return _load(mode, config_file)


def set_mode(mode: str) -> Settings:
    """Fija el modo para el resto del proceso (lo usan la CLI y los notebooks)."""
    os.environ["HERETICS_MODE"] = mode
    _load.cache_clear()
    return get_settings()
