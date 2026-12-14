from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "PolymerScope API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite+aiosqlite:///./data/polymerscope.db"
    storage_dir: Path = Path("./data/storage")
    remote_sam2_url: str | None = None
    remote_sam2_token: str | None = None
    remote_sam2_timeout_seconds: float = 600.0
    remote_sam2_max_archive_bytes: int = 536_870_912
    modeling_service_url: str | None = None
    modeling_service_token: str | None = None
    modeling_timeout_seconds: float = 600.0
    modeling_max_bundle_bytes: int = 268_435_456
    execution_poll_seconds: float = 0.35
    cors_origins: list[str] = [
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="POLYMER_SCOPE_",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
