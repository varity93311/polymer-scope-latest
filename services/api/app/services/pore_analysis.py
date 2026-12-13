from __future__ import annotations

import csv
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageSequence
from skimage import draw, filters, measure, morphology
from skimage.segmentation import clear_border

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}
MAX_ANALYSIS_FRAMES = 48


@dataclass(frozen=True)
class PoreAnalysisResult:
    summary: dict[str, Any]
    metrics: dict[str, Any]
    outputs: dict[str, Path]


def analyze_dataset(
    *,
    dataset_dir: Path,
    output_dir: Path,
    config: dict[str, object] | None = None,
) -> PoreAnalysisResult:
    config = config or {}
    min_area = max(8, int(config.get("min_area_px", 36)))
    max_frames = min(MAX_ANALYSIS_FRAMES, max(1, int(config.get("max_frames", 24))))

    frames, source_meta = _load_frames(dataset_dir, max_frames=max_frames)
    labels = [_segment(frame, min_area=min_area) for frame in frames]
    rows, tracking = _quantify(labels, frames[0].shape)

    output_dir.mkdir(parents=True, exist_ok=True)
    mask_path = output_dir / "mask.png"
    overlay_path = output_dir / "overlay.png"
    metrics_path = output_dir / "metrics.json"
    summary_path = output_dir / "summary.json"
    tracks_path = output_dir / "tracks.csv"
    provenance_path = output_dir / "provenance.json"

    Image.fromarray(labels[0].astype(np.uint16)).save(mask_path)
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
        "porosity": round(
            float(
                sum(item["area_px"] for item in rows)
                / (frames[0].shape[0] * frames[0].shape[1])
            ),
            6,
        ),
        "size_histogram": {
            "bins": [_bin_label(value) for value in bin_edges],
            "counts": distribution.astype(int).tolist(),
        },
        "objects": rows[:5000],
    }

    summary: dict[str, Any] = {
        "schema_version": "polymer-scope.pore.summary/v1",
        "provider": "classical",
        "algorithm": "otsu-morphology-regionprops",
        "synthetic": source_meta["synthetic"],
        "source_files": source_meta["files"],
        "image_shape": list(frames[0].shape),
        "object_count": int(len(areas)),
        "track_count": int(tracking["track_count"]),
        "mean_track_displacement_px": tracking["mean_displacement"],
        "status": "completed",
        "quality_checks": {
            "non_empty_frames": len(frames),
            "valid_mask": bool(len(areas) > 0),
            "real_input": not source_meta["synthetic"],
        },
    }

    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    provenance_path.write_text(
        json.dumps(
            {
                "inputs": source_meta["files"],
                "synthetic": source_meta["synthetic"],
                "random_seed": source_meta.get("random_seed"),
                "parameters": {"min_area_px": min_area, "max_frames": max_frames},
                "versions": {"numpy": np.__version__},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    with tracks_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=[
                "frame",
                "label",
                "track_id",
                "centroid_y",
                "centroid_x",
                "area_px",
                "equivalent_diameter",
                "circularity",
                "solidity",
            ],
        )
        writer.writeheader()
        writer.writerows(tracking["rows"])

    return PoreAnalysisResult(
        summary=summary,
        metrics=metrics,
        outputs={
            "mask": mask_path,
            "overlay": overlay_path,
            "metrics": metrics_path,
            "summary": summary_path,
            "tracks": tracks_path,
            "provenance": provenance_path,
        },
    )


def _load_frames(dataset_dir: Path, *, max_frames: int) -> tuple[list[np.ndarray], dict[str, Any]]:
    files = (
        sorted(
            path
            for path in dataset_dir.rglob("*")
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        )
        if dataset_dir.exists()
        else []
    )
    frames: list[np.ndarray] = []
    source_files: list[dict[str, Any]] = []

    for path in files:
        try:
            with Image.open(path) as image:
                for index, page in enumerate(ImageSequence.Iterator(image)):
                    if len(frames) >= max_frames:
                        break
                    frames.append(_to_grayscale(page))
                    source_files.append(
                        {
                            "path": str(path.relative_to(dataset_dir)),
                            "page": index,
                            "sha256": _file_sha256(path),
                        }
                    )
        except (OSError, ValueError):
            continue
        if len(frames) >= max_frames:
            break

    if frames:
        return frames, {"synthetic": False, "files": source_files}

    frame = _synthetic_micrograph(seed=20261214)
    return [frame], {
        "synthetic": True,
        "files": [],
        "random_seed": 20261214,
        "reason": "No readable image files were found in the dataset.",
    }


def _to_grayscale(image: Image.Image) -> np.ndarray:
    converted = image.convert("L")
    array = np.asarray(converted, dtype=np.uint8)
    if max(array.shape) > 1400:
        scale = 1400 / max(array.shape)
        resized = converted.resize(
            (max(1, int(array.shape[1] * scale)), max(1, int(array.shape[0] * scale))),
            Image.Resampling.BILINEAR,
        )
        return np.asarray(resized, dtype=np.uint8)
    return array


def _synthetic_micrograph(*, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    height, width = 480, 640
    background = rng.normal(176, 14, (height, width))
    yy, xx = np.mgrid[:height, :width]
    background += 16 * np.sin(xx / 85) + 10 * np.cos(yy / 61)
    image = np.clip(background, 0, 255)

    for _ in range(92):
        radius = int(rng.integers(3, 18))
        center_y = int(rng.integers(radius + 2, height - radius - 2))
        center_x = int(rng.integers(radius + 2, width - radius - 2))
        rows, cols = draw.disk(
            (center_y, center_x),
            radius,
            shape=image.shape,
        )
        darkness = rng.uniform(42, 91)
        image[rows, cols] = np.minimum(image[rows, cols], darkness)
    return np.asarray(np.clip(image, 0, 255), dtype=np.uint8)


def _segment(frame: np.ndarray, *, min_area: int) -> np.ndarray:
    smoothed = filters.gaussian(frame, sigma=1.0, preserve_range=True)
    threshold = filters.threshold_otsu(smoothed)
    mask = smoothed < threshold
    mask = morphology.remove_small_objects(mask, max_size=min_area, connectivity=2)
    mask = morphology.remove_small_holes(mask, max_size=min_area, connectivity=2)
    mask = morphology.opening(mask, morphology.disk(1))
    mask = morphology.closing(mask, morphology.disk(1))
    mask = clear_border(mask)
    return measure.label(mask, connectivity=2)


def _quantify(
    labels: list[np.ndarray],
    shape: tuple[int, int],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    track_rows: list[dict[str, Any]] = []
    previous: dict[int, tuple[float, float]] = {}
    next_track_id = 1
    displacements: list[float] = []

    for frame_index, label_image in enumerate(labels):
        properties = measure.regionprops(label_image)
        current: dict[int, tuple[float, float]] = {}
        used_tracks: set[int] = set()
        for prop in properties:
            centroid_y, centroid_x = prop.centroid
            track_id = _match_track(previous, used_tracks, centroid_y, centroid_x)
            if track_id is None:
                track_id = next_track_id
                next_track_id += 1
            else:
                used_tracks.add(track_id)
                previous_y, previous_x = previous[track_id]
                displacements.append(
                    math.hypot(centroid_y - previous_y, centroid_x - previous_x)
                )

            current[track_id] = (centroid_y, centroid_x)
            perimeter = float(prop.perimeter or 0.0)
            circularity = (
                4.0 * math.pi * float(prop.area) / (perimeter**2) if perimeter else 0.0
            )
            row = {
                "frame": frame_index,
                "label": int(prop.label),
                "track_id": track_id,
                "centroid_y": round(centroid_y, 3),
                "centroid_x": round(centroid_x, 3),
                "area_px": int(prop.area),
                "equivalent_diameter": round(float(prop.equivalent_diameter_area), 4),
                "circularity": round(circularity, 5),
                "solidity": round(float(prop.solidity), 5),
            }
            track_rows.append(row)
            rows.append(
                {
                    "frame": frame_index,
                    "track_id": track_id,
                    "area_px": row["area_px"],
                    "equivalent_diameter_px": row["equivalent_diameter"],
                    "circularity": row["circularity"],
                    "solidity": row["solidity"],
                    "centroid_y": row["centroid_y"],
                    "centroid_x": row["centroid_x"],
                }
            )
        previous = current

    return rows, {
        "rows": track_rows,
        "areas": [row["area_px"] for row in rows],
        "equivalent_diameters": [row["equivalent_diameter_px"] for row in rows],
        "circularities": [row["circularity"] for row in rows],
        "solidities": [row["solidity"] for row in rows],
        "track_count": next_track_id - 1,
        "mean_displacement": round(float(np.mean(displacements)) if displacements else 0.0, 4),
        "image_area": shape[0] * shape[1],
    }


def _match_track(
    previous: dict[int, tuple[float, float]],
    used_tracks: set[int],
    y: float,
    x: float,
) -> int | None:
    if not previous:
        return None
    best: tuple[float, int] | None = None
    for track_id, (previous_y, previous_x) in previous.items():
        if track_id in used_tracks:
            continue
        distance = math.hypot(y - previous_y, x - previous_x)
        if distance <= 45 and (best is None or distance < best[0]):
            best = (distance, track_id)
    return None if best is None else best[1]


def _overlay(frame: np.ndarray, labels: np.ndarray) -> np.ndarray:
    rgb = np.repeat(frame[:, :, None], 3, axis=2).astype(np.float32)
    boundaries = morphology.dilation(labels > 0, morphology.disk(1)) & (labels == 0)
    rgb[boundaries] = np.array([236, 82, 71], dtype=np.float32)
    return np.clip(rgb, 0, 255).astype(np.uint8)


def _distribution(values: np.ndarray) -> dict[str, float | int | None]:
    if not len(values):
        return {
            "count": 0,
            "mean": None,
            "median": None,
            "p10": None,
            "p90": None,
            "p95": None,
            "min": None,
            "max": None,
        }
    return {
        "count": int(len(values)),
        "mean": round(float(np.mean(values)), 4),
        "median": round(float(np.median(values)), 4),
        "p10": round(float(np.percentile(values, 10)), 4),
        "p90": round(float(np.percentile(values, 90)), 4),
        "p95": round(float(np.percentile(values, 95)), 4),
        "min": round(float(np.min(values)), 4),
        "max": round(float(np.max(values)), 4),
    }


def _bin_label(value: float) -> str:
    if math.isinf(value):
        return ">28"
    return f"{value:g}"


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def file_sha256(path: Path) -> str:
    return _file_sha256(path)


def json_text(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)
