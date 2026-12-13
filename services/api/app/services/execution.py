from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db import session_factory
from app.models import AnalysisRun, Artifact, Dataset, DecisionRecord, PipelineTemplate
from app.services.common import encode_json, record_audit
from app.services.pore_analysis import analyze_dataset, file_sha256
from app.services.remote_sam2 import analyze_remote_sam2
from app.services.zstack_analysis import analyze_zstack


class ExecutionError(RuntimeError):
    pass


async def execute_run_task(run_id: str) -> None:
    async with session_factory() as session:
        run = await session.get(AnalysisRun, run_id)
        if run is None or run.status == "cancelled":
            return

        started = datetime.now(UTC)
        run.status = "running"
        run.progress = 8
        await session.commit()
        await record_audit(
            session,
            entity_type="run",
            entity_id=run.id,
            action="run.started",
            actor=run.owner,
            detail={"model": run.model, "dataset": run.dataset},
        )
        await session.commit()

        try:
            dataset = await session.scalar(
                select(Dataset).where(or_(Dataset.sample == run.dataset, Dataset.id == run.dataset))
            )
            if dataset is None:
                raise ExecutionError(f"Dataset '{run.dataset}' does not exist")

            config = _decode(run.config_json)
            pipeline = await _resolve_pipeline(session, config)
            provider = str(
                config.get("provider")
                or (pipeline.provider if pipeline else None)
                or _provider_from_model(run.model)
            )
            if provider not in {"classical", "remote-sam2"}:
                raise ExecutionError(
                    f"Execution provider '{provider}' is unavailable. Configure remote SAM2 or "
                    "install the local CUDA worker."
                )

            run.progress = 34
            await session.commit()

            dataset_dir = settings.storage_dir / dataset.id
            output_dir = settings.storage_dir / "runs" / run.id
            analysis_mode = str(config.get("analysis_mode", "time_series"))
            if provider == "remote-sam2":
                result = await analyze_remote_sam2(
                    dataset_dir=dataset_dir,
                    output_dir=output_dir,
                    config=config,
                )
            else:
                if analysis_mode == "time_series":
                    analyzer = analyze_dataset
                elif analysis_mode == "z_stack":
                    analyzer = analyze_zstack
                else:
                    raise ExecutionError(f"Unsupported analysis mode '{analysis_mode}'")
                result = await asyncio.to_thread(
                    analyzer,
                    dataset_dir=dataset_dir,
                    output_dir=output_dir,
                    config=config,
                )

            run.progress = 86
            await session.commit()

            await session.execute(delete(Artifact).where(Artifact.run_id == run.id))
            await _store_artifacts(session, run.id, result.outputs, result.summary, result.metrics)

            run.status = "completed"
            run.progress = 100
            elapsed_seconds = max(1, int((datetime.now(UTC) - started).total_seconds()))
            run.elapsed = f"{elapsed_seconds // 60:02d}:{elapsed_seconds % 60:02d}"

            decision = _decision_for_run(run, dataset, result.summary, result.metrics)
            session.add(decision)
            await record_audit(
                session,
                entity_type="run",
                entity_id=run.id,
                action="run.completed",
                actor=run.owner,
                detail={
                    "synthetic": result.summary["synthetic"],
                    "object_count": result.summary["object_count"],
                    "track_count": result.summary["track_count"],
                    "decision_id": decision.id,
                },
            )
            await record_audit(
                session,
                entity_type="decision",
                entity_id=decision.id,
                action="decision.proposed",
                actor="system",
                detail={"run_id": run.id, "confidence": decision.confidence},
            )
            await session.commit()
        except Exception as exc:
            run.status = "failed"
            run.progress = 100
            elapsed_seconds = max(1, int((datetime.now(UTC) - started).total_seconds()))
            run.elapsed = f"{elapsed_seconds // 60:02d}:{elapsed_seconds % 60:02d}"
            session.add(
                Artifact(
                    id=f"ART-{uuid4().hex[:10].upper()}",
                    run_id=run.id,
                    type="error",
                    name="execution-error.json",
                    uri=f"error://{run.id}",
                    content_json=encode_json({"message": str(exc), "type": type(exc).__name__}),
                )
            )
            await record_audit(
                session,
                entity_type="run",
                entity_id=run.id,
                action="run.failed",
                actor=run.owner,
                detail={"error": str(exc)},
            )
            await session.commit()


async def _resolve_pipeline(
    session: AsyncSession,
    config: dict[str, Any],
) -> PipelineTemplate | None:
    pipeline_id = config.get("pipeline_id")
    if pipeline_id:
        return await session.get(PipelineTemplate, str(pipeline_id))
    return await session.scalar(
        select(PipelineTemplate).where(PipelineTemplate.provider == "classical").limit(1)
    )


async def _store_artifacts(
    session: AsyncSession,
    run_id: str,
    outputs: dict[str, Path],
    summary: dict[str, Any],
    metrics: dict[str, Any],
) -> None:
    content_by_type = {
        "summary": summary,
        "metrics": metrics,
        "provenance": json.loads(outputs["provenance"].read_text(encoding="utf-8")),
        "network": json.loads(outputs["network"].read_text(encoding="utf-8"))
        if "network" in outputs
        else None,
    }
    for artifact_type, path in outputs.items():
        session.add(
            Artifact(
                id=f"ART-{uuid4().hex[:10].upper()}",
                run_id=run_id,
                type=artifact_type,
                name=path.name,
                uri=str(path),
                checksum=file_sha256(path),
                schema_version="1.0",
                content_json=(
                    encode_json(content_by_type[artifact_type])
                    if artifact_type in content_by_type
                    else None
                ),
            )
        )


def _decision_for_run(
    run: AnalysisRun,
    dataset: Dataset,
    summary: dict[str, Any],
    metrics: dict[str, Any],
) -> DecisionRecord:
    diameter = metrics.get("equivalent_diameter_px", {})
    p90 = diameter.get("p90")
    confidence = 0.62 if summary.get("synthetic") else 0.78
    if summary.get("object_count", 0) < 5:
        confidence = 0.35

    title = f"复核 {dataset.sample} 的孔隙结构结果"
    synthetic_note = (
        "本次输入为明确标记的合成测试图，仅用于验证流程。" if summary.get("synthetic") else ""
    )
    description = (
        f"运行 {run.id} 已完成 {summary.get('object_count', 0)} 个孔隙实例分析和 "
        f"{summary.get('track_count', 0)} 条轨迹关联。{synthetic_note}"
        "在接受工艺结论前，需要由材料专家复核掩膜边界并补充真实样本。"
    )
    return DecisionRecord(
        id=f"DEC-{uuid4().hex[:8].upper()}",
        title=title,
        description=description,
        confidence=confidence,
        impact="进入人工证据复核，确认后可加入下一轮实验设计",
        status="proposed",
        evidence_json=encode_json(
            [
                f"运行 {run.id}",
                f"{summary.get('object_count', 0)} 个孔隙实例",
                f"P90 等效直径 {p90 if p90 is not None else 'n/a'} px",
                "synthetic-input" if summary.get("synthetic") else "real-image-input",
            ]
        ),
        experiment_json=encode_json(
            {
                "action": "expert-review",
                "dataset": dataset.id,
                "run_id": run.id,
                "next_step": "review-mask-and-validate-structure-metrics",
            }
        ),
        source_run_ids_json=encode_json([run.id]),
    )


def _decode(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _provider_from_model(model: str) -> str:
    normalized = model.lower()
    if "sam 2" in normalized or "sam2" in normalized:
        return "remote-sam2"
    return "classical"
