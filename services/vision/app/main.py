import os
from pathlib import Path

from fastapi import FastAPI

ROOT = Path(__file__).resolve().parents[3]
SAM2_SOURCE = ROOT / "third_party" / "sam2"

app = FastAPI(title="PolymerScope Vision Worker", version="0.1.0")


@app.get("/health")
def health() -> dict[str, object]:
    checkpoint_dir = SAM2_SOURCE / "checkpoints"
    checkpoints = (
        sorted(path.name for path in checkpoint_dir.glob("*.pt"))
        if checkpoint_dir.exists()
        else []
    )
    return {
        "status": "ok",
        "mode": "source-ready",
        "sam2_source": SAM2_SOURCE.exists(),
        "checkpoints": checkpoints,
        "cuda_requested": os.environ.get("POLYMER_SCOPE_DEVICE", "cuda"),
    }


@app.get("/capabilities")
def capabilities() -> dict[str, object]:
    return {
        "source": "facebookresearch/sam2",
        "fork": "varity93311/sam2",
        "integration": "Python source + editable uv dependency",
        "features": ["image prompts", "video propagation", "mask tracking", "fine-tuning"],
    }
