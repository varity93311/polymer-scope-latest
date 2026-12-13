# PolymerScope AI

材料微观结构智能研发平台的工作名称。目标不是复制一个通用图像工具，而是把数据接入、显微图像分析、实验追踪、模型注册、工作流编排和实验决策放进同一个可追溯工作区。

## Current build

- Next.js 16 + React 19 + TypeScript 工作台
- FastAPI + SQLAlchemy + SQLite 本地算法服务
- 数据集导入、SHA-256 指纹、运行记录和 `api online/offline` 状态
- SAM2 源码以 Git submodule 固定在 `third_party/sam2`，业务平台独立于上游代码
- 桌面端和移动端 Playwright 验收

## Architecture

```text
Next.js workspace
  |  /backend/* proxy
  v
FastAPI control plane
  |-- SQLAlchemy metadata store
  |-- local object storage with checksums
  |-- run and capability contracts
  v
Replaceable workers (planned)
  |-- SAM2 segmentation and tracking
  |-- TrackMate / scikit-image quantification
  |-- MLflow experiment tracking
  |-- Prefect orchestration
  |-- Optuna / agent decision layer
```

The control plane never owns tensors. Vision and modelling work run behind service boundaries so GPU hosts, model versions, and orchestration backends can change without rewriting the product.

## Run locally

Prerequisites: Node.js 20+, pnpm 10+, Python 3.12+, uv.

Clone the platform and all pinned GitHub sources:

```powershell
git clone --recurse-submodules https://github.com/varity93311/polymer-scope.git
cd polymer-scope
```

If the repository was cloned without `--recurse-submodules`, restore upstream source before installing:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap-upstreams.ps1
```

Install the application dependencies:

```powershell
pnpm install
cd services/api
uv sync
cd ../vision
uv sync
cd ../..
pnpm dev
```

In another terminal:

```powershell
cd services/api
uv run uvicorn app.main:app --reload --port 8000
```

Or open this folder in VS Code and run the task `Full stack: PolymerScope`.

- Web: `http://127.0.0.1:3000`
- OpenAPI: `http://127.0.0.1:8000/docs`
- API health: `http://127.0.0.1:8000/health`
- Vision worker health: `http://127.0.0.1:8100/health`

## Verification

```powershell
pnpm lint
pnpm exec tsc --noEmit
pnpm build
pnpm test:e2e
cd services/api
uv run ruff check .
uv run pytest -q
cd ../vision
uv run ruff check .
uv run pytest -q
```

## Environment limits

This machine currently has no NVIDIA GPU, CUDA runtime, Docker, or usable WSL. The product and control plane run locally, but real SAM2 inference cannot be called until a CUDA host or remote GPU worker is provided.

## Documents

- [Architecture](docs/ARCHITECTURE.md)
- [Upstream source policy](docs/UPSTREAMS.md)
- [Technology radar](docs/TECHNOLOGY_RADAR.md)
- [Roadmap](docs/ROADMAP.md)
- [API service](services/api/README.md)
