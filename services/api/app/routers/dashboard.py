from fastapi import APIRouter
from sqlalchemy import func, select

from app.deps import SessionDep
from app.models import (
    AnalysisRun,
    AnnotationTask,
    Artifact,
    AuditEvent,
    Dataset,
    DecisionRecord,
    RegisteredModel,
)
from app.schemas import DashboardRead
from app.services.serializers import audit_read, decision_read, run_read

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


async def _count(session: SessionDep, model: type[object]) -> int:
    value = await session.scalar(select(func.count()).select_from(model))
    return int(value or 0)


@router.get("", response_model=DashboardRead)
async def dashboard(session: SessionDep) -> DashboardRead:
    latest_runs = list(
        await session.scalars(select(AnalysisRun).order_by(AnalysisRun.created_at.desc()).limit(6))
    )
    latest_decisions = list(
        await session.scalars(
            select(DecisionRecord).order_by(DecisionRecord.updated_at.desc()).limit(6)
        )
    )
    recent_audit = list(
        await session.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(12))
    )
    datasets = await _count(session, Dataset)
    runs = await _count(session, AnalysisRun)
    completed_runs = int(
        await session.scalar(
            select(func.count()).select_from(AnalysisRun).where(AnalysisRun.status == "completed")
        )
        or 0
    )
    artifacts = await _count(session, Artifact)
    frames = int(await session.scalar(select(func.coalesce(func.sum(Dataset.frames), 0))) or 0)
    active_models = int(
        await session.scalar(
            select(func.count())
            .select_from(RegisteredModel)
            .where(
                RegisteredModel.status.in_(
                    ["available", "online", "adapter", "candidate", "production"]
                )
            )
        )
        or 0
    )
    pending_decisions = int(
        await session.scalar(
            select(func.count())
            .select_from(DecisionRecord)
            .where(DecisionRecord.status == "proposed")
        )
        or 0
    )
    annotations = await _count(session, AnnotationTask)
    traceability = 100.0 if runs == 0 else round(completed_runs / runs * 100, 1)

    return DashboardRead(
        datasets=datasets,
        frames=frames,
        runs=runs,
        completed_runs=completed_runs,
        active_models=active_models,
        pending_decisions=pending_decisions,
        artifacts=artifacts,
        annotation_tasks=annotations,
        traceability_ratio=traceability,
        latest_runs=[run_read(item) for item in latest_runs],
        latest_decisions=[decision_read(item) for item in latest_decisions],
        recent_audit=[audit_read(item) for item in recent_audit],
    )
