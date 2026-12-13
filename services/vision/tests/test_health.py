from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_pinned_source() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["sam2_source"] is True


def test_capabilities_are_discoverable() -> None:
    response = client.get("/capabilities")

    assert response.status_code == 200
    assert "mask tracking" in response.json()["features"]
