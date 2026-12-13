# PolymerScope API

The API owns research metadata, dataset ingestion, run state, and capability discovery. Image inference remains a separate replaceable service behind the SAM2 adapter boundary.

## Local development

```powershell
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

OpenAPI is available at `http://127.0.0.1:8000/docs`.

## Design boundary

- The API stores immutable dataset metadata and run lineage, not GPU tensors.
- Large raw files are streamed to object storage with SHA-256 fingerprints.
- PostgreSQL and S3-compatible storage replace SQLite and local files through settings.
- The SAM2 worker reads a run job, writes artifacts, and reports progress back through the same run contract.
