import json
from uuid import uuid4

from fastapi import APIRouter, status
from sqlalchemy import select

from app.deps import SessionDep
from app.models import AnalysisRun
from app.schemas import RunCreate, RunRead

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("", response_model=list[RunRead])
async def list_runs(session: SessionDep) -> list[AnalysisRun]:
    result = await session.scalars(select(AnalysisRun).order_by(AnalysisRun.created_at.desc()))
    return list(result)


@router.post("", response_model=RunRead, status_code=status.HTTP_201_CREATED)
async def create_run(payload: RunCreate, session: SessionDep) -> AnalysisRun:
    run = AnalysisRun(
        id=f"RUN-{uuid4().hex[:8].upper()}",
        name=payload.name,
        dataset=payload.dataset,
        model=payload.model,
        owner=payload.owner,
        status="queued",
        progress=0,
        config_json=json.dumps(payload.config, ensure_ascii=False),
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)
    return run
