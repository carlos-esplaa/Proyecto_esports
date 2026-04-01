from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    riot_api_key: str = ""

    database_url: str = "sqlite+aiosqlite:///./esports.db"

    ml_models_path: str = "app/ml/models"

    riot_requests_per_second: int = 20
    riot_requests_per_2min: int = 100

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
