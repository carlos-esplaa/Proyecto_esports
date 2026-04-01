"""
Feature engineering for ML models.
Transforms raw match data into feature vectors suitable for training.
"""
import json
import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lol_match import LoLMatch, LoLMatchParticipant, LoLDraft, LoLBuild
from app.models.val_match import ValMatch, ValMatchParticipant


async def build_champion_encoder(db: AsyncSession) -> dict[str, int]:
    result = await db.execute(
        select(LoLMatchParticipant.champion).distinct()
    )
    champions = sorted([row[0] for row in result.all()])
    return {name: idx for idx, name in enumerate(champions)}


async def build_agent_encoder(db: AsyncSession) -> dict[str, int]:
    result = await db.execute(
        select(ValMatchParticipant.agent).distinct()
    )
    agents = sorted([row[0] for row in result.all()])
    return {name: idx for idx, name in enumerate(agents)}


async def extract_lol_draft_features(db: AsyncSession) -> tuple[np.ndarray, np.ndarray, dict]:
    """
    Extract feature vectors for LoL draft prediction.
    Each sample: one pick event from a match.
    Features: one-hot encoding of blue picks so far + red picks so far + bans.
    Target: the champion picked at that position.
    """
    champion_encoder = await build_champion_encoder(db)
    n_champs = len(champion_encoder)

    if n_champs == 0:
        return np.array([]), np.array([]), champion_encoder

    result = await db.execute(
        select(LoLMatchParticipant).order_by(LoLMatchParticipant.match_id)
    )
    participants = result.scalars().all()

    matches: dict[str, list] = {}
    for p in participants:
        matches.setdefault(p.match_id, []).append(p)

    ban_result = await db.execute(
        select(LoLDraft).where(LoLDraft.action_type == "ban")
    )
    bans_data = ban_result.scalars().all()
    match_bans: dict[str, list[str]] = {}
    for b in bans_data:
        match_bans.setdefault(b.match_id, []).append(b.champion)

    features_list = []
    targets_list = []

    for match_id, parts in matches.items():
        blue_parts = [p for p in parts if p.team_id_game == 100]
        red_parts = [p for p in parts if p.team_id_game == 200]
        bans = match_bans.get(match_id, [])

        blue_champs = [p.champion for p in blue_parts]
        red_champs = [p.champion for p in red_parts]
        all_picks = blue_champs + red_champs

        for step in range(len(all_picks)):
            target_champ = all_picks[step]
            if target_champ not in champion_encoder:
                continue

            feature_vec = np.zeros(n_champs * 3, dtype=np.float32)

            for c in blue_champs[:min(step, len(blue_champs))]:
                idx = champion_encoder.get(c)
                if idx is not None:
                    feature_vec[idx] = 1.0

            already_picked_blue = min(step, len(blue_champs))
            red_so_far = max(0, step - already_picked_blue)
            for c in red_champs[:red_so_far]:
                idx = champion_encoder.get(c)
                if idx is not None:
                    feature_vec[n_champs + idx] = 1.0

            for c in bans:
                idx = champion_encoder.get(c)
                if idx is not None:
                    feature_vec[2 * n_champs + idx] = 1.0

            features_list.append(feature_vec)
            targets_list.append(champion_encoder[target_champ])

    X = np.array(features_list, dtype=np.float32) if features_list else np.array([])
    y = np.array(targets_list, dtype=np.int32) if targets_list else np.array([])
    return X, y, champion_encoder


async def extract_lol_winrate_features(db: AsyncSession) -> tuple[np.ndarray, np.ndarray, dict]:
    """
    Extract feature vectors for win-rate prediction.
    Each sample: one full match composition.
    Features: one-hot of blue team (5 champs) + one-hot of red team (5 champs).
    Target: 1 if blue wins, 0 otherwise.
    """
    champion_encoder = await build_champion_encoder(db)
    n_champs = len(champion_encoder)

    if n_champs == 0:
        return np.array([]), np.array([]), champion_encoder

    result = await db.execute(
        select(LoLMatchParticipant).order_by(LoLMatchParticipant.match_id)
    )
    participants = result.scalars().all()

    matches: dict[str, list] = {}
    for p in participants:
        matches.setdefault(p.match_id, []).append(p)

    features_list = []
    targets_list = []

    for match_id, parts in matches.items():
        if len(parts) != 10:
            continue

        feature_vec = np.zeros(n_champs * 2, dtype=np.float32)
        blue_win = False

        for p in parts:
            idx = champion_encoder.get(p.champion)
            if idx is None:
                continue
            if p.team_id_game == 100:
                feature_vec[idx] = 1.0
                if p.win:
                    blue_win = True
            else:
                feature_vec[n_champs + idx] = 1.0

        features_list.append(feature_vec)
        targets_list.append(1 if blue_win else 0)

    X = np.array(features_list, dtype=np.float32) if features_list else np.array([])
    y = np.array(targets_list, dtype=np.int32) if targets_list else np.array([])
    return X, y, champion_encoder


async def extract_lol_build_data(db: AsyncSession) -> pd.DataFrame:
    """
    Extract build data for the build recommender.
    Returns DataFrame with champion, role, items, runes, win columns.
    """
    result = await db.execute(
        select(LoLMatchParticipant, LoLBuild)
        .join(LoLBuild, LoLBuild.participant_id == LoLMatchParticipant.id)
    )
    rows = result.all()

    records = []
    for participant, build in rows:
        records.append({
            "champion": participant.champion,
            "role": participant.role,
            "items": build.items_json,
            "runes": build.runes_json,
            "summoner_spells": build.summoner_spells,
            "win": participant.win,
            "kills": participant.kills,
            "deaths": participant.deaths,
            "assists": participant.assists,
        })

    return pd.DataFrame(records) if records else pd.DataFrame()


async def extract_val_composition_features(
    db: AsyncSession,
) -> tuple[np.ndarray, np.ndarray, dict, dict]:
    """
    Extract feature vectors for Valorant composition prediction.
    Features: one-hot of ally agents + one-hot of enemy agents + map encoding.
    Target: agent index.
    """
    agent_encoder = await build_agent_encoder(db)
    n_agents = len(agent_encoder)

    if n_agents == 0:
        return np.array([]), np.array([]), agent_encoder, {}

    result = await db.execute(
        select(ValMatchParticipant, ValMatch.map_name)
        .join(ValMatch, ValMatch.match_id == ValMatchParticipant.match_id)
        .order_by(ValMatchParticipant.match_id)
    )
    rows = result.all()

    matches: dict[str, dict] = {}
    for participant, map_name in rows:
        mid = participant.match_id
        if mid not in matches:
            matches[mid] = {"map": map_name, "blue": [], "red": []}
        if participant.team_id_game == "Blue":
            matches[mid]["blue"].append(participant.agent)
        else:
            matches[mid]["red"].append(participant.agent)

    map_names = list({m["map"] for m in matches.values()})
    map_encoder = {name: idx for idx, name in enumerate(map_names)}
    n_maps = max(len(map_encoder), 1)

    features_list = []
    targets_list = []

    for match_id, mdata in matches.items():
        blue_agents = mdata["blue"]
        red_agents = mdata["red"]

        for side_agents, opp_agents in [(blue_agents, red_agents), (red_agents, blue_agents)]:
            for step in range(len(side_agents)):
                target_agent = side_agents[step]
                if target_agent not in agent_encoder:
                    continue

                feature_vec = np.zeros(n_agents * 2 + n_maps, dtype=np.float32)

                for a in side_agents[:step]:
                    idx = agent_encoder.get(a)
                    if idx is not None:
                        feature_vec[idx] = 1.0

                for a in opp_agents[:min(step + 1, len(opp_agents))]:
                    idx = agent_encoder.get(a)
                    if idx is not None:
                        feature_vec[n_agents + idx] = 1.0

                map_idx = map_encoder.get(mdata["map"], 0)
                feature_vec[2 * n_agents + map_idx] = 1.0

                features_list.append(feature_vec)
                targets_list.append(agent_encoder[target_agent])

    X = np.array(features_list, dtype=np.float32) if features_list else np.array([])
    y = np.array(targets_list, dtype=np.int32) if targets_list else np.array([])
    return X, y, agent_encoder, map_encoder
