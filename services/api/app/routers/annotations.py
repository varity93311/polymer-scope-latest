from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import SessionDep
from app.models import AnnotationTask, Dataset
from app.schemas import AnnotationTaskCreate, AnnotationTaskRead, AnnotationTaskUpdate
from app.services.common import encode_json, make_id, record_audit
from app.services.serializers import annotation_read

router = APIRouter(prefix="/annotation-tasks", tags=["annotations"])


@router.get("", response_model=list[AnnotationTaskRead])
async def list_annotation_tasks(session: SessionDep) -> list[AnnotationTaskRead]:
    rows = await session.scalars(
        select(AnnotationTask).order_by(AnnotationTask.updated_at.desc())
    )
    return [annotation_read(item) for item in rows]


@router.post("", response_model=AnnotationTaskRead, status_code=status.HTTP_201_CREATED)
async def create_annotation_task(
    payload: AnnotationTaskCreate,
    session: SessionDep,
) -> AnnotationTaskRead:
    dataset = await session.get(Dataset, payload.dataset_id)
    if dataset is None:
        raise HTTPException(status_code=422, detail="Dataset not found")

    item = AnnotationTask(
        id=make_id("ANN"),
        dataset_id=payload.dataset_id,
        name=payload.name,
        status=payload.status,
        assignee=payload.assignee,
        progress=payload.progress,
        instructions=payload.instructions,
        label_schema_json=encode_json(payload.label_schema),
    )
    session.add(item)
    await record_audit(
        session,
        entity_type="annotation",
        entity_id=item.id,
        action="annotation.created",
        detail={"dataset_id": item.dataset_id, "assignee": item.assignee},
    )
    await session.commit()
    await session.refresh(item)
    return annotation_read(item)


@router.patch("/{task_id}", response_model=AnnotationTaskRead)
async def update_annotation_task(
    task_id: str,
    payload: AnnotationTaskUpdate,
    session: SessionDep,
) -> AnnotationTaskRead:
    item = await session.get(AnnotationTask, task_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Annotation task not found")

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if field == "status":
            item.status = str(value)
        elif value is not None:
            setattr(item, field, value)
    await record_audit(
        session,
        entity_type="annotation",
        entity_id=item.id,
        action="annotation.updated",
        detail=changes,
    )
    await session.commit()
    await session.refresh(item)
    return annotation_read(item)
