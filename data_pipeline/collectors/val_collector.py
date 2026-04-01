"""
Collector for Valorant match data.
Note: Valorant API match access is more restricted than LoL.
Development keys only have access to the user's own matches.
This collector provides the framework for when production access is granted.
"""
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.riot_api import RiotAPIClient
from app.services.val_data_service import ValDataService

logger = logging.getLogger(__name__)


class ValCollector:
    def __init__(
        self,
        riot_client: RiotAPIClient,
        db: AsyncSession,
        region: str = "europe",
    ):
        self.riot = riot_client
        self.db = db
        self.region = region
        self.data_service = ValDataService(db)

    async def collect_matches_for_puuid(self, puuid: str) -> int:
        saved = 0
        try:
            match_list = await self.riot.get_val_match_ids_by_puuid(
                self.region, puuid
            )
            match_ids = [
                h.get("matchId", "")
                for h in match_list.get("history", [])
            ]
        except Exception as e:
            logger.warning(f"Failed to get Valorant match list for {puuid}: {e}")
            return 0

        for match_id in match_ids:
            if not match_id or await self.data_service.match_exists(match_id):
                continue
            try:
                match_data = await self.riot.get_val_match_detail(
                    self.region, match_id
                )
                result = await self.data_service.save_match(match_data)
                if result:
                    saved += 1
            except Exception as e:
                logger.warning(f"Failed to fetch/save Valorant match {match_id}: {e}")

        return saved

    async def run(self, puuids: list[str]) -> dict:
        logger.info(f"Starting Valorant collection for {len(puuids)} players")
        total_saved = 0

        for i, puuid in enumerate(puuids):
            saved = await self.collect_matches_for_puuid(puuid)
            total_saved += saved
            if saved > 0:
                await self.db.commit()
            if (i + 1) % 10 == 0:
                logger.info(
                    f"Progress: {i + 1}/{len(puuids)} players, "
                    f"{total_saved} matches saved"
                )

        await self.db.commit()
        logger.info(f"Valorant collection complete: {total_saved} new matches saved")
        return {"players_processed": len(puuids), "matches_saved": total_saved}
