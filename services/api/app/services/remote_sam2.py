from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import zipfile
from pathlib import Path
from typing import Any

import httpx
import numpy as np
from PIL import Image, ImageSequence

from app.core.config import settings
from app.services.pore_analysis import (
    DEFAULT_MAX_IMAGE_DIMENSION,
    IMAGE_SUFFIXES,
    MAX_MAX_IMAGE_DIMENSION,
    MIN_MAX_IMAGE_DIMENSION,
    PoreAnalysisResult,
    _bin_label,
    _distribution,
    _load_frames,
    _mask_preview,
    _overlay,
    _quantify,
)


class RemoteSam2Error(RuntimeError):
    pass


async def analyze_remote_sam2(
    *,
    dataset_dir: Path,
    output_dir: Path,
    config: dict[str, object] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> PoreAnalysisResult:
    config = config or {}
    if not settings.remote_sam2_url:
        raise RemoteSam2Error("POLYMER_SCOPE_REMOTE_SAM2_URL is not configured")
    if str(config.get("analysis_mode", "time_series")) != "time_series":
        raise RemoteSam2Error("Remote SAM2 currently supports time-series image analysis only")

    max_frames = min(48, max(1, int(config.get("max_frames", 24))))
    max_image_dimension = min(
        MAX_MAX_IMAGE_DIMENSION,
        max(
            MIN_MAX_IMAGE_DIMENSION,
            int(config.get("max_image_dimension", DEFAULT_MAX_IMAGE_DIMENSION)),
        ),
    )
    worker_config = {
        **config,
        "max_frames": max_frames,
        "max_image_dimension": max_image_dimension,
    }
    frames, source_meta = _load_frames(
        dataset_dir,
        max_frames=max_frames,
        max_image_dimension=max_image_dimension,
    )
    if source_meta["synthetic"]:
        raise RemoteSam2Error(
            "Remote SAM2 requires readable image files; synthetic fallback is disabled"
        )

    archive = _build_dataset_archive(dataset_dir)
    headers = {"Accept": "application/zip"}
    if settings.remote_sam2_token:
        headers["X-Worker-Token"] = settings.remote_sam2_token
    endpoint = f"{settings.remote_sam2_url.rstrip('/')}/v1/segment"
    try:
        async with httpx.AsyncClient(
            timeout=settings.remote_sam2_timeout_seconds,
            transport=transport,
        ) as client:
            response = await client.post(
                endpoint,
                headers=headers,
                files={"archive": ("dataset.zip", archive, "application/zip")},
                data={"config": json.dumps(worker_config, default=str)},
            )
    except httpx.HTTPError as exc:
        raise RemoteSam2Error(f"Remote SAM2 request failed: {exc}") from exc
    if response.status_code != 200:
        detail = response.text[:2000]
        raise RemoteSam2Error(f"Remote SAM2 worker returned {response.status_code}: {detail}")

    labels, segmentation = _decode_segmentation_bundle(response.content)
    if len(labels) != len(frames):
        raise RemoteSam2Error(
            f"Remote SAM2 returned {len(labels)} masks for {len(frames)} source frames"
        )
    for index, (label, frame) in enumerate(zip(labels, frames, strict=True)):
        if label.shape != frame.shape:
            raise RemoteSam2Error(
                f"Remote mask {index} shape {label.shape} does not match frame {frame.shape}"
            )

    return _write_result(
        output_dir=output_dir,
        frames=frames,
        labels=labels,
        source_meta=source_meta,
        config=worker_config,
        segmentation=segmentation,
        response_sha256=hashlib.sha256(response.content).hexdigest(),
    )


def _build_dataset_archive(dataset_dir: Path) -> bytes:
    files = sorted(
        path
        for path in dataset_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )
    total_bytes = sum(path.stat().st_size for path in files)
    if total_bytes > settings.remote_sam2_max_archive_bytes:
        raise RemoteSam2Error("Dataset exceeds the remote SAM2 archive size limit")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in files:
            bundle.write(path, path.relative_to(dataset_dir).as_posix())
    return output.getvalue()


def _decode_segmentation_bundle(content: bytes) -> tuple[list[np.ndarray], dict[str, Any]]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as bundle:
            names = set(bundle.namelist())
            required = {"masks.tiff", "summary.json", "provenance.json"}
            if not required <= names:
                raise RemoteSam2Error("Remote SAM2 response is missing required files")
            segmentation = json.loads(bundle.read("summary.json"))
            provenance = json.loads(bundle.read("provenance.json"))
            mask_bytes = bundle.read("masks.tiff")
    except (zipfile.BadZipFile, json.JSONDecodeError) as exc:
        raise RemoteSam2Error("Remote SAM2 response is not a valid result bundle") from exc

    labels: list[np.ndarray] = []
    try:
        with Image.open(io.BytesIO(mask_bytes)) as masks:
            for page in ImageSequence.Iterator(masks):
                labels.append(np.asarray(page, dtype=np.uint16))
    except (OSError, ValueError) as exc:
        raise RemoteSam2Error("Remote SAM2 masks.tiff is unreadable") from exc
    if not labels:
        raise RemoteSam2Error("Remote SAM2 returned an empty mask stack")
    segmentation["provenance"] = provenance
    return labels, segmentation


def _write_result(
    *,
    output_dir: Path,
    frames: list[np.ndarray],
    labels: list[np.ndarray],
    source_meta: dict[str, Any],
    config: dict[str, object],
    segmentation: dict[str, Any],
    response_sha256: str,
) -> PoreAnalysisResult:
    output_dir.mkdir(parents=True, exist_ok=True)
    rows, tracking = _quantify(labels, frames[0].shape)

    mask_path = output_dir / "mask.png"
    mask_labels_path = output_dir / "mask-labels.tiff"
    overlay_path = output_dir / "overlay.png"
    metrics_path = output_dir / "metrics.json"
    summary_path = output_dir / "summary.json"
    tracks_path = output_dir / "tracks.csv"
    events_path = output_dir / "events.csv"
    timeline_path = output_dir / "timeline.csv"
    provenance_path = output_dir / "provenance.json"

    Image.fromarray(_mask_preview(labels[0])).save(mask_path)
    Image.fromarray(labels[0].astype(np.uint16)).save(mask_labels_path)
    Image.fromarray(_overlay(frames[0], labels[0])).save(overlay_path)

    areas = np.asarray(tracking["areas"], dtype=float)
    diameters = np.asarray(tracking["equivalent_diameters"], dtype=float)
    circularities = np.asarray(tracking["circularities"], dtype=float)
    solidities = np.asarray(tracking["solidities"], dtype=float)
    distribution, bin_edges = np.histogram(
        diameters,
        bins=[0, 4, 8, 12, 16, 20, 28, math.inf],
    )
    metrics: dict[str, Any] = {
        "object_count": int(len(areas)),
        "frame_count_analyzed": len(frames),
        "area_px": _distribution(areas),
        "equivalent_diameter_px": _distribution(diameters),
        "circularity": _distribution(circularities),
        "solidity": _distribution(solidities),
        "porosity": round(float(np.mean([item["porosity"] for item in tracking["timeline"]])), 6),
        "event_count": len(tracking["events"]),
        "events": tracking["events"][:5000],
        "timeline": tracking["timeline"],
        "size_histogram": {
            "bins": [_bin_label(value) for value in bin_edges],
            "counts": distribution.astype(int).tolist(),
        },
        "objects": rows[:5000],
    }
    summary: dict[str, Any] = {
        "schema_version": "polymer-scope.pore.summary/v1",
        "provider": "remote-sam2",
        "algorithm": "sam2-automatic-masks + morphology lineage",
        "synthetic": False,
        "source_files": source_meta["files"],
        "image_shape": list(frames[0].shape),
        "object_count": int(len(areas)),
        "track_count": int(tracking["track_count"]),
        "mean_track_displacement_px": tracking["mean_displacement"],
        "lineage_events": {
            event_type: sum(event["type"] == event_type for event in tracking["events"])
            for event_type in ["birth", "death", "merge", "split"]
        },
        "segmentation": segmentation,
        "status": "completed",
        "quality_checks": {
            "non_empty_frames": len(frames),
            "valid_mask": bool(len(areas) > 0),
            "real_input": True,
            "remote_worker": True,
        },
    }
    provenance = {
        "inputs": source_meta["files"],
        "synthetic": False,
        "parameters": {
            "min_area_px": max(8, int(config.get("min_area_px", 36))),
            "max_frames": len(frames),
            "max_image_dimension": max(frames[0].shape),
        },
        "segmentation": segmentation,
        "remote_response_sha256": response_sha256,
        "versions": {"numpy": np.__version__},
    }

    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    provenance_path.write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    with tracks_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(
            output, fieldnames=list(tracking["rows"][0]) if tracking["rows"] else ["frame"]
        )
        writer.writeheader()
        writer.writerows(tracking["rows"])
    with events_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=[
                "frame",
                "type",
                "track_id",
                "source_track_ids",
                "centroid_y",
                "centroid_x",
                "area_px",
            ],
        )
        writer.writeheader()
        writer.writerows(tracking["events"])
    with timeline_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(tracking["timeline"][0]))
        writer.writeheader()
        writer.writerows(tracking["timeline"])

    return PoreAnalysisResult(
        summary=summary,
        metrics=metrics,
        outputs={
            "mask": mask_path,
            "mask_labels": mask_labels_path,
            "overlay": overlay_path,
            "metrics": metrics_path,
            "summary": summary_path,
            "tracks": tracks_path,
            "events": events_path,
            "timeline": timeline_path,
            "provenance": provenance_path,
        },
    )
