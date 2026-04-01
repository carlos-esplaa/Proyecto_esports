from pydantic import BaseModel


class TeamOut(BaseModel):
    team_id: str
    name: str
    region: str | None = None
    league: str | None = None

    model_config = {"from_attributes": True}


class PlayerOut(BaseModel):
    puuid: str
    riot_id: str
    tag_line: str | None = None
    team_id: str | None = None
    role: str | None = None
    region: str

    model_config = {"from_attributes": True}


class ChampionInfo(BaseModel):
    champion_id: int
    name: str
    win_rate: float | None = None
    pick_rate: float | None = None


class LoLMatchOut(BaseModel):
    match_id: str
    date: str | None = None
    patch: str | None = None
    duration_seconds: int | None = None

    model_config = {"from_attributes": True}
