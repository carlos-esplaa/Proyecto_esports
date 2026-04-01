from pydantic import BaseModel, Field


class DraftPredictionRequest(BaseModel):
    blue_picks: list[str] = Field(default_factory=list, description="Blue team champion names")
    red_picks: list[str] = Field(default_factory=list, description="Red team champion names")
    bans: list[str] = Field(default_factory=list, description="Banned champion names")
    team_side: str = Field(description="Which side is the user on: 'blue' or 'red'")
    pick_position: int = Field(
        default=0, description="Current pick position in the draft (0-indexed)"
    )


class ChampionRecommendation(BaseModel):
    champion: str
    confidence: float = Field(ge=0, le=1)
    expected_win_rate: float | None = None


class BuildRecommendation(BaseModel):
    items: list[str]
    runes: dict[str, list[str]] = Field(default_factory=dict)
    win_rate: float | None = None


class DraftPredictionResponse(BaseModel):
    recommended_champions: list[ChampionRecommendation]
    win_probability: float = Field(ge=0, le=1)
    recommended_build: BuildRecommendation | None = None


class WinPredictionRequest(BaseModel):
    blue_picks: list[str]
    red_picks: list[str]


class WinPredictionResponse(BaseModel):
    blue_win_probability: float = Field(ge=0, le=1)
    red_win_probability: float = Field(ge=0, le=1)


class ValCompositionRequest(BaseModel):
    map_name: str
    ally_agents: list[str] = Field(default_factory=list)
    enemy_agents: list[str] = Field(default_factory=list)
    ally_side: str = Field(default="Blue", description="'Blue' or 'Red'")


class AgentRecommendation(BaseModel):
    agent: str
    confidence: float = Field(ge=0, le=1)
    expected_win_rate: float | None = None


class ValCompositionResponse(BaseModel):
    recommended_agents: list[AgentRecommendation]
    win_probability: float = Field(ge=0, le=1)
