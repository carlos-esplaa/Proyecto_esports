"""
Collector for League of Legends match data from high-ELO SoloQ (Master+).
Strategy: get Challenger/Grandmaster/Master league → extract summoner PUUIDs →
fetch match history for each → fetch match details → store.
"""
import asyncio
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.riot_api import RiotAPIClient
from app.services.lol_data_service import LoLDataService

logger = logging.getLogger(__name__)


class LoLCollector:
    QUEUE_RANKED_SOLO = 420

    def __init__(
        self,
        riot_client: RiotAPIClient,
        db: AsyncSession,
        platform: str = "euw1",
        region: str = "europe",
    ):
        self.riot = riot_client
        self.db = db
        self.platform = platform
        self.region = region
        self.data_service = LoLDataService(db)

    async def collect_high_elo_puuids(self, max_players: int = 200) -> list[str]:
        puuids: list[str] = []

        for tier_fn in [
            self.riot.get_challenger_league,
            self.riot.get_grandmaster_league,
            self.riot.get_master_league,
        ]:
            if len(puuids) >= max_players:
                break
            try:
                data = await tier_fn(self.platform)
                entries = data.get("entries", [])
                entries.sort(key=lambda e: e.get("leaguePoints", 0), reverse=True)
                for entry in entries:
                    if len(puuids) >= max_players:
                        break
                    summoner_id = entry.get("summonerId", "")
                    if summoner_id:
                        try:
                            summoner = await self.riot.get_summoner_by_id(
                                self.platform, summoner_id
                            )
                            puuid = summoner.get("puuid", "")
                            if puuid and puuid not in puuids:
                                puuids.append(puuid)
                        except Exception as e:
                            logger.warning(f"Failed to get summoner {summoner_id}: {e}")
            except Exception as e:
                logger.warning(f"Failed to get league data: {e}")

        logger.info(f"Collected {len(puuids)} high-ELO PUUIDs from {self.platform}")
        return puuids

    async def collect_matches_for_puuid(
        self, puuid: str, count: int = 20
    ) -> int:
        saved = 0
        try:
            match_ids = await self.riot.get_match_ids_by_puuid(
                region=self.region,
                puuid=puuid,
                count=count,
                queue=self.QUEUE_RANKED_SOLO,
            )
        except Exception as e:
            logger.warning(f"Failed to get match IDs for {puuid}: {e}")
            return 0

        for match_id in match_ids:
            if await self.data_service.match_exists(match_id):
                continue
            try:
                match_data = await self.riot.get_match_detail(self.region, match_id)
                result = await self.data_service.save_match(match_data)
                if result:
                    saved += 1
            except Exception as e:
                logger.warning(f"Failed to fetch/save match {match_id}: {e}")

        return saved

    async def run(
        self,
        max_players: int = 200,
        matches_per_player: int = 20,
    ) -> dict:
        logger.info(
            f"Starting LoL collection: {max_players} players, "
            f"{matches_per_player} matches each"
        )

        puuids = await self.collect_high_elo_puuids(max_players)
        total_saved = 0

        for i, puuid in enumerate(puuids):
            saved = await self.collect_matches_for_puuid(puuid, matches_per_player)
            total_saved += saved
            if saved > 0:
                await self.db.commit()
            if (i + 1) % 10 == 0:
                logger.info(
                    f"Progress: {i + 1}/{len(puuids)} players, "
                    f"{total_saved} matches saved"
                )

        await self.db.commit()
        logger.info(f"LoL collection complete: {total_saved} new matches saved")
        return {"players_processed": len(puuids), "matches_saved": total_saved}
