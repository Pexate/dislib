from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Crust Punk Recommender API"
    database_url: str = (
        "postgresql+asyncpg://dislib:dislib@localhost:5432/dislib"
    )
    audio_dir: Path = Path("data/audio")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
