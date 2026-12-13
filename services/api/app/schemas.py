from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DatasetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    sample: str
    material: str
    condition: str
    frames: int
    size: str
    status: str
    updated_at: datetime


class RunCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    dataset: str = Field(min_length=1, max_length=120)
    model: str = Field(default="SAM 2.1 Hiera-L", max_length=120)
    owner: str = Field(default="ZL", max_length=32)
    config: dict[str, object] = Field(default_factory=dict)


class RunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    model: str
    dataset: str
    status: Literal["running", "queued", "completed", "failed"]
    progress: int
    elapsed: str
    owner: str
    created_at: datetime


class HealthRead(BaseModel):
    status: Literal["ok"]
    service: str
    environment: str
    version: str


class IntegrationRead(BaseModel):
    id: str
    name: str
    category: str
    status: Literal["online", "adapter", "offline", "planned"]
    version: str | None = None
    repository: str


class CapabilityRead(BaseModel):
    gpu_available: bool
    docker_available: bool
    python_version: str
    integrations: list[IntegrationRead]
