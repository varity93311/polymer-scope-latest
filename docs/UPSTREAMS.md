# Upstream source policy

PolymerScope pins GitHub source through Git submodules only when the platform imports or modifies that source directly. Normal libraries remain package-managed so lockfiles, security updates, and platform wheels stay authoritative.

## Source-level integration

| Component | GitHub source | Local path | Mode |
| --- | --- | --- | --- |
| SAM2 | `varity93311/sam2` fork of `facebookresearch/sam2` | `third_party/sam2` | Git submodule pinned to one commit |
| LightGBM | `microsoft/LightGBM` | `third_party/lightgbm` | Git submodule pinned to `v4.7.0` |

The committed SAM2 pointer is `2b90b9f5ceec907a1c18123530e92e794ad901a4`; LightGBM points to release commit `8f7036f03627054d5a54a6f965b13f4b9ff2cb63`. A fresh clone is reproducible even if either upstream default branch advances.

```powershell
git clone --recurse-submodules https://github.com/varity93311/polymer-scope.git
```

If the main repository already exists:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap-upstreams.ps1
```

Verify that the checked-out source matches the recorded pointer:

```powershell
git submodule status --recursive
```

## Package-managed integrations

| Component | GitHub source | Lock owner |
| --- | --- | --- |
| Next.js | `vercel/next.js` | `pnpm-lock.yaml` |
| FastAPI | `fastapi/fastapi` | `services/api/uv.lock` |
| MLflow | `mlflow/mlflow` | Future MLOps lockfile |
| Optuna | `optuna/optuna` | Future decision-engine lockfile |
| Prefect | `PrefectHQ/prefect` | Future orchestration lockfile |

## Deferred source

CVAT and Napari stay out of the repository until their integration phase. They are large applications with their own deployment and release cadence. The platform will use a narrow adapter or package boundary first, then pin source only if direct source changes become necessary.

## Upgrade rule

Do not run `git submodule update --remote` on production branches. Update a submodule deliberately, run contract and quality tests, record the old and new commits in the pull request, and commit the new pointer.
