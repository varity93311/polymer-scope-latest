import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditEvent


def decode_json(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return default


def encode_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def make_id(prefix: str) -> str:
    return f"{prefix}-{datetime.now(UTC):%Y%m%d}-{uuid4().hex[:6].upper()}"


async def record_audit(
    session: AsyncSession,
    *,
    entity_type: str,
    entity_id: str,
    action: str,
    actor: str = "system",
    detail: dict[str, object] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        id=make_id("AUD"),
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        actor=actor,
        detail_json=encode_json(detail or {}),
    )
    session.add(event)
    return event
