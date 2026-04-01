from functools import lru_cache
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.riot_api import RiotAPIClient
from app.services.prediction_service import PredictionService
from app.config import settings


@lru_cache
def get_riot_client() -> RiotAPIClient:
    return RiotAPIClient(
        api_key=settings.riot_api_key,
        requests_per_second=settings.riot_requests_per_second,
        requests_per_2min=settings.riot_requests_per_2min,
    )


@lru_cache
def get_prediction_service() -> PredictionService:
    return PredictionService()
