# Architecture

## Product boundary

PolymerScope is a research operating layer for microstructure evolution. It coordinates best-in-class upstream projects instead of forking every capability into one process.

## Principles

1. **Upstream remains upstream.** SAM2, LightGBM, Napari, MLflow, Prefect, and CVAT are pinned dependencies or adapters, not rewritten source trees.
2. **Contract before implementation.** UI and workers exchange versioned dataset, run, artifact, and decision records.
3. **Local-first, service-ready.** SQLite and local files support immediate work; PostgreSQL and S3-compatible storage replace them through settings.
4. **Every result is traceable.** A result resolves to input checksum, pipeline version, model revision, configuration, environment, and operator action.
5. **Failure is visible.** GPU and API status are surfaced in the interface; the app does not silently pretend a sample inference is a real one.
6. **Replaceable at every stage.** Each stage has a typed input/output contract and can be benchmarked or swapped.

## Runtime layers

### Experience layer

`app/` contains the Next.js workspace. It is a dense laboratory cockpit, not a marketing site. The current modules are overview, image studio, datasets, runs, model registry, pipelines, and decisions.

### Control plane

`services/api/` contains the FastAPI service. It owns:

- dataset and file metadata
- SHA-256 ingestion fingerprints
- analysis run state
- capability discovery
- experiment records, training jobs, prediction logs and model promotion state
- future user, project, annotation, and artifact APIs

### Data plane

Local mode uses SQLite plus `services/api/data/storage`. Production mode targets PostgreSQL and S3-compatible object storage. MLflow can register models while the control plane stores only stable model references.

### Worker plane

The SAM2 repository at `third_party/sam2` is a pinned Git submodule. The replaceable worker in `services/vision` exposes a versioned HTTP boundary: the API uploads a bounded ZIP of source images, the worker calls `SAM2AutomaticMaskGenerator`, and the worker returns `masks.tiff`, `summary.json`, and `provenance.json` as one result bundle. The API then performs lineage tracking and writes the same artifacts as the classical provider.

Both sides apply the same `max_frames` and `max_image_dimension` contract before inference. The worker rejects missing dependencies or checkpoints with HTTP 503 instead of returning fabricated output. Production transport uses a worker token and TLS ingress.

The modeling worker in `services/modeling` is built around LightGBM 4.7.0. It accepts flattened experiment records, trains one point model and two quantile members per target, performs repeated K-fold evaluation, and returns a deterministic ZIP. The API stores the bundle SHA-256, writes an immutable provenance record, and registers every result as a candidate. Promotion and rollback are audited separately from training.

The LightGBM upstream source is pinned as the `third_party/lightgbm` submodule at tag `v4.7.0`. Runtime dependency installation remains lockfile-driven so CI and production do not perform ad hoc source compilation.

## Critical contracts

```text
Dataset(id, sample, material, condition, frames, checksum, status)
Run(id, dataset, pipeline, model, config, environment, status, progress)
Artifact(run_id, type, uri, checksum, schema_version)
Decision(id, evidence_refs, recommendation, uncertainty, experiment_plan)
ExperimentRecord(id, material, process, structure, properties, quality, provenance)
TrainingJob(id, features, targets, config, metrics, feature_importance, bundle_sha256)
RegisteredModel(id, provider, status, bundle_path, training_job_id)
```

## Non-negotiable quality gates

- TypeScript strict mode and ESLint
- Ruff and pytest for the API
- Playwright desktop and mobile smoke tests
- Remote worker contract tests for mask shape, frame count, artifact checksums, and failure modes
- Canvas pixel checks for scientific visualization
- Production build required before release
- No unpinned production dependency upgrades
