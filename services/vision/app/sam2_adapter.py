from pathlib import Path
from typing import Any


class Sam2SourceUnavailable(RuntimeError):
    pass


def build_image_predictor(checkpoint: Path, model_config: str) -> Any:
    """Load SAM2 lazily so the worker can start on machines without CUDA."""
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

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = build_sam2(model_config, str(checkpoint), device=device)
    return SAM2ImagePredictor(model)
