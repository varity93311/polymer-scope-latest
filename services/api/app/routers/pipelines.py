from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import SessionDep
from app.models import PipelineTemplate
from app.schemas import PipelineCreate, PipelineRead
from app.services.common import encode_json, make_id, record_audit
from app.services.serializers import pipeline_read

router = APIRouter(prefix="/pipelines", tags=["pipelines"])


@router.get("", response_model=list[PipelineRead])
async def list_pipelines(session: SessionDep) -> list[PipelineRead]:
    rows = await session.scalars(
        select(PipelineTemplate).order_by(PipelineTemplate.created_at.desc())
    )
    return [pipeline_read(item) for item in rows]


@router.post("", response_model=PipelineRead, status_code=status.HTTP_201_CREATED)
async def create_pipeline(payload: PipelineCreate, session: SessionDep) -> PipelineRead:
    item = PipelineTemplate(
        id=make_id("PIPE"),
        name=payload.name,
        version=payload.version,
        description=payload.description,
        provider=payload.provider,
        status=payload.status,
        steps_json=encode_json(payload.steps),
        checks_json=encode_json(payload.checks),
    )
    session.add(item)
    await record_audit(
        session,
        entity_type="pipeline",
        entity_id=item.id,
        action="pipeline.created",
        detail={"provider": item.provider, "version": item.version},
    )
    await session.commit()
    await session.refresh(item)
    return pipeline_read(item)


@router.get("/{pipeline_id}", response_model=PipelineRead)
async def get_pipeline(pipeline_id: str, session: SessionDep) -> PipelineRead:
    item = await session.get(PipelineTemplate, pipeline_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return pipeline_read(item)
