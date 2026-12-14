from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RunStatus = Literal["running", "queued", "completed", "failed", "cancelled"]


class DatasetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    sample: str
    material: str
    condition: str
    frames: int
    size: str
    status: str
    checksum: str | None = None
    notes: str | None = None
    updated_at: datetime


class RunCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    dataset: str = Field(min_length=1, max_length=120)
    model: str = Field(default="Classical Pore Analyzer", max_length=120)
    owner: str = Field(default="workspace", max_length=32)
    pipeline_id: str | None = Field(default=None, max_length=64)
    config: dict[str, object] = Field(default_factory=dict)


class RunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    model: str
    dataset: str
    status: RunStatus
    progress: int
    elapsed: str
    owner: str
    config: dict[str, object] = Field(default_factory=dict)
    created_at: datetime


class ArtifactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    run_id: str
    type: str
    name: str
    uri: str
    checksum: str | None = None
    schema_version: str
    content: dict[str, object] | None = None
    created_at: datetime


class RunDetail(RunRead):
    artifacts: list[ArtifactRead] = Field(default_factory=list)


class ModelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider: str = Field(min_length=1, max_length=80)
    version: str = Field(default="local", max_length=120)
    status: str = Field(default="available", max_length=32)
    repository: str = Field(default="", max_length=240)
    license: str = Field(default="unknown", max_length=80)
    capability: str = Field(default="segmentation", max_length=240)
    config: dict[str, object] = Field(default_factory=dict)


class ModelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    provider: str
    version: str
    status: str
    repository: str
    license: str
    capability: str
    config: dict[str, object] = Field(default_factory=dict)
    created_at: datetime


class ModelPromotionUpdate(BaseModel):
    status: Literal["candidate", "production", "archived"]
    note: str = Field(default="", max_length=2000)


class ExperimentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    material: str = Field(default="unknown", max_length=120)
    process: dict[str, float | str] = Field(default_factory=dict)
    structure: dict[str, float | str] = Field(default_factory=dict)
    properties: dict[str, float | str] = Field(default_factory=dict)
    source_dataset: str | None = Field(default=None, max_length=64)
    source_run: str | None = Field(default=None, max_length=64)
    quality_score: float = Field(default=1.0, ge=0, le=1)
    synthetic: bool = False


class ExperimentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    material: str
    process: dict[str, object] = Field(default_factory=dict)
    structure: dict[str, object] = Field(default_factory=dict)
    properties: dict[str, object] = Field(default_factory=dict)
    source_dataset: str | None = None
    source_run: str | None = None
    quality_score: float
    synthetic: bool
    created_at: datetime


class TrainingJobCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    features: list[str] = Field(default_factory=list, min_length=1, max_length=128)
    targets: list[str] = Field(default_factory=list, min_length=1, max_length=16)
    config: dict[str, object] = Field(default_factory=dict)


class TrainingJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    status: Literal["queued", "running", "completed", "failed"]
    progress: int
    elapsed: str
    features: list[str] = Field(default_factory=list)
    targets: list[str] = Field(default_factory=list)
    config: dict[str, object] = Field(default_factory=dict)
    metrics: dict[str, object] = Field(default_factory=dict)
    feature_importance: dict[str, float] = Field(default_factory=dict)
    model_id: str | None = None
    bundle_sha256: str | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class PredictionCreate(BaseModel):
    features: dict[str, object] = Field(min_length=1)


class PredictionRead(BaseModel):
    id: str
    model_id: str
    input: dict[str, object]
    result: dict[str, object]
    created_at: datetime


class PipelineCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    version: str = Field(default="1.0.0", max_length=40)
    description: str = Field(default="", max_length=2000)
    provider: str = Field(default="classical", max_length=80)
    status: str = Field(default="active", max_length=32)
    steps: list[dict[str, object]] = Field(default_factory=list)
    checks: list[str] = Field(default_factory=list)


class PipelineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    version: str
    description: str
    provider: str
    status: str
    steps: list[dict[str, object]] = Field(default_factory=list)
    checks: list[str] = Field(default_factory=list)
    created_at: datetime


class AnnotationTaskCreate(BaseModel):
    dataset_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=180)
    assignee: str = Field(default="unassigned", max_length=64)
    instructions: str = Field(default="", max_length=4000)
    label_schema: list[str] = Field(default_factory=lambda: ["pore", "bubble", "artifact"])
    status: Literal["open", "in_progress", "review", "completed"] = "open"
    progress: int = Field(default=0, ge=0, le=100)


class AnnotationTaskUpdate(BaseModel):
    status: Literal["open", "in_progress", "review", "completed"] | None = None
    assignee: str | None = Field(default=None, max_length=64)
    progress: int | None = Field(default=None, ge=0, le=100)
    instructions: str | None = Field(default=None, max_length=4000)


class AnnotationTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    name: str
    status: str
    assignee: str
    progress: int
    instructions: str
    label_schema: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class DecisionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=220)
    description: str = Field(default="", max_length=4000)
    confidence: float = Field(default=0.5, ge=0, le=1)
    impact: str = Field(default="", max_length=240)
    evidence: list[str] = Field(default_factory=list)
    experiment: dict[str, object] = Field(default_factory=dict)
    source_run_ids: list[str] = Field(default_factory=list)
    status: Literal["proposed", "accepted", "rejected", "archived"] = "proposed"


class DecisionUpdate(BaseModel):
    status: Literal["accepted", "rejected", "archived", "proposed"]
    note: str = Field(default="", max_length=2000)


class DecisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    confidence: float
    impact: str
    status: str
    evidence: list[str] = Field(default_factory=list)
    experiment: dict[str, object] = Field(default_factory=dict)
    source_run_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    entity_type: str
    entity_id: str
    action: str
    actor: str
    detail: dict[str, object] = Field(default_factory=dict)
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


class ExecutionProviderRead(BaseModel):
    id: str
    name: str
    status: Literal["available", "unconfigured", "unavailable"]
    capabilities: list[str]
    description: str


class CapabilityRead(BaseModel):
    gpu_available: bool
    docker_available: bool
    python_version: str
    integrations: list[IntegrationRead]
    execution_providers: list[ExecutionProviderRead]


class DashboardRead(BaseModel):
    datasets: int
    frames: int
    runs: int
    completed_runs: int
    active_models: int
    pending_decisions: int
    artifacts: int
    annotation_tasks: int
    traceability_ratio: float
    latest_runs: list[RunRead]
    latest_decisions: list[DecisionRead]
    recent_audit: list[AuditEventRead]
