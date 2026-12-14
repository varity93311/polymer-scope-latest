# Roadmap

## Phase 0: product foundation

Status: complete.

- Unified research workspace
- Seven product surfaces
- Typed web/API boundary
- Local persistence and file ingestion
- Desktop and mobile browser verification

## Phase 1: real SAM2 worker

Status: implementation complete; real GPU acceptance pending.

Acceptance criteria:

- API routes SAM2 runs to a versioned remote worker endpoint
- Tiny and large checkpoints are selectable
- Automatic mask generation returns aligned masks for every requested frame
- Point and box prompt APIs are exposed for annotation-driven refinement
- Masks, track IDs, metrics, logs, and environment are written as artifacts
- A failed run preserves logs and can be replayed
- A real labelled microscopy sequence passes segmentation and tracking acceptance on the target GPU

## Phase 2: annotation loop

- CVAT export/import adapter
- Manual correction records linked to model output
- Active-learning candidate selection
- Dataset split and label quality dashboard

## Phase 3: scientific visualization and 3D

Status: browser 3D pore-network slice complete.

- Napari bridge for desktop inspection
- Browser 3D pore graph with physical centroids, diameters, and connectivity
- Cross-section, volume, diameter, sphericity, and connectivity views

## Phase 4: modelling and MLOps

Status: LightGBM training, evaluation and model promotion are implemented; MLflow and Prefect adapters remain pending.

- MLflow tracking and model registry
- Prefect job orchestration
- Small-data ensembles with uncertainty estimates
- Feature importance and out-of-distribution checks

## Phase 5: decision system

- Process-to-structure surrogate models
- Constraint-aware experiment recommendation
- Active-learning query selection
- Evidence graph with operator approval and audit history

## Required user inputs

- Target deployment: single workstation or multi-user server
- GPU host: local CUDA machine, SSH server, or cloud provider
- First real microscopy sequence and its acquisition metadata
- Acceptance metrics for segmentation, tracking, and decision quality
