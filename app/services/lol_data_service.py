import json
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lol_match import LoLMatch, LoLMatchParticipant, LoLDraft, LoLBuild
from app.models.player import Player


class LoLDataService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def match_exists(self, match_id: str) -> bool:
        result = await self.db.execute(
            select(LoLMatch.match_id).where(LoLMatch.match_id == match_id)
        )
        return result.scalar_one_or_none() is not None

    async def save_match(self, match_data: dict) -> LoLMatch | None:
        info = match_data.get("info", {})
        metadata = match_data.get("metadata", {})
        match_id = metadata.get("matchId", "")

        if await self.match_exists(match_id):
            return None

        ts = info.get("gameCreation", 0) / 1000
        match = LoLMatch(
            match_id=match_id,
            date=datetime.fromtimestamp(ts, tz=timezone.utc) if ts else None,
            patch=info.get("gameVersion", ""),
            game_mode=info.get("gameMode", ""),
            queue_id=info.get("queueId"),
            duration_seconds=info.get("gameDuration"),
        )
        self.db.add(match)

        ban_order = 0
        for team_data in info.get("teams", []):
            team_id_game = team_data.get("teamId", 0)
            for ban_info in team_data.get("bans", []):
                champion_id = ban_info.get("championId", -1)
                if champion_id > 0:
                    draft = LoLDraft(
                        match_id=match_id,
                        team_id_game=team_id_game,
                        pick_order=ban_order,
                        champion=str(champion_id),
                        champion_id=champion_id,
                        action_type="ban",
                    )
                    self.db.add(draft)
                    ban_order += 1

        pick_order = 0
        for p in info.get("participants", []):
            participant = LoLMatchParticipant(
                match_id=match_id,
                puuid=p.get("puuid", ""),
                team_id_game=p.get("teamId", 0),
                champion=p.get("championName", ""),
                champion_id=p.get("championId", 0),
                role=p.get("teamPosition", ""),
                lane=p.get("lane", ""),
                win=p.get("win", False),
                kills=p.get("kills", 0),
                deaths=p.get("deaths", 0),
                assists=p.get("assists", 0),
                gold_earned=p.get("goldEarned", 0),
                total_damage_dealt=p.get("totalDamageDealtToChampions", 0),
                vision_score=p.get("visionScore", 0),
            )
            self.db.add(participant)
            await self.db.flush()

            items = [p.get(f"item{i}", 0) for i in range(7)]
            perks = p.get("perks", {})
            build = LoLBuild(
                participant_id=participant.id,
                items_json=json.dumps(items),
                runes_json=json.dumps(perks),
                summoner_spells=f"{p.get('summoner1Id', 0)},{p.get('summoner2Id', 0)}",
            )
            self.db.add(build)

            draft_pick = LoLDraft(
                match_id=match_id,
                team_id_game=p.get("teamId", 0),
                pick_order=ban_order + pick_order,
                champion=p.get("championName", ""),
                champion_id=p.get("championId", 0),
                action_type="pick",
            )
            self.db.add(draft_pick)
            pick_order += 1

            existing_player = await self.db.execute(
                select(Player).where(Player.puuid == p.get("puuid", ""))
            )
            if existing_player.scalar_one_or_none() is None:
                player = Player(
                    puuid=p.get("puuid", ""),
                    riot_id=p.get("riotIdGameName", p.get("summonerName", "")),
                    tag_line=p.get("riotIdTagline", ""),
                    region="unknown",
                )
                self.db.add(player)

        await self.db.flush()
        return match

    async def get_all_matches(self, limit: int = 100, offset: int = 0) -> list[LoLMatch]:
        result = await self.db.execute(
            select(LoLMatch).order_by(LoLMatch.date.desc()).limit(limit).offset(offset)
        )
        return list(result.scalars().all())

    async def get_champion_stats(self) -> list[dict]:
        result = await self.db.execute(select(LoLMatchParticipant))
        participants = result.scalars().all()

        stats: dict[str, dict] = {}
        for p in participants:
            if p.champion not in stats:
                stats[p.champion] = {"wins": 0, "total": 0, "champion_id": p.champion_id}
            stats[p.champion]["total"] += 1
            if p.win:
                stats[p.champion]["wins"] += 1

        total_matches = len(participants) / 10 if participants else 1
        return [
            {
                "champion": name,
                "champion_id": data["champion_id"],
                "win_rate": data["wins"] / data["total"] if data["total"] > 0 else 0,
                "pick_rate": data["total"] / total_matches if total_matches > 0 else 0,
            }
            for name, data in sorted(stats.items(), key=lambda x: x[1]["total"], reverse=True)
        ]
