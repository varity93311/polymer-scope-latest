import io
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

os.environ["POLYMER_SCOPE_DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["POLYMER_SCOPE_STORAGE_DIR"] = str(Path("data/test-storage").resolve())

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def _png_bytes() -> bytes:
    rng = np.random.default_rng(91)
    data = np.full((96, 128), 210, dtype=np.uint8)
    for center_y, center_x, radius in [(20, 25, 7), (42, 68, 11), (70, 98, 6)]:
        yy, xx = np.ogrid[: data.shape[0], : data.shape[1]]
        data[(yy - center_y) ** 2 + (xx - center_x) ** 2 <= radius**2] = 25
    data = np.clip(data.astype(np.int16) + rng.normal(0, 4, data.shape), 0, 255)
    buffer = io.BytesIO()
    Image.fromarray(data.astype(np.uint8)).save(buffer, format="PNG")
    return buffer.getvalue()


def _zstack_bytes(index: int) -> bytes:
    image = Image.new("L", (72, 72), 210)
    draw = ImageDraw.Draw(image)
    radius = 11 - abs(index - 3)
    draw.ellipse(
        (36 - radius, 36 - radius, 36 + radius, 36 + radius),
        fill=25,
    )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_health_and_seeded_resources() -> None:
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        datasets = client.get("/api/v1/datasets")
        assert datasets.status_code == 200
        assert len(datasets.json()) >= 3

        models = client.get("/api/v1/models")
        assert models.status_code == 200
        assert {item["provider"] for item in models.json()} >= {
            "classical",
            "remote-sam2",
            "lightgbm",
        }

        pipelines = client.get("/api/v1/pipelines")
        assert pipelines.status_code == 200
        assert {item["id"] for item in pipelines.json()} >= {
            "PIPE-CLASSICAL-PORE",
            "PIPE-CLASSICAL-ZSTACK",
            "PIPE-SAM2-SEGMENT",
        }

        dashboard = client.get("/api/v1/dashboard")
        assert dashboard.status_code == 200
        assert dashboard.json()["datasets"] >= 3
        assert dashboard.json()["pending_decisions"] >= 2


def test_import_create_execute_and_audit() -> None:
    with TestClient(app) as client:
        imported = client.post(
            "/api/v1/imports",
            files={"files": ("micrograph.png", _png_bytes(), "image/png")},
            data={"sample": "TEST-PORE", "material": "PEEK", "condition": "380C / 18MPa"},
        )
        assert imported.status_code == 201
        dataset = imported.json()
        assert dataset["status"] == "ready"
        assert dataset["frames"] == 1
        assert dataset["checksum"]

        created = client.post(
            "/api/v1/runs",
            json={
                "name": "真实 CPU 孔隙分析",
                "dataset": "TEST-PORE",
                "model": "Classical Pore Analyzer",
                "pipeline_id": "PIPE-CLASSICAL-PORE",
                "config": {"min_area_px": 20, "max_frames": 1},
            },
        )
        assert created.status_code == 201
        run_id = created.json()["id"]
        assert created.json()["status"] == "queued"

        executed = client.post(f"/api/v1/runs/{run_id}/execute")
        assert executed.status_code == 200

        detail = client.get(f"/api/v1/runs/{run_id}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["status"] == "completed"
        assert body["progress"] == 100
        types = {artifact["type"] for artifact in body["artifacts"]}
        assert {
            "mask",
            "mask_labels",
            "metrics",
            "summary",
            "tracks",
            "events",
            "timeline",
            "provenance",
        } <= types
        metrics = next(artifact for artifact in body["artifacts"] if artifact["type"] == "metrics")
        assert metrics["content"]["object_count"] >= 3
        assert metrics["checksum"]

        decisions = client.get("/api/v1/decisions").json()
        generated = next(item for item in decisions if run_id in item["source_run_ids"])
        assert generated["status"] == "proposed"

        accepted = client.patch(
            f"/api/v1/decisions/{generated['id']}",
            json={"status": "accepted", "note": "测试通过"},
        )
        assert accepted.status_code == 200
        assert accepted.json()["status"] == "accepted"

        audit = client.get("/api/v1/audit-events").json()
        actions = {item["action"] for item in audit}
        assert {"run.created", "run.started", "run.completed", "decision.accepted"} <= actions


def test_zstack_run_creates_volume_network_and_objects() -> None:
    with TestClient(app) as client:
        imported = client.post(
            "/api/v1/imports",
            files=[
                ("files", (f"slice-{index:03d}.png", _zstack_bytes(index), "image/png"))
                for index in range(7)
            ],
            data={"sample": "TEST-ZSTACK", "material": "PEEK", "condition": "Z calibration"},
        )
        assert imported.status_code == 201
        assert imported.json()["frames"] == 7

        created = client.post(
            "/api/v1/runs",
            json={
                "name": "3D connected pore network",
                "dataset": "TEST-ZSTACK",
                "model": "Classical Pore Analyzer",
                "pipeline_id": "PIPE-CLASSICAL-ZSTACK",
                "config": {
                    "analysis_mode": "z_stack",
                    "min_area_px": 12,
                    "xy_scale_um": 0.5,
                    "z_scale_um": 1.5,
                },
            },
        )
        assert created.status_code == 201
        run_id = created.json()["id"]
        assert client.post(f"/api/v1/runs/{run_id}/execute").status_code == 200

        detail = client.get(f"/api/v1/runs/{run_id}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["status"] == "completed"
        artifacts = {artifact["type"]: artifact for artifact in body["artifacts"]}
        assert {"mask", "mask_labels", "volume", "network", "pore_objects", "metrics"} <= set(
            artifacts
        )
        assert all(artifact["checksum"] for artifact in artifacts.values())
        metrics = artifacts["metrics"]["content"]
        assert metrics["object_count_3d"] >= 1
        assert metrics["network"]["node_count"] >= 1
        assert metrics["slice_count"] == 7
        network = artifacts["network"]["content"]
        assert len(network["nodes"]) == metrics["network"]["node_count"]
        assert "centroid_z_um" in network["nodes"][0]


def test_remote_sam2_run_routes_through_worker_adapter(monkeypatch) -> None:
    from app.services import execution as execution_service
    from app.services.pore_analysis import PoreAnalysisResult

    async def fake_remote_sam2(*, dataset_dir, output_dir, config):
        assert dataset_dir.is_dir()
        assert config["pipeline_id"] == "PIPE-SAM2-SEGMENT"
        output_dir.mkdir(parents=True, exist_ok=True)
        outputs = {}
        for artifact_type, filename in {
            "mask": "mask.png",
            "mask_labels": "mask-labels.tiff",
            "overlay": "overlay.png",
            "metrics": "metrics.json",
            "summary": "summary.json",
            "tracks": "tracks.csv",
            "events": "events.csv",
            "timeline": "timeline.csv",
            "provenance": "provenance.json",
        }.items():
            path = output_dir / filename
            path.write_text("artifact", encoding="utf-8")
            outputs[artifact_type] = path
        outputs["provenance"].write_text(json.dumps({"provider": "remote-sam2"}), encoding="utf-8")
        return PoreAnalysisResult(
            summary={
                "provider": "remote-sam2",
                "synthetic": False,
                "object_count": 1,
                "track_count": 1,
            },
            metrics={"equivalent_diameter_px": {"p90": 8.0}},
            outputs=outputs,
        )

    monkeypatch.setattr(execution_service, "analyze_remote_sam2", fake_remote_sam2)
    with TestClient(app) as client:
        imported = client.post(
            "/api/v1/imports",
            files={"files": ("sam2-frame.png", _png_bytes(), "image/png")},
            data={"sample": "TEST-SAM2", "material": "PEEK", "condition": "remote worker"},
        )
        assert imported.status_code == 201
        created = client.post(
            "/api/v1/runs",
            json={
                "name": "Remote SAM2 contract run",
                "dataset": "TEST-SAM2",
                "model": "SAM 2.1 Hiera-L",
                "pipeline_id": "PIPE-SAM2-SEGMENT",
                "config": {"max_frames": 1, "min_area_px": 8},
            },
        )
        run_id = created.json()["id"]
        assert client.post(f"/api/v1/runs/{run_id}/execute").status_code == 200

        detail = client.get(f"/api/v1/runs/{run_id}").json()
        assert detail["status"] == "completed"
        artifacts = {item["type"]: item for item in detail["artifacts"]}
        assert artifacts["summary"]["content"]["provider"] == "remote-sam2"
        assert "mask_labels" in artifacts
        assert artifacts["provenance"]["content"]["provider"] == "remote-sam2"


def test_unknown_analysis_mode_fails_explicitly() -> None:
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/runs",
            json={
                "name": "Unsupported analysis mode",
                "dataset": "DS-PEEK-042",
                "model": "Classical Pore Analyzer",
                "pipeline_id": "PIPE-CLASSICAL-PORE",
                "config": {"analysis_mode": "two_and_a_half_d"},
            },
        )
        run_id = created.json()["id"]
        assert client.post(f"/api/v1/runs/{run_id}/execute").status_code == 200

        detail = client.get(f"/api/v1/runs/{run_id}").json()
        assert detail["status"] == "failed"
        error_artifact = next(item for item in detail["artifacts"] if item["type"] == "error")
        assert "Unsupported analysis mode" in error_artifact["content"]["message"]


def test_annotation_model_and_pipeline_workflows() -> None:
    with TestClient(app) as client:
        annotation = client.post(
            "/api/v1/annotation-tasks",
            json={
                "dataset_id": "DS-PEEK-042",
                "name": "测试标注任务",
                "assignee": "QA",
                "progress": 10,
            },
        )
        assert annotation.status_code == 201
        task_id = annotation.json()["id"]

        updated = client.patch(
            f"/api/v1/annotation-tasks/{task_id}",
            json={"status": "in_progress", "progress": 55},
        )
        assert updated.status_code == 200
        assert updated.json()["status"] == "in_progress"
        assert updated.json()["progress"] == 55

        model = client.post(
            "/api/v1/models",
            json={
                "name": "Test Adapter",
                "provider": "remote-sam2",
                "version": "test",
                "repository": "facebookresearch/sam2",
                "capability": "segmentation",
            },
        )
        assert model.status_code == 201
        assert model.json()["config"] == {}

        pipeline = client.post(
            "/api/v1/pipelines",
            json={
                "name": "Test Pipeline",
                "provider": "classical",
                "steps": [{"id": "segment", "provider": "scikit-image"}],
                "checks": ["mask-valid"],
            },
        )
        assert pipeline.status_code == 201
        assert pipeline.json()["steps"][0]["id"] == "segment"


def test_capabilities_describe_replaceable_execution_providers() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/capabilities")
        assert response.status_code == 200
        body = response.json()
        assert isinstance(body["gpu_available"], bool)
        assert {item["id"] for item in body["integrations"]} >= {"sam2", "mlflow", "napari"}
        providers = {item["id"]: item for item in body["execution_providers"]}
        assert providers["classical"]["status"] == "available"
        assert "quantification" in providers["classical"]["capabilities"]
        assert providers["remote-sam2"]["status"] in {"available", "unconfigured"}


def test_lightgbm_training_prediction_and_promotion_lifecycle(monkeypatch) -> None:
    from app.routers import modeling as modeling_router
    from app.services import modeling_workflow

    async def fake_train_lightgbm(*, records, features, targets, config):
        assert len(records) >= 36
        assert features == [
            "material",
            "temperature_c",
            "pressure_mpa",
            "hold_min",
            "porosity",
        ]
        assert targets == ["tensile_strength_mpa", "elongation_pct"]
        assert config["n_splits"] == 4
        return b"fake-lightgbm-bundle", {
            "algorithm": "LightGBM test contract",
            "lightgbm_version": "test",
            "aggregate": {"mean_r2": 0.91, "record_count": len(records)},
            "metrics": {
                "tensile_strength_mpa": {"mean": {"r2": 0.93, "rmse": 2.1}},
                "elongation_pct": {"mean": {"r2": 0.89, "rmse": 0.12}},
            },
            "feature_importance": {
                "material": 0.08,
                "temperature_c": 0.24,
                "pressure_mpa": 0.22,
                "hold_min": 0.18,
                "porosity": 0.28,
            },
            "warnings": [],
        }

    async def fake_predict_lightgbm(*, bundle, features):
        assert bundle == b"fake-lightgbm-bundle"
        assert features["material"] == "PEEK"
        return {
            "schema_version": "polymer-scope.lightgbm.bundle/v1",
            "predictions": {
                "tensile_strength_mpa": {
                    "mean": 301.2,
                    "p10": 297.0,
                    "p90": 305.0,
                    "conformal_low": 296.4,
                    "conformal_high": 306.0,
                    "uncertainty": 4.8,
                }
            },
            "warnings": [],
        }

    monkeypatch.setattr(modeling_workflow, "train_lightgbm", fake_train_lightgbm)
    monkeypatch.setattr(modeling_router, "predict_lightgbm", fake_predict_lightgbm)

    with TestClient(app) as client:
        experiments = client.get("/api/v1/experiments")
        assert experiments.status_code == 200
        assert len(experiments.json()) >= 36
        assert experiments.json()[0]["synthetic"] is True

        created = client.post(
            "/api/v1/training-jobs",
            json={
                "name": "API LightGBM contract",
                "features": [
                    "material",
                    "temperature_c",
                    "pressure_mpa",
                    "hold_min",
                    "porosity",
                ],
                "targets": ["tensile_strength_mpa", "elongation_pct"],
                "config": {"n_splits": 4, "repeats": 2, "n_estimators": 60},
            },
        )
        assert created.status_code == 201
        job_id = created.json()["id"]
        assert client.post(f"/api/v1/training-jobs/{job_id}/execute").status_code == 200

        job = client.get(f"/api/v1/training-jobs/{job_id}").json()
        assert job["status"] == "completed"
        assert job["progress"] == 100
        assert job["metrics"]["tensile_strength_mpa"]["mean"]["r2"] == 0.93
        assert job["feature_importance"]["porosity"] == 0.28
        assert len(job["bundle_sha256"]) == 64
        assert job["model_id"]

        replay = client.post(f"/api/v1/training-jobs/{job_id}/execute")
        assert replay.status_code == 409
        assert client.get(f"/api/v1/training-jobs/{job_id}").json()["model_id"] == job["model_id"]

        model = client.get(f"/api/v1/models/{job['model_id']}")
        assert model.status_code == 200
        assert model.json()["provider"] == "lightgbm"
        assert model.json()["status"] == "candidate"

        promoted = client.patch(
            f"/api/v1/models/{job['model_id']}/promotion",
            json={"status": "production", "note": "contract test"},
        )
        assert promoted.status_code == 200
        assert promoted.json()["status"] == "production"

        prediction = client.post(
            f"/api/v1/models/{job['model_id']}/predict",
            json={
                "features": {
                    "material": "PEEK",
                    "temperature_c": 344,
                    "pressure_mpa": 16,
                    "hold_min": 30,
                    "porosity": 0.06,
                }
            },
        )
        assert prediction.status_code == 201
        predicted = prediction.json()["result"]["predictions"]
        assert predicted["tensile_strength_mpa"]["mean"] == 301.2

        actions = {item["action"] for item in client.get("/api/v1/audit-events").json()}
        assert {
            "training.queued",
            "training.started",
            "training.completed",
            "model.candidate_registered",
            "model.production",
            "model.predicted",
        } <= actions
