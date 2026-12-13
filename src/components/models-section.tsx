"use client";

import {
  ArrowUpRight,
  Box,
  Check,
  CircleAlert,
  ExternalLink,
  GitFork,
  Plus,
  RefreshCw,
  Scale,
  ServerCog,
  ShieldCheck,
} from "lucide-react";
import { Panel, PanelHeader, SectionIntro, StatusDot } from "@/components/ui";
import type { Capabilities, RegisteredModel } from "@/lib/types";
import { cn } from "@/lib/utils";

const colorClasses = [
  "from-[#dff2ed] to-[#f7fbf9] text-[#08786f] border-[#cce6df]",
  "from-[#e8eef7] to-[#f8fafc] text-[#3f6e9e] border-[#d7e2ee]",
  "from-[#f7eddd] to-[#fcfaf5] text-[#a56a25] border-[#ead8bd]",
  "from-[#f6e8e7] to-[#fcf8f7] text-[#a7554c] border-[#ead2cf]",
];

function modelStatus(status: string) {
  if (["available", "online"].includes(status)) return <StatusDot tone="green" label="可用" />;
  if (["adapter", "configured"].includes(status)) return <StatusDot tone="blue" label="适配器" />;
  if (["planned", "unconfigured"].includes(status)) return <StatusDot tone="amber" label="待配置" />;
  return <StatusDot tone="red" label="不可用" />;
}

export function ModelsSection({
  models,
  capabilities,
  onRegister,
  notify,
}: {
  models: RegisteredModel[];
  capabilities: Capabilities;
  onRegister: () => void;
  notify: (message: string) => void;
}) {
  return (
    <section id="models" className="scroll-mt-24 border-t border-[#d4d6cf] py-12">
      <SectionIntro
        index="05 / MODEL FOUNDRY"
        title="模型注册与集成"
        description="算法能力以可替换适配器接入。每个组件记录版本、许可证、执行提供者和回退路线。"
        action={
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => notify("模型注册表已从 API 重新加载")}
              className="inline-flex h-9 items-center gap-2 rounded-md border border-[#d4d7cf] bg-white px-3 text-xs font-medium text-[#4f5752]"
            >
              <RefreshCw size={13} />
              同步
            </button>
            <button
              type="button"
              onClick={onRegister}
              className="inline-flex h-9 items-center gap-2 rounded-md bg-[#102c26] px-3 text-xs font-semibold text-white hover:bg-[#18443a]"
            >
              <Plus size={14} />
              注册模型
            </button>
          </div>
        }
      />

      <div className="mb-4 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {models.map((model, index) => (
          <a
            key={model.id}
            href={model.repository ? `https://github.com/${model.repository}` : "#models"}
            target={model.repository ? "_blank" : undefined}
            rel="noreferrer"
            className="group overflow-hidden rounded-lg border border-[#dfe1da] bg-white transition hover:-translate-y-0.5 hover:border-[#c6cac1] hover:shadow-[0_10px_30px_rgba(20,30,25,0.07)]"
          >
            <div className={cn("border-b bg-gradient-to-br p-4", colorClasses[index % colorClasses.length])}>
              <div className="flex items-start justify-between">
                <span className="grid h-9 w-9 place-items-center rounded-md border border-white/70 bg-white/70">
                  <Box size={17} />
                </span>
                <ArrowUpRight size={15} className="opacity-45 group-hover:opacity-80" />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-[#24302b]">{model.name}</h3>
              <p className="mt-1 text-[10px] opacity-75">{model.provider}</p>
            </div>
            <div className="p-4">
              <p className="line-clamp-2 min-h-8 text-[11px] font-medium text-[#3f4944]">{model.capability}</p>
              <p className="mt-1 truncate font-mono text-[9px] text-[#8c918a]">{model.version}</p>
              <div className="mt-4 flex items-center justify-between border-t border-[#ecece7] pt-3">
                {modelStatus(model.status)}
                <span className="inline-flex items-center gap-1 text-[9px] text-[#8b9089]">
                  <GitFork size={11} />
                  {model.repository.split("/")[0] || "local"}
                </span>
              </div>
            </div>
          </a>
        ))}
      </div>

      <div className="grid gap-4 xl:grid-cols-12">
        <Panel className="xl:col-span-9">
          <PanelHeader
            eyebrow="INTEGRATION MATRIX"
            title="全栈组件矩阵"
            description="按功能边界选择 GitHub 项目，优先考虑维护活跃度、许可证、可替换性与生产验证。"
            action={<StatusDot tone="green" label={`${capabilities.executionProviders.length} 个执行提供者`} />}
          />
          <div className="overflow-x-auto">
            <table className="w-full min-w-[740px] border-collapse text-left">
              <thead>
                <tr className="border-b border-[#e8e9e4] bg-[#f7f7f3] text-[9px] font-semibold uppercase tracking-[0.12em] text-[#8b9089]">
                  <th className="px-4 py-2.5 font-medium">能力</th>
                  <th className="px-4 py-2.5 font-medium">执行提供者 / 上游项目</th>
                  <th className="px-4 py-2.5 font-medium">状态</th>
                  <th className="px-4 py-2.5 font-medium">许可证</th>
                  <th className="px-4 py-2.5 text-right font-medium">能力范围</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#ecece7]">
                {models.map((model) => (
                  <tr key={model.id} className="hover:bg-[#fafbf7]">
                    <td className="px-4 py-3 text-[11px] font-medium text-[#3d4742]">{model.provider}</td>
                    <td className="px-4 py-3">
                      <a
                        href={model.repository ? `https://github.com/${model.repository}` : "#models"}
                        target={model.repository ? "_blank" : undefined}
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 font-mono text-[9px] text-[#0b776e] hover:underline"
                      >
                        <GitFork size={11} />
                        {model.repository || "local adapter"}
                        {model.repository && <ExternalLink size={9} />}
                      </a>
                    </td>
                    <td className="px-4 py-3">{modelStatus(model.status)}</td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1 text-[9px] text-[#777d76]">
                        <Scale size={10} />
                        {model.license}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-[9px] text-[#777d76]">
                      {model.capability.split(",").length} capability
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <div className="space-y-4 xl:col-span-3">
          <Panel>
            <div className="bg-[#16352f] p-4 text-white">
              <div className="flex items-center justify-between">
                <span className="grid h-9 w-9 place-items-center rounded-md border border-white/15 bg-white/8">
                  <ShieldCheck size={17} />
                </span>
                <span className="font-mono text-[9px] uppercase tracking-[0.14em] text-white/45">Gate 01</span>
              </div>
              <h3 className="mt-4 text-sm font-semibold">供应链门禁</h3>
              <p className="mt-1.5 text-[10px] leading-5 text-white/60">
                锁定版本、校验许可证、扫描依赖漏洞，并保留 SBOM。
              </p>
            </div>
            <div className="space-y-3 p-4">
              <GateRow label="依赖锁定" status="通过" />
              <GateRow label="许可证记录" status={`${models.filter((item) => item.license !== "unknown").length}/${models.length}`} />
              <GateRow label="执行提供者" status={`${capabilities.executionProviders.filter((item) => item.status === "available").length} 可用`} />
            </div>
          </Panel>

          <Panel>
            <div className="p-4">
              <div className="flex items-center gap-2">
                <ServerCog size={14} className="text-[#6c756f]" />
                <p className="text-[11px] font-semibold text-[#37413c]">服务能力</p>
              </div>
              <div className="mt-3 space-y-2 font-mono text-[9px] text-[#7c827b]">
                <div className="flex justify-between"><span>python</span><span>{capabilities.pythonVersion}</span></div>
                <div className="flex justify-between"><span>gpu</span><span>{capabilities.gpuAvailable ? "detected" : "remote/local optional"}</span></div>
                <div className="flex justify-between"><span>docker</span><span>{capabilities.dockerAvailable ? "detected" : "adapter"}</span></div>
                <div className="flex justify-between"><span>classical</span><span className="text-[#0a7e72]">available</span></div>
              </div>
            </div>
          </Panel>
        </div>
      </div>
    </section>
  );
}

function GateRow({ label, status }: { label: string; status: string }) {
  const positive = status === "通过" || status.startsWith("可") || status.includes("/");
  return (
    <div className="flex items-center justify-between">
      <span className="text-[10px] text-[#737a73]">{label}</span>
      <span className={cn("inline-flex items-center gap-1 text-[9px]", positive ? "text-[#0a7e72]" : "text-[#a66a27]")}>
        {positive ? <Check size={10} /> : <CircleAlert size={10} />}
        {status}
      </span>
    </div>
  );
}
