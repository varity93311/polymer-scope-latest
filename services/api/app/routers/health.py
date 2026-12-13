from fastapi import APIRouter

from app.core.config import settings
from app.schemas import HealthRead

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthRead)
async def health() -> HealthRead:
    return HealthRead(
        status="ok",
        service=settings.app_name,
        environment=settings.environment,
        version="0.1.0",
    )
