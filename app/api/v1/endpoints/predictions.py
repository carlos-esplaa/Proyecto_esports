from fastapi import APIRouter, Depends, HTTPException

from app.schemas.predictions import (
    DraftPredictionRequest,
    DraftPredictionResponse,
    ChampionRecommendation,
    BuildRecommendation,
    WinPredictionRequest,
    WinPredictionResponse,
    ValCompositionRequest,
    ValCompositionResponse,
    AgentRecommendation,
)
from app.services.prediction_service import PredictionService
from app.api.deps import get_prediction_service

router = APIRouter(prefix="/predict", tags=["predictions"])


@router.post("/lol/draft", response_model=DraftPredictionResponse)
async def predict_lol_draft(
    request: DraftPredictionRequest,
    service: PredictionService = Depends(get_prediction_service),
):
    try:
        result = await service.predict_draft(
            blue_team_picks=request.blue_picks,
            red_team_picks=request.red_picks,
            bans=request.bans,
            team_side=request.team_side,
            pick_position=request.pick_position,
        )
        champions = [
            ChampionRecommendation(**c) for c in result["champions"]
        ]
        build = None
        if result.get("build"):
            build = BuildRecommendation(**result["build"])

        return DraftPredictionResponse(
            recommended_champions=champions,
            win_probability=result["win_probability"],
            recommended_build=build,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/lol/winrate", response_model=WinPredictionResponse)
async def predict_lol_winrate(
    request: WinPredictionRequest,
    service: PredictionService = Depends(get_prediction_service),
):
    try:
        result = await service.predict_winrate(
            blue_picks=request.blue_picks,
            red_picks=request.red_picks,
        )
        return WinPredictionResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/val/composition", response_model=ValCompositionResponse)
async def predict_val_composition(
    request: ValCompositionRequest,
    service: PredictionService = Depends(get_prediction_service),
):
    try:
        result = await service.predict_val_composition(
            map_name=request.map_name,
            ally_agents=request.ally_agents,
            enemy_agents=request.enemy_agents,
            ally_side=request.ally_side,
        )
        agents = [AgentRecommendation(**a) for a in result["recommended_agents"]]
        return ValCompositionResponse(
            recommended_agents=agents,
            win_probability=result["win_probability"],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
