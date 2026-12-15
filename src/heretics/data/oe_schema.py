"""Esquema de columnas de Oracle's Elixir (ficheros *_LoL_esports_match_data_from_OraclesElixir.csv)."""

OE_COLUMNS = [
    "gameid", "datacompleteness", "url", "league", "year", "split", "playoffs", "date", "game", "patch",
    "participantid", "side", "position", "playername", "playerid", "teamname", "teamid", "firstPick",
    "champion", "ban1", "ban2", "ban3", "ban4", "ban5", "pick1", "pick2", "pick3", "pick4", "pick5",
    "gamelength", "result", "kills", "deaths", "assists", "teamkills", "teamdeaths", "doublekills",
    "triplekills", "quadrakills", "pentakills", "firstblood", "firstbloodkill", "firstbloodassist",
    "firstbloodvictim", "team kpm", "ckpm", "firstdragon", "dragons", "opp_dragons", "elementaldrakes",
    "opp_elementaldrakes", "infernals", "mountains", "clouds", "oceans", "chemtechs", "hextechs",
    "dragons (type unknown)", "elders", "opp_elders", "firstherald", "heralds", "opp_heralds",
    "void_grubs", "opp_void_grubs", "firstbaron", "barons", "opp_barons", "atakhans", "opp_atakhans",
    "firsttower", "towers", "opp_towers", "firstmidtower", "firsttothreetowers", "turretplates",
    "opp_turretplates", "inhibitors", "opp_inhibitors", "damagetochampions", "dpm", "damageshare",
    "damagetakenperminute", "damagemitigatedperminute", "damagetotowers", "wardsplaced", "wpm",
    "wardskilled", "wcpm", "controlwardsbought", "visionscore", "vspm", "totalgold", "earnedgold",
    "earned gpm", "earnedgoldshare", "goldspent", "gspd", "gpr", "total cs", "minionkills", "monsterkills",
    "monsterkillsownjungle", "monsterkillsenemyjungle", "cspm",
]
for _m in (10, 15, 20, 25):
    OE_COLUMNS += [
        f"goldat{_m}", f"xpat{_m}", f"csat{_m}", f"opp_goldat{_m}", f"opp_xpat{_m}", f"opp_csat{_m}",
        f"golddiffat{_m}", f"xpdiffat{_m}", f"csdiffat{_m}", f"killsat{_m}", f"assistsat{_m}",
        f"deathsat{_m}", f"opp_killsat{_m}", f"opp_assistsat{_m}", f"opp_deathsat{_m}",
    ]

SNAPSHOT_MINUTES = (10, 15, 20, 25)

# Columnas mínimas sin las que el pipeline no puede funcionar
REQUIRED_COLUMNS = [
    "gameid", "league", "year", "date", "patch", "side", "position", "playername", "playerid",
    "teamname", "teamid", "champion", "gamelength", "result", "kills", "deaths", "assists",
]

# Renombrado a snake_case para la base de datos
RENAME = {
    "team kpm": "team_kpm",
    "dragons (type unknown)": "dragons_unknown",
    "earned gpm": "earned_gpm",
    "total cs": "total_cs",
    "firstPick": "first_pick",
}
