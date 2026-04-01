"""
Scheduler for periodic data collection using APScheduler.
Can be run as a background process alongside the API.
"""
import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from data_pipeline.etl import run_lol_collection

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def scheduled_lol_collection():
    logger.info("Running scheduled LoL data collection...")
    await run_lol_collection(max_players=50, matches_per_player=10)


def start_scheduler():
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        scheduled_lol_collection,
        "interval",
        hours=6,
        id="lol_collection",
        name="LoL Data Collection",
    )
    scheduler.start()
    logger.info("Scheduler started. LoL collection every 6 hours.")

    try:
        asyncio.get_event_loop().run_forever()
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logger.info("Scheduler shut down.")


if __name__ == "__main__":
    start_scheduler()
