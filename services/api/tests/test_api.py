import io
import os
from pathlib import Path

import numpy as np
from PIL import Image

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
        assert {"mask", "metrics", "summary", "tracks", "provenance"} <= types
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
