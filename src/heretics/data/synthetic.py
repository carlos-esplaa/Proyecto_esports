"""Generador de datos de demostración.

Produce ficheros con **el mismo esquema que Oracle's Elixir** (una fila por jugador y dos por equipo en
cada partida) y timelines minuto a minuto con las mismas columnas que se extraen de la API de Riot
(match-v5 timeline). Así el resto del pipeline es idéntico en modo demo y en modo real.

El mundo simulado tiene una "verdad" oculta para que los análisis tengan algo que encontrar:

* Jugadores con habilidad y estilo latentes; los mejores de las ERL ascienden a LEC con un ojeo
  imperfecto (habilidad + ruido), y su rendimiento en LEC depende de su habilidad real.
* Campeones con fuerza real por parche y con "afinidad de élite": algunos los eligen sobre todo los
  equipos fuertes aunque no sean mejores (picks sobrevalorados) y otros son buenos pero poco jugados.
* Parejas de campeones con sinergia real.
* Un motor de partida minuto a minuto: ventaja de oro con bola de nieve, dragones, larvas, heraldo,
  barón, torres, alma y dragón ancestral. El ganador sale del propio proceso, de modo que las
  ventajas tempranas predicen sin decidir.

Todo es determinista a partir de la semilla.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import POSITIONS, REFERENCE_DIR
from .oe_schema import OE_COLUMNS

# ---------------------------------------------------------------------------
# Parámetros del motor de partida
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EngineParams:
    drift: float = 260.0          # oro/min por unidad de ventaja de fuerza
    snowball: float = 55.0        # oro/min extra por cada 1k de ventaja
    gold_sd: float = 330.0        # ruido de oro por minuto
    kill_rate: float = 0.42       # kills por minuto (ambos equipos) a mitad de partida
    objective_skill: float = 0.9  # cuánto convierte la ventaja en objetivos
    end_bias: float = -4.5        # sesgo de la probabilidad de cerrar la partida
    end_power: float = 0.45       # cuánto acelera el cierre una ventaja grande
    end_time: float = 0.15        # cuánto acelera el cierre el paso del tiempo
    fight_power: float = 1.25     # peso de la ventaja en la pelea decisiva
    scaling: float = 18.0         # oro/min por unidad de "escalado" a partir del 22
    side_adv: float = 0.10        # ventaja del lado azul (logit)
    fight_rate: float = 0.16      # probabilidad por minuto de teamfight grande (desde el 14)
    fight_swing: float = 1700.0   # oro medio que gana el vencedor de una teamfight
    fight_adv: float = 0.22       # cuánto depende de la ventaja ganar la teamfight
    tower_gold: float = 300.0


PRO = EngineParams(drift=90.0, snowball=5.0, gold_sd=120.0, kill_rate=0.4, end_bias=-6.6,
                   end_power=0.45, end_time=0.18, fight_adv=0.1, fight_rate=0.18)
ERL = EngineParams(drift=90.0, snowball=5.0, gold_sd=140.0, kill_rate=0.52, objective_skill=0.75,
                   end_bias=-6.6, end_power=0.45, end_time=0.18, fight_power=1.1, fight_rate=0.21,
                   fight_adv=0.08)
RANKED = EngineParams(drift=85.0, snowball=8.0, gold_sd=170.0, kill_rate=0.8, objective_skill=0.55,
                      end_bias=-6.0, end_power=0.45, end_time=0.2, fight_power=0.7, scaling=14.0,
                      side_adv=0.04, fight_rate=0.30, fight_swing=2300.0, fight_adv=0.04)

LEAGUE_PARAMS = {"LEC": PRO}

DEMO_ERL = ["LFL", "LVP SL", "PRM", "NLC"]
ERL_LEVEL = {"LFL": -0.55, "LVP SL": -0.62, "PRM": -0.70, "NLC": -0.95}  # media de habilidad vs LEC (0)

ROLE_KILL_SHARE = {"top": 0.18, "jng": 0.17, "mid": 0.25, "bot": 0.32, "sup": 0.08}
ROLE_DEATH_SHARE = {"top": 0.21, "jng": 0.20, "mid": 0.19, "bot": 0.18, "sup": 0.22}
ROLE_ASSIST_P = {"top": 0.36, "jng": 0.60, "mid": 0.50, "bot": 0.46, "sup": 0.70}
ROLE_DPM = {"top": 560, "jng": 390, "mid": 650, "bot": 720, "sup": 230}
ROLE_DTPM = {"top": 920, "jng": 860, "mid": 600, "bot": 560, "sup": 650}
ROLE_EGPM = {"top": 255, "jng": 215, "mid": 270, "bot": 300, "sup": 115}
ROLE_CSPM = {"top": 8.2, "jng": 6.1, "mid": 8.7, "bot": 9.5, "sup": 1.2}
ROLE_WPM = {"top": 0.42, "jng": 0.48, "mid": 0.42, "bot": 0.45, "sup": 1.30}
ROLE_WCPM = {"top": 0.18, "jng": 0.27, "mid": 0.21, "bot": 0.20, "sup": 0.30}
ROLE_VSPM = {"top": 1.15, "jng": 1.65, "mid": 1.20, "bot": 1.25, "sup": 2.75}
ROLE_GOLD_SHARE = {"top": 0.21, "jng": 0.18, "mid": 0.22, "bot": 0.26, "sup": 0.13}
CLASS_DMG = {"tank": 0.78, "fighter": 1.0, "mage": 1.12, "assassin": 1.08, "marksman": 1.08, "enchanter": 0.72}
CLASS_DTPM = {"tank": 1.35, "fighter": 1.15, "mage": 0.9, "assassin": 0.85, "marksman": 0.82, "enchanter": 0.75}

ADJ = ["Crimson", "Northern", "Iron", "Silver", "Golden", "Shadow", "Storm", "Frost", "Ember", "Azure",
       "Obsidian", "Royal", "Wild", "Solar", "Lunar", "Scarlet", "Ivory", "Onyx", "Emerald", "Cobalt",
       "Thunder", "Granite", "Velvet", "Rogue", "Atlas"]
NOUN = ["Lynx", "Tide", "Owls", "Wolves", "Ravens", "Serpents", "Titans", "Foxes", "Bears", "Falcons",
        "Vipers", "Stags", "Krakens", "Hornets", "Phoenix", "Sharks", "Bulls", "Jackals", "Herons", "Mantis",
        "Panthers", "Rams", "Cobras", "Orcas", "Wyverns"]
SYL = ["ka", "ri", "zen", "mo", "tav", "lo", "vex", "nir", "sa", "dra", "kel", "fi", "zor", "ul", "ny",
       "mar", "pek", "so", "vin", "tel", "ash", "qu", "ren", "bo", "lix", "gar", "ion", "xa", "mel", "tor"]


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


TEAM_SUM_COLS = ["assists", "damagetochampions", "dpm", "damagetakenperminute", "wardsplaced", "wpm",
                 "wardskilled", "wcpm", "controlwardsbought", "visionscore", "vspm", "totalgold", "earnedgold",
                 "earned gpm", "goldspent", "total cs", "minionkills", "monsterkills", "cspm"]


def _mirror_lanes(blue_rows: list[dict], red_rows: list[dict]) -> None:
    """Hace que cada jugador rojo vea exactamente lo contrario que su rival azul de línea (como en OE)."""
    for b, r in zip(blue_rows, red_rows, strict=True):
        for m in (10, 15, 20, 25):
            if f"goldat{m}" not in b or f"goldat{m}" not in r:
                continue
            for kind in ("gold", "xp", "cs"):
                r[f"{kind}at{m}"], r[f"opp_{kind}at{m}"] = b[f"opp_{kind}at{m}"], b[f"{kind}at{m}"]
                r[f"{kind}diffat{m}"] = -b[f"{kind}diffat{m}"]
            for kind in ("kills", "assists", "deaths"):
                b[f"opp_{kind}at{m}"] = r[f"{kind}at{m}"]
                r[f"opp_{kind}at{m}"] = b[f"{kind}at{m}"]


# ---------------------------------------------------------------------------
# Entidades
# ---------------------------------------------------------------------------


@dataclass
class Player:
    pid: str
    name: str
    pos: str
    skill: float
    age: int
    aggression: float
    tankiness: float
    vision: float
    farming: float
    pool: dict[str, float] = field(default_factory=dict)


@dataclass
class Team:
    tid: str
    name: str
    league: str
    roster: dict[str, str]
    chem: float = 0.0
    obj_focus: float = 0.0  # preferencia por dragones/larvas (estilo del equipo)


# ---------------------------------------------------------------------------
# Motor de partida minuto a minuto
# ---------------------------------------------------------------------------


@dataclass
class GameTrace:
    length: int
    blue_win: bool
    frames: list[dict]
    first_blood_blue: bool | None
    first_dragon_blue: bool | None
    first_herald_blue: bool | None
    first_baron_blue: bool | None
    first_tower_blue: bool | None
    first_mid_tower_blue: bool | None
    first_three_blue: bool | None
    plates: tuple[int, int]


def simulate_game(delta: float, scaling_diff: float, p: EngineParams, rng: np.random.Generator,
                  max_minutes: int = 50, obj_bias: float = 0.0) -> GameTrace:
    """Simula una partida. `delta` es la ventaja de fuerza azul (logit), `scaling_diff` su escalado y
    `obj_bias` cuánto más prioriza el azul los objetivos neutrales (dragones, larvas, heraldo)."""
    g = 0.0
    xp = 0.0
    s = {k: 0 for k in ("bk", "rk", "bt", "rt", "bi", "ri", "bd", "rd", "bh", "rh", "bg", "rg",
                        "bb", "rb", "be", "re")}
    soul = 0  # +1 azul, -1 rojo
    baron_until = {"b": -1, "r": -1}
    elder_until = {"b": -1, "r": -1}
    next_dragon, next_baron, elder_spawn = 5, 20, None
    first = {"fb": None, "fd": None, "fh": None, "fbar": None, "ft": None, "fmt": None, "f3": None}
    plates = [0, 0]
    frames: list[dict] = []
    blue_win = None
    length = max_minutes

    for t in range(1, max_minutes + 1):
        adv = g / 1000.0
        # --- kills
        lam = p.kill_rate * (0.45 + t / 22.0)
        n_k = rng.poisson(lam)
        p_blue_kill = _sigmoid(0.55 * delta + 0.20 * adv + 0.05 * scaling_diff * max(0, t - 25))
        kb = int(rng.binomial(n_k, p_blue_kill)) if n_k else 0
        kr = n_k - kb
        if first["fb"] is None and n_k:
            if kb and kr:
                first["fb"] = bool(rng.random() < kb / n_k)
            else:
                first["fb"] = kb > 0
        s["bk"] += kb
        s["rk"] += kr
        # --- oro
        mu = p.drift * delta + p.snowball * adv + p.scaling * scaling_diff * max(0, t - 22)
        g += mu + rng.normal(0.0, p.gold_sd * (1 + t / 15.0)) + (kb - kr) * 300.0
        # --- teamfights: pueden remontar una partida
        if t >= 14 and rng.random() < p.fight_rate:
            fb_ = rng.random() < _sigmoid(p.fight_adv * adv + 0.3 * delta
                                          + 0.06 * scaling_diff * max(0, t - 24))
            sign_ = 1 if fb_ else -1
            g += sign_ * max(300.0, rng.normal(p.fight_swing * (1 + (t - 14) / 20.0), 700.0))
            wk, lk = 2 + int(rng.poisson(1.5)), int(rng.poisson(0.8))
            s["bk"] += wk if fb_ else lk
            s["rk"] += lk if fb_ else wk
            adv = g / 1000.0
        # --- larvas (6') y heraldo (14')
        if t == 6:
            pb = _sigmoid(p.objective_skill * (0.7 * adv + 0.4 * delta) + obj_bias)
            gb = int(rng.binomial(3, pb))
            s["bg"] += gb
            s["rg"] += 3 - gb
        if t == 14 + int(rng.integers(0, 2)) and first["fh"] is None:
            hb = rng.random() < _sigmoid(p.objective_skill * (0.8 * adv + 0.4 * delta) + 0.5 * obj_bias)
            first["fh"] = bool(hb)
            s["bh" if hb else "rh"] += 1
            g += 400 if hb else -400
        # --- dragones
        if t >= next_dragon and soul == 0 and rng.random() < 0.62:
            db = rng.random() < _sigmoid(p.objective_skill * (0.8 * adv + 0.45 * delta) + obj_bias
                                         + rng.normal(0, 0.3))
            s["bd" if db else "rd"] += 1
            if first["fd"] is None:
                first["fd"] = bool(db)
            g += 150 if db else -150
            next_dragon = t + 5
            if s["bd"] >= 4 or s["rd"] >= 4:
                soul = 1 if s["bd"] >= 4 else -1
                elder_spawn = t + 6
        if elder_spawn is not None and t >= elder_spawn and rng.random() < 0.5:
            eb = rng.random() < _sigmoid(p.objective_skill * (0.9 * adv + 0.4 * delta))
            s["be" if eb else "re"] += 1
            elder_until["b" if eb else "r"] = t + 3
            elder_spawn = t + 6
        # --- barón
        if t >= next_baron:
            p_take = _sigmoid(-3.6 + 0.35 * abs(adv) + 0.05 * (t - 20))
            if rng.random() < p_take:
                bb = rng.random() < _sigmoid(1.3 * adv + 0.3 * delta)
                s["bb" if bb else "rb"] += 1
                if first["fbar"] is None:
                    first["fbar"] = bool(bb)
                baron_until["b" if bb else "r"] = t + 3
                g += 1500 if bb else -1500
                next_baron = t + 6
        b_buff = int(baron_until["b"] >= t) - int(baron_until["r"] >= t)
        e_buff = int(elder_until["b"] >= t) - int(elder_until["r"] >= t)
        # --- placas y torres
        if t < 14:
            pb = rng.binomial(2, _sigmoid(-1.2 + 0.6 * adv))
            pr = rng.binomial(2, _sigmoid(-1.2 - 0.6 * adv))
            plates[0] += int(pb)
            plates[1] += int(pr)
        if t >= 8:
            for side, sign in (("b", 1), ("r", -1)):
                own = s[f"{side}t"]
                if own >= 11:
                    continue
                pt = _sigmoid(-4.3 + 0.45 * sign * adv + t / 15.0 + 1.5 * max(0, sign * b_buff)
                              + 2.0 * max(0, sign * e_buff))
                if rng.random() < pt:
                    s[f"{side}t"] += 1
                    if first["ft"] is None:
                        first["ft"] = side == "b"
                    if first["fmt"] is None and rng.random() < 0.35:
                        first["fmt"] = side == "b"
                    if first["f3"] is None and s[f"{side}t"] >= 3:
                        first["f3"] = side == "b"
                    g += sign * p.tower_gold
                    if s[f"{side}t"] >= 5 and s[f"{side}i"] < 3 and rng.random() < 0.45:
                        s[f"{side}i"] += 1
        xp = 0.82 * g + rng.normal(0, 250)
        power = (0.6 * g / 1000.0 + 1.3 * b_buff + 2.6 * e_buff + 0.3 * (s["bt"] - s["rt"])
                 + 0.7 * (s["bi"] - s["ri"]) + 0.6 * soul + 0.12 * scaling_diff * max(0, t - 25))
        frames.append({
            "minute": t, "gold_diff": round(g), "xp_diff": round(xp),
            "blue_kills": s["bk"], "red_kills": s["rk"],
            "blue_towers": s["bt"], "red_towers": s["rt"],
            "blue_inhibs": s["bi"], "red_inhibs": s["ri"],
            "blue_dragons": s["bd"], "red_dragons": s["rd"],
            "blue_soul": int(soul == 1), "red_soul": int(soul == -1),
            "blue_heralds": s["bh"], "red_heralds": s["rh"],
            "blue_grubs": s["bg"], "red_grubs": s["rg"],
            "blue_barons": s["bb"], "red_barons": s["rb"],
            "blue_baron_active": int(baron_until["b"] >= t), "red_baron_active": int(baron_until["r"] >= t),
            "blue_elders": s["be"], "red_elders": s["re"],
            "blue_elder_active": int(elder_until["b"] >= t), "red_elder_active": int(elder_until["r"] >= t),
        })
        # --- final de partida
        if t >= 20:
            p_end = _sigmoid(p.end_bias + p.end_power * abs(power) + p.end_time * (t - 25))
            if rng.random() < p_end or t == max_minutes:
                blue_win = bool(rng.random() < _sigmoid(p.fight_power * power + 0.45 * delta))
                length = t
                break

    return GameTrace(
        length=length, blue_win=bool(blue_win), frames=frames,
        first_blood_blue=first["fb"], first_dragon_blue=first["fd"], first_herald_blue=first["fh"],
        first_baron_blue=first["fbar"], first_tower_blue=first["ft"], first_mid_tower_blue=first["fmt"],
        first_three_blue=first["f3"], plates=(plates[0], plates[1]),
    )


# ---------------------------------------------------------------------------
# Mundo competitivo
# ---------------------------------------------------------------------------


class DemoWorld:
    def __init__(self, seed: int = 42, years: tuple[int, ...] = (2024, 2025, 2026)):
        self.rng = np.random.default_rng(seed)
        self.years = list(years)
        self.players: dict[str, Player] = {}
        self.teams: dict[str, Team] = {}
        self._names: set[str] = set()
        self._pid = 0
        self._build_champions()
        self._build_patches()
        self._build_leagues()

    # ----- campeones ------------------------------------------------------
    def _build_champions(self) -> None:
        tags = pd.read_csv(REFERENCE_DIR / "champion_tags.csv")
        tags["positions"] = tags["positions"].str.split("|")
        rng = self.rng
        # Subconjunto "competitivo": los campeones con presencia pro habitual
        self.champs = tags.reset_index(drop=True)
        n = len(self.champs)
        self.champ_base = rng.normal(0, 0.07, n)
        self.champ_elite = rng.normal(0, 0.7, n)
        self.champ_pop = rng.normal(0, 0.6, n)  # popularidad intrínseca (comodidad/meta percibido)
        # Picks "sobrevalorados": los eligen los equipos fuertes, pero no son mejores
        order = rng.permutation(n)
        self.overrated = [int(i) for i in order[:8]]
        self.underrated = [int(i) for i in order[8:16]]
        for i in self.overrated:
            self.champ_base[i] = rng.normal(-0.05, 0.02)
            self.champ_elite[i] = rng.uniform(1.8, 2.6)
            self.champ_pop[i] = rng.uniform(0.6, 1.0)
        for i in self.underrated:
            self.champ_base[i] = rng.uniform(0.14, 0.22)
            self.champ_elite[i] = rng.uniform(-1.2, -0.6)
            self.champ_pop[i] = rng.uniform(-0.4, 0.1)
        self.champ_index = {c: i for i, c in enumerate(self.champs["champion"])}
        self.role_champs = {pos: [i for i in range(n) if pos in self.champs.at[i, "positions"]]
                            for pos in POSITIONS}
        # Sinergias reales jungla-mid y bot-soporte
        self.synergy: dict[tuple[int, int], float] = {}
        for a_pos, b_pos, k in (("jng", "mid", 10), ("bot", "sup", 10), ("top", "jng", 5)):
            for _ in range(k):
                a = int(rng.choice(self.role_champs[a_pos]))
                b = int(rng.choice(self.role_champs[b_pos]))
                self.synergy[(min(a, b), max(a, b))] = float(rng.uniform(0.25, 0.45))
        self.archetype = {}
        for i in range(n):
            t = str(self.champs.at[i, "tags"])
            self.archetype[i] = (1.0 if "scaling" in t else 0.0) - (1.0 if "early" in t else 0.0)

    # ----- parches ----------------------------------------------------------
    def _build_patches(self) -> None:
        self.patches: list[tuple[str, date]] = []
        for y in self.years:
            start = date(y, 1, 8)
            for k in range(24):
                self.patches.append((f"{y - 2010}.{k + 1:02d}", start + timedelta(days=14 * k)))
        n_p, n_c = len(self.patches), len(self.champs)
        walk = np.zeros((n_p, n_c))
        for k in range(1, n_p):
            walk[k] = 0.8 * walk[k - 1] + self.rng.normal(0, 0.045, n_c)
        self.power = self.champ_base[None, :] + walk
        self.perceived = self.power + self.rng.normal(0, 0.05, (n_p, n_c))

    def patch_index(self, d: date) -> int:
        idx = 0
        for k, (_, start) in enumerate(self.patches):
            if start <= d:
                idx = k
        return idx

    # ----- jugadores y equipos ----------------------------------------------
    def _new_name(self) -> str:
        while True:
            parts = self.rng.choice(SYL, size=int(self.rng.integers(2, 4)))
            name = "".join(parts).capitalize()
            if self.rng.random() < 0.12:
                name += str(int(self.rng.integers(1, 99)))
            if name not in self._names and 3 <= len(name) <= 11:
                self._names.add(name)
                return name

    def _new_player(self, pos: str, level: float, age: int | None = None) -> Player:
        rng = self.rng
        self._pid += 1
        p = Player(
            pid=f"oe:player:demo{self._pid:05d}", name=self._new_name(), pos=pos,
            skill=float(rng.normal(level, 0.42)),
            age=int(age if age is not None else rng.integers(17, 27)),
            aggression=float(rng.normal()), tankiness=float(rng.normal()),
            vision=float(rng.normal()), farming=float(rng.normal()),
        )
        # Pool de campeones coherente con el estilo
        pool = {}
        for ci in self.role_champs[pos]:
            cls = self.champs.at[ci, "class"]
            tags = str(self.champs.at[ci, "tags"])
            w = rng.normal(0, 0.5)
            w += 0.6 * p.tankiness * (1 if cls == "tank" else -0.4 if cls in ("mage", "marksman", "assassin") else 0)
            w += 0.5 * p.aggression * (1 if ("early" in tags or cls == "assassin") else 0)
            pool[self.champs.at[ci, "champion"]] = float(w)
        p.pool = pool
        self.players[p.pid] = p
        return p

    def _new_team(self, league: str, level: float) -> Team:
        while True:
            name = f"{self.rng.choice(ADJ)} {self.rng.choice(NOUN)}"
            if name not in {t.name for t in self.teams.values()}:
                break
        tid = f"oe:team:demo{len(self.teams) + 1:04d}"
        roster = {pos: self._new_player(pos, level).pid for pos in POSITIONS}
        team = Team(tid=tid, name=name, league=league, roster=roster, chem=float(self.rng.normal(0, 0.08)),
                    obj_focus=float(self.rng.normal(0, 0.45)))
        self.teams[tid] = team
        return team

    def _build_leagues(self) -> None:
        self.league_teams: dict[str, list[str]] = {"LEC": []}
        for _ in range(10):
            self.league_teams["LEC"].append(self._new_team("LEC", 0.0).tid)
        for lg in DEMO_ERL:
            self.league_teams[lg] = [self._new_team(lg, ERL_LEVEL[lg]).tid for _ in range(10)]

    def team_strength(self, tid: str) -> float:
        t = self.teams[tid]
        return float(np.mean([self.players[p].skill for p in t.roster.values()]) + t.chem)

    # ----- draft ------------------------------------------------------------
    def _draft(self, blue: str, red: str, pidx: int, strength_z: dict[str, float]):
        rng = self.rng
        taken: set[int] = set()
        bans = {blue: [], red: []}
        picks = {blue: [], red: []}  # (champ_idx, pos)
        role_order = {blue: list(rng.permutation(POSITIONS)), red: list(rng.permutation(POSITIONS))}
        perceived = self.perceived[pidx]

        def ban(team: str, opp: str) -> None:
            score = 5.0 * perceived + 0.25 * self.champ_elite * strength_z[opp] + 0.6 * self.champ_pop
            score = score + rng.gumbel(0, 0.6, len(score))
            for i in np.argsort(-score):
                if int(i) not in taken:
                    taken.add(int(i))
                    bans[team].append(int(i))
                    return

        def pick(team: str) -> None:
            pos = role_order[team][len(picks[team])]
            player = self.players[self.teams[team].roster[pos]]
            cands = [i for i in self.role_champs[pos] if i not in taken]
            names = [self.champs.at[i, "champion"] for i in cands]
            score = np.array([
                4.0 * perceived[i] + 0.75 * self.champ_elite[i] * strength_z[team] + 0.5 * self.champ_pop[i]
                + 0.6 * player.pool.get(nm, -1.0)
                for i, nm in zip(cands, names, strict=True)
            ]) + rng.gumbel(0, 0.7, len(cands))
            choice = cands[int(np.argmax(score))]
            taken.add(choice)
            picks[team].append((choice, pos))

        seq = ["Bb", "Br", "Bb", "Br", "Bb", "Br", "Pb", "Pr", "Pr", "Pb", "Pb", "Pr",
               "Br", "Bb", "Br", "Bb", "Pr", "Pb", "Pb", "Pr"]
        for step in seq:
            team, opp = (blue, red) if step[1] == "b" else (red, blue)
            if step[0] == "B":
                ban(team, opp)
            else:
                pick(team)
        return bans, picks

    def _draft_value(self, picks: list[tuple[int, str]], pidx: int, team: str) -> tuple[float, float]:
        idx = [c for c, _ in picks]
        value = float(sum(self.power[pidx][i] for i in idx))
        for a in range(5):
            for b in range(a + 1, 5):
                value += self.synergy.get((min(idx[a], idx[b]), max(idx[a], idx[b])), 0.0)
        # comodidad: el jugador rinde mejor con sus campeones
        for ci, pos in picks:
            player = self.players[self.teams[team].roster[pos]]
            value += 0.04 * player.pool.get(self.champs.at[ci, "champion"], -1.0)
        scaling = float(sum(self.archetype[i] for i in idx))
        return value, scaling

    # ----- simulación de una partida a filas OE ----------------------------
    def play(self, gameid: str, league: str, split: str, playoffs: int, when: datetime, game_no: int,
             blue: str, red: str, strength_z: dict[str, float]) -> list[dict]:
        rng = self.rng
        pidx = self.patch_index(when.date())
        patch = self.patches[pidx][0]
        params = LEAGUE_PARAMS.get(league, ERL if league != "LEC" else PRO)
        bans, picks = self._draft(blue, red, pidx, strength_z)
        vb, sb = self._draft_value(picks[blue], pidx, blue)
        vr, sr = self._draft_value(picks[red], pidx, red)
        delta = 2.0 * (self.team_strength(blue) - self.team_strength(red)) + (vb - vr) + params.side_adv
        tr = simulate_game(delta, 0.15 * (sb - sr), params, rng,
                           obj_bias=self.teams[blue].obj_focus - self.teams[red].obj_focus)
        rows = []
        by_side: dict[str, list[dict]] = {}
        length_s = int(tr.length * 60 + rng.integers(-40, 40))
        minutes = length_s / 60.0
        frames = {f["minute"]: f for f in tr.frames}
        last = tr.frames[-1]
        for side, team, opp, sign in (("Blue", blue, red, 1), ("Red", red, blue, -1)):
            won = tr.blue_win if sign == 1 else not tr.blue_win
            own = "blue" if sign == 1 else "red"
            oth = "red" if sign == 1 else "blue"
            k_team, k_opp = last[f"{own}_kills"], last[f"{oth}_kills"]
            team_row = self._team_row(tr, frames, last, sign, own, oth, k_team, k_opp, minutes, length_s, won)
            players = self._player_rows(team, opp, picks[team], picks[opp], tr, frames, sign, own, oth,
                                        k_team, k_opp, minutes, length_s, won, team_row, rng)
            ban_names = [self.champs.at[i, "champion"] for i in bans[team]]
            pick_names = [self.champs.at[c, "champion"] for c, _ in picks[team]]
            common = {
                "gameid": gameid, "datacompleteness": "complete", "url": "", "league": league,
                "year": when.year, "split": split, "playoffs": playoffs,
                "date": when.strftime("%Y-%m-%d %H:%M:%S"), "game": game_no, "patch": patch, "side": side,
                "teamname": self.teams[team].name, "teamid": team,
                "firstPick": 1 if side == "Blue" else 0, "gamelength": length_s, "result": int(won),
                **{f"ban{i + 1}": ban_names[i] for i in range(5)},
            }
            for col in TEAM_SUM_COLS:
                team_row[col] = round(sum(r[col] for r in players), 4)
            team_row["damageshare"] = 1.0
            team_row["earnedgoldshare"] = 1.0
            by_side[side] = players
            base_pid = 1 if side == "Blue" else 6
            for k, prow in enumerate(players):
                prow.update(common)
                prow["participantid"] = base_pid + k
                rows.append(prow)
            team_row.update(common)
            team_row.update({"participantid": 100 if side == "Blue" else 200, "position": "team",
                             **{f"pick{i + 1}": pick_names[i] for i in range(5)}})
            rows.append(team_row)
        _mirror_lanes(by_side["Blue"], by_side["Red"])
        # orden OE: 10 jugadores y después las 2 filas de equipo
        players_rows = [r for r in rows if r["position"] != "team"]
        team_rows = [r for r in rows if r["position"] == "team"]
        return players_rows + team_rows

    def _team_row(self, tr, frames, last, sign, own, oth, k_team, k_opp, minutes, length_s, won) -> dict:
        def fb(v):
            return None if v is None else int(v if sign == 1 else not v)

        row = {
            "kills": k_team, "deaths": k_opp, "teamkills": k_team, "teamdeaths": k_opp,
            "firstblood": fb(tr.first_blood_blue), "team kpm": round(k_team / minutes, 4),
            "ckpm": round((k_team + k_opp) / minutes, 4),
            "firstdragon": fb(tr.first_dragon_blue), "dragons": last[f"{own}_dragons"],
            "opp_dragons": last[f"{oth}_dragons"], "elementaldrakes": last[f"{own}_dragons"],
            "opp_elementaldrakes": last[f"{oth}_dragons"], "elders": last[f"{own}_elders"],
            "opp_elders": last[f"{oth}_elders"], "firstherald": fb(tr.first_herald_blue),
            "heralds": last[f"{own}_heralds"], "opp_heralds": last[f"{oth}_heralds"],
            "void_grubs": last[f"{own}_grubs"], "opp_void_grubs": last[f"{oth}_grubs"],
            "firstbaron": fb(tr.first_baron_blue) if tr.first_baron_blue is not None else 0,
            "barons": last[f"{own}_barons"], "opp_barons": last[f"{oth}_barons"],
            "atakhans": 0, "opp_atakhans": 0,
            "firsttower": fb(tr.first_tower_blue), "towers": last[f"{own}_towers"],
            "opp_towers": last[f"{oth}_towers"], "firstmidtower": fb(tr.first_mid_tower_blue),
            "firsttothreetowers": fb(tr.first_three_blue),
            "turretplates": tr.plates[0 if sign == 1 else 1], "opp_turretplates": tr.plates[1 if sign == 1 else 0],
            "inhibitors": last[f"{own}_inhibs"], "opp_inhibitors": last[f"{oth}_inhibs"],
        }
        if row["firstbaron"] is None:
            row["firstbaron"] = 0
        for m in (10, 15, 20, 25):
            f = frames.get(m)
            if f is None:
                continue
            gd = sign * f["gold_diff"]
            xd = sign * f["xp_diff"]
            base_g, base_x, base_cs = 2500 + 1520 * m, 1900 * m + 0.0, 31.5 * m
            cd = round(gd / 42.0 + self.rng.normal(0, 6))
            row.update({
                f"goldat{m}": round(base_g + gd / 2), f"opp_goldat{m}": round(base_g - gd / 2),
                f"xpat{m}": round(base_x + xd / 2), f"opp_xpat{m}": round(base_x - xd / 2),
                f"csat{m}": round(base_cs + cd / 2), f"opp_csat{m}": round(base_cs - cd / 2),
                f"golddiffat{m}": gd, f"xpdiffat{m}": xd, f"csdiffat{m}": cd,
                f"killsat{m}": f[f"{own}_kills"], f"deathsat{m}": f[f"{oth}_kills"],
                f"opp_killsat{m}": f[f"{oth}_kills"], f"opp_deathsat{m}": f[f"{own}_kills"],
            })
        return row

    def _player_rows(self, team, opp, picks, opp_picks, tr, frames, sign, own, oth, k_team, k_opp,
                     minutes, length_s, won, team_row, rng) -> list[dict]:
        roster = self.teams[team].roster
        opp_roster = self.teams[opp].roster
        by_pos = {pos: ci for ci, pos in picks}
        pl = {pos: self.players[roster[pos]] for pos in POSITIONS}
        op = {pos: self.players[opp_roster[pos]] for pos in POSITIONS}
        mean_skill = np.mean([pl[x].skill for x in POSITIONS])

        def shares(base, trait_w):
            w = np.array([base[pos] * math.exp(trait_w(pl[pos])) for pos in POSITIONS])
            return w / w.sum()

        kill_sh = shares(ROLE_KILL_SHARE, lambda p_: 0.3 * p_.aggression + 0.25 * (p_.skill - mean_skill))
        death_sh = shares(ROLE_DEATH_SHARE, lambda p_: 0.25 * p_.aggression - 0.3 * (p_.skill - mean_skill))
        kills = rng.multinomial(k_team, kill_sh) if k_team else np.zeros(5, int)
        deaths = rng.multinomial(k_opp, death_sh) if k_opp else np.zeros(5, int)
        rows = []
        # Diferencias de línea: componente de equipo + duelo individual, suman la diferencia del equipo
        lane = {}
        for m in (10, 15, 20, 25):
            f = frames.get(m)
            if f is None:
                continue
            G = sign * f["gold_diff"]
            raw = np.array([
                (260 if pos != "sup" else 120) * (pl[pos].skill - op[pos].skill) * (m / 15)
                + 60 * (pl[pos].aggression - op[pos].aggression) + rng.normal(0, 380 if pos != "sup" else 170)
                for pos in POSITIONS
            ])
            share = np.array([ROLE_GOLD_SHARE[pos] for pos in POSITIONS])
            lane[m] = share * G + (raw - raw.mean())
        team_dpm_scale = 1 + 0.12 * ((k_team + k_opp) / minutes - 0.45)
        dpms, egpms = {}, {}
        for i, pos in enumerate(POSITIONS):
            p_ = pl[pos]
            cls = self.champs.at[by_pos[pos], "class"]
            dpms[pos] = ROLE_DPM[pos] * CLASS_DMG[cls] * team_dpm_scale * math.exp(
                0.12 * p_.aggression - 0.10 * p_.tankiness + 0.10 * (p_.skill + 0.5) + rng.normal(0, 0.16))
            egpms[pos] = ROLE_EGPM[pos] * math.exp(0.10 * p_.skill + 0.04 * kills[i] / max(minutes / 10, 1)
                                                   + 0.06 * p_.farming + rng.normal(0, 0.07)) * (1.06 if won else 0.94)
        team_dmg = sum(dpms.values())
        team_eg = sum(egpms.values())
        for i, pos in enumerate(POSITIONS):
            p_ = pl[pos]
            cls = self.champs.at[by_pos[pos], "class"]
            others = k_team - kills[i]
            assists = int(rng.binomial(others, min(0.95, ROLE_ASSIST_P[pos] * math.exp(
                0.12 * p_.aggression + 0.08 * p_.skill)))) if others > 0 else 0
            cspm = max(0.3, ROLE_CSPM[pos] * (1 + 0.035 * p_.skill + 0.03 * p_.farming) + rng.normal(0, 0.35 if pos != "sup" else 0.15))
            dtpm = ROLE_DTPM[pos] * CLASS_DTPM[cls] * math.exp(0.15 * p_.tankiness + rng.normal(0, 0.15))
            wpm = ROLE_WPM[pos] * math.exp(0.15 * p_.vision + 0.04 * p_.skill + rng.normal(0, 0.12))
            wcpm = ROLE_WCPM[pos] * math.exp(0.12 * p_.vision + 0.05 * p_.skill + rng.normal(0, 0.15))
            vspm = ROLE_VSPM[pos] * math.exp(0.14 * p_.vision + 0.05 * p_.skill + rng.normal(0, 0.1))
            total_cs = int(cspm * minutes)
            name = p_.name
            row = {
                "position": pos, "playername": name, "playerid": p_.pid,
                "champion": self.champs.at[by_pos[pos], "champion"],
                "kills": int(kills[i]), "deaths": int(deaths[i]), "assists": assists,
                "teamkills": k_team, "teamdeaths": k_opp,
                "doublekills": int(kills[i] >= 4 and rng.random() < 0.5), "triplekills": 0,
                "quadrakills": 0, "pentakills": 0,
                "firstblood": None, "firstbloodkill": 0, "firstbloodassist": 0, "firstbloodvictim": 0,
                "team kpm": team_row["team kpm"], "ckpm": team_row["ckpm"],
                "damagetochampions": round(dpms[pos] * minutes), "dpm": round(dpms[pos], 4),
                "damageshare": round(dpms[pos] / team_dmg, 6),
                "damagetakenperminute": round(dtpm, 4), "damagemitigatedperminute": round(dtpm * 0.8, 4),
                "damagetotowers": round(max(0, rng.normal(1500, 900)) * (2 if pos in ("top", "bot") else 1)),
                "wardsplaced": round(wpm * minutes), "wpm": round(wpm, 4),
                "wardskilled": round(wcpm * minutes), "wcpm": round(wcpm, 4),
                "controlwardsbought": round((0.5 if pos == "sup" else 0.15) * minutes / 3),
                "visionscore": round(vspm * minutes), "vspm": round(vspm, 4),
                "earnedgold": round(egpms[pos] * minutes), "earned gpm": round(egpms[pos], 4),
                "earnedgoldshare": round(egpms[pos] / team_eg, 6),
                "totalgold": round(egpms[pos] * minutes + 500 + 122.4 * minutes),
                "total cs": total_cs,
                "minionkills": total_cs if pos != "jng" else int(total_cs * 0.15),
                "monsterkills": 0 if pos != "jng" else int(total_cs * 0.85),
                "cspm": round(cspm, 4),
            }
            row["goldspent"] = round(row["totalgold"] * 0.93)
            fb_blue = tr.first_blood_blue
            if fb_blue is not None:
                my_fb = (fb_blue and sign == 1) or ((not fb_blue) and sign == -1)
                row["firstblood"] = int(my_fb)
            for m, diffs in lane.items():
                d = float(diffs[i])
                base_g = 500 + (ROLE_EGPM[pos] + 125) * m
                base_cs = ROLE_CSPM[pos] * m * 0.92
                cd = round(d / (32 if pos != "sup" else 90) + rng.normal(0, 4 if pos != "sup" else 1.5))
                f = frames[m]
                tk, td = f[f"{own}_kills"], f[f"{oth}_kills"]
                k_m = int(rng.binomial(tk, kill_sh[i])) if tk else 0
                d_m = int(rng.binomial(td, death_sh[i])) if td else 0
                a_m = int(rng.binomial(max(tk - k_m, 0), ROLE_ASSIST_P[pos])) if tk > k_m else 0
                row.update({
                    f"goldat{m}": round(base_g + d / 2), f"opp_goldat{m}": round(base_g - d / 2),
                    f"xpat{m}": round(380 * m + 0.8 * d / 2), f"opp_xpat{m}": round(380 * m - 0.8 * d / 2),
                    f"csat{m}": round(base_cs + cd / 2), f"opp_csat{m}": round(base_cs - cd / 2),
                    f"golddiffat{m}": round(d), f"xpdiffat{m}": round(0.8 * d + rng.normal(0, 150)),
                    f"csdiffat{m}": cd, f"killsat{m}": k_m, f"assistsat{m}": a_m, f"deathsat{m}": d_m,
                })
            rows.append(row)
        # El jugador rival de línea ve la diferencia con signo opuesto: se ajusta al montar la partida
        return rows

    # ----- calendario --------------------------------------------------------
    def _round_robin(self, teams: list[str], double: bool = True) -> list[tuple[str, str]]:
        ts = list(teams)
        if len(ts) % 2:
            ts.append(None)  # type: ignore[arg-type]
        n = len(ts)
        rounds = []
        for r in range(n - 1):
            pairs = [(ts[i], ts[n - 1 - i]) for i in range(n // 2)]
            rounds.append([(a, b) if r % 2 == 0 else (b, a) for a, b in pairs if a and b])
            ts = [ts[0]] + [ts[-1]] + ts[1:-1]
        if double:
            rounds += [[(b, a) for a, b in rd] for rd in rounds]
        return [m for rd in rounds for m in rd]

    def _strength_z(self, league_teams: list[str]) -> dict[str, float]:
        vals = np.array([self.team_strength(t) for t in league_teams])
        z = (vals - vals.mean()) / (vals.std() + 1e-9)
        return dict(zip(league_teams, z, strict=True))

    def _play_split(self, league: str, split: str, start: date, year: int, rows: list[dict],
                    days: tuple[int, ...], games_per_day: int, playoffs: bool = True) -> None:
        teams = self.league_teams[league]
        sz = self._strength_z(teams)
        schedule = self._round_robin(teams)
        d = start
        slot = 0
        standings = {t: 0 for t in teams}
        for blue, red in schedule:
            while d.weekday() not in days:
                d += timedelta(days=1)
            when = datetime(d.year, d.month, d.day, 17, 0) + timedelta(hours=slot)
            self._counter += 1
            gid = f"DEMO-{year}-{self._counter:05d}"
            game = self.play(gid, league, split, 0, when, 1, blue, red, sz)
            rows.extend(game)
            winner = blue if game[-2]["result"] == 1 else red
            standings[winner] += 1
            slot += 1
            if slot >= games_per_day:
                slot = 0
                d += timedelta(days=1)
        if not playoffs:
            return
        seeds = sorted(teams, key=lambda t: -standings[t] - 0.001 * self.rng.random())
        d += timedelta(days=5)

        def series(a: str, b: str, bo: int, day: date) -> str:
            wins = {a: 0, b: 0}
            g_no = 0
            while max(wins.values()) < bo // 2 + 1:
                g_no += 1
                blue, red = (a, b) if g_no % 2 else (b, a)
                when = datetime(day.year, day.month, day.day, 17, 0) + timedelta(hours=g_no)
                self._counter += 1
                game = self.play(f"DEMO-{year}-{self._counter:05d}", league, split, 1, when, g_no, blue, red, sz)
                rows.extend(game)
                wins[blue if game[-2]["result"] == 1 else red] += 1
            return max(wins, key=wins.get)

        f1 = series(seeds[0], seeds[3], 3, d)
        f2 = series(seeds[1], seeds[2], 3, d + timedelta(days=1))
        self.split_winners[(league, year, split)] = series(f1, f2, 5, d + timedelta(days=7))
        self.split_seeds[(league, year, split)] = seeds

    def _play_masters(self, year: int, split: str, start: date, rows: list[dict]) -> None:
        teams = []
        for lg in DEMO_ERL:
            seeds = self.split_seeds.get((lg, year, split))
            if seeds:
                teams += seeds[:2]
        sz = self._strength_z(teams)
        d = start
        slot = 0
        for blue, red in self._round_robin(teams, double=False):
            when = datetime(d.year, d.month, d.day, 16, 0) + timedelta(hours=slot)
            self._counter += 1
            rows.extend(self.play(f"DEMO-{year}-{self._counter:05d}", "EM", split, 0, when, 1, blue, red, sz))
            slot += 1
            if slot >= 7:
                slot = 0
                d += timedelta(days=1)

    # ----- mercado entre temporadas ------------------------------------------
    def _offseason(self) -> None:
        rng = self.rng
        for p in self.players.values():
            growth = 0.16 if p.age <= 19 else 0.08 if p.age <= 21 else 0.0 if p.age <= 24 else -0.06
            p.skill += growth + rng.normal(0, 0.10)
            p.age += 1
        erl_teams = [t for lg in DEMO_ERL for t in self.league_teams[lg]]
        # Ascensos: el staff de LEC ve habilidad + ruido (ojeo imperfecto)
        for tid in self.league_teams["LEC"]:
            team = self.teams[tid]
            for pos in POSITIONS:
                cur = self.players[team.roster[pos]]
                if rng.random() > 0.40 and cur.age < 28:
                    continue
                pool = [(self.players[self.teams[e].roster[pos]], e) for e in erl_teams]
                signal = [(c.skill + rng.normal(0, 0.30), c, e) for c, e in pool]
                signal.sort(key=lambda x: -x[0])
                for _, cand, from_tid in signal[:3]:
                    if cand.skill + rng.normal(0, 0.3) > cur.skill - 0.15:
                        team.roster[pos] = cand.pid
                        cand.skill += rng.normal(-0.05, 0.30)  # adaptación a LEC: no todos rinden igual
                        # El jugador de LEC baja a la ERL que pierde al suyo (o se retira)
                        if cur.age >= 28 or rng.random() < 0.4:
                            repl = self._new_player(pos, ERL_LEVEL[self.teams[from_tid].league], age=17)
                            self.teams[from_tid].roster[pos] = repl.pid
                        else:
                            self.teams[from_tid].roster[pos] = cur.pid
                        break
        # Rotación en ERL: retiradas y novatos
        for tid in erl_teams:
            team = self.teams[tid]
            for pos in POSITIONS:
                cur = self.players[team.roster[pos]]
                if cur.age >= 27 or rng.random() < 0.18:
                    team.roster[pos] = self._new_player(pos, ERL_LEVEL[team.league], age=int(rng.integers(17, 20))).pid
        # Cambios de nombre (mismo playerid): ejercicio de limpieza
        for p in list(self.players.values()):
            if rng.random() < 0.06:
                self._names.discard(p.name)
                p.name = self._new_name()
        # Rebrandings de equipos ERL
        for tid in rng.choice(erl_teams, size=2, replace=False):
            t = self.teams[str(tid)]
            t.name = f"{t.name.split()[0]} {rng.choice(NOUN)} Academy"

    # ----- generación completa -----------------------------------------------
    def generate(self) -> pd.DataFrame:
        rows: list[dict] = []
        self._counter = 0
        self.split_winners: dict = {}
        self.split_seeds: dict = {}
        for k, year in enumerate(self.years):
            if k:
                self._offseason()
            self._counter = 0
            # ERL: Spring (enero-abril) y Summer (mayo-agosto), lunes a jueves
            for split, start in (("Spring", date(year, 1, 15)), ("Summer", date(year, 5, 20))):
                for lg in DEMO_ERL:
                    self._play_split(lg, split, start, year, rows, days=(0, 1, 2, 3), games_per_day=3)
            self._play_masters(year, "Spring", date(year, 4, 20), rows)
            self._play_masters(year, "Summer", date(year, 9, 1), rows)
            # LEC: Winter, Spring, Summer, viernes a domingo
            for split, start in (("Winter", date(year, 1, 17)), ("Spring", date(year, 3, 14)),
                                 ("Summer", date(year, 6, 13))):
                self._play_split("LEC", split, start, year, rows, days=(4, 5, 6), games_per_day=5)
        df = pd.DataFrame(rows)
        df = self._inject_dirty_names(df)
        for col in OE_COLUMNS:
            if col not in df.columns:
                df[col] = np.nan
        return df[OE_COLUMNS]

    def _inject_dirty_names(self, df: pd.DataFrame) -> pd.DataFrame:
        """Simula datos 'parciales' de ERL: sin playerid y con el nombre mal escrito."""
        rng = np.random.default_rng(7)
        mask = (df["position"] != "team") & (df["league"] != "LEC") & (rng.random(len(df)) < 0.03)
        idx = df.index[mask]
        variants = [lambda s: s.upper(), lambda s: f" {s} ", lambda s: s.lower(), lambda s: f"{s}​"]
        df.loc[idx, "playerid"] = np.nan
        df.loc[idx, "datacompleteness"] = "partial"
        df.loc[idx, "playername"] = [variants[int(rng.integers(0, 4))](n) for n in df.loc[idx, "playername"]]
        df["gameid"] = df["gameid"].astype(str)
        return df


# ---------------------------------------------------------------------------
# Partidas tipo ranked (versión 2 del proyecto de probabilidad de victoria)
# ---------------------------------------------------------------------------


def generate_ranked_frames(n_matches: int, seed: int = 42) -> pd.DataFrame:
    """Timelines minuto a minuto con las columnas que produce `riot_api.parse_timeline`."""
    rng = np.random.default_rng(seed + 1000)
    out = []
    start = datetime(2026, 1, 10)
    for i in range(n_matches):
        delta = float(rng.normal(0, 0.45)) + RANKED.side_adv
        tr = simulate_game(delta, float(rng.normal(0, 0.6)), RANKED, rng)
        mid = f"EUW1_DEMO{i:07d}"
        when = start + timedelta(minutes=int(i * 330 * 24 * 60 / n_matches))
        for f in tr.frames:
            out.append({"match_id": mid, "game_date": when.strftime("%Y-%m-%d %H:%M:%S"), **f,
                        "blue_win": int(tr.blue_win), "game_length": tr.length})
    return pd.DataFrame(out)


def write_demo_dataset(out_dir: Path, seed: int = 42, years: tuple[int, ...] = (2024, 2025, 2026),
                       ranked_matches: int = 6000) -> list[Path]:
    """Genera los CSV de demostración en `out_dir` con los mismos nombres que Oracle's Elixir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    world = DemoWorld(seed=seed, years=years)
    df = world.generate()
    paths = []
    for year, part in df.groupby("year"):
        path = out_dir / f"{year}_LoL_esports_match_data_from_OraclesElixir.csv"
        part.to_csv(path, index=False, lineterminator="\n")
        paths.append(path)
    frames = generate_ranked_frames(ranked_matches, seed=seed)
    fpath = out_dir / "ranked_frames.csv.gz"
    frames.to_csv(fpath, index=False, compression={"method": "gzip", "mtime": 0}, lineterminator="\n")
    paths.append(fpath)
    # "Verdad" de la simulación: sirve para comprobar que los análisis la recuperan (solo demo)
    truth = pd.DataFrame({
        "champion": world.champs["champion"],
        "true_power_mean": world.power.mean(axis=0).round(4),
        "elite_affinity": world.champ_elite.round(3),
        "planted": ["overrated" if i in world.overrated else "underrated" if i in world.underrated else ""
                    for i in range(len(world.champs))],
    })
    truth.to_csv(out_dir / "demo_truth_champions.csv", index=False, lineterminator="\n")
    pd.DataFrame([{"playerid": p.pid, "true_skill_final": round(p.skill, 3), "position": p.pos}
                  for p in world.players.values()]).to_csv(out_dir / "demo_truth_players.csv", index=False, lineterminator="\n")
    return paths
