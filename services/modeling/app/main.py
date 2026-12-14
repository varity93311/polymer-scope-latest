from __future__ import annotations

import json
import secrets
from typing import Annotated

import lightgbm as lgb
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from app.config import settings
from app.schemas import PredictionRequest, TrainingRequest
from app.trainer import ModelingError, predict_bundle, train_bundle

app = FastAPI(title="PolymerScope Modeling Worker", version="0.1.0")


def _require_token(token: str | None) -> None:
    if settings.worker_token and (
        token is None or not secrets.compare_digest(token, settings.worker_token)
    ):
        raise HTTPException(status_code=401, detail="Invalid worker token")


@app.get("/health")
def health() -> dict[str, object]:
    return {
        "status": "ok",
        "mode": "modeling-ready",
        "lightgbm_version": lgb.__version__,
        "limits": {
            "max_records": settings.max_records,
            "max_features": settings.max_features,
            "max_targets": settings.max_targets,
        },
    }


@app.get("/capabilities")
def capabilities() -> dict[str, object]:
    return {
        "source": "microsoft/LightGBM",
        "algorithms": [
            "gradient-boosted trees",
            "quantile regression",
            "conformal residual interval",
        ],
        "features": [
            "multi-target regression",
            "repeated cross-validation",
            "feature importance",
            "prediction uncertainty",
        ],
    }


@app.post("/v1/train")
async def train(
    request: TrainingRequest,
    x_worker_token: Annotated[str | None, Header()] = None,
) -> Response:
    _require_token(x_worker_token)
    if len(request.records) > settings.max_records:
        raise HTTPException(status_code=413, detail="Training record limit exceeded")
    if len(request.features) > settings.max_features:
        raise HTTPException(status_code=413, detail="Feature limit exceeded")
    if len(request.targets) > settings.max_targets:
        raise HTTPException(status_code=413, detail="Target limit exceeded")
    try:
        bundle = await run_in_threadpool(train_bundle, request)
    except ModelingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(
        content=bundle,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="lightgbm-model.zip"'},
    )


@app.post("/v1/predict")
async def predict(
    model: Annotated[UploadFile, File()],
    features: Annotated[str, Form()],
    x_worker_token: Annotated[str | None, Header()] = None,
):
    _require_token(x_worker_token)
    bundle = await model.read()
    if len(bundle) > settings.max_bundle_bytes:
        raise HTTPException(status_code=413, detail="Model bundle exceeds the size limit")
    try:
        parsed = PredictionRequest(features=json.loads(features))
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="features must be a JSON object") from exc
    try:
        return await run_in_threadpool(predict_bundle, bundle, parsed.features)
    except ModelingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
