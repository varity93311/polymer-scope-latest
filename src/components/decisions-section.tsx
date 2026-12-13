"use client";

import {
  ArrowRight,
  BrainCircuit,
  Check,
  CircleDot,
  FlaskConical,
  Gauge,
  ShieldCheck,
  Sparkles,
  Target,
} from "lucide-react";
import { useState } from "react";
import {
  ConfidenceRing,
  Panel,
  PanelHeader,
  SectionIntro,
  StatusDot,
} from "@/components/ui";
import { decisions } from "@/lib/demo-data";
import { cn } from "@/lib/utils";

const scatterPoints = [
  [18, 72, "known"],
  [28, 61, "known"],
  [37, 71, "known"],
  [46, 47, "known"],
  [56, 53, "known"],
  [64, 37, "known"],
  [75, 45, "known"],
  [31, 35, "gap"],
  [72, 68, "gap"],
  [53, 26, "next"],
  [84, 24, "gap"],
];

export function DecisionsSection({ notify }: { notify: (message: string) => void }) {
  const [accepted, setAccepted] = useState<string[]>([]);

  const accept = (title: string) => {
    setAccepted((current) => (current.includes(title) ? current : [...current, title]));
    notify("建议已加入下一轮实验计划");
  };

  return (
    <section id="decisions" className="scroll-mt-24 border-t border-[#d4d6cf] py-12">
      <SectionIntro
        index="07 / DECISION INTELLIGENCE"
        title="材料研发决策中心"
        description="把结构、工艺、性能与不确定性组织成可审查的证据链，输出能落地执行的实验建议。"
        action={<StatusDot tone="blue" label="证据链完整度 0.87" />}
      />

      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          { label: "有效建议", value: "02", icon: Target, detail: "均附不确定性与证据" },
          { label: "中位置信度", value: "77.5%", icon: Gauge, detail: "较上一轮 +6.2%" },
          { label: "下一轮实验", value: "04", icon: FlaskConical, detail: "预计 2.5 小时" },
          { label: "证据节点", value: "28", icon: CircleDot, detail: "数据 14 · 模型 9 · 约束 5" },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.label} className="rounded-lg border border-[#dfe1da] bg-white p-4">
              <div className="flex items-center justify-between">
                <p className="text-[11px] text-[#777c75]">{item.label}</p>
                <Icon size={14} className="text-[#69746d]" />
              </div>
              <p className="mt-2 text-lg font-semibold text-[#1b2621]">{item.value}</p>
              <p className="mt-1 text-[10px] text-[#8a8f88]">{item.detail}</p>
            </div>
          );
        })}
      </div>

      <div className="grid gap-4 xl:grid-cols-12">
        <Panel className="xl:col-span-8">
          <div className="border-b border-[#e5e6e0] bg-[#15352e] p-5 text-white">
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2 text-[9px] font-semibold uppercase tracking-[0.16em] text-[#7fd2c5]">
                  <Sparkles size={12} />
                  Recommended intervention
                </div>
                <h3 className="mt-2 text-lg font-semibold">{decisions[0].title}</h3>
                <p className="mt-2 max-w-2xl text-xs leading-6 text-white/64">{decisions[0].description}</p>
              </div>
              <div className="rounded-full bg-white/8 p-1">
                <ConfidenceRing value={decisions[0].confidence} />
              </div>
            </div>
            <div className="mt-5 grid gap-2 sm:grid-cols-3">
              {decisions[0].evidence.map((item) => (
                <div
                  key={item}
                  className="flex items-center gap-2 rounded-md border border-white/10 bg-white/5 px-2.5 py-2 text-[10px] text-white/65"
                >
                  <Check size={10} className="text-[#68ccbd]" />
                  {item}
                </div>
              ))}
            </div>
          </div>
          <div className="grid gap-4 p-4 md:grid-cols-[1fr_220px]">
            <div>
              <p className="text-[9px] font-semibold uppercase tracking-[0.12em] text-[#8b9089]">
                建议工艺窗口
              </p>
              <div className="mt-2 grid grid-cols-3 gap-px overflow-hidden rounded-md border border-[#e0e2dc] bg-[#e0e2dc]">
                {[
                  ["温度", "382 ± 2°C"],
                  ["压力", "18 MPa"],
                  ["保温", "30 min"],
                ].map(([label, value]) => (
                  <div key={label} className="bg-[#fafbf7] p-3">
                    <p className="text-[9px] text-[#8a8f88]">{label}</p>
                    <p className="mt-1 text-xs font-semibold text-[#344139]">{value}</p>
                  </div>
                ))}
              </div>
              <div className="mt-3 flex items-start gap-2 rounded-md border border-[#d9e1d6] bg-[#f3f8f2] p-3 text-[10px] leading-5 text-[#557050]">
                <ShieldCheck size={13} className="mt-0.5 shrink-0" />
                <span>
                  推荐位于历史参数包络内，模型外推风险低。预计大孔比例下降 11–16%。
                </span>
              </div>
            </div>
            <div className="flex flex-col justify-between rounded-md border border-[#e0e2dc] bg-[#fafbf7] p-3">
              <div>
                <p className="text-[9px] font-semibold uppercase tracking-[0.12em] text-[#8b9089]">
                  预期影响
                </p>
                <p className="mt-2 text-sm font-semibold text-[#234039]">{decisions[0].impact}</p>
                <p className="mt-2 text-[10px] leading-5 text-[#777d76]">基于 1,000 次后验采样</p>
              </div>
              <button
                type="button"
                onClick={() => accept(decisions[0].title)}
                className={cn(
                  "mt-4 inline-flex h-9 items-center justify-center gap-2 rounded-md px-3 text-[10px] font-semibold transition",
                  accepted.includes(decisions[0].title)
                    ? "bg-[#e1eee8] text-[#28725f]"
                    : "bg-[#102c26] text-white hover:bg-[#18443a]",
                )}
              >
                {accepted.includes(decisions[0].title) ? <Check size={12} /> : <FlaskConical size={12} />}
                {accepted.includes(decisions[0].title) ? "已加入实验计划" : "接受并生成实验"}
              </button>
            </div>
          </div>
        </Panel>

        <div className="space-y-4 xl:col-span-4">
          <Panel>
            <PanelHeader
              eyebrow="ACTIVE LEARNING"
              title="下一组最值实验"
              description="参数空间探索评分 0.91"
            />
            <div className="p-4">
              <div className="relative h-48 overflow-hidden rounded-md border border-[#dfe2da] bg-[#f6f7f3]">
                <div className="absolute inset-0 bg-[linear-gradient(#e2e4de_1px,transparent_1px),linear-gradient(90deg,#e2e4de_1px,transparent_1px)] bg-[size:24px_24px] opacity-60" />
                {scatterPoints.map(([x, y, type], index) => (
                  <span
                    key={index}
                    className={cn(
                      "absolute -translate-x-1/2 -translate-y-1/2 rounded-full border",
                      type === "next"
                        ? "h-5 w-5 animate-pulse border-[#b7733a] bg-[#f1ba7d]/45 ring-4 ring-[#f4dfc8]/50"
                        : type === "gap"
                          ? "h-2.5 w-2.5 border-[#b7bbb3] bg-white"
                          : "h-2.5 w-2.5 border-[#3f8e82] bg-[#82c5ba]",
                    )}
                    style={{ left: `${x}%`, top: `${y}%` }}
                  />
                ))}
                <span className="absolute bottom-2 left-3 text-[8px] uppercase tracking-[0.1em] text-[#8d928b]">
                  压力
                </span>
                <span className="absolute bottom-4 left-1/2 -translate-x-1/2 text-[8px] uppercase tracking-[0.1em] text-[#8d928b]">
                  温度
                </span>
                <span className="absolute bottom-2 right-3 rounded bg-white/90 px-1.5 py-1 text-[8px] text-[#8b9089]">
                  预测采样点
                </span>
              </div>
              <div className="mt-3 flex items-center justify-between">
                <span className="text-[10px] text-[#747b74]">建议补充 2 组压力对照</span>
                <StatusDot tone="amber" label="信息增益高" />
              </div>
            </div>
          </Panel>

          <Panel>
            <div className="p-4">
              <div className="flex items-center gap-2">
                <BrainCircuit size={14} className="text-[#0b796f]" />
                <p className="text-[11px] font-semibold text-[#37413c]">推理约束</p>
              </div>
              <div className="mt-3 space-y-2.5">
                {[
                  ["历史参数包络", "通过"],
                  ["材料物理边界", "通过"],
                  ["设备能力", "通过"],
                  ["样本量下限", "需补实验"],
                ].map(([label, status]) => (
                  <div key={label} className="flex items-center justify-between text-[10px]">
                    <span className="text-[#737a73]">{label}</span>
                    <span className={status === "通过" ? "text-[#0a7e72]" : "text-[#a66a27]"}>{status}</span>
                  </div>
                ))}
              </div>
            </div>
          </Panel>
        </div>
      </div>

      <Panel className="mt-4">
        <PanelHeader
          eyebrow="NEXT EVIDENCE GAP"
          title={decisions[1].title}
          description={decisions[1].description}
          action={<ConfidenceRing value={decisions[1].confidence} />}
        />
        <div className="flex flex-col justify-between gap-4 p-4 sm:flex-row sm:items-center">
          <div className="flex flex-wrap gap-2">
            {decisions[1].evidence.map((item) => (
              <span
                key={item}
                className="rounded border border-[#e0e2dc] bg-[#f7f8f4] px-2 py-1 text-[9px] text-[#6f766f]"
              >
                {item}
              </span>
            ))}
          </div>
          <button
            type="button"
            onClick={() => accept(decisions[1].title)}
            className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[#cfd3ca] bg-white px-3 text-[10px] font-medium text-[#435049] hover:border-[#aeb6ab]"
          >
            {accepted.includes(decisions[1].title) ? (
              <Check size={11} className="text-[#0a7e72]" />
            ) : (
              <ArrowRight size={11} />
            )}
            {accepted.includes(decisions[1].title) ? "已加入计划" : "加入实验计划"}
          </button>
        </div>
      </Panel>
    </section>
  );
}
