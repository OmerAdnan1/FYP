"""Settings read from environment variables, or from the repo's .env file in development."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://quorum:quorum@localhost:5432/quorum"
    qdrant_url: str = "http://localhost:6333"
    use_fakes: bool = True  # true = stub Memory, checker and model calls (no paid calls)
    web_origin: str = "http://localhost:3000"  # the only origin allowed by CORS


@lru_cache
def get_settings() -> Settings:
    return Settings()
