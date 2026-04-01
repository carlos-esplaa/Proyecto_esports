from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.lol_data_service import LoLDataService
from app.schemas.lol import TeamOut, ChampionInfo, LoLMatchOut

router = APIRouter(prefix="/lol", tags=["league-of-legends"])


@router.get("/champions", response_model=list[ChampionInfo])
async def list_champions(db: AsyncSession = Depends(get_db)):
    service = LoLDataService(db)
    stats = await service.get_champion_stats()
    return [
        ChampionInfo(
            champion_id=s["champion_id"],
            name=s["champion"],
            win_rate=s["win_rate"],
            pick_rate=s["pick_rate"],
        )
        for s in stats
    ]


@router.get("/matches", response_model=list[LoLMatchOut])
async def list_matches(
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    service = LoLDataService(db)
    matches = await service.get_all_matches(limit=limit, offset=offset)
    return matches
