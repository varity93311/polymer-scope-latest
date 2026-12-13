from pathlib import Path
from typing import Any


class Sam2SourceUnavailable(RuntimeError):
    pass


def build_image_predictor(checkpoint: Path, model_config: str) -> Any:
    """Load SAM2 lazily so the worker can start on machines without CUDA."""
    _, predictor = build_model_and_predictor(checkpoint, model_config)
    return predictor


def build_auto_mask_generator(
    checkpoint: Path,
    model_config: str,
    *,
    device: str | None = None,
    points_per_side: int = 16,
    pred_iou_threshold: float = 0.75,
    stability_score_threshold: float = 0.9,
) -> Any:
    try:
        from sam2.automatic_mask_generator import SAM2AutomaticMaskGenerator
    except ImportError as exc:
        raise Sam2SourceUnavailable(
            "SAM2 inference dependencies are not installed in this environment"
        ) from exc

    model, _ = build_model_and_predictor(checkpoint, model_config, device=device)
    return SAM2AutomaticMaskGenerator(
        model,
        points_per_side=points_per_side,
        pred_iou_thresh=pred_iou_threshold,
        stability_score_thresh=stability_score_threshold,
        output_mode="binary_mask",
    )


def build_model_and_predictor(
    checkpoint: Path,
    model_config: str,
    *,
    device: str | None = None,
) -> tuple[Any, Any]:
    if not checkpoint.exists():
        raise Sam2SourceUnavailable(f"Checkpoint not found: {checkpoint}")

    try:
        import torch
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor
    except ImportError as exc:
        raise Sam2SourceUnavailable(
            "SAM2 dependencies are not installed in this environment"
        ) from exc

    resolved_device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    model = build_sam2(model_config, str(checkpoint), device=resolved_device)
    return model, SAM2ImagePredictor(model)
