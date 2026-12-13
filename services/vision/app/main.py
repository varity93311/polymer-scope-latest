import importlib.util
import json
import secrets
from functools import lru_cache
from typing import Annotated

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from app.analyzer import segment_archive
from app.config import SAM2_SOURCE, settings
from app.sam2_adapter import Sam2SourceUnavailable, build_auto_mask_generator

app = FastAPI(title="PolymerScope Vision Worker", version="0.1.0")


@lru_cache
def get_segmenter() -> object:
    return build_auto_mask_generator(
        settings.sam2_checkpoint,
        settings.sam2_model_config,
        device=settings.device,
        points_per_side=settings.points_per_side,
        pred_iou_threshold=settings.pred_iou_threshold,
        stability_score_threshold=settings.stability_score_threshold,
    )


def _require_token(token: str | None) -> None:
    if settings.worker_token and (
        token is None or not secrets.compare_digest(token, settings.worker_token)
    ):
        raise HTTPException(status_code=401, detail="Invalid worker token")


@app.get("/health")
def health() -> dict[str, object]:
    checkpoint_dir = SAM2_SOURCE / "checkpoints"
    checkpoints = (
        sorted(path.name for path in checkpoint_dir.glob("*.pt")) if checkpoint_dir.exists() else []
    )
    dependencies_ready = (
        importlib.util.find_spec("torch") is not None
        and importlib.util.find_spec("sam2") is not None
    )
    return {
        "status": "ok",
        "mode": "inference-ready"
        if dependencies_ready and settings.sam2_checkpoint.exists()
        else "source-ready",
        "sam2_source": SAM2_SOURCE.exists(),
        "checkpoint": str(settings.sam2_checkpoint),
        "checkpoint_ready": settings.sam2_checkpoint.exists(),
        "dependencies_ready": dependencies_ready,
        "checkpoints": checkpoints,
        "device": settings.device,
    }


@app.get("/capabilities")
def capabilities() -> dict[str, object]:
    return {
        "source": "facebookresearch/sam2",
        "fork": "varity93311/sam2",
        "integration": "HTTP ZIP contract + Python source + editable uv dependency",
        "features": ["image prompts", "video propagation", "mask tracking", "fine-tuning"],
        "endpoint": "/v1/segment",
    }


@app.post("/v1/segment")
async def segment(
    archive: Annotated[UploadFile, File()],
    config: Annotated[str, Form()] = "{}",
    x_worker_token: Annotated[str | None, Header()] = None,
) -> Response:
    _require_token(x_worker_token)
    archive_bytes = await archive.read()
    if len(archive_bytes) > settings.max_archive_bytes:
        raise HTTPException(status_code=413, detail="Dataset archive exceeds the size limit")
    try:
        parsed_config = json.loads(config)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="config must be valid JSON") from exc
    if not isinstance(parsed_config, dict):
        raise HTTPException(status_code=422, detail="config must be a JSON object")

    try:
        segmenter = get_segmenter()
        output = await run_in_threadpool(
            segment_archive,
            archive_bytes=archive_bytes,
            segmenter=segmenter,
            config=parsed_config,
            checkpoint=settings.sam2_checkpoint,
            model_config=settings.sam2_model_config,
            max_frames=settings.max_frames,
            max_uncompressed_bytes=settings.max_archive_bytes,
        )
    except Sam2SourceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(
        content=output,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="sam2-masks.zip"'},
    )
