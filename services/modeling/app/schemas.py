from typing import Any

from pydantic import BaseModel, Field


class TrainingConfig(BaseModel):
    minimum_records: int = Field(default=12, ge=6, le=10_000)
    n_splits: int = Field(default=5, ge=2, le=10)
    repeats: int = Field(default=2, ge=1, le=10)
    random_seed: int = Field(default=20261214, ge=0)
    n_estimators: int = Field(default=240, ge=40, le=2000)
    learning_rate: float = Field(default=0.04, gt=0, le=1)
    num_leaves: int = Field(default=7, ge=3, le=255)


class TrainingRequest(BaseModel):
    records: list[dict[str, Any]]
    features: list[str] = Field(min_length=1)
    targets: list[str] = Field(min_length=1)
    config: TrainingConfig = Field(default_factory=TrainingConfig)


class PredictionRequest(BaseModel):
    features: dict[str, Any]


class TargetPrediction(BaseModel):
    mean: float
    p10: float
    p90: float
    conformal_low: float
    conformal_high: float
    uncertainty: float


class PredictionResponse(BaseModel):
    schema_version: str
    predictions: dict[str, TargetPrediction]
    warnings: list[str] = Field(default_factory=list)
