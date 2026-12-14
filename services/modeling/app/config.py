from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelingSettings(BaseSettings):
    max_records: int = 10_000
    max_features: int = 128
    max_targets: int = 16
    max_bundle_bytes: int = 256 * 1024 * 1024
    worker_token: str | None = None

    model_config = SettingsConfigDict(
        env_prefix="POLYMER_SCOPE_",
        env_file=".env",
        extra="ignore",
    )


@lru_cache
def get_settings() -> ModelingSettings:
    return ModelingSettings()


settings = get_settings()
