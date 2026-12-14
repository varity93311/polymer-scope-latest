# Technology radar

Selections are evaluated by maintenance activity, ecosystem fit, license, replaceability, and the cost of local operation. The target is a cohesive platform, not a bundle of unrelated demos.

| Capability | Selected project | Role | License | Current state | Why selected |
| --- | --- | --- | --- | --- | --- |
| Promptable segmentation | `facebookresearch/sam2` | Pore masks and video propagation | Apache-2.0 | Pinned source submodule, GPU missing | Strong promptable image/video baseline with training and web demo code |
| Structure-property modeling | `microsoft/LightGBM` | Small-data multi-target regression and uncertainty | MIT | Pinned v4.7.0, worker and promotion loop implemented | Strong tabular accuracy, native portability and low operational overhead |
| Scientific viewer | `napari/napari` | Multi-dimensional scientific image inspection | BSD-3-Clause | Adapter planned | Native microscopy conventions and Python ecosystem |
| Annotation | `cvat-ai/cvat` | Human labels, review, correction | MIT | Integration planned | Mature web annotation architecture and review workflows |
| Experiment tracking | `mlflow/mlflow` | Runs, artifacts, model registry | Apache-2.0 | Adapter contract | Widely deployed and easy to operate |
| Optimization | `optuna/optuna` | Process and model search | MIT | Decision engine planned | Strong pruning and search support |
| Orchestration | `PrefectHQ/prefect` | Retryable research DAGs | Apache-2.0 | Contract planned | Python-native and suitable for scientific jobs |
| Web application | `vercel/next.js` | Product shell and server proxy | MIT | Implemented | React 19 support, strong routing and deployment tooling |
| API | `fastapi/fastapi` | Control plane contracts | MIT | Implemented | Typed OpenAPI-first service layer |
| Metadata store | `postgres/postgres` | Production relational store | PostgreSQL | SQLite locally | Transactional lineage and mature operations |
| Object store | `minio/minio` | Raw images and artifacts | AGPL-3.0 | Local filesystem | S3 API for on-prem or remote storage |
| Observability | `open-telemetry/opentelemetry-collector` | Traces, metrics, logs | Apache-2.0 | Planned | Vendor-neutral instrumentation |

## Decision rules

- AGPL components are isolated behind network or storage boundaries and reviewed before distribution.
- Model checkpoints are pinned separately from application dependencies.
- Upstream repositories are not modified in place. Integration changes live in adapters owned by PolymerScope.
- A replacement must pass the same contract tests before it can replace a selected component.

## Immediate benchmark targets

1. SAM2 segmentation quality against a hand-labelled microscopy subset.
2. Tracking identity switches on bubble merge and split events.
3. End-to-end run reproducibility using identical checksums and configuration.
4. Browser responsiveness with 2,000+ frame sequences.
5. Import throughput and object-store integrity checks.
