import platform
import shutil

from fastapi import APIRouter

from app.schemas import CapabilityRead, IntegrationRead

router = APIRouter(prefix="/capabilities", tags=["capabilities"])


def _integration_status(available: bool, default: str) -> str:
    return "online" if available else default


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
                status=_integration_status(gpu_available, "offline"),
                version="Hiera-L / 224M",
                repository="facebookresearch/sam2",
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
    )
