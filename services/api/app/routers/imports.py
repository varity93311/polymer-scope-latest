import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, File, Form, UploadFile, status
from PIL import Image

from app.core.config import settings
from app.deps import SessionDep
from app.models import Dataset
from app.schemas import DatasetRead
from app.services.common import record_audit

router = APIRouter(prefix="/imports", tags=["imports"])

CHUNK_SIZE = 1024 * 1024
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}


@router.post("", response_model=DatasetRead, status_code=status.HTTP_201_CREATED)
async def import_dataset(
    session: SessionDep,
    files: Annotated[list[UploadFile], File()],
    sample: Annotated[str, Form()] = "IMPORT",
    material: Annotated[str, Form()] = "未分类材料",
    condition: Annotated[str, Form()] = "待补充",
) -> Dataset:
    dataset_id = f"DS-{datetime.now(UTC):%Y%m%d}-{uuid4().hex[:6].upper()}"
    dataset_dir = settings.storage_dir / dataset_id
    dataset_dir.mkdir(parents=True, exist_ok=True)

    total_bytes = 0
    combined_hash = hashlib.sha256()
    for upload in files:
        safe_name = Path(upload.filename or "unlabeled.bin").name
        target = dataset_dir / safe_name
        if target.exists():
            target = dataset_dir / f"{target.stem}-{uuid4().hex[:6]}{target.suffix}"
        with target.open("wb") as output:
            while chunk := await upload.read(CHUNK_SIZE):
                output.write(chunk)
                total_bytes += len(chunk)
                combined_hash.update(chunk)
        await upload.close()

    frames = _count_frames(dataset_dir)
    dataset = Dataset(
        id=dataset_id,
        sample=sample,
        material=material,
        condition=condition,
        frames=frames,
        size=_format_size(total_bytes),
        status="ready" if frames else "processing",
        checksum=combined_hash.hexdigest(),
        notes=f"{len(files)} file(s) imported; {frames} readable image frame(s)",
    )
    session.add(dataset)
    await record_audit(
        session,
        entity_type="dataset",
        entity_id=dataset.id,
        action="dataset.imported",
        detail={"files": len(files), "frames": frames, "bytes": total_bytes},
    )
    await session.commit()
    await session.refresh(dataset)
    return dataset


def _count_frames(dataset_dir: Path) -> int:
    count = 0
    for path in dataset_dir.iterdir():
        if not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        try:
            with Image.open(path) as image:
                count += max(1, getattr(image, "n_frames", 1))
        except (OSError, ValueError):
            continue
    return count


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024**2:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024**3:
        return f"{size_bytes / 1024**2:.1f} MB"
    return f"{size_bytes / 1024**3:.1f} GB"
