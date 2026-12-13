from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AnalysisRun, Dataset


async def seed_demo_data(session: AsyncSession) -> None:
    dataset_count = await session.scalar(select(func.count()).select_from(Dataset))
    if not dataset_count:
        session.add_all(
            [
                Dataset(
                    id="DS-PEEK-042",
                    sample="PEEK-CF-07",
                    material="碳纤维增强聚醚醚酮",
                    condition="380°C / 18 MPa",
                    frames=2480,
                    size="38.4 GB",
                    status="ready",
                ),
                Dataset(
                    id="DS-PI-019",
                    sample="PI-HP-12",
                    material="热塑性聚酰亚胺",
                    condition="365°C / 14 MPa",
                    frames=1860,
                    size="26.8 GB",
                    status="processing",
                ),
                Dataset(
                    id="DS-PPS-008",
                    sample="PPS-GF-03",
                    material="玻纤增强聚苯硫醚",
                    condition="342°C / 11 MPa",
                    frames=1120,
                    size="17.2 GB",
                    status="ready",
                ),
            ]
        )

    run_count = await session.scalar(select(func.count()).select_from(AnalysisRun))
    if not run_count:
        session.add_all(
            [
                AnalysisRun(
                    id="RUN-0248",
                    name="孔隙分割与形态测量",
                    model="SAM 2.1 Hiera-L",
                    dataset="PEEK-CF-07",
                    status="running",
                    progress=76,
                    elapsed="08:42",
                    owner="ZL",
                ),
                AnalysisRun(
                    id="RUN-0247",
                    name="多目标轨迹一致性校正",
                    model="TrackMate Adapter",
                    dataset="PI-HP-12",
                    status="queued",
                    progress=18,
                    elapsed="00:00",
                    owner="YX",
                ),
                AnalysisRun(
                    id="RUN-0246",
                    name="孔洞等效直径回归",
                    model="Small-Data Ensemble",
                    dataset="PPS-GF-03",
                    status="completed",
                    progress=100,
                    elapsed="12:19",
                    owner="ZL",
                ),
            ]
        )

    await session.commit()
