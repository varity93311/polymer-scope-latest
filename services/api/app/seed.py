from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AnnotationTask,
    AuditEvent,
    Dataset,
    DecisionRecord,
    ExperimentRecord,
    PipelineTemplate,
    RegisteredModel,
)
from app.services.common import encode_json


async def seed_demo_data(session: AsyncSession) -> None:
    if not await _has_rows(session, Dataset):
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
                    notes="演示元数据；导入真实文件后由分析运行产生可追溯产物。",
                ),
                Dataset(
                    id="DS-PI-019",
                    sample="PI-HP-12",
                    material="热塑性聚酰亚胺",
                    condition="365°C / 14 MPa",
                    frames=1860,
                    size="26.8 GB",
                    status="processing",
                    notes="演示元数据；等待原始观测文件接入。",
                ),
                Dataset(
                    id="DS-PPS-008",
                    sample="PPS-GF-03",
                    material="玻纤增强聚苯硫醚",
                    condition="342°C / 11 MPa",
                    frames=1120,
                    size="17.2 GB",
                    status="ready",
                    notes="演示元数据；导入真实文件后由分析运行产生可追溯产物。",
                ),
            ]
        )

    if not await _has_rows(session, ExperimentRecord):
        session.add_all(_experiment_seed_rows())

    if not await _has_rows(session, RegisteredModel):
        session.add_all(
            [
                RegisteredModel(
                    id="MDL-CLASSICAL-PORE",
                    name="Classical Pore Analyzer",
                    provider="classical",
                    version="1.0.0",
                    status="available",
                    repository="scikit-image/scikit-image",
                    license="BSD-3-Clause",
                    capability="Otsu segmentation, morphology, tracking and quantification",
                    config_json=encode_json({"min_area_px": 36, "max_frames": 24}),
                ),
                RegisteredModel(
                    id="MDL-SAM2-HIERA-L",
                    name="SAM 2.1 Hiera-L",
                    provider="remote-sam2",
                    version="2.1 / 224M",
                    status="adapter",
                    repository="facebookresearch/sam2",
                    license="Apache-2.0",
                    capability="Promptable segmentation and video object tracking",
                    config_json=encode_json(
                        {
                            "upstream": "third_party/sam2",
                            "requires": "remote GPU worker or local CUDA",
                        }
                    ),
                ),
                RegisteredModel(
                    id="MDL-LIGHTGBM-STRUCTURE",
                    name="Structure-Property Ensemble",
                    provider="lightgbm",
                    version="adapter",
                    status="planned",
                    repository="microsoft/LightGBM",
                    license="MIT",
                    capability="Small-data multi-target property prediction",
                    config_json=encode_json({"training_data_minimum": 62}),
                ),
            ]
        )

    if not await _has_rows(session, PipelineTemplate):
        session.add_all(
            [
                PipelineTemplate(
                    id="PIPE-CLASSICAL-PORE",
                    name="Classical Pore Morphology",
                    version="1.0.0",
                    description=(
                        "Runs real CPU image segmentation, morphology, tracking and metrics."
                    ),
                    provider="classical",
                    status="active",
                    steps_json=encode_json(
                        [
                            {"id": "load", "name": "Image loading", "provider": "Pillow"},
                            {
                                "id": "segment",
                                "name": "Otsu segmentation",
                                "provider": "scikit-image",
                            },
                            {"id": "track", "name": "Centroid tracking", "provider": "numpy"},
                            {
                                "id": "quantify",
                                "name": "Morphology metrics",
                                "provider": "scikit-image",
                            },
                        ]
                    ),
                    checks_json=encode_json(
                        ["readable-input", "non-empty-mask", "artifact-checksum", "provenance"]
                    ),
                ),
                PipelineTemplate(
                    id="PIPE-CLASSICAL-ZSTACK",
                    name="Classical Z-stack Pore Network",
                    version="1.0.0",
                    description=(
                        "Runs 3D connected-component reconstruction, physical calibration, "
                        "sphericity and pore-network analysis on image slices."
                    ),
                    provider="classical",
                    status="active",
                    steps_json=encode_json(
                        [
                            {"id": "load", "name": "Slice loading", "provider": "Pillow"},
                            {
                                "id": "reconstruct-3d",
                                "name": "3D connected components",
                                "provider": "scikit-image",
                            },
                            {
                                "id": "network",
                                "name": "Pore network",
                                "provider": "numpy",
                            },
                        ]
                    ),
                    checks_json=encode_json(
                        [
                            "slice-stack-complete",
                            "physical-calibration",
                            "volume-schema",
                            "artifact-checksum",
                        ]
                    ),
                ),
                PipelineTemplate(
                    id="PIPE-SAM2-SEGMENT",
                    name="SAM 2 Segmentation",
                    version="2.1.0",
                    description=(
                        "Promptable segmentation through a configured remote or CUDA worker."
                    ),
                    provider="remote-sam2",
                    status="adapter",
                    steps_json=encode_json(
                        [
                            {"id": "load", "name": "Frame decode", "provider": "Pillow"},
                            {"id": "segment", "name": "SAM 2.1", "provider": "remote-sam2"},
                        ]
                    ),
                    checks_json=encode_json(["prompt-present", "worker-health", "mask-quality"]),
                ),
                PipelineTemplate(
                    id="PIPE-SAM2-TRACK",
                    name="SAM 2 Track and Quantify",
                    version="2.1.0",
                    description="Video tracking followed by morphology and lineage quantification.",
                    provider="remote-sam2",
                    status="adapter",
                    steps_json=encode_json(
                        [
                            {"id": "segment", "name": "SAM 2.1", "provider": "remote-sam2"},
                            {"id": "track", "name": "Memory tracking", "provider": "SAM 2.1"},
                            {"id": "quantify", "name": "Morphology", "provider": "scikit-image"},
                        ]
                    ),
                    checks_json=encode_json(
                        ["worker-health", "track-continuity", "object-count", "metrics-schema"]
                    ),
                ),
            ]
        )

    if not await _has_rows(session, AnnotationTask):
        session.add_all(
            [
                AnnotationTask(
                    id="ANN-PEEK-BASELINE",
                    dataset_id="DS-PEEK-042",
                    name="PEEK 孔隙边界基线标注",
                    status="in_progress",
                    assignee="workspace",
                    progress=42,
                    instructions="标注孔隙边界，并区分孔隙、气泡与成像伪影。",
                    label_schema_json=encode_json(["pore", "bubble", "artifact"]),
                ),
                AnnotationTask(
                    id="ANN-PPS-REVIEW",
                    dataset_id="DS-PPS-008",
                    name="PPS 合并事件复核",
                    status="review",
                    assignee="workspace",
                    progress=78,
                    instructions="复核帧间合并与分裂事件，保留轨迹 ID 连续性。",
                    label_schema_json=encode_json(["merge", "split", "track-break"]),
                ),
            ]
        )

    if not await _has_rows(session, DecisionRecord):
        session.add_all(
            [
                DecisionRecord(
                    id="DEC-TEMP-WINDOW",
                    title="收窄退火温度窗口",
                    description=(
                        "当前建议来自演示基线，不能替代真实模型结果。接入完整时间序列后，"
                        "应基于特征重要性和不确定性重新计算工艺窗口。"
                    ),
                    confidence=0.84,
                    impact="目标：降低大孔尾部比例",
                    status="proposed",
                    evidence_json=encode_json(["演示基线建议", "等待真实运行证据", "需要专家复核"]),
                    experiment_json=encode_json(
                        {"temperature_c": [380, 384], "pressure_mpa": 18, "hold_min": 30}
                    ),
                    source_run_ids_json="[]",
                ),
                DecisionRecord(
                    id="DEC-PRESSURE-GAP",
                    title="补做压力对照实验",
                    description=(
                        "主动学习模块尚未接入真实训练集。建议先补齐 16 MPa 与 20 MPa "
                        "两组对照，再估计压力与气泡合并率的交互项。"
                    ),
                    confidence=0.71,
                    impact="优先补足参数空间覆盖",
                    status="proposed",
                    evidence_json=encode_json(["参数空间缺口", "低样本不确定性", "实验设计建议"]),
                    experiment_json=encode_json(
                        {"pressure_mpa": [16, 20], "replicates": 1, "mode": "short-sequence"}
                    ),
                    source_run_ids_json="[]",
                ),
            ]
        )

    if not await _has_rows(session, AuditEvent):
        session.add(
            AuditEvent(
                id="AUD-000001",
                entity_type="workspace",
                entity_id="POLYMER-SCOPE",
                action="workspace.bootstrapped",
                actor="system",
                detail_json=encode_json({"providers": ["classical", "remote-sam2", "local-sam2"]}),
            )
        )

    await session.commit()




def _experiment_seed_rows() -> list[ExperimentRecord]:
    materials = [
        ("PEEK-CF", 31.0, 0.3),
        ("PEEK", 24.0, 0.7),
        ("PPS-GF", 18.0, 0.1),
        ("PI", 12.0, 1.1),
    ]
    rows: list[ExperimentRecord] = []
    for index in range(36):
        material, strength_offset, elongation_offset = materials[index % len(materials)]
        temperature = 330 + (index % 7) * 8 + (index // 7) * 2
        pressure = round(10 + (index % 6) * 1.8, 2)
        hold = 20 + (index % 5) * 4
        porosity = round(
            0.035 + ((index * 3) % 11) * 0.006 + (index % 4) * 0.002,
            5,
        )
        pore_diameter = round(7.5 + ((index * 5) % 13) * 0.7, 3)
        crystallinity = round(
            27 + (index % 8) * 1.7 + (temperature - 330) * 0.08,
            3,
        )
        strength = round(
            286
            + strength_offset
            - 0.68 * (temperature - 330)
            + 4.2 * (pressure - 10)
            + 0.38 * (hold - 20)
            - 390 * (porosity - 0.035)
            + 0.72 * (crystallinity - 30)
            + 0.25 * pore_diameter,
            4,
        )
        elongation = round(
            4.8
            + elongation_offset
            - 0.011 * (temperature - 330)
            + 0.045 * (hold - 20)
            - 8.2 * (porosity - 0.035)
            - 0.035 * (crystallinity - 30),
            4,
        )
        rows.append(
            ExperimentRecord(
                id=f"EXP-DEMO-{index + 1:03d}",
                name=f"工艺-结构-性能基线 {index + 1:02d}",
                material=material,
                process_json=encode_json(
                    {
                        "temperature_c": temperature,
                        "pressure_mpa": pressure,
                        "hold_min": hold,
                    }
                ),
                structure_json=encode_json(
                    {
                        "porosity": porosity,
                        "pore_diameter_um": pore_diameter,
                        "crystallinity_pct": crystallinity,
                    }
                ),
                properties_json=encode_json(
                    {
                        "tensile_strength_mpa": strength,
                        "elongation_pct": elongation,
                    }
                ),
                quality_score=round(0.78 + (index % 5) * 0.04, 2),
                synthetic=1,
            )
        )
    return rows


async def _has_rows(session: AsyncSession, model: type[object]) -> bool:
    count = await session.scalar(select(func.count()).select_from(model))
    return bool(count)
