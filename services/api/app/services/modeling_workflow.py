from __future__ import annotations

import asyncio
import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select, update

from app.core.config import settings
from app.db import session_factory
from app.models import ExperimentRecord, RegisteredModel, TrainingJob
from app.services.common import decode_json, encode_json, make_id, record_audit
from app.services.modeling_service import train_lightgbm


class TrainingWorkflowError(RuntimeError):
    pass


async def execute_training_job(job_id: str) -> None:
    async with session_factory() as session:
        started = datetime.now(UTC)
        claim = await session.execute(
            update(TrainingJob)
            .where(TrainingJob.id == job_id, TrainingJob.status == "queued")
            .values(status="running", progress=5, error=None)
        )
        await session.commit()
        if claim.rowcount != 1:
            return
        job = await session.get(TrainingJob, job_id)
        if job is None:
            return
        await record_audit(
            session,
            entity_type="training_job",
            entity_id=job.id,
            action="training.started",
            detail={
                "features": decode_json(job.feature_names_json, []),
                "targets": decode_json(job.target_names_json, []),
            },
        )
        await session.commit()

        try:
            experiments = list(
                await session.scalars(
                    select(ExperimentRecord).order_by(ExperimentRecord.created_at)
                )
            )
            if not experiments:
                raise TrainingWorkflowError("No experiment records are available for training")

            records = [flatten_experiment(item) for item in experiments]
            features = decode_json(job.feature_names_json, [])
            targets = decode_json(job.target_names_json, [])
            missing_features = sorted(
                {
                    feature
                    for feature in features
                    if not any(feature in record for record in records)
                }
            )
            missing_targets = sorted(
                {target for target in targets if not any(target in record for record in records)}
            )
            if missing_features or missing_targets:
                raise TrainingWorkflowError(
                    "Training contract references unknown fields: "
                    f"features={missing_features}, targets={missing_targets}"
                )

            job.progress = 20
            await session.commit()
            bundle, metadata = await train_lightgbm(
                records=records,
                features=features,
                targets=targets,
                config=decode_json(job.config_json, {}),
            )

            bundle_sha256 = hashlib.sha256(bundle).hexdigest()
            relative_bundle_path = Path("modeling") / job.id / "model.zip"
            await asyncio.to_thread(
                _write_bundle,
                settings.storage_dir / relative_bundle_path,
                bundle,
            )

            job.progress = 88
            await session.commit()

            job_metrics = metadata.get("metrics", {})
            job_importance = metadata.get("feature_importance", {})
            aggregate = metadata.get("aggregate", {})
            model = RegisteredModel(
                id=make_id("MDL"),
                name=f"{job.name} / LightGBM",
                provider="lightgbm",
                version=f"sha256:{bundle_sha256[:12]}",
                status="candidate",
                repository="microsoft/LightGBM",
                license="MIT",
                capability=", ".join(f"{target} regression" for target in targets),
                config_json=encode_json(
                    {
                        "training_job_id": job.id,
                        "bundle_path": relative_bundle_path.as_posix(),
                        "bundle_sha256": bundle_sha256,
                        "features": features,
                        "targets": targets,
                        "metrics": job_metrics,
                        "aggregate": aggregate,
                        "warnings": metadata.get("warnings", []),
                        "record_count": len(records),
                        "synthetic_record_count": sum(item.synthetic for item in experiments),
                        "algorithm": metadata.get("algorithm"),
                        "lightgbm_version": metadata.get("lightgbm_version"),
                    }
                ),
            )
            session.add(model)
            await session.flush()

            job.status = "completed"
            job.progress = 100
            job.elapsed = _elapsed(started)
            job.metrics_json = encode_json(job_metrics)
            job.feature_importance_json = encode_json(job_importance)
            job.model_id = model.id
            job.bundle_path = relative_bundle_path.as_posix()
            job.bundle_sha256 = bundle_sha256
            await record_audit(
                session,
                entity_type="training_job",
                entity_id=job.id,
                action="training.completed",
                detail={
                    "model_id": model.id,
                    "bundle_sha256": bundle_sha256,
                    "record_count": len(records),
                    "synthetic_record_count": sum(item.synthetic for item in experiments),
                    "mean_r2": aggregate.get("mean_r2"),
                },
            )
            await record_audit(
                session,
                entity_type="model",
                entity_id=model.id,
                action="model.candidate_registered",
                detail={"training_job_id": job.id, "provider": model.provider},
            )
            await session.commit()
        except Exception as exc:
            job.status = "failed"
            job.progress = 100
            job.elapsed = _elapsed(started)
            job.error = str(exc)
            await record_audit(
                session,
                entity_type="training_job",
                entity_id=job.id,
                action="training.failed",
                detail={"error": str(exc), "error_type": type(exc).__name__},
            )
            await session.commit()


def flatten_experiment(item: ExperimentRecord) -> dict[str, Any]:
    record: dict[str, Any] = {"material": item.material}
    for label, raw in (
        ("process", item.process_json),
        ("structure", item.structure_json),
        ("properties", item.properties_json),
    ):
        values = decode_json(raw, {})
        if not isinstance(values, dict):
            raise TrainingWorkflowError(f"{label} payload for {item.id} must be an object")
        duplicates = sorted(set(record).intersection(values))
        if duplicates:
            raise TrainingWorkflowError(
                f"Experiment {item.id} contains duplicate flattened fields: {duplicates}"
            )
        record.update(values)
    record["quality_score"] = item.quality_score
    record["synthetic"] = bool(item.synthetic)
    return record


def resolve_bundle_path(model: RegisteredModel) -> Path:
    config = decode_json(model.config_json, {})
    relative = config.get("bundle_path")
    if not isinstance(relative, str) or not relative.strip():
        raise TrainingWorkflowError("Model does not contain a stored bundle path")

    storage_root = settings.storage_dir.resolve()
    try:
        path = (storage_root / relative).resolve(strict=True)
        path.relative_to(storage_root)
    except (OSError, ValueError) as exc:
        raise TrainingWorkflowError("Stored model bundle is unavailable") from exc
    if not path.is_file():
        raise TrainingWorkflowError("Stored model bundle is unavailable")
    return path


def model_bundle_config(model: RegisteredModel) -> dict[str, Any]:
    config = decode_json(model.config_json, {})
    return config if isinstance(config, dict) else {}


def _write_bundle(path: Path, bundle: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(bundle)
    temporary.replace(path)


def _elapsed(started: datetime) -> str:
    elapsed_seconds = max(1, int((datetime.now(UTC) - started).total_seconds()))
    return f"{elapsed_seconds // 60:02d}:{elapsed_seconds % 60:02d}"
