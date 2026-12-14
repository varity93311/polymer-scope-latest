from __future__ import annotations

import io
import json
import zipfile
from typing import Any

import httpx

from app.core.config import settings


class ModelingServiceError(RuntimeError):
    pass


async def train_lightgbm(
    *,
    records: list[dict[str, Any]],
    features: list[str],
    targets: list[str],
    config: dict[str, object],
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[bytes, dict[str, Any]]:
    if not settings.modeling_service_url:
        raise ModelingServiceError("POLYMER_SCOPE_MODELING_SERVICE_URL is not configured")
    payload = {
        "records": records,
        "features": features,
        "targets": targets,
        "config": config,
    }
    headers = _headers()
    endpoint = f"{settings.modeling_service_url.rstrip('/')}/v1/train"
    try:
        async with httpx.AsyncClient(
            timeout=settings.modeling_timeout_seconds,
            transport=transport,
        ) as client:
            response = await client.post(endpoint, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise ModelingServiceError(f"Modeling worker request failed: {exc}") from exc
    if response.status_code != 200:
        raise ModelingServiceError(
            f"Modeling worker returned {response.status_code}: {response.text[:2000]}"
        )
    if len(response.content) > settings.modeling_max_bundle_bytes:
        raise ModelingServiceError("Modeling worker bundle exceeds the size limit")
    metadata = inspect_bundle(response.content)
    return response.content, metadata


async def predict_lightgbm(
    *,
    bundle: bytes,
    features: dict[str, Any],
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    if not settings.modeling_service_url:
        raise ModelingServiceError("POLYMER_SCOPE_MODELING_SERVICE_URL is not configured")
    if len(bundle) > settings.modeling_max_bundle_bytes:
        raise ModelingServiceError("Stored model bundle exceeds the size limit")
    headers = _headers()
    endpoint = f"{settings.modeling_service_url.rstrip('/')}/v1/predict"
    try:
        async with httpx.AsyncClient(
            timeout=settings.modeling_timeout_seconds,
            transport=transport,
        ) as client:
            response = await client.post(
                endpoint,
                headers=headers,
                files={"model": ("model.zip", bundle, "application/zip")},
                data={"features": json.dumps(features, ensure_ascii=False, default=str)},
            )
    except httpx.HTTPError as exc:
        raise ModelingServiceError(f"Modeling worker request failed: {exc}") from exc
    if response.status_code != 200:
        raise ModelingServiceError(
            f"Modeling worker returned {response.status_code}: {response.text[:2000]}"
        )
    parsed = response.json()
    if not isinstance(parsed, dict) or not isinstance(parsed.get("predictions"), dict):
        raise ModelingServiceError("Modeling worker returned an invalid prediction payload")
    return parsed


def inspect_bundle(bundle: bytes) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
            names = set(archive.namelist())
            required = {"metadata.json", "provenance.json", "cv-predictions.csv"}
            if not required <= names:
                raise ModelingServiceError("Model bundle is missing required files")
            metadata = json.loads(archive.read("metadata.json"))
    except (zipfile.BadZipFile, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ModelingServiceError("Model bundle is invalid") from exc
    if not isinstance(metadata, dict):
        raise ModelingServiceError("Model bundle metadata must be an object")
    if metadata.get("schema_version") != "polymer-scope.lightgbm.bundle/v1":
        raise ModelingServiceError("Unsupported model bundle schema")
    return metadata


def _headers() -> dict[str, str]:
    headers = {"Accept": "application/zip, application/json"}
    if settings.modeling_service_token:
        headers["X-Worker-Token"] = settings.modeling_service_token
    return headers
