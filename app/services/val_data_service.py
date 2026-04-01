from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.val_match import ValMatch, ValMatchParticipant
from app.models.player import Player


class ValDataService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def match_exists(self, match_id: str) -> bool:
        result = await self.db.execute(
            select(ValMatch.match_id).where(ValMatch.match_id == match_id)
        )
        return result.scalar_one_or_none() is not None

    async def save_match(self, match_data: dict) -> ValMatch | None:
        match_info = match_data.get("matchInfo", {})
        match_id = match_info.get("matchId", "")

        if await self.match_exists(match_id):
            return None

        ts = match_info.get("gameStartMillis", 0) / 1000
        teams = {
            t.get("teamId", ""): t
            for t in match_data.get("teams", [])
        }

        blue_rounds = 0
        red_rounds = 0
        for tid, team_data in teams.items():
            if tid == "Blue":
                blue_rounds = team_data.get("roundsWon", 0)
            else:
                red_rounds = team_data.get("roundsWon", 0)

        match = ValMatch(
            match_id=match_id,
            date=datetime.fromtimestamp(ts, tz=timezone.utc) if ts else None,
            map_name=match_info.get("mapId", ""),
            game_mode=match_info.get("gameMode", ""),
            rounds_played=match_info.get("roundsPlayed"),
            rounds_won_team_blue=blue_rounds,
            rounds_won_team_red=red_rounds,
        )
        self.db.add(match)

        winning_team = "Blue" if blue_rounds > red_rounds else "Red"

        for p in match_data.get("players", []):
            pstats = p.get("stats", {})
            team_id = p.get("teamId", "")

            participant = ValMatchParticipant(
                match_id=match_id,
                puuid=p.get("puuid", ""),
                team_id_game=team_id,
                agent=p.get("characterId", ""),
                win=team_id == winning_team,
                kills=pstats.get("kills", 0),
                deaths=pstats.get("deaths", 0),
                assists=pstats.get("assists", 0),
                average_combat_score=pstats.get("score", 0)
                / max(match_info.get("roundsPlayed", 1), 1),
                rounds_played=match_info.get("roundsPlayed", 0),
            )
            self.db.add(participant)

            existing_player = await self.db.execute(
                select(Player).where(Player.puuid == p.get("puuid", ""))
            )
            if existing_player.scalar_one_or_none() is None:
                player = Player(
                    puuid=p.get("puuid", ""),
                    riot_id=p.get("gameName", ""),
                    tag_line=p.get("tagLine", ""),
                    region="unknown",
                )
                self.db.add(player)

        await self.db.flush()
        return match

    async def get_all_matches(self, limit: int = 100, offset: int = 0) -> list[ValMatch]:
        result = await self.db.execute(
            select(ValMatch).order_by(ValMatch.date.desc()).limit(limit).offset(offset)
        )
        return list(result.scalars().all())

    async def get_agent_stats(self) -> list[dict]:
        result = await self.db.execute(select(ValMatchParticipant))
        participants = result.scalars().all()

        stats: dict[str, dict] = {}
        for p in participants:
            if p.agent not in stats:
                stats[p.agent] = {"wins": 0, "total": 0}
            stats[p.agent]["total"] += 1
            if p.win:
                stats[p.agent]["wins"] += 1

        total_matches = len(participants) / 10 if participants else 1
        return [
            {
                "agent": name,
                "win_rate": data["wins"] / data["total"] if data["total"] > 0 else 0,
                "pick_rate": data["total"] / total_matches if total_matches > 0 else 0,
            }
            for name, data in sorted(stats.items(), key=lambda x: x[1]["total"], reverse=True)
        ]
