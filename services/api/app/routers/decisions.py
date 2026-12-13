from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import SessionDep
from app.models import DecisionRecord
from app.schemas import DecisionCreate, DecisionRead, DecisionUpdate
from app.services.common import encode_json, make_id, record_audit
from app.services.serializers import decision_read

router = APIRouter(prefix="/decisions", tags=["decisions"])


@router.get("", response_model=list[DecisionRead])
async def list_decisions(session: SessionDep) -> list[DecisionRead]:
    rows = await session.scalars(
        select(DecisionRecord).order_by(DecisionRecord.updated_at.desc())
    )
    return [decision_read(item) for item in rows]


@router.post("", response_model=DecisionRead, status_code=status.HTTP_201_CREATED)
async def create_decision(payload: DecisionCreate, session: SessionDep) -> DecisionRead:
    item = DecisionRecord(
        id=make_id("DEC"),
        title=payload.title,
        description=payload.description,
        confidence=payload.confidence,
        impact=payload.impact,
        status=payload.status,
        evidence_json=encode_json(payload.evidence),
        experiment_json=encode_json(payload.experiment),
        source_run_ids_json=encode_json(payload.source_run_ids),
    )
    session.add(item)
    await record_audit(
        session,
        entity_type="decision",
        entity_id=item.id,
        action="decision.created",
        detail={"confidence": item.confidence, "source_runs": payload.source_run_ids},
    )
    await session.commit()
    await session.refresh(item)
    return decision_read(item)


@router.patch("/{decision_id}", response_model=DecisionRead)
async def update_decision(
    decision_id: str,
    payload: DecisionUpdate,
    session: SessionDep,
) -> DecisionRead:
    item = await session.get(DecisionRecord, decision_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Decision not found")

    previous = item.status
    item.status = payload.status
    await record_audit(
        session,
        entity_type="decision",
        entity_id=item.id,
        action=f"decision.{payload.status}",
        detail={"previous": previous, "note": payload.note},
    )
    await session.commit()
    await session.refresh(item)
    return decision_read(item)
