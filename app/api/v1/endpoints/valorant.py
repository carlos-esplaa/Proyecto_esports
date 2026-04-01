from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.val_data_service import ValDataService
from app.schemas.valorant import AgentInfo, ValMatchOut

router = APIRouter(prefix="/val", tags=["valorant"])

AGENTS_METADATA: dict[str, dict] = {
    "Brimstone": {"role": "Controller"},
    "Viper": {"role": "Controller"},
    "Omen": {"role": "Controller"},
    "Astra": {"role": "Controller"},
    "Harbor": {"role": "Controller"},
    "Clove": {"role": "Controller"},
    "Jett": {"role": "Duelist"},
    "Phoenix": {"role": "Duelist"},
    "Raze": {"role": "Duelist"},
    "Reyna": {"role": "Duelist"},
    "Yoru": {"role": "Duelist"},
    "Neon": {"role": "Duelist"},
    "Iso": {"role": "Duelist"},
    "Waylay": {"role": "Duelist"},
    "Sova": {"role": "Initiator"},
    "Breach": {"role": "Initiator"},
    "Skye": {"role": "Initiator"},
    "KAY/O": {"role": "Initiator"},
    "Fade": {"role": "Initiator"},
    "Gekko": {"role": "Initiator"},
    "Tejo": {"role": "Initiator"},
    "Cypher": {"role": "Sentinel"},
    "Killjoy": {"role": "Sentinel"},
    "Sage": {"role": "Sentinel"},
    "Chamber": {"role": "Sentinel"},
    "Deadlock": {"role": "Sentinel"},
    "Vyse": {"role": "Sentinel"},
}

MAPS = [
    {"map_id": "ascent", "name": "Ascent"},
    {"map_id": "bind", "name": "Bind"},
    {"map_id": "haven", "name": "Haven"},
    {"map_id": "split", "name": "Split"},
    {"map_id": "icebox", "name": "Icebox"},
    {"map_id": "breeze", "name": "Breeze"},
    {"map_id": "fracture", "name": "Fracture"},
    {"map_id": "pearl", "name": "Pearl"},
    {"map_id": "lotus", "name": "Lotus"},
    {"map_id": "sunset", "name": "Sunset"},
    {"map_id": "abyss", "name": "Abyss"},
]


@router.get("/agents", response_model=list[AgentInfo])
async def list_agents(db: AsyncSession = Depends(get_db)):
    service = ValDataService(db)
    stats_list = await service.get_agent_stats()
    stats_map = {s["agent"]: s for s in stats_list}

    agents = []
    for name, meta in AGENTS_METADATA.items():
        s = stats_map.get(name, {})
        agents.append(
            AgentInfo(
                agent_id=name.lower().replace("/", ""),
                name=name,
                role=meta["role"],
                win_rate=s.get("win_rate"),
                pick_rate=s.get("pick_rate"),
            )
        )
    return agents


@router.get("/maps")
async def list_maps():
    return MAPS


@router.get("/matches", response_model=list[ValMatchOut])
async def list_matches(
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    service = ValDataService(db)
    matches = await service.get_all_matches(limit=limit, offset=offset)
    return matches
