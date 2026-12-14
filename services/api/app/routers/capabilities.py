import platform
import shutil

from fastapi import APIRouter

from app.core.config import settings
from app.schemas import CapabilityRead, ExecutionProviderRead, IntegrationRead

router = APIRouter(prefix="/capabilities", tags=["capabilities"])


@router.get("", response_model=CapabilityRead)
async def capabilities() -> CapabilityRead:
    gpu_available = shutil.which("nvidia-smi") is not None
    docker_available = shutil.which("docker") is not None

    return CapabilityRead(
        gpu_available=gpu_available,
        docker_available=docker_available,
        python_version=platform.python_version(),
        integrations=[
            IntegrationRead(
                id="sam2",
                name="SAM 2.1",
                category="segmentation",
                status="adapter",
                version="Hiera-L / 224M",
                repository="facebookresearch/sam2",
            ),
            IntegrationRead(
                id="lightgbm",
                name="LightGBM",
                category="structure-property-modeling",
                status="online" if settings.modeling_service_url else "adapter",
                version="4.7.0",
                repository="microsoft/LightGBM",
            ),
            IntegrationRead(
                id="mlflow",
                name="MLflow",
                category="experiment-tracking",
                status="adapter",
                repository="mlflow/mlflow",
            ),
            IntegrationRead(
                id="napari",
                name="Napari",
                category="scientific-visualization",
                status="adapter",
                repository="napari/napari",
            ),
            IntegrationRead(
                id="prefect",
                name="Prefect",
                category="orchestration",
                status="planned",
                repository="PrefectHQ/prefect",
            ),
            IntegrationRead(
                id="postgres",
                name="PostgreSQL",
                category="metadata-store",
                status="adapter",
                repository="postgres/postgres",
            ),
        ],
        execution_providers=[
            ExecutionProviderRead(
                id="classical",
                name="Classical Pore Analyzer",
                status="available",
                capabilities=["segmentation", "morphology", "tracking", "quantification"],
                description="CPU baseline with Otsu thresholding, morphology and region props.",
            ),
            ExecutionProviderRead(
                id="lightgbm",
                name="LightGBM Modeling Worker",
                status="available" if settings.modeling_service_url else "unconfigured",
                capabilities=[
                    "multi-target-regression",
                    "quantile-uncertainty",
                    "feature-importance",
                ],
                description=(
                    "Configure POLYMER_SCOPE_MODELING_SERVICE_URL to enable training."
                    if not settings.modeling_service_url
                    else f"Configured at {settings.modeling_service_url}"
                ),
            ),
            ExecutionProviderRead(
                id="remote-sam2",
                name="Remote SAM 2 Worker",
                status="available" if settings.remote_sam2_url else "unconfigured",
                capabilities=["promptable-segmentation", "video-tracking"],
                description=(
                    "HTTP/gRPC GPU worker adapter. Configure POLYMER_SCOPE_REMOTE_SAM2_URL."
                    if not settings.remote_sam2_url
                    else f"Configured at {settings.remote_sam2_url}"
                ),
            ),
            ExecutionProviderRead(
                id="local-sam2",
                name="Local SAM 2 Worker",
                status="available" if gpu_available else "unavailable",
                capabilities=["promptable-segmentation", "video-tracking"],
                description="CUDA worker backed by the vendored SAM 2.1 repository.",
            ),
        ],
    )
