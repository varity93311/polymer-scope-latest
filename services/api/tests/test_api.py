import os
from pathlib import Path

os.environ["POLYMER_SCOPE_DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["POLYMER_SCOPE_STORAGE_DIR"] = str(Path("data/test-storage").resolve())

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def test_health_and_seeded_resources() -> None:
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        datasets = client.get("/api/v1/datasets")
        assert datasets.status_code == 200
        assert len(datasets.json()) == 3

        runs = client.get("/api/v1/runs")
        assert runs.status_code == 200
        assert {run["id"] for run in runs.json()} >= {"RUN-0246", "RUN-0247", "RUN-0248"}


def test_create_run_and_import_dataset() -> None:
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/runs",
            json={
                "name": "孔隙分割与形态测量",
                "dataset": "PEEK-CF-07",
                "model": "SAM 2.1 Hiera-L",
                "config": {"prompt": "全部孔隙"},
            },
        )
        assert created.status_code == 201
        assert created.json()["status"] == "queued"
        assert created.json()["id"].startswith("RUN-")

        imported = client.post(
            "/api/v1/imports",
            files={"files": ("micrograph.tif", b"II*\x00demo", "image/tiff")},
            data={"sample": "TEST-IMPORT", "material": "PEEK", "condition": "380C / 18MPa"},
        )
        assert imported.status_code == 201
        body = imported.json()
        assert body["sample"] == "TEST-IMPORT"
        assert body["status"] == "processing"
        assert body["id"].startswith("DS-")


def test_capabilities_describe_replaceable_components() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/capabilities")
        assert response.status_code == 200
        body = response.json()
        assert isinstance(body["gpu_available"], bool)
        assert {item["id"] for item in body["integrations"]} >= {"sam2", "mlflow", "napari"}
