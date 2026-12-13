from fastapi import APIRouter
from sqlalchemy import select

from app.deps import SessionDep
from app.models import Dataset
from app.schemas import DatasetRead

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.get("", response_model=list[DatasetRead])
async def list_datasets(session: SessionDep) -> list[Dataset]:
    result = await session.scalars(select(Dataset).order_by(Dataset.updated_at.desc()))
    return list(result)
