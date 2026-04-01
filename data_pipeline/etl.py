"""
Main ETL orchestrator. Can be run as a script:
    python -m data_pipeline.etl --game lol --players 50 --matches 10
"""
import argparse
import asyncio
import logging
import sys

from app.config import settings
from app.db.session import AsyncSessionLocal
from app.services.riot_api import RiotAPIClient
from data_pipeline.collectors.lol_collector import LoLCollector
from data_pipeline.collectors.val_collector import ValCollector

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def run_lol_collection(
    max_players: int = 50,
    matches_per_player: int = 10,
    platform: str = "euw1",
    region: str = "europe",
):
    if not settings.riot_api_key:
        logger.error("RIOT_API_KEY not set. Add it to your .env file.")
        return

    riot_client = RiotAPIClient(
        api_key=settings.riot_api_key,
        requests_per_second=settings.riot_requests_per_second,
        requests_per_2min=settings.riot_requests_per_2min,
    )

    async with AsyncSessionLocal() as db:
        collector = LoLCollector(riot_client, db, platform, region)
        result = await collector.run(max_players, matches_per_player)
        logger.info(f"LoL ETL result: {result}")

    await riot_client.close()


async def run_val_collection(
    puuids: list[str],
    region: str = "europe",
):
    if not settings.riot_api_key:
        logger.error("RIOT_API_KEY not set. Add it to your .env file.")
        return

    riot_client = RiotAPIClient(
        api_key=settings.riot_api_key,
        requests_per_second=settings.riot_requests_per_second,
        requests_per_2min=settings.riot_requests_per_2min,
    )

    async with AsyncSessionLocal() as db:
        collector = ValCollector(riot_client, db, region)
        result = await collector.run(puuids)
        logger.info(f"Valorant ETL result: {result}")

    await riot_client.close()


def main():
    parser = argparse.ArgumentParser(description="Esports Data ETL Pipeline")
    parser.add_argument(
        "--game",
        choices=["lol", "val", "all"],
        default="lol",
        help="Which game to collect data for",
    )
    parser.add_argument(
        "--players", type=int, default=50, help="Max number of players to collect"
    )
    parser.add_argument(
        "--matches", type=int, default=10, help="Matches per player"
    )
    parser.add_argument(
        "--platform", default="euw1", help="Platform (euw1, na1, kr, etc.)"
    )
    parser.add_argument(
        "--region", default="europe", help="Region (europe, americas, asia)"
    )

    args = parser.parse_args()

    if args.game in ("lol", "all"):
        asyncio.run(
            run_lol_collection(
                max_players=args.players,
                matches_per_player=args.matches,
                platform=args.platform,
                region=args.region,
            )
        )

    if args.game in ("val", "all"):
        logger.info(
            "Valorant collection requires PUUIDs. "
            "Use the API to look up players first."
        )


if __name__ == "__main__":
    main()
