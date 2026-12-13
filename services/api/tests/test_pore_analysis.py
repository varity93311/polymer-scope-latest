import numpy as np
from PIL import Image, ImageDraw
from skimage.draw import disk

from app.services.pore_analysis import _quantify
from app.services.zstack_analysis import analyze_zstack


def _labels(*objects: tuple[int, int, int]) -> np.ndarray:
    labels = np.zeros((64, 64), dtype=np.int32)
    for label, y, x in objects:
        if label:
            rows, cols = disk((y, x), 8, shape=labels.shape)
            labels[rows, cols] = label
    return labels


def test_lineage_tracking_reports_merge_split_birth_and_death() -> None:
    labels = [
        _labels((1, 21, 21), (2, 42, 42)),
        _labels((1, 21, 21), (2, 42, 42)),
        _labels((1, 21, 21), (1, 42, 42)),
        _labels((1, 21, 21), (2, 42, 42), (3, 10, 52)),
        _labels((1, 21, 21), (2, 42, 42)),
    ]

    _, tracking = _quantify(labels, (64, 64))
    event_types = [event["type"] for event in tracking["events"]]

    assert tracking["track_count"] >= 2
    assert event_types.count("merge") >= 1
    assert event_types.count("split") >= 1
    assert "birth" in event_types
    assert "death" in event_types
    assert len(tracking["timeline"]) == len(labels)
    assert tracking["timeline"][2]["merge_count"] == 1
    assert tracking["timeline"][3]["split_count"] >= 1


def test_zstack_reconstruction_creates_volume_and_pore_network(tmp_path) -> None:
    dataset_dir = tmp_path / "dataset"
    output_dir = tmp_path / "output"
    dataset_dir.mkdir()
    for index in range(7):
        image = Image.new("L", (96, 96), 210)
        draw = ImageDraw.Draw(image)
        radius = 15 - abs(index - 3)
        draw.ellipse(
            (48 - radius, 48 - radius, 48 + radius, 48 + radius),
            fill=25,
        )
        image.save(dataset_dir / f"slice-{index:03d}.png")

    result = analyze_zstack(
        dataset_dir=dataset_dir,
        output_dir=output_dir,
        config={"min_area_px": 12, "xy_scale_um": 0.5, "z_scale_um": 1.5},
    )

    assert result.summary["analysis_mode"] == "z_stack"
    assert result.metrics["object_count_3d"] >= 1
    assert result.metrics["network"]["node_count"] >= 1
    assert {"volume", "network", "pore_objects"} <= set(result.outputs)
    assert (output_dir / "volume-labels.tiff").is_file()
    assert (output_dir / "pore-network.json").is_file()
