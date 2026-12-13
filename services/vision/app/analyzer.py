from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from PIL import Image, ImageSequence

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}
DEFAULT_MAX_IMAGE_DIMENSION = 1400
MIN_MAX_IMAGE_DIMENSION = 64
MAX_MAX_IMAGE_DIMENSION = 8192


class MaskGenerator(Protocol):
    def generate(self, image: np.ndarray) -> list[dict[str, Any]]: ...


def segment_archive(
    *,
    archive_bytes: bytes,
    segmenter: MaskGenerator,
    config: dict[str, Any],
    checkpoint: Path,
    model_config: str,
    max_frames: int,
    max_uncompressed_bytes: int,
) -> bytes:
    requested_max_frames = max(1, int(config.get("max_frames", max_frames)))
    effective_max_frames = min(max_frames, requested_max_frames)
    max_image_dimension = min(
        MAX_MAX_IMAGE_DIMENSION,
        max(
            MIN_MAX_IMAGE_DIMENSION,
            int(config.get("max_image_dimension", DEFAULT_MAX_IMAGE_DIMENSION)),
        ),
    )
    frames, source_files = _read_archive_frames(
        archive_bytes,
        max_frames=effective_max_frames,
        max_image_dimension=max_image_dimension,
        max_uncompressed_bytes=max_uncompressed_bytes,
    )
    min_area = max(1, int(config.get("min_area_px", 36)))
    labels: list[np.ndarray] = []
    mask_counts: list[int] = []

    for _, rgb in frames:
        annotations = segmenter.generate(rgb)
        label_image = np.zeros(rgb.shape[:2], dtype=np.uint16)
        accepted = 0
        next_label = 1
        for annotation in sorted(
            annotations,
            key=lambda item: int(item.get("area", 0)),
            reverse=True,
        ):
            mask = np.asarray(annotation.get("segmentation"), dtype=bool)
            if mask.shape != label_image.shape or int(mask.sum()) < min_area:
                continue
            available = mask & (label_image == 0)
            if int(available.sum()) < min_area:
                continue
            label_image[available] = next_label
            next_label += 1
            accepted += 1
        labels.append(label_image)
        mask_counts.append(accepted)

    mask_buffer = io.BytesIO()
    images = [Image.fromarray(label.astype(np.uint16)) for label in labels]
    images[0].save(mask_buffer, save_all=True, append_images=images[1:], format="TIFF")
    summary = {
        "schema_version": "polymer-scope.sam2.masks/v1",
        "provider": "remote-sam2",
        "algorithm": "sam2.1-automatic-mask-generator",
        "frame_count": len(labels),
        "mask_counts": mask_counts,
        "source_files": source_files,
        "checkpoint": checkpoint.name,
        "model_config": model_config,
    }
    provenance = {
        "inputs": source_files,
        "parameters": {
            "min_area_px": min_area,
            "max_frames": effective_max_frames,
            "max_image_dimension": max_image_dimension,
        },
        "model": {
            "checkpoint": str(checkpoint),
            "config": model_config,
        },
        "outputs": {
            "masks_tiff": "masks.tiff",
            "frame_count": len(labels),
        },
    }

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr("masks.tiff", mask_buffer.getvalue())
        bundle.writestr("summary.json", json.dumps(summary, ensure_ascii=False, indent=2))
        bundle.writestr("provenance.json", json.dumps(provenance, ensure_ascii=False, indent=2))
    return output.getvalue()


def _read_archive_frames(
    archive_bytes: bytes,
    *,
    max_frames: int,
    max_image_dimension: int,
    max_uncompressed_bytes: int,
) -> tuple[list[tuple[str, np.ndarray]], list[dict[str, Any]]]:
    frames: list[tuple[str, np.ndarray]] = []
    source_files: list[dict[str, Any]] = []
    try:
        bundle = zipfile.ZipFile(io.BytesIO(archive_bytes))
    except zipfile.BadZipFile as exc:
        raise ValueError("Uploaded dataset is not a valid ZIP archive") from exc

    with bundle:
        members = [
            item
            for item in bundle.infolist()
            if not item.is_dir()
            and Path(item.filename).suffix.lower() in IMAGE_SUFFIXES
            and not item.filename.startswith("/")
            and ".." not in Path(item.filename).parts
        ]
        total_uncompressed = sum(item.file_size for item in members)
        if total_uncompressed > max_uncompressed_bytes:
            raise ValueError("Dataset archive exceeds the uncompressed size limit")
        for member in sorted(members, key=lambda item: item.filename):
            if len(frames) >= max_frames:
                break
            try:
                with Image.open(io.BytesIO(bundle.read(member))) as image:
                    for page_index, page in enumerate(ImageSequence.Iterator(image)):
                        if len(frames) >= max_frames:
                            break
                        rgb = _to_rgb(page, max_dimension=max_image_dimension)
                        frames.append((member.filename, rgb))
                        source_files.append(
                            {
                                "path": member.filename,
                                "page": page_index,
                                "width": int(rgb.shape[1]),
                                "height": int(rgb.shape[0]),
                            }
                        )
            except (OSError, ValueError):
                continue

    if not frames:
        raise ValueError("Dataset archive contains no readable image frames")
    return frames, source_files


def _to_rgb(image: Image.Image, *, max_dimension: int) -> np.ndarray:
    converted = image.convert("RGB")
    array = np.asarray(converted, dtype=np.uint8)
    if max(array.shape[:2]) <= max_dimension:
        return array
    scale = max_dimension / max(array.shape[:2])
    resized = converted.resize(
        (max(1, int(array.shape[1] * scale)), max(1, int(array.shape[0] * scale))),
        Image.Resampling.BILINEAR,
    )
    return np.asarray(resized, dtype=np.uint8)
