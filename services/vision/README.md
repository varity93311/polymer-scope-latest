# PolymerScope vision worker

This service is the only place that imports SAM2 source directly. It resolves the pinned submodule at `third_party/sam2` through the local `uv` source setting.

```powershell
cd services/vision
uv sync
uv run uvicorn app.main:app --reload --port 8100
```

The default sync installs only the lightweight API and test dependencies. Install the inference extra only on a machine with the required PyTorch and CUDA environment:

```powershell
uv sync --extra inference
```
