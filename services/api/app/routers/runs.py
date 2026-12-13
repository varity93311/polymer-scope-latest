from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import delete, select

from app.core.config import settings
from app.deps import SessionDep
from app.models import AnalysisRun, Artifact, Dataset
from app.schemas import ArtifactRead, RunCreate, RunDetail, RunRead
from app.services.common import encode_json, make_id, record_audit
from app.services.execution import execute_run_task
from app.services.serializers import artifact_read, run_read

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("", response_model=list[RunRead])
async def list_runs(session: SessionDep) -> list[RunRead]:
    rows = await session.scalars(select(AnalysisRun).order_by(AnalysisRun.created_at.desc()))
    return [run_read(item) for item in rows]


@router.post("", response_model=RunRead, status_code=status.HTTP_201_CREATED)
async def create_run(payload: RunCreate, session: SessionDep) -> RunRead:
    dataset = await session.scalar(
        select(Dataset).where(
            (Dataset.sample == payload.dataset) | (Dataset.id == payload.dataset)
        )
    )
    if dataset is None:
        raise HTTPException(status_code=422, detail="Dataset not found")

    config = dict(payload.config)
    if payload.pipeline_id:
        config["pipeline_id"] = payload.pipeline_id
    run = AnalysisRun(
        id=make_id("RUN"),
        name=payload.name,
        dataset=dataset.sample,
        model=payload.model,
        owner=payload.owner,
        status="queued",
        progress=0,
        config_json=encode_json(config),
    )
    session.add(run)
    await record_audit(
        session,
        entity_type="run",
        entity_id=run.id,
        action="run.created",
        actor=run.owner,
        detail={"dataset": run.dataset, "model": run.model, "config": config},
    )
    await session.commit()
    await session.refresh(run)
    return run_read(run)


@router.get("/{run_id}", response_model=RunDetail)
async def get_run(run_id: str, session: SessionDep) -> RunDetail:
    run = await session.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    artifacts = list(
        await session.scalars(
            select(Artifact).where(Artifact.run_id == run_id).order_by(Artifact.created_at)
        )
    )
    base = run_read(run).model_dump()
    return RunDetail(**base, artifacts=[artifact_read(item) for item in artifacts])


@router.get("/{run_id}/artifacts", response_model=list[ArtifactRead])
async def list_run_artifacts(run_id: str, session: SessionDep) -> list[ArtifactRead]:
    run = await session.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    rows = await session.scalars(
        select(Artifact).where(Artifact.run_id == run_id).order_by(Artifact.created_at)
    )
    return [artifact_read(item) for item in rows]


@router.get("/{run_id}/artifacts/{artifact_id}/download")
async def download_run_artifact(
    run_id: str,
    artifact_id: str,
    session: SessionDep,
) -> FileResponse:
    artifact = await session.get(Artifact, artifact_id)
    if artifact is None or artifact.run_id != run_id:
        raise HTTPException(status_code=404, detail="Artifact not found")

    try:
        path = Path(artifact.uri).resolve(strict=True)
        path.relative_to(settings.storage_dir.resolve())
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail="Artifact file is unavailable") from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Artifact file is unavailable")
    return FileResponse(path, filename=artifact.name)


@router.post("/{run_id}/execute", response_model=RunRead)
async def execute_run(
    run_id: str,
    background_tasks: BackgroundTasks,
    session: SessionDep,
) -> RunRead:
    run = await session.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status == "running":
        raise HTTPException(status_code=409, detail="Run is already executing")
    if run.status == "completed":
        raise HTTPException(status_code=409, detail="Completed run must be retried explicitly")

    run.status = "queued"
    run.progress = 1
    run.elapsed = "00:00"
    await record_audit(
        session,
        entity_type="run",
        entity_id=run.id,
        action="run.queued",
        actor=run.owner,
    )
    await session.commit()
    background_tasks.add_task(execute_run_task, run.id)
    return run_read(run)


@router.post("/{run_id}/retry", response_model=RunRead)
async def retry_run(
    run_id: str,
    background_tasks: BackgroundTasks,
    session: SessionDep,
) -> RunRead:
    run = await session.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status == "running":
        raise HTTPException(status_code=409, detail="Cancel the running task before retrying")

    await session.execute(delete(Artifact).where(Artifact.run_id == run.id))
    run.status = "queued"
    run.progress = 1
    run.elapsed = "00:00"
    await record_audit(
        session,
        entity_type="run",
        entity_id=run.id,
        action="run.retried",
        actor=run.owner,
    )
    await session.commit()
    background_tasks.add_task(execute_run_task, run.id)
    return run_read(run)


@router.post("/{run_id}/cancel", response_model=RunRead)
async def cancel_run(run_id: str, session: SessionDep) -> RunRead:
    run = await session.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status in {"completed", "failed", "cancelled"}:
        raise HTTPException(status_code=409, detail="Run is not active")

    run.status = "cancelled"
    run.progress = min(run.progress, 99)
    run.elapsed = "cancelled"
    await record_audit(
        session,
        entity_type="run",
        entity_id=run.id,
        action="run.cancelled",
        actor=run.owner,
    )
    await session.commit()
    return run_read(run)
