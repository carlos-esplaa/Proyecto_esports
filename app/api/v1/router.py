from fastapi import APIRouter

from app.api.v1.endpoints import lol, valorant, predictions, pipeline

api_router = APIRouter()
api_router.include_router(lol.router)
api_router.include_router(valorant.router)
api_router.include_router(predictions.router)
api_router.include_router(pipeline.router)
