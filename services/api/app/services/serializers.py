from app.models import (
    AnalysisRun,
    AnnotationTask,
    Artifact,
    AuditEvent,
    Dataset,
    DecisionRecord,
    PipelineTemplate,
    RegisteredModel,
)
from app.schemas import (
    AnnotationTaskRead,
    ArtifactRead,
    AuditEventRead,
    DatasetRead,
    DecisionRead,
    ModelRead,
    PipelineRead,
    RunRead,
)
from app.services.common import decode_json


def dataset_read(item: Dataset) -> DatasetRead:
    return DatasetRead.model_validate(item)


def run_read(item: AnalysisRun) -> RunRead:
    return RunRead(
        id=item.id,
        name=item.name,
        model=item.model,
        dataset=item.dataset,
        status=item.status,  # type: ignore[arg-type]
        progress=item.progress,
        elapsed=item.elapsed,
        owner=item.owner,
        config=decode_json(item.config_json, {}),
        created_at=item.created_at,
    )


def artifact_read(item: Artifact) -> ArtifactRead:
    return ArtifactRead(
        id=item.id,
        run_id=item.run_id,
        type=item.type,
        name=item.name,
        uri=item.uri,
        checksum=item.checksum,
        schema_version=item.schema_version,
        content=decode_json(item.content_json, None),
        created_at=item.created_at,
    )


def model_read(item: RegisteredModel) -> ModelRead:
    return ModelRead(
        id=item.id,
        name=item.name,
        provider=item.provider,
        version=item.version,
        status=item.status,
        repository=item.repository,
        license=item.license,
        capability=item.capability,
        config=decode_json(item.config_json, {}),
        created_at=item.created_at,
    )


def pipeline_read(item: PipelineTemplate) -> PipelineRead:
    return PipelineRead(
        id=item.id,
        name=item.name,
        version=item.version,
        description=item.description,
        provider=item.provider,
        status=item.status,
        steps=decode_json(item.steps_json, []),
        checks=decode_json(item.checks_json, []),
        created_at=item.created_at,
    )


def annotation_read(item: AnnotationTask) -> AnnotationTaskRead:
    return AnnotationTaskRead(
        id=item.id,
        dataset_id=item.dataset_id,
        name=item.name,
        status=item.status,
        assignee=item.assignee,
        progress=item.progress,
        instructions=item.instructions,
        label_schema=decode_json(item.label_schema_json, []),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def decision_read(item: DecisionRecord) -> DecisionRead:
    return DecisionRead(
        id=item.id,
        title=item.title,
        description=item.description,
        confidence=item.confidence,
        impact=item.impact,
        status=item.status,
        evidence=decode_json(item.evidence_json, []),
        experiment=decode_json(item.experiment_json, {}),
        source_run_ids=decode_json(item.source_run_ids_json, []),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def audit_read(item: AuditEvent) -> AuditEventRead:
    return AuditEventRead(
        id=item.id,
        entity_type=item.entity_type,
        entity_id=item.entity_id,
        action=item.action,
        actor=item.actor,
        detail=decode_json(item.detail_json, {}),
        created_at=item.created_at,
    )
