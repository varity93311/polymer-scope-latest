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
DEFAULT_MAX_IMAGE_DIMENSION = 1400
MIN_MAX_IMAGE_DIMENSION = 64
MAX_MAX_IMAGE_DIMENSION = 8192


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
        "provider": "classical",
        "algorithm": "otsu-morphology-regionprops",
        "synthetic": source_meta["synthetic"],
        "source_files": source_meta["files"],
        "image_shape": list(frames[0].shape),
        "object_count": int(len(areas)),
        "track_count": int(tracking["track_count"]),
        "mean_track_displacement_px": tracking["mean_displacement"],
        "lineage_events": {
            event_type: sum(event["type"] == event_type for event in tracking["events"])
            for event_type in ["birth", "death", "merge", "split"]
        },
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
                "event",
                "source_track_ids",
            ],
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


def _load_frames(
    dataset_dir: Path,
    *,
    max_frames: int,
    max_image_dimension: int | None = DEFAULT_MAX_IMAGE_DIMENSION,
) -> tuple[list[np.ndarray], dict[str, Any]]:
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
                    frame = _to_grayscale(page, max_dimension=max_image_dimension)
                    frames.append(frame)
                    source_files.append(
                        {
                            "path": str(path.relative_to(dataset_dir)),
                            "page": index,
                            "width": int(frame.shape[1]),
                            "height": int(frame.shape[0]),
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


def _to_grayscale(
    image: Image.Image,
    *,
    max_dimension: int | None = DEFAULT_MAX_IMAGE_DIMENSION,
) -> np.ndarray:
    converted = image.convert("L")
    array = np.asarray(converted, dtype=np.uint8)
    if max_dimension is not None and max(array.shape) > max_dimension:
        scale = max_dimension / max(array.shape)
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
    events: list[dict[str, Any]] = []
    timeline: list[dict[str, Any]] = []
    previous_labels: np.ndarray | None = None
    previous_tracks: dict[int, int] = {}
    previous_centroids: dict[int, tuple[float, float]] = {}
    previous_diameters: dict[int, float] = {}
    previous_count = 0
    next_track_id = 1
    displacements: list[float] = []
    image_area = shape[0] * shape[1]

    for frame_index, label_image in enumerate(labels):
        properties = measure.regionprops(label_image)
        provisional: list[dict[str, Any]] = []
        merge_sources: set[int] = set()
        growth_values: list[float] = []

        for prop in properties:
            centroid_y, centroid_x = prop.centroid
            overlaps = _overlap_tracks(prop.image, prop.slice, previous_labels, previous_tracks)
            source_track_ids = [track_id for _, track_id in overlaps]
            if overlaps:
                track_id = overlaps[0][1]
                previous_diameter = previous_diameters.get(track_id)
                event = "merge" if len(set(source_track_ids)) > 1 else None
            else:
                track_id = _match_track(previous_centroids, centroid_y, centroid_x)
                previous_diameter = (
                    previous_diameters.get(track_id) if track_id is not None else None
                )
                if track_id is None:
                    track_id = next_track_id
                    next_track_id += 1
                    event = "birth"
                    source_track_ids = []
                else:
                    event = None
                    source_track_ids = [track_id]

            diameter = float(prop.equivalent_diameter_area)
            if previous_diameter is not None:
                growth_values.append(diameter - previous_diameter)
            if len(set(source_track_ids)) > 1:
                event = "merge"
                merge_sources.update(source_track_ids)

            provisional.append(
                {
                    "prop": prop,
                    "track_id": track_id,
                    "source_track_ids": sorted(set(source_track_ids)),
                    "event": event,
                    "diameter": diameter,
                }
            )

        by_track: dict[int, list[dict[str, Any]]] = {}
        for item in provisional:
            by_track.setdefault(int(item["track_id"]), []).append(item)
        for parent_track, children in by_track.items():
            if len(children) < 2:
                continue
            children.sort(key=lambda item: int(item["prop"].area), reverse=True)
            for child in children[1:]:
                child_track = next_track_id
                next_track_id += 1
                child["track_id"] = child_track
                child["event"] = "split"
                events.append(
                    _event_row(
                        frame_index=frame_index,
                        event_type="split",
                        track_id=child_track,
                        source_track_ids=[parent_track],
                        centroid=child["prop"].centroid,
                        area=int(child["prop"].area),
                    )
                )

        current_centroids: dict[int, tuple[float, float]] = {}
        current_diameters: dict[int, float] = {}
        current_tracks: dict[int, int] = {}
        area_sum = 0
        for item in sorted(provisional, key=lambda entry: int(entry["prop"].area), reverse=True):
            prop = item["prop"]
            track_id = int(item["track_id"])
            centroid_y, centroid_x = prop.centroid
            perimeter = float(prop.perimeter or 0.0)
            circularity = 4.0 * math.pi * float(prop.area) / (perimeter**2) if perimeter else 0.0
            track_row = {
                "frame": frame_index,
                "label": int(prop.label),
                "track_id": track_id,
                "centroid_y": round(centroid_y, 3),
                "centroid_x": round(centroid_x, 3),
                "area_px": int(prop.area),
                "equivalent_diameter": round(float(item["diameter"]), 4),
                "circularity": round(circularity, 5),
                "solidity": round(float(prop.solidity), 5),
                "event": item["event"] or "tracked",
                "source_track_ids": "|".join(str(value) for value in item["source_track_ids"]),
            }
            track_rows.append(track_row)
            rows.append(
                {
                    "frame": frame_index,
                    "track_id": track_id,
                    "area_px": track_row["area_px"],
                    "equivalent_diameter_px": track_row["equivalent_diameter"],
                    "circularity": track_row["circularity"],
                    "solidity": track_row["solidity"],
                    "centroid_y": track_row["centroid_y"],
                    "centroid_x": track_row["centroid_x"],
                    "event": track_row["event"],
                }
            )
            current_tracks[int(prop.label)] = track_id
            current_centroids[track_id] = (centroid_y, centroid_x)
            current_diameters[track_id] = float(item["diameter"])
            area_sum += int(prop.area)
            if item["event"] == "birth":
                events.append(
                    _event_row(
                        frame_index=frame_index,
                        event_type="birth",
                        track_id=track_id,
                        source_track_ids=[],
                        centroid=(centroid_y, centroid_x),
                        area=int(prop.area),
                    )
                )
            elif item["event"] == "merge":
                events.append(
                    _event_row(
                        frame_index=frame_index,
                        event_type="merge",
                        track_id=track_id,
                        source_track_ids=item["source_track_ids"],
                        centroid=(centroid_y, centroid_x),
                        area=int(prop.area),
                    )
                )

        if previous_labels is not None:
            for previous_track in previous_tracks.values():
                if previous_track in current_centroids or previous_track in merge_sources:
                    continue
                events.append(
                    _event_row(
                        frame_index=frame_index,
                        event_type="death",
                        track_id=previous_track,
                        source_track_ids=[],
                        centroid=previous_centroids.get(previous_track, (0.0, 0.0)),
                        area=0,
                    )
                )
            for track_id in current_centroids:
                if track_id in previous_centroids:
                    previous_y, previous_x = previous_centroids[track_id]
                    current_y, current_x = current_centroids[track_id]
                    displacements.append(math.hypot(current_y - previous_y, current_x - previous_x))

        frame_events = [event for event in events if event["frame"] == frame_index]
        births = sum(event["type"] == "birth" for event in frame_events)
        deaths = sum(event["type"] == "death" for event in frame_events)
        merges = sum(event["type"] == "merge" for event in frame_events)
        splits = sum(event["type"] == "split" for event in frame_events)
        porosity = area_sum / image_area if image_area else 0.0
        timeline.append(
            {
                "frame": frame_index,
                "object_count": len(provisional),
                "porosity": round(porosity, 6),
                "birth_count": births,
                "death_count": deaths,
                "merge_count": merges,
                "split_count": splits,
                "nucleation_rate_per_frame_mpx": round(births / max(image_area / 1e6, 1e-9), 6),
                "growth_rate_px_per_frame": round(
                    float(np.mean(growth_values)) if growth_values else 0.0, 6
                ),
                "coalescence_rate": round(merges / max(previous_count, 1), 6),
            }
        )
        previous_labels = label_image
        previous_tracks = current_tracks
        previous_centroids = current_centroids
        previous_diameters = current_diameters
        previous_count = len(provisional)

    return rows, {
        "rows": track_rows,
        "events": events,
        "timeline": timeline,
        "areas": [row["area_px"] for row in rows],
        "equivalent_diameters": [row["equivalent_diameter_px"] for row in rows],
        "circularities": [row["circularity"] for row in rows],
        "solidities": [row["solidity"] for row in rows],
        "track_count": next_track_id - 1,
        "mean_displacement": round(float(np.mean(displacements)) if displacements else 0.0, 4),
        "image_area": image_area,
    }


def _overlap_tracks(
    region: np.ndarray,
    region_slice: tuple[slice, slice],
    previous_labels: np.ndarray | None,
    previous_tracks: dict[int, int],
) -> list[tuple[int, int]]:
    if previous_labels is None or not previous_tracks:
        return []
    crop = previous_labels[region_slice]
    labels, counts = np.unique(crop[region], return_counts=True)
    minimum_overlap = max(1, min(12, region.size // 50))
    matches = [
        (int(count), previous_tracks[int(label)])
        for label, count in zip(labels, counts, strict=True)
        if label and count >= minimum_overlap and int(label) in previous_tracks
    ]
    matches.sort(reverse=True)
    unique: list[tuple[int, int]] = []
    seen: set[int] = set()
    for count, track_id in matches:
        if track_id not in seen:
            unique.append((count, track_id))
            seen.add(track_id)
    return unique[:4]


def _event_row(
    *,
    frame_index: int,
    event_type: str,
    track_id: int,
    source_track_ids: list[int],
    centroid: tuple[float, float],
    area: int,
) -> dict[str, Any]:
    return {
        "frame": frame_index,
        "type": event_type,
        "track_id": track_id,
        "source_track_ids": "|".join(str(value) for value in source_track_ids),
        "centroid_y": round(float(centroid[0]), 3),
        "centroid_x": round(float(centroid[1]), 3),
        "area_px": area,
    }


def _match_track(
    previous: dict[int, tuple[float, float]],
    y: float,
    x: float,
) -> int | None:
    if not previous:
        return None
    best: tuple[float, int] | None = None
    for track_id, (previous_y, previous_x) in previous.items():
        distance = math.hypot(y - previous_y, x - previous_x)
        if distance <= 45 and (best is None or distance < best[0]):
            best = (distance, track_id)
    return None if best is None else best[1]


def _overlay(frame: np.ndarray, labels: np.ndarray) -> np.ndarray:
    rgb = np.repeat(frame[:, :, None], 3, axis=2).astype(np.float32)
    boundaries = morphology.dilation(labels > 0, morphology.disk(1)) & (labels == 0)
    rgb[boundaries] = np.array([236, 82, 71], dtype=np.float32)
    return np.clip(rgb, 0, 255).astype(np.uint8)


def _mask_preview(labels: np.ndarray) -> np.ndarray:
    preview = np.zeros((*labels.shape, 3), dtype=np.uint8)
    preview[:, :] = np.array([9, 16, 14], dtype=np.uint8)
    occupied = labels > 0
    if not np.any(occupied):
        return preview
    values = labels[occupied].astype(np.uint64)
    colors = np.empty((values.size, 3), dtype=np.uint8)
    colors[:, 0] = 52 + ((values * 89) % 180).astype(np.uint8)
    colors[:, 1] = 76 + ((values * 131) % 156).astype(np.uint8)
    colors[:, 2] = 68 + ((values * 173) % 160).astype(np.uint8)
    preview[occupied] = colors
    return preview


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
