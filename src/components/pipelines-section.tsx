"use client";

import {
  ArrowRight,
  Boxes,
  BrainCircuit,
  Check,
  CirclePause,
  Database,
  GitBranch,
  GitFork,
  Layers3,
  Play,
  ScanLine,
  Sparkles,
  Workflow,
} from "lucide-react";
import { useState } from "react";
import { Panel, PanelHeader, SectionIntro, StatusDot } from "@/components/ui";
import { cn } from "@/lib/utils";

const stages = [
  {
    id: "ingest",
    name: "接入",
    engine: "PostgreSQL + MinIO",
    repo: "minio/minio",
    icon: Database,
    status: "adapter",
    description: "原始图像、元数据、校验值和实验条件进入不可变数据层。",
    input: "OME-TIFF / MP4 / CSV",
    output: "版本化数据快照",
  },
  {
    id: "segment",
    name: "感知",
    engine: "SAM 2.1",
    repo: "facebookresearch/sam2",
    icon: ScanLine,
    status: "gpu",
    description: "通过点、框或文本提示完成孔隙分割、视频传播和交互修正。",
    input: "图像帧 / 提示",
    output: "实例掩膜",
  },
  {
    id: "track",
    name: "跟踪",
    engine: "TrackMate / SAM2 Memory",
    repo: "trackmate-sc/TrackMate",
    icon: Layers3,
    status: "adapter",
    description: "关联帧间实例，处理气泡合并、分裂和短暂消失。",
    input: "实例掩膜",
    output: "轨迹 ID / 运动参数",
  },
  {
    id: "quantify",
    name: "量化",
    engine: "scikit-image",
    repo: "scikit-image/scikit-image",
    icon: Boxes,
    status: "ready",
    description: "计算等效直径、圆度、面积、合并率和时序曲线。",
    input: "掩膜 / 轨迹",
    output: "结构参数表",
  },
  {
    id: "predict",
    name: "预测",
    engine: "LightGBM + Optuna",
    repo: "microsoft/LightGBM",
    icon: BrainCircuit,
    status: "ready",
    description: "小样本多任务回归与不确定性估计，输出结构参数和工艺窗口。",
    input: "结构 / 工艺参数",
    output: "性能预测 / 特征重要性",
  },
  {
    id: "decide",
    name: "决策",
    engine: "LangGraph",
    repo: "langchain-ai/langgraph",
    icon: Sparkles,
    status: "adapter",
    description: "组织证据、反事实分析、主动学习评分和下一轮实验建议。",
    input: "预测 / 约束",
    output: "实验方案 / 不确定性",
  },
];

function stageStatus(status: string) {
  if (status === "ready") return <StatusDot tone="green" label="在线" />;
  if (status === "adapter") return <StatusDot tone="blue" label="适配器" />;
  if (status === "gpu") return <StatusDot tone="red" label="待 GPU" />;
  return <StatusDot tone="slate" label="规划" />;
}

export function PipelinesSection({ notify }: { notify: (message: string) => void }) {
  const [selectedId, setSelectedId] = useState("segment");
  const selected = stages.find((stage) => stage.id === selectedId) ?? stages[0];

  return (
    <section id="pipelines" className="scroll-mt-24 border-t border-[#d4d6cf] py-12">
      <SectionIntro
        index="06 / ORCHESTRATION"
        title="统一分析流水线"
        description="以数据契约连接最佳独立组件；每一步可单独替换、评估和回滚，不被单一框架锁死。"
        action={
          <button
            type="button"
            onClick={() => notify("全链路运行已加入队列，等待计算后端连接")}
            className="inline-flex h-9 items-center gap-2 rounded-md bg-[#102c26] px-3 text-xs font-semibold text-white hover:bg-[#18443a]"
          >
            <Play size={13} fill="currentColor" />
            运行完整链路
          </button>
        }
      />

      <Panel className="mb-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e4e5df] px-4 py-3">
          <div className="flex items-center gap-2 text-[11px] font-semibold text-[#3a4540]">
            <Workflow size={15} className="text-[#0c7b70]" />
            microstructure-evolution-v3
          </div>
          <div className="flex items-center gap-4">
            <StatusDot tone="green" label="DAG 有效" />
            <span className="font-mono text-[9px] text-[#8b9089]">6 stages · 12 checks</span>
          </div>
        </div>

        <div className="overflow-x-auto p-4">
          <div className="flex min-w-[900px] items-stretch">
            {stages.map((stage, index) => {
              const Icon = stage.icon;
              const active = stage.id === selectedId;
              return (
                <div key={stage.id} className="flex flex-1 items-center">
                  <button
                    type="button"
                    onClick={() => setSelectedId(stage.id)}
                    className={cn(
                      "relative min-h-32 w-full rounded-md border p-3 text-left transition",
                      active
                        ? "border-[#0f8b80] bg-[#edf7f3] shadow-[inset_0_0_0_1px_rgba(15,139,128,0.1)]"
                        : "border-[#e0e2dc] bg-[#fbfbf8] hover:border-[#bbc2b8] hover:bg-white",
                    )}
                  >
                    <div className="flex items-start justify-between">
                      <span
                        className={cn(
                          "grid h-8 w-8 place-items-center rounded-md",
                          active ? "bg-[#0f8b80] text-white" : "bg-[#eff1ec] text-[#647069]",
                        )}
                      >
                        <Icon size={15} />
                      </span>
                      <span className="font-mono text-[9px] text-[#9a9e98]">0{index + 1}</span>
                    </div>
                    <p className="mt-3 text-xs font-semibold text-[#28332e]">{stage.name}</p>
                    <p className="mt-1 truncate text-[9px] text-[#7f847d]">{stage.engine}</p>
                    {active && (
                      <span className="absolute -bottom-1 left-1/2 h-2 w-2 -translate-x-1/2 rotate-45 border-b border-r border-[#0f8b80] bg-[#edf7f3]" />
                    )}
                  </button>
                  {index < stages.length - 1 && (
                    <div className="flex w-8 shrink-0 items-center justify-center">
                      <ArrowRight size={13} className="text-[#a3a79f]" />
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        <div className="grid gap-px border-t border-[#e5e6e0] bg-[#e5e6e0] lg:grid-cols-3">
          {[
            ["调度器", "Prefect 3", "重试 / 缓存 / 并发限制"],
            ["环境隔离", "Docker + uv", "每次运行可重建"],
            ["审计策略", "OpenTelemetry", "链路、日志、指标"],
          ].map(([label, value, detail]) => (
            <div key={label} className="bg-[#f8f8f4] px-4 py-3">
              <p className="text-[9px] uppercase tracking-[0.12em] text-[#8b9089]">{label}</p>
              <div className="mt-1 flex items-center justify-between gap-2">
                <span className="text-[11px] font-semibold text-[#3e4943]">{value}</span>
                <span className="text-[9px] text-[#8a8f88]">{detail}</span>
              </div>
            </div>
          ))}
        </div>
      </Panel>

      <div className="grid gap-4 xl:grid-cols-12">
        <Panel className="xl:col-span-8">
          <PanelHeader
            eyebrow={`STAGE ${stages.findIndex((stage) => stage.id === selected.id) + 1} / 06`}
            title={`${selected.name}层 · ${selected.engine}`}
            description={selected.description}
            action={stageStatus(selected.status)}
          />
          <div className="grid gap-4 p-4 md:grid-cols-2">
            <div className="rounded-md border border-[#e0e2dc] bg-[#f8f8f4] p-3">
              <p className="text-[9px] font-semibold uppercase tracking-[0.12em] text-[#8b9089]">输入契约</p>
              <p className="mt-2 font-mono text-[11px] text-[#3f4a44]">{selected.input}</p>
            </div>
            <div className="rounded-md border border-[#e0e2dc] bg-[#f8f8f4] p-3">
              <p className="text-[9px] font-semibold uppercase tracking-[0.12em] text-[#8b9089]">输出契约</p>
              <p className="mt-2 font-mono text-[11px] text-[#3f4a44]">{selected.output}</p>
            </div>
            <div className="md:col-span-2">
              <p className="mb-2 text-[9px] font-semibold uppercase tracking-[0.12em] text-[#8b9089]">
                质量门禁
              </p>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {["输入模式校验", "对象完整性", "结果可重现", "性能阈值"].map((check, index) => (
                  <div
                    key={check}
                    className="flex items-center gap-2 rounded-md border border-[#e2e3de] bg-white px-2.5 py-2 text-[10px] text-[#59615c]"
                  >
                    <span
                      className={cn(
                        "grid h-4 w-4 place-items-center rounded-full",
                        index < (selected.status === "ready" ? 4 : 2)
                          ? "bg-[#dff1eb] text-[#0a7e72]"
                          : "bg-[#eef0ea] text-[#959a93]",
                      )}
                    >
                      {index < (selected.status === "ready" ? 4 : 2) ? (
                        <Check size={9} />
                      ) : (
                        <CirclePause size={9} />
                      )}
                    </span>
                    {check}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Panel>

        <div className="space-y-4 xl:col-span-4">
          <Panel>
            <PanelHeader eyebrow="ENGINE" title="上游组件" />
            <div className="p-4">
              <a
                href={`https://github.com/${selected.repo}`}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-3 rounded-md border border-[#dfe1da] bg-[#fafbf7] p-3 transition hover:border-[#c6cbc1] hover:bg-white"
              >
                <span className="grid h-9 w-9 place-items-center rounded-md bg-[#172f2a] text-white">
                  <GitFork size={16} />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-mono text-[10px] font-medium text-[#35423c]">{selected.repo}</p>
                  <p className="mt-1 text-[9px] text-[#8b9089]">固定版本 · 许可证已锁定</p>
                </div>
                <ArrowRight size={13} className="text-[#8c928b]" />
              </a>
            </div>
          </Panel>

          <Panel>
            <PanelHeader eyebrow="VERSION GRAPH" title="当前链路版本" />
            <div className="space-y-3 p-4">
              {[
                ["数据快照", "v0.18.4"],
                ["流水线定义", "v3.2.0"],
                ["模型组合", "bundle-2026.12"],
                ["校验状态", "通过"],
              ].map(([label, value]) => (
                <div key={label} className="flex items-center justify-between">
                  <span className="text-[10px] text-[#737a73]">{label}</span>
                  <span className="inline-flex items-center gap-1 font-mono text-[9px] text-[#59635d]">
                    <GitBranch size={10} className="text-[#8c918a]" />
                    {value}
                  </span>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </div>
    </section>
  );
}
