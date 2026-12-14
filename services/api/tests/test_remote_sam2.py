import io
import json
import zipfile

import httpx
import numpy as np
import pytest
from PIL import Image

from app.core.config import settings
from app.services.remote_sam2 import RemoteSam2Error, analyze_remote_sam2


def _image_bytes(size: tuple[int, int] = (64, 64)) -> bytes:
    image = Image.new("L", size, 210)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _worker_bundle(shape: tuple[int, int] = (64, 64)) -> bytes:
    labels = np.zeros(shape, dtype=np.uint16)
    labels[10:22, 12:25] = 1
    labels[36:48, 40:52] = 2
    masks = io.BytesIO()
    Image.fromarray(labels).save(masks, format="TIFF")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr("masks.tiff", masks.getvalue())
        bundle.writestr(
            "summary.json",
            json.dumps(
                {
                    "provider": "remote-sam2",
                    "frame_count": 1,
                    "mask_counts": [2],
                    "checkpoint": "test.pt",
                    "model_config": "test.yaml",
                }
            ),
        )
        bundle.writestr("provenance.json", json.dumps({"model": {"checkpoint": "test.pt"}}))
    return output.getvalue()


@pytest.mark.asyncio
async def test_remote_sam2_sends_frame_and_resolution_contract(tmp_path, monkeypatch) -> None:
    dataset_dir = tmp_path / "dataset"
    output_dir = tmp_path / "output"
    dataset_dir.mkdir()
    (dataset_dir / "frame-000.png").write_bytes(_image_bytes((320, 160)))
    result_bundle = _worker_bundle((32, 64))

    async def handler(request: httpx.Request) -> httpx.Response:
        body = await request.aread()
        assert b'"max_frames": 1' in body
        assert b'"max_image_dimension": 64' in body
        return httpx.Response(200, content=result_bundle)

    monkeypatch.setattr(settings, "remote_sam2_url", "http://sam2-worker.test")
    result = await analyze_remote_sam2(
        dataset_dir=dataset_dir,
        output_dir=output_dir,
        config={"max_frames": 1, "max_image_dimension": 64, "min_area_px": 8},
        transport=httpx.MockTransport(handler),
    )

    assert result.summary["image_shape"] == [32, 64]
    assert result.summary["source_files"][0]["width"] == 64
    assert result.summary["source_files"][0]["height"] == 32
    assert result.metrics["frame_count_analyzed"] == 1


@pytest.mark.asyncio
async def test_remote_sam2_contract_creates_traceable_artifacts(tmp_path, monkeypatch) -> None:
    dataset_dir = tmp_path / "dataset"
    output_dir = tmp_path / "output"
    dataset_dir.mkdir()
    (dataset_dir / "frame-000.png").write_bytes(_image_bytes())
    result_bundle = _worker_bundle()

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/segment"
        assert request.headers["x-worker-token"] == "test-token"
        return httpx.Response(200, content=result_bundle)

    monkeypatch.setattr(settings, "remote_sam2_url", "http://sam2-worker.test")
    monkeypatch.setattr(settings, "remote_sam2_token", "test-token")
    result = await analyze_remote_sam2(
        dataset_dir=dataset_dir,
        output_dir=output_dir,
        config={"min_area_px": 8},
        transport=httpx.MockTransport(handler),
    )

    assert result.summary["provider"] == "remote-sam2"
    assert result.summary["synthetic"] is False
    assert result.metrics["object_count"] == 2
    assert result.metrics["frame_count_analyzed"] == 1
    assert {
        "mask",
        "mask_labels",
        "metrics",
        "tracks",
        "events",
        "timeline",
        "provenance",
    } <= set(result.outputs)
    with Image.open(result.outputs["mask"]) as preview:
        assert preview.mode == "RGB"
        preview_pixels = np.asarray(preview)
    assert int(preview_pixels.max()) > 16
    with Image.open(result.outputs["mask_labels"]) as raw_labels:
        assert raw_labels.format == "TIFF"
        labels = np.asarray(raw_labels)
    assert np.all(labels[10:22, 12:25] == 1)
    assert np.all(labels[36:48, 40:52] == 2)
    assert all(path.is_file() for path in result.outputs.values())
    provenance = json.loads(result.outputs["provenance"].read_text(encoding="utf-8"))
    assert provenance["remote_response_sha256"]


@pytest.mark.asyncio
async def test_remote_sam2_rejects_synthetic_dataset(tmp_path, monkeypatch) -> None:
    dataset_dir = tmp_path / "empty"
    dataset_dir.mkdir()
    monkeypatch.setattr(settings, "remote_sam2_url", "http://sam2-worker.test")

    with pytest.raises(RemoteSam2Error, match="synthetic fallback is disabled"):
        await analyze_remote_sam2(
            dataset_dir=dataset_dir,
            output_dir=tmp_path / "output",
            config={},
        )
