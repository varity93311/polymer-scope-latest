from __future__ import annotations

import asyncio

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from sqlalchemy import select

from app.deps import SessionDep
from app.models import ExperimentRecord, PredictionLog, RegisteredModel, TrainingJob
from app.schemas import (
    ExperimentCreate,
    ExperimentRead,
    ModelPromotionUpdate,
    ModelRead,
    PredictionCreate,
    PredictionRead,
    TrainingJobCreate,
    TrainingJobRead,
)
from app.services.common import encode_json, make_id, record_audit
from app.services.modeling_service import ModelingServiceError, predict_lightgbm
from app.services.modeling_workflow import (
    TrainingWorkflowError,
    execute_training_job,
    model_bundle_config,
    resolve_bundle_path,
)
from app.services.serializers import (
    experiment_read,
    model_read,
    training_job_read,
)

router = APIRouter(tags=["modeling"])


@router.get("/experiments", response_model=list[ExperimentRead])
async def list_experiments(session: SessionDep) -> list[ExperimentRead]:
    rows = await session.scalars(
        select(ExperimentRecord).order_by(ExperimentRecord.created_at.desc())
    )
    return [experiment_read(item) for item in rows]


@router.post(
    "/experiments",
    response_model=ExperimentRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_experiment(
    payload: ExperimentCreate,
    session: SessionDep,
) -> ExperimentRead:
    item = ExperimentRecord(
        id=make_id("EXP"),
        name=payload.name,
        material=payload.material,
        process_json=encode_json(payload.process),
        structure_json=encode_json(payload.structure),
        properties_json=encode_json(payload.properties),
        source_dataset=payload.source_dataset,
        source_run=payload.source_run,
        quality_score=payload.quality_score,
        synthetic=int(payload.synthetic),
    )
    session.add(item)
    await record_audit(
        session,
        entity_type="experiment",
        entity_id=item.id,
        action="experiment.created",
        detail={
            "material": item.material,
            "synthetic": payload.synthetic,
            "quality_score": item.quality_score,
        },
    )
    await session.commit()
    await session.refresh(item)
    return experiment_read(item)


@router.get("/training-jobs", response_model=list[TrainingJobRead])
async def list_training_jobs(session: SessionDep) -> list[TrainingJobRead]:
    rows = await session.scalars(select(TrainingJob).order_by(TrainingJob.created_at.desc()))
    return [training_job_read(item) for item in rows]


@router.post(
    "/training-jobs",
    response_model=TrainingJobRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_training_job(
    payload: TrainingJobCreate,
    session: SessionDep,
) -> TrainingJobRead:
    if len(set(payload.features)) != len(payload.features):
        raise HTTPException(status_code=422, detail="Feature names must be unique")
    if len(set(payload.targets)) != len(payload.targets):
        raise HTTPException(status_code=422, detail="Target names must be unique")
    overlap = sorted(set(payload.features).intersection(payload.targets))
    if overlap:
        raise HTTPException(
            status_code=422,
            detail=f"Features and targets must not overlap: {overlap}",
        )

    item = TrainingJob(
        id=make_id("TRN"),
        name=payload.name,
        status="queued",
        progress=0,
        feature_names_json=encode_json(payload.features),
        target_names_json=encode_json(payload.targets),
        config_json=encode_json(payload.config),
    )
    session.add(item)
    await record_audit(
        session,
        entity_type="training_job",
        entity_id=item.id,
        action="training.queued",
        detail={
            "features": payload.features,
            "targets": payload.targets,
            "config": payload.config,
        },
    )
    await session.commit()
    await session.refresh(item)
    return training_job_read(item)


@router.get("/training-jobs/{job_id}", response_model=TrainingJobRead)
async def get_training_job(job_id: str, session: SessionDep) -> TrainingJobRead:
    item = await session.get(TrainingJob, job_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Training job not found")
    return training_job_read(item)


@router.post("/training-jobs/{job_id}/execute", response_model=TrainingJobRead)
async def execute_training(
    job_id: str,
    background_tasks: BackgroundTasks,
    session: SessionDep,
) -> TrainingJobRead:
    job = await session.get(TrainingJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Training job not found")
    if job.status == "running":
        raise HTTPException(status_code=409, detail="Training job is already executing")
    if job.status == "completed":
        raise HTTPException(status_code=409, detail="Completed jobs cannot be executed again")

    job.status = "queued"
    job.progress = 1
    job.elapsed = "00:00"
    job.error = None
    await record_audit(
        session,
        entity_type="training_job",
        entity_id=job.id,
        action="training.queued_for_execution",
    )
    await session.commit()
    background_tasks.add_task(execute_training_job, job.id)
    return training_job_read(job)


@router.patch("/models/{model_id}/promotion", response_model=ModelRead)
async def update_model_promotion(
    model_id: str,
    payload: ModelPromotionUpdate,
    session: SessionDep,
) -> ModelRead:
    model = await session.get(RegisteredModel, model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")

    previous = model.status
    replaced: list[str] = []
    if payload.status == "production":
        current = list(
            await session.scalars(
                select(RegisteredModel).where(
                    RegisteredModel.id != model.id,
                    RegisteredModel.provider == model.provider,
                    RegisteredModel.capability == model.capability,
                    RegisteredModel.status == "production",
                )
            )
        )
        for item in current:
            item.status = "archived"
            replaced.append(item.id)
            await record_audit(
                session,
                entity_type="model",
                entity_id=item.id,
                action="model.archived",
                detail={"reason": "replaced_by_promotion", "replacement_id": model.id},
            )

    model.status = payload.status
    await record_audit(
        session,
        entity_type="model",
        entity_id=model.id,
        action=f"model.{payload.status}",
        detail={
            "previous": previous,
            "note": payload.note,
            "replaced_models": replaced,
        },
    )
    await session.commit()
    await session.refresh(model)
    return model_read(model)


@router.post(
    "/models/{model_id}/predict",
    response_model=PredictionRead,
    status_code=status.HTTP_201_CREATED,
)
async def predict_model(
    model_id: str,
    payload: PredictionCreate,
    session: SessionDep,
) -> PredictionRead:
    model = await session.get(RegisteredModel, model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")
    if model.provider != "lightgbm":
        raise HTTPException(status_code=409, detail="Model does not support tabular prediction")
    if model.status not in {"candidate", "production"}:
        raise HTTPException(status_code=409, detail="Only active models can serve predictions")

    try:
        bundle = await asyncio.to_thread(resolve_bundle_path(model).read_bytes)
        result = await predict_lightgbm(bundle=bundle, features=payload.features)
    except (ModelingServiceError, TrainingWorkflowError, OSError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    log = PredictionLog(
        id=make_id("PRD"),
        model_id=model.id,
        input_json=encode_json(payload.features),
        result_json=encode_json(result),
    )
    session.add(log)
    await record_audit(
        session,
        entity_type="model",
        entity_id=model.id,
        action="model.predicted",
        detail={
            "prediction_id": log.id,
            "bundle_sha256": model_bundle_config(model).get("bundle_sha256"),
            "targets": sorted(result.get("predictions", {})),
        },
    )
    await session.commit()
    await session.refresh(log)
    return PredictionRead(
        id=log.id,
        model_id=model.id,
        input=payload.features,
        result=result,
        created_at=log.created_at,
    )
