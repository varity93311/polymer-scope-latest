import io
import json
import zipfile
from typing import Any

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageSequence

from app.main import app
from app.sam2_adapter import Sam2SourceUnavailable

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
    assert response.json()["endpoint"] == "/v1/segment"


def test_segment_endpoint_reports_unavailable_inference(monkeypatch) -> None:
    def unavailable_segmenter() -> None:
        raise Sam2SourceUnavailable("Checkpoint not found")

    monkeypatch.setattr("app.main.get_segmenter", unavailable_segmenter)
    response = client.post(
        "/v1/segment",
        files={"archive": ("frames.zip", b"not-a-zip", "application/zip")},
    )
    assert response.status_code == 503


class _FakeSegmenter:
    def generate(self, image: np.ndarray) -> list[dict[str, Any]]:
        yy, xx = np.ogrid[: image.shape[0], : image.shape[1]]
        masks = [
            (yy - 14) ** 2 + (xx - 16) ** 2 <= 7**2,
            (yy - 30) ** 2 + (xx - 33) ** 2 <= 6**2,
        ]
        return [
            {"segmentation": mask, "area": int(mask.sum()), "predicted_iou": 0.92} for mask in masks
        ]


def test_segment_endpoint_returns_masks_tiff(monkeypatch) -> None:
    monkeypatch.setattr("app.main.get_segmenter", lambda: _FakeSegmenter())
    image_buffer = io.BytesIO()
    Image.new("RGB", (48, 48), (210, 210, 210)).save(image_buffer, format="PNG")
    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w") as archive:
        archive.writestr("frame-000.png", image_buffer.getvalue())

    response = client.post(
        "/v1/segment",
        files={"archive": ("frames.zip", archive_buffer.getvalue(), "application/zip")},
        data={"config": json.dumps({"min_area_px": 8})},
    )

    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as bundle:
        summary = json.loads(bundle.read("summary.json"))
        assert summary["provider"] == "remote-sam2"
        assert summary["mask_counts"] == [2]
        with Image.open(io.BytesIO(bundle.read("masks.tiff"))) as masks:
            pages = list(ImageSequence.Iterator(masks))
            assert len(pages) == 1
            labels = np.asarray(pages[0])
            assert set(np.unique(labels)) == {0, 1, 2}


class _CenteredSegmenter:
    def generate(self, image: np.ndarray) -> list[dict[str, Any]]:
        height, width = image.shape[:2]
        yy, xx = np.ogrid[:height, :width]
        radius = max(2, min(height, width) // 8)
        mask = (yy - height // 2) ** 2 + (xx - width // 2) ** 2 <= radius**2
        return [{"segmentation": mask, "area": int(mask.sum()), "predicted_iou": 0.92}]


def test_segment_endpoint_honors_frame_and_resolution_limits(monkeypatch) -> None:
    monkeypatch.setattr("app.main.get_segmenter", lambda: _CenteredSegmenter())
    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w") as archive:
        for index in range(2):
            image_buffer = io.BytesIO()
            Image.new("RGB", (160, 120), (210, 210, 210)).save(
                image_buffer,
                format="PNG",
            )
            archive.writestr(f"frame-{index:03d}.png", image_buffer.getvalue())

    response = client.post(
        "/v1/segment",
        files={"archive": ("frames.zip", archive_buffer.getvalue(), "application/zip")},
        data={"config": json.dumps({"min_area_px": 8, "max_frames": 1, "max_image_dimension": 64})},
    )

    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as bundle:
        summary = json.loads(bundle.read("summary.json"))
        assert summary["frame_count"] == 1
        assert summary["source_files"][0]["width"] == 64
        assert summary["source_files"][0]["height"] == 48
        with Image.open(io.BytesIO(bundle.read("masks.tiff"))) as masks:
            page = np.asarray(next(ImageSequence.Iterator(masks)))
            assert page.shape == (48, 64)
            assert set(np.unique(page)) == {0, 1}
