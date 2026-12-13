from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import SessionDep
from app.models import RegisteredModel
from app.schemas import ModelCreate, ModelRead
from app.services.common import encode_json, make_id, record_audit
from app.services.serializers import model_read

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=list[ModelRead])
async def list_models(session: SessionDep) -> list[ModelRead]:
    rows = await session.scalars(
        select(RegisteredModel).order_by(RegisteredModel.created_at.desc())
    )
    return [model_read(item) for item in rows]


@router.post("", response_model=ModelRead, status_code=status.HTTP_201_CREATED)
async def create_model(payload: ModelCreate, session: SessionDep) -> ModelRead:
    item = RegisteredModel(
        id=make_id("MDL"),
        name=payload.name,
        provider=payload.provider,
        version=payload.version,
        status=payload.status,
        repository=payload.repository,
        license=payload.license,
        capability=payload.capability,
        config_json=encode_json(payload.config),
    )
    session.add(item)
    await record_audit(
        session,
        entity_type="model",
        entity_id=item.id,
        action="model.registered",
        detail={"provider": item.provider, "version": item.version},
    )
    await session.commit()
    await session.refresh(item)
    return model_read(item)


@router.get("/{model_id}", response_model=ModelRead)
async def get_model(model_id: str, session: SessionDep) -> ModelRead:
    item = await session.get(RegisteredModel, model_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Model not found")
    return model_read(item)
