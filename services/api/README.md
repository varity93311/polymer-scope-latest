# PolymerScope API

The API owns research metadata, dataset ingestion, run state, and capability discovery. Image inference remains a separate replaceable service behind the SAM2 adapter boundary.

## Local development

```powershell
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

OpenAPI is available at `http://127.0.0.1:8000/docs`.

## SAM2 routing

`PIPE-SAM2-SEGMENT` and `PIPE-SAM2-TRACK` use the `remote-sam2` provider. Configure the worker endpoint and shared token in `services/api/.env`:

```dotenv
POLYMER_SCOPE_REMOTE_SAM2_URL=https://your-gpu-worker.example
POLYMER_SCOPE_REMOTE_SAM2_TOKEN=replace-with-a-long-random-token
POLYMER_SCOPE_REMOTE_SAM2_TIMEOUT_SECONDS=600
```

The API uploads a bounded image ZIP, validates the returned mask stack against every source frame, and records the worker response hash in run provenance. Missing worker configuration produces a failed run with an explicit error artifact.

## LightGBM routing

Training and prediction are delegated to `services/modeling` through a worker token boundary:

```dotenv
POLYMER_SCOPE_MODELING_SERVICE_URL=http://127.0.0.1:8101
POLYMER_SCOPE_MODELING_SERVICE_TOKEN=replace-with-a-long-random-token
```

The API exposes experiment records, queued training jobs, candidate promotion, rollback and prediction logs. Model bundles are written under `POLYMER_SCOPE_STORAGE_DIR/modeling/<job-id>/model.zip`; their SHA-256 and training provenance are retained in the registry.

## Design boundary

- The API stores immutable dataset metadata and run lineage, not GPU tensors.
- Large raw files are streamed to object storage with SHA-256 fingerprints.
- PostgreSQL and S3-compatible storage replace SQLite and local files through settings.
- The SAM2 worker reads a run job, writes artifacts, and reports progress back through the same run contract.
