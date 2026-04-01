from pydantic import BaseModel


class AgentInfo(BaseModel):
    agent_id: str
    name: str
    role: str
    win_rate: float | None = None
    pick_rate: float | None = None


class MapInfo(BaseModel):
    map_id: str
    name: str


class ValMatchOut(BaseModel):
    match_id: str
    date: str | None = None
    map_name: str | None = None
    rounds_played: int | None = None

    model_config = {"from_attributes": True}
