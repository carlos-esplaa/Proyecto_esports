import asyncio
from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.api.deps import get_riot_client
from app.services.riot_api import RiotAPIClient
from data_pipeline.collectors.lol_collector import LoLCollector
from data_pipeline.collectors.val_collector import ValCollector

router = APIRouter(prefix="/pipeline", tags=["pipeline"])

_pipeline_status: dict = {"lol": "idle", "val": "idle", "last_result": None}


async def _run_lol_background(
    riot_client: RiotAPIClient, db: AsyncSession, max_players: int, matches_per_player: int
):
    _pipeline_status["lol"] = "running"
    try:
        collector = LoLCollector(riot_client, db)
        result = await collector.run(max_players, matches_per_player)
        _pipeline_status["last_result"] = result
    except Exception as e:
        _pipeline_status["last_result"] = {"error": str(e)}
    finally:
        _pipeline_status["lol"] = "idle"


@router.post("/collect/lol")
async def trigger_lol_collection(
    background_tasks: BackgroundTasks,
    max_players: int = 50,
    matches_per_player: int = 10,
    db: AsyncSession = Depends(get_db),
    riot_client: RiotAPIClient = Depends(get_riot_client),
):
    if _pipeline_status["lol"] == "running":
        return {"status": "already_running"}

    background_tasks.add_task(
        _run_lol_background, riot_client, db, max_players, matches_per_player
    )
    return {"status": "started", "max_players": max_players}


@router.post("/collect/val")
async def trigger_val_collection(
    background_tasks: BackgroundTasks,
    puuids: list[str] = [],
    db: AsyncSession = Depends(get_db),
    riot_client: RiotAPIClient = Depends(get_riot_client),
):
    if _pipeline_status["val"] == "running":
        return {"status": "already_running"}

    if not puuids:
        return {"status": "error", "message": "No PUUIDs provided"}

    async def run_val():
        _pipeline_status["val"] = "running"
        try:
            collector = ValCollector(riot_client, db)
            result = await collector.run(puuids)
            _pipeline_status["last_result"] = result
        except Exception as e:
            _pipeline_status["last_result"] = {"error": str(e)}
        finally:
            _pipeline_status["val"] = "idle"

    background_tasks.add_task(run_val)
    return {"status": "started", "puuids_count": len(puuids)}


@router.get("/status")
async def get_pipeline_status():
    return _pipeline_status
