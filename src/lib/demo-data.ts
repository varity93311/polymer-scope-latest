import type { AnalysisRun, Dataset, Decision, ModelCard } from "@/lib/types";

export const metrics = [
  {
    label: "原始图像",
    value: "12,480",
    unit: "帧",
    delta: "+8.2%",
    trend: "up" as const,
    icon: "frames",
  },
  {
    label: "孔隙实例",
    value: "48,392",
    unit: "个",
    delta: "+12.6%",
    trend: "up" as const,
    icon: "pores",
  },
  {
    label: "活跃模型",
    value: "04",
    unit: "个",
    delta: "+1",
    trend: "up" as const,
    icon: "models",
  },
  {
    label: "数据可追溯率",
    value: "100",
    unit: "%",
    delta: "稳定",
    trend: "flat" as const,
    icon: "trace",
  },
];

export const datasets: Dataset[] = [
  {
    id: "DS-PEEK-042",
    sample: "PEEK-CF-07",
    material: "碳纤维增强聚醚醚酮",
    condition: "380°C / 18 MPa",
    frames: 2480,
    size: "38.4 GB",
    status: "ready",
    updatedAt: "12 分钟前",
  },
  {
    id: "DS-PI-019",
    sample: "PI-HP-12",
    material: "热塑性聚酰亚胺",
    condition: "365°C / 14 MPa",
    frames: 1860,
    size: "26.8 GB",
    status: "processing",
    updatedAt: "35 分钟前",
  },
  {
    id: "DS-PPS-008",
    sample: "PPS-GF-03",
    material: "玻纤增强聚苯硫醚",
    condition: "342°C / 11 MPa",
    frames: 1120,
    size: "17.2 GB",
    status: "ready",
    updatedAt: "2 小时前",
  },
];

export const analysisRuns: AnalysisRun[] = [
  {
    id: "RUN-0248",
    name: "孔隙分割与形态测量",
    model: "SAM 2.1 Hiera-L",
    dataset: "PEEK-CF-07",
    status: "running",
    progress: 76,
    elapsed: "08:42",
    owner: "ZL",
  },
  {
    id: "RUN-0247",
    name: "多目标轨迹一致性校正",
    model: "TrackMate Adapter",
    dataset: "PI-HP-12",
    status: "queued",
    progress: 18,
    elapsed: "00:00",
    owner: "YX",
  },
  {
    id: "RUN-0246",
    name: "孔洞等效直径回归",
    model: "Small-Data Ensemble",
    dataset: "PPS-GF-03",
    status: "completed",
    progress: 100,
    elapsed: "12:19",
    owner: "ZL",
  },
];

export const modelCards: ModelCard[] = [
  {
    name: "SAM 2.1",
    vendor: "Meta FAIR",
    repository: "facebookresearch/sam2",
    capability: "可提示分割 / 视频跟踪",
    version: "Hiera-L · 224M",
    status: "offline",
    color: "teal",
  },
  {
    name: "Napari",
    vendor: "Napari",
    repository: "napari/napari",
    capability: "多维科学图像可视化",
    version: "Desktop bridge",
    status: "adapter",
    color: "blue",
  },
  {
    name: "MLflow",
    vendor: "LF AI & Data",
    repository: "mlflow/mlflow",
    capability: "实验记录 / 模型注册",
    version: "Tracking adapter",
    status: "adapter",
    color: "amber",
  },
  {
    name: "Optuna",
    vendor: "Optuna",
    repository: "optuna/optuna",
    capability: "工艺参数 / 超参数优化",
    version: "Decision engine",
    status: "online",
    color: "rose",
  },
];

export const decisions: Decision[] = [
  {
    title: "收窄退火温度窗口",
    description:
      "基于当前 3 组工艺条件与孔隙演化曲线，建议将下一轮退火温度控制在 380–384°C，以降低孔径尾部分布。",
    confidence: 0.84,
    impact: "预计大孔比例下降 11–16%",
    evidence: ["24,600 个孔隙实例", "4 组完整时间序列", "特征重要性稳定"],
  },
  {
    title: "补做 2 组压力对照",
    description:
      "压力与气泡合并率的交互项仍存在 0.19 的不确定性。建议在 16 与 20 MPa 下各补一组短时实验。",
    confidence: 0.71,
    impact: "预计决策置信度提升至 0.88",
    evidence: ["主动学习评分 0.91", "参数空间覆盖不足", "无模型外推风险"],
  },
];

export const poreDistribution = [
  { range: "0–4", count: 1840, baseline: 1520 },
  { range: "4–8", count: 4960, baseline: 4410 },
  { range: "8–12", count: 7820, baseline: 7240 },
  { range: "12–16", count: 6140, baseline: 5920 },
  { range: "16–20", count: 3480, baseline: 3660 },
  { range: "20–28", count: 2120, baseline: 2540 },
  { range: ">28", count: 860, baseline: 1320 },
];

export const recentActivity = [
  { time: "11:42", text: "RUN-0248 完成第 1,880 帧分割", type: "run" },
  { time: "11:36", text: "模型注册表同步 SAM 2.1 Hiera-L", type: "model" },
  { time: "11:18", text: "DS-PEEK-042 完成质量检查", type: "data" },
  { time: "10:54", text: "决策引擎生成 2 条实验建议", type: "decision" },
];
