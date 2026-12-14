# PolymerScope AI

材料微观结构智能研发平台的工作名称。目标不是复制一个通用图像工具，而是把数据接入、显微图像分析、实验追踪、模型注册、工作流编排和实验决策放进同一个可追溯工作区。

## Current build

- Next.js 16 + React 19 + TypeScript 工作台
- FastAPI + SQLAlchemy + SQLite 本地算法服务
- 数据集导入、SHA-256 指纹、运行记录和 `api online/offline` 状态
- SAM2 源码以 Git submodule 固定在 `third_party/sam2`，业务平台独立于上游代码
- 时序孔隙分割、轨迹关联、`birth/death/merge/split` 谱系事件和变化率
- Z-stack 3D 连通域、物理标定球度、孔隙网络和 Three.js 浏览器检查
- replaceable remote SAM2 worker：`POST /v1/segment` 返回掩膜、模型来源和输入指纹
- LightGBM 4.7.0 小样本多目标回归：重复 K-fold、R²/RMSE/MAE、分位数区间、特征重要性和数据 SHA-256
- 可追溯训练队列、候选模型注册、生产晋升/回滚和 SHA-256 模型包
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
Replaceable workers
  |-- SAM2 segmentation and tracking (local or remote GPU)
  |-- TrackMate / scikit-image quantification
  |-- LightGBM structure-property model worker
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
cd ../modeling
uv sync
cd ../..
pnpm dev
```

In another terminal:

```powershell
cd services/api
uv run uvicorn app.main:app --reload --port 8000
```

In another terminal, start the model worker:

```powershell
cd services/modeling
uv run uvicorn app.main:app --reload --port 8101
```

Configure the API with `POLYMER_SCOPE_MODELING_SERVICE_URL=http://127.0.0.1:8101`.

Or open this folder in VS Code and run the task `Full stack: PolymerScope`.

- Web: `http://127.0.0.1:3000`
- OpenAPI: `http://127.0.0.1:8000/docs`
- API health: `http://127.0.0.1:8000/health`
- Vision worker health: `http://127.0.0.1:8100/health`
- Modeling worker health: `http://127.0.0.1:8101/health`

## Remote SAM2 worker

The control plane routes `PIPE-SAM2-SEGMENT` to the remote worker when these API settings are present:

```dotenv
POLYMER_SCOPE_REMOTE_SAM2_URL=https://your-gpu-worker.example
POLYMER_SCOPE_REMOTE_SAM2_TOKEN=replace-with-a-long-random-token
POLYMER_SCOPE_REMOTE_SAM2_TIMEOUT_SECONDS=600
```

On the GPU host, install the inference extra and point the worker at the checkpoint:

```powershell
cd services/vision
uv sync --extra inference
$env:POLYMER_SCOPE_DEVICE="cuda"
$env:POLYMER_SCOPE_SAM2_CHECKPOINT="D:\models\sam2.1_hiera_large.pt"
$env:POLYMER_SCOPE_WORKER_TOKEN="replace-with-a-long-random-token"
uv run uvicorn app.main:app --host 0.0.0.0 --port 8100
```

`GET /health` reports `source-ready` until both PyTorch/SAM2 dependencies and the checkpoint are available. A production deployment must terminate TLS at the worker or an ingress proxy and keep the token outside Git.

## LightGBM model worker

`services/modeling` is a separate worker built on the pinned `microsoft/LightGBM` v4.7.0 source submodule. The API owns experiment records, training job state, model promotion, prediction logs and audit events. The worker owns CPU model fitting and inference.

```dotenv
POLYMER_SCOPE_MODELING_SERVICE_URL=http://127.0.0.1:8101
POLYMER_SCOPE_MODELING_SERVICE_TOKEN=replace-with-a-long-random-token
POLYMER_SCOPE_MODELING_TIMEOUT_SECONDS=600
POLYMER_SCOPE_MODELING_MAX_BUNDLE_BYTES=268435456
```

Every model ZIP contains native LightGBM model text, `metadata.json`, `provenance.json` and out-of-fold predictions. Training refuses undersized datasets, and every generated model enters the registry as `candidate`; only an explicit promotion action can move it to `production`. Demo experiment records are labelled synthetic and the UI keeps that limitation visible.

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
cd ../modeling
uv run ruff check .
uv run pytest -q
```

## Deployment profiles

The product has two first-class inference profiles: a local CUDA worker and a remote GPU worker over the versioned ZIP contract. Classical and 3D analysis remain CPU-capable for workflow validation. Production quality is not inferred from development-machine hardware; it is measured against the target GPU host and real microscopy sequences.

Real SAM2 acceptance still requires a GPU endpoint or host, the selected checkpoint, and representative annotated frames. The platform never reports a synthetic fallback as a real SAM2 result.

## Documents

- [Architecture](docs/ARCHITECTURE.md)
- [Upstream source policy](docs/UPSTREAMS.md)
- [Technology radar](docs/TECHNOLOGY_RADAR.md)
- [Roadmap](docs/ROADMAP.md)
- [API service](services/api/README.md)
