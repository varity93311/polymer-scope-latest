# PolymerScope vision worker

This service is the only place that imports SAM2 source directly. It resolves the pinned submodule at `third_party/sam2` through the local `uv` source setting and exposes `POST /v1/segment` to the control plane.

## Lightweight development

```powershell
cd services/vision
uv sync
uv run uvicorn app.main:app --reload --port 8100
```

This profile starts the HTTP worker and contract tests but does not install PyTorch or the SAM2 inference extra. `GET /health` reports `source-ready`, not `inference-ready`.

## GPU inference

Install the pinned inference extra on the GPU host:

```powershell
cd services/vision
uv sync --extra inference
$env:POLYMER_SCOPE_DEVICE = "cuda"
$env:POLYMER_SCOPE_SAM2_CHECKPOINT = "D:\models\sam2.1_hiera_large.pt"
$env:POLYMER_SCOPE_SAM2_MODEL_CONFIG = "configs/sam2.1/sam2.1_hiera_l.yaml"
$env:POLYMER_SCOPE_WORKER_TOKEN = "replace-with-a-long-random-token"
uv run uvicorn app.main:app --host 0.0.0.0 --port 8100
```

The checkpoint is intentionally not stored in Git. `GET /health` reports `inference-ready` only when both the SAM2 dependencies and the configured checkpoint exist.

## Environment

| Variable | Default | Purpose |
| --- | --- | --- |
| `POLYMER_SCOPE_DEVICE` | `cuda` | Torch device used for the model |
| `POLYMER_SCOPE_SAM2_CHECKPOINT` | SAM2 source `checkpoints/sam2.1_hiera_large.pt` | Model weights |
| `POLYMER_SCOPE_SAM2_MODEL_CONFIG` | `configs/sam2.1/sam2.1_hiera_l.yaml` | Hydra model config |
| `POLYMER_SCOPE_POINTS_PER_SIDE` | `16` | Automatic-mask prompt grid density |
| `POLYMER_SCOPE_PRED_IOU_THRESHOLD` | `0.75` | Mask quality threshold |
| `POLYMER_SCOPE_STABILITY_SCORE_THRESHOLD` | `0.90` | Mask stability threshold |
| `POLYMER_SCOPE_MAX_ARCHIVE_BYTES` | `536870912` | Compressed and uncompressed ZIP limit |
| `POLYMER_SCOPE_MAX_FRAMES` | `48` | Hard per-request frame limit |
| `POLYMER_SCOPE_WORKER_TOKEN` | unset | Optional `X-Worker-Token` requirement |

## Result contract

The request is multipart form data:

- `archive`: ZIP archive containing source microscopy images
- `config`: JSON object with at least `max_frames`, `max_image_dimension`, and `min_area_px`
- `X-Worker-Token`: required when `POLYMER_SCOPE_WORKER_TOKEN` is set

A successful response is a ZIP containing:

- `masks.tiff`: one `uint16` label image per input frame
- `summary.json`: frame count, mask counts, source dimensions, checkpoint, and model config
- `provenance.json`: input records, parameters, model identity, and output manifest

Missing dependencies or checkpoints return HTTP 503. Invalid archives, oversized inputs, bad JSON, and frame/shape contract violations fail explicitly.
