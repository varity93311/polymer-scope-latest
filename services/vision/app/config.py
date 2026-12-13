from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]
SAM2_SOURCE = ROOT / "third_party" / "sam2"


class VisionSettings(BaseSettings):
    device: str = "cuda"
    sam2_checkpoint: Path = SAM2_SOURCE / "checkpoints" / "sam2.1_hiera_large.pt"
    sam2_model_config: str = "configs/sam2.1/sam2.1_hiera_l.yaml"
    points_per_side: int = 16
    pred_iou_threshold: float = 0.75
    stability_score_threshold: float = 0.9
    max_archive_bytes: int = 512 * 1024 * 1024
    max_frames: int = 48
    worker_token: str | None = None

    model_config = SettingsConfigDict(
        env_prefix="POLYMER_SCOPE_",
        env_file=".env",
        extra="ignore",
    )


@lru_cache
def get_settings() -> VisionSettings:
    return VisionSettings()


settings = get_settings()
