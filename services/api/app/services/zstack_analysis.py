from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from skimage import measure

from app.services.pore_analysis import (
    PoreAnalysisResult,
    _bin_label,
    _distribution,
    _load_frames,
    _mask_preview,
    _overlay,
    _segment,
    file_sha256,
)

MAX_3D_VOXELS = 48_000_000
MAX_3D_OBJECTS = 500


def analyze_zstack(
    *,
    dataset_dir: Path,
    output_dir: Path,
    config: dict[str, object] | None = None,
) -> PoreAnalysisResult:
    config = config or {}
    min_area = max(8, int(config.get("min_area_px", 36)))
    max_slices = min(64, max(2, int(config.get("max_frames", 32))))
    xy_scale_um = max(0.001, float(config.get("xy_scale_um", 1.0)))
    z_scale_um = max(0.001, float(config.get("z_scale_um", 1.0)))

    frames, source_meta = _load_frames(dataset_dir, max_frames=max_slices)
    labels = [_segment(frame, min_area=min_area) for frame in frames]
    label_volume = np.stack(labels)
    downsample = _downsample_volume(label_volume)
    if downsample < 1.0:
        resized = [
            np.asarray(
                Image.fromarray(slice_labels.astype(np.uint16)).resize(
                    (
                        max(1, int(slice_labels.shape[1] * downsample)),
                        max(1, int(slice_labels.shape[0] * downsample)),
                    ),
                    Image.Resampling.NEAREST,
                ),
                dtype=np.uint16,
            )
            for slice_labels in label_volume
        ]
        label_volume = np.stack(resized)
        frames = [
            np.asarray(
                Image.fromarray(frame).resize(
                    (label_volume.shape[2], label_volume.shape[1]),
                    Image.Resampling.BILINEAR,
                ),
                dtype=np.uint8,
            )
            for frame in frames
        ]
    effective_xy = xy_scale_um / max(downsample, 1e-9)
    effective_z = z_scale_um

    binary = label_volume > 0
    objects_volume = measure.label(binary, connectivity=3)
    properties = sorted(
        measure.regionprops(objects_volume),
        key=lambda item: int(item.area),
        reverse=True,
    )[:MAX_3D_OBJECTS]

    voxel_volume_um3 = effective_xy**2 * effective_z
    objects: list[dict[str, Any]] = []
    for index, prop in enumerate(properties, start=1):
        volume_um3 = float(prop.area) * voxel_volume_um3
        equivalent_diameter = 2.0 * (3.0 * volume_um3 / (4.0 * math.pi)) ** (1.0 / 3.0)
        equivalent_diameter_voxel = 2.0 * (3.0 * float(prop.area) / (4.0 * math.pi)) ** (1.0 / 3.0)
        sphericity = _sphericity(objects_volume, prop, effective_xy, effective_z)
        centroid_z, centroid_y, centroid_x = prop.centroid
        objects.append(
            {
                "id": index,
                "voxel_count": int(prop.area),
                "volume_um3": round(volume_um3, 6),
                "equivalent_diameter_um": round(equivalent_diameter, 6),
                "equivalent_diameter_voxel": round(equivalent_diameter_voxel, 6),
                "sphericity": round(sphericity, 6),
                "centroid_z_um": round(centroid_z * effective_z, 6),
                "centroid_y_um": round(centroid_y * effective_xy, 6),
                "centroid_x_um": round(centroid_x * effective_xy, 6),
                "bbox": [int(value) for value in prop.bbox],
            }
        )

    network = _pore_network(objects)
    diameters = np.asarray(
        [item["equivalent_diameter_um"] for item in objects],
        dtype=float,
    )
    diameters_voxel = np.asarray(
        [item["equivalent_diameter_voxel"] for item in objects],
        dtype=float,
    )
    volumes = np.asarray([item["volume_um3"] for item in objects], dtype=float)
    sphericities = np.asarray([item["sphericity"] for item in objects], dtype=float)
    histogram, bin_edges = np.histogram(
        diameters,
        bins=[0, 2, 4, 8, 12, 20, 32, math.inf],
    )

    metrics: dict[str, Any] = {
        "object_count": len(objects),
        "object_count_3d": len(objects),
        "slice_count": label_volume.shape[0],
        "porosity": round(float(binary.mean()), 6),
        "voxel_volume_um3": round(voxel_volume_um3, 9),
        "volume_um3": _distribution(volumes),
        "equivalent_diameter_um": _distribution(diameters),
        "equivalent_diameter_px": _distribution(diameters_voxel),
        "sphericity": _distribution(sphericities),
        "size_histogram": {
            "bins": [_bin_label(value) for value in bin_edges],
            "counts": histogram.astype(int).tolist(),
        },
        "network": {
            "node_count": len(network["nodes"]),
            "edge_count": len(network["edges"]),
            "component_count": network["component_count"],
            "mean_degree": network["mean_degree"],
            "largest_component_nodes": network["largest_component_nodes"],
        },
        "objects": objects,
    }
    summary: dict[str, Any] = {
        "schema_version": "polymer-scope.zstack.summary/v1",
        "provider": "classical",
        "algorithm": "z-stack-otsu-morphology-3d-network",
        "analysis_mode": "z_stack",
        "synthetic": source_meta["synthetic"],
        "source_files": source_meta["files"],
        "image_shape": list(frames[0].shape),
        "slice_count": label_volume.shape[0],
        "object_count": len(objects),
        "track_count": 0,
        "downsample_factor": downsample,
        "calibration": {"xy_um": effective_xy, "z_um": effective_z},
        "network_edge_count": len(network["edges"]),
        "status": "completed",
        "quality_checks": {
            "non_empty_slices": len(frames),
            "valid_volume": bool(objects),
            "real_input": not source_meta["synthetic"],
        },
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    mask_path = output_dir / "mask.png"
    mask_labels_path = output_dir / "mask-labels.tiff"
    overlay_path = output_dir / "overlay.png"
    metrics_path = output_dir / "metrics.json"
    summary_path = output_dir / "summary.json"
    volume_path = output_dir / "volume-labels.tiff"
    network_path = output_dir / "pore-network.json"
    objects_path = output_dir / "pore-objects.csv"
    provenance_path = output_dir / "provenance.json"

    mask_labels = label_volume.max(axis=0)
    Image.fromarray(_mask_preview(mask_labels)).save(mask_path)
    Image.fromarray(mask_labels.astype(np.uint16)).save(mask_labels_path)
    Image.fromarray(_overlay(frames[0], label_volume[0])).save(overlay_path)
    volume_images = [
        Image.fromarray(slice_labels.astype(np.uint16)) for slice_labels in label_volume
    ]
    volume_images[0].save(volume_path, save_all=True, append_images=volume_images[1:])
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    network_path.write_text(json.dumps(network, ensure_ascii=False, indent=2), encoding="utf-8")
    provenance_path.write_text(
        json.dumps(
            {
                "inputs": source_meta["files"],
                "synthetic": source_meta["synthetic"],
                "parameters": {
                    "min_area_px": min_area,
                    "max_slices": max_slices,
                    "xy_scale_um": xy_scale_um,
                    "z_scale_um": z_scale_um,
                    "downsample_factor": downsample,
                },
                "versions": {"numpy": np.__version__},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    with objects_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(objects[0]) if objects else ["id"])
        writer.writeheader()
        writer.writerows(objects)

    return PoreAnalysisResult(
        summary=summary,
        metrics=metrics,
        outputs={
            "mask": mask_path,
            "mask_labels": mask_labels_path,
            "overlay": overlay_path,
            "metrics": metrics_path,
            "summary": summary_path,
            "volume": volume_path,
            "network": network_path,
            "pore_objects": objects_path,
            "provenance": provenance_path,
        },
    )


def _downsample_volume(volume: np.ndarray) -> float:
    total = int(np.prod(volume.shape))
    if total <= MAX_3D_VOXELS:
        return 1.0
    return (MAX_3D_VOXELS / total) ** (1.0 / 3.0)


def _sphericity(
    volume: np.ndarray,
    prop: measure.RegionProperties,
    xy_scale_um: float,
    z_scale_um: float,
) -> float:
    if prop.area <= 1:
        return 0.0
    local = np.pad((volume[prop.slice] == prop.label).astype(np.float32), 1)
    try:
        vertices, faces, _, _ = measure.marching_cubes(local, level=0.5)
        physical_vertices = vertices * np.asarray(
            [z_scale_um, xy_scale_um, xy_scale_um],
            dtype=float,
        )
        triangles = physical_vertices[faces]
        surface_area = 0.5 * float(
            np.linalg.norm(
                np.cross(
                    triangles[:, 1] - triangles[:, 0],
                    triangles[:, 2] - triangles[:, 0],
                ),
                axis=1,
            ).sum()
        )
        if surface_area <= 0:
            return 0.0
        volume_um3 = prop.area * xy_scale_um**2 * z_scale_um
        return min(
            1.0,
            math.pi ** (1.0 / 3.0) * (6.0 * volume_um3) ** (2.0 / 3.0) / surface_area,
        )
    except (RuntimeError, ValueError):
        return 0.0


def _pore_network(
    objects: list[dict[str, Any]],
) -> dict[str, Any]:
    if not objects:
        return {
            "nodes": [],
            "edges": [],
            "component_count": 0,
            "mean_degree": 0.0,
            "largest_component_nodes": 0,
        }
    points = np.asarray(
        [
            (
                item["centroid_z_um"],
                item["centroid_y_um"],
                item["centroid_x_um"],
            )
            for item in objects
        ],
        dtype=float,
    )
    diameters = np.asarray([item["equivalent_diameter_um"] for item in objects], dtype=float)
    connection_threshold_um = max(float(np.median(diameters)) * 1.8, 1.0)
    parent = list(range(len(objects)))

    def find(value: int) -> int:
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    edges: list[dict[str, Any]] = []
    degree = np.zeros(len(objects), dtype=int)
    seen: set[tuple[int, int]] = set()
    for index, point in enumerate(points):
        distances = np.sqrt(np.sum((points - point) ** 2, axis=1))
        distances[index] = np.inf
        for neighbor in np.argsort(distances)[:3]:
            pair = tuple(sorted((index, int(neighbor))))
            distance = float(distances[neighbor])
            if pair in seen or distance > connection_threshold_um:
                continue
            seen.add(pair)
            degree[index] += 1
            degree[neighbor] += 1
            union(index, int(neighbor))
            edges.append(
                {
                    "source": index + 1,
                    "target": int(neighbor) + 1,
                    "length_um": round(distance, 6),
                }
            )

    components: dict[int, int] = {}
    for index in range(len(objects)):
        root = find(index)
        components[root] = components.get(root, 0) + 1
    nodes = [
        {
            "id": item["id"],
            "diameter_um": item["equivalent_diameter_um"],
            "volume_um3": item["volume_um3"],
            "centroid_z_um": item["centroid_z_um"],
            "centroid_y_um": item["centroid_y_um"],
            "centroid_x_um": item["centroid_x_um"],
        }
        for item in objects
    ]
    return {
        "nodes": nodes,
        "edges": edges,
        "component_count": len(components),
        "mean_degree": round(float(degree.mean()), 6) if len(degree) else 0.0,
        "largest_component_nodes": max(components.values(), default=0),
        "connection_threshold_um": round(connection_threshold_um, 6),
    }


def volume_sha256(path: Path) -> str:
    return file_sha256(path)
