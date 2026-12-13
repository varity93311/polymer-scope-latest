from fastapi import APIRouter
from sqlalchemy import select

from app.deps import SessionDep
from app.models import AuditEvent
from app.schemas import AuditEventRead
from app.services.serializers import audit_read

router = APIRouter(prefix="/audit-events", tags=["audit"])


@router.get("", response_model=list[AuditEventRead])
async def list_audit_events(session: SessionDep, limit: int = 100) -> list[AuditEventRead]:
    rows = await session.scalars(
        select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(min(max(limit, 1), 500))
    )
    return [audit_read(item) for item in rows]
