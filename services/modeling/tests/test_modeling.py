import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas import TrainingConfig, TrainingRequest
from app.trainer import ModelingError, predict_bundle, train_bundle

client = TestClient(app)


def _records(count: int = 36) -> list[dict[str, object]]:
    records = []
    for index in range(count):
        temperature = 320 + (index % 6) * 8
        pressure = 10 + (index % 5) * 2
        hold = 20 + (index % 4) * 5
        porosity = 0.04 + (index % 7) * 0.008
        strength = (
            305
            - 0.72 * (temperature - 320)
            + 2.4 * pressure
            + 0.35 * hold
            - 420 * porosity
            + (index % 3) * 1.8
        )
        elongation = 5.2 - 0.014 * (temperature - 320) + 0.045 * hold - 7.5 * porosity
        records.append(
            {
                "material": "PEEK" if index % 2 == 0 else "PPS",
                "temperature_c": temperature,
                "pressure_mpa": pressure,
                "hold_min": hold,
                "porosity": porosity,
                "tensile_strength_mpa": strength,
                "elongation_pct": elongation,
            }
        )
    return records


def _request(count: int = 36) -> TrainingRequest:
    return TrainingRequest(
        records=_records(count),
        features=["material", "temperature_c", "pressure_mpa", "hold_min", "porosity"],
        targets=["tensile_strength_mpa", "elongation_pct"],
        config=TrainingConfig(
            minimum_records=12,
            n_splits=4,
            repeats=2,
            n_estimators=80,
            num_leaves=7,
        ),
    )


def test_health_reports_lightgbm_ready() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["mode"] == "modeling-ready"
    assert response.json()["lightgbm_version"]


def test_training_bundle_and_prediction_are_traceable() -> None:
    request = _request()
    bundle = train_bundle(request)

    with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
        names = set(archive.namelist())
        metadata = json.loads(archive.read("metadata.json"))
        provenance = json.loads(archive.read("provenance.json"))
        assert "cv-predictions.csv" in names
        assert metadata["aggregate"]["record_count"] == 36
        assert set(metadata["targets"]) == {"tensile_strength_mpa", "elongation_pct"}
        assert metadata["aggregate"]["mean_r2"] is not None
        assert sum(metadata["feature_importance"].values()) == pytest.approx(1.0)
        assert provenance["inputs"]["sha256"]
        assert all(path in names for path in metadata["models"]["tensile_strength_mpa"].values())

    prediction = predict_bundle(
        bundle,
        {
            "material": "PEEK",
            "temperature_c": 336,
            "pressure_mpa": 16,
            "hold_min": 30,
            "porosity": 0.06,
        },
    )
    strength = prediction.predictions["tensile_strength_mpa"]
    assert strength.conformal_low <= strength.mean <= strength.conformal_high
    assert strength.uncertainty >= 0
    assert prediction.schema_version == "polymer-scope.lightgbm.bundle/v1"


def test_http_train_and_predict_contract() -> None:
    response = client.post("/v1/train", json=_request().model_dump())
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"

    prediction = client.post(
        "/v1/predict",
        files={"model": ("model.zip", response.content, "application/zip")},
        data={
            "features": json.dumps(
                {
                    "material": "PPS",
                    "temperature_c": 344,
                    "pressure_mpa": 14,
                    "hold_min": 25,
                    "porosity": 0.07,
                }
            )
        },
    )
    assert prediction.status_code == 200
    assert "elongation_pct" in prediction.json()["predictions"]


def test_training_rejects_too_few_records() -> None:
    with pytest.raises(ModelingError, match="At least 12 records"):
        train_bundle(_request(count=8))


def test_training_masks_missing_values_per_target() -> None:
    records = _records(count=24)
    for index, record in enumerate(records):
        if index % 2:
            record["elongation_pct"] = None
    request = _request(count=24).model_copy(update={"records": records})

    bundle = train_bundle(request)

    with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
        metadata = json.loads(archive.read("metadata.json"))
        assert metadata["metrics"]["elongation_pct"]["record_count"] == 12
        assert metadata["metrics"]["tensile_strength_mpa"]["record_count"] == 24

    prediction = predict_bundle(
        bundle,
        {
            "material": "PEEK",
            "temperature_c": 336,
            "pressure_mpa": 16,
            "hold_min": 30,
            "porosity": 0.06,
        },
    )
    assert prediction.predictions["elongation_pct"].mean is not None
