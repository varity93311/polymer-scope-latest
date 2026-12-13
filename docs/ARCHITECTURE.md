# Architecture

## Product boundary

PolymerScope is a research operating layer for microstructure evolution. It coordinates best-in-class upstream projects instead of forking every capability into one process.

## Principles

1. **Upstream remains upstream.** SAM2, Napari, MLflow, Prefect, and CVAT are pinned dependencies or adapters, not rewritten source trees.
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
- future user, project, annotation, and artifact APIs

### Data plane

Local mode uses SQLite plus `services/api/data/storage`. Production mode targets PostgreSQL and S3-compatible object storage. MLflow can register models while the control plane stores only stable model references.

### Worker plane

The SAM2 repository at `third_party/sam2` is a pinned Git submodule. The replaceable worker in `services/vision` consumes a run job, materializes frames, calls `SAM2VideoPredictor` or a fine-tuned model, writes masks and tracks, and reports progress through the API.

## Critical contracts

```text
Dataset(id, sample, material, condition, frames, checksum, status)
Run(id, dataset, pipeline, model, config, environment, status, progress)
Artifact(run_id, type, uri, checksum, schema_version)
Decision(id, evidence_refs, recommendation, uncertainty, experiment_plan)
```

## Non-negotiable quality gates

- TypeScript strict mode and ESLint
- Ruff and pytest for the API
- Playwright desktop and mobile smoke tests
- Canvas pixel checks for scientific visualization
- Production build required before release
- No unpinned production dependency upgrades
