"use client";

import {
  ArrowUpRight,
  Box,
  Check,
  CircleAlert,
  ExternalLink,
  GitFork,
  RefreshCw,
  Scale,
  ServerCog,
  ShieldCheck,
} from "lucide-react";
import { Panel, PanelHeader, SectionIntro, StatusDot } from "@/components/ui";
import { modelCards } from "@/lib/demo-data";
import { cn } from "@/lib/utils";

const integrations = [
  { category: "图像处理核心", project: "facebookresearch/sam2", role: "分割 / 跟踪", license: "Apache-2.0", state: "待 GPU" },
  { category: "科学图像查看", project: "napari/napari", role: "多维可视化桥", license: "BSD-3-Clause", state: "适配器" },
  { category: "标注协作", project: "cvat-ai/cvat", role: "人工标注 / 复核", license: "MIT", state: "规划" },
  { category: "实验追踪", project: "mlflow/mlflow", role: "运行 / 模型注册", license: "Apache-2.0", state: "适配器" },
  { category: "参数优化", project: "optuna/optuna", role: "工艺 / 超参数搜索", license: "MIT", state: "在线" },
  { category: "工作流编排", project: "PrefectHQ/prefect", role: "任务 DAG / 失败重试", license: "Apache-2.0", state: "规划" },
  { category: "关系数据", project: "postgres/postgres", role: "元数据主库", license: "PostgreSQL", state: "规划" },
  { category: "对象存储", project: "minio/minio", role: "原始数据 / 产物", license: "AGPL-3.0", state: "规划" },
  { category: "可观测性", project: "open-telemetry/opentelemetry-collector", role: "链路 / 指标 / 日志", license: "Apache-2.0", state: "规划" },
];

const colorClasses = {
  teal: "from-[#dff2ed] to-[#f7fbf9] text-[#08786f] border-[#cce6df]",
  blue: "from-[#e8eef7] to-[#f8fafc] text-[#3f6e9e] border-[#d7e2ee]",
  amber: "from-[#f7eddd] to-[#fcfaf5] text-[#a56a25] border-[#ead8bd]",
  rose: "from-[#f6e8e7] to-[#fcf8f7] text-[#a7554c] border-[#ead2cf]",
};

export function ModelsSection({ notify }: { notify: (message: string) => void }) {
  return (
    <section id="models" className="scroll-mt-24 border-t border-[#d4d6cf] py-12">
      <SectionIntro
        index="05 / MODEL FOUNDRY"
        title="模型注册与集成"
        description="算法能力以可替换适配器接入。每个组件都记录版本、许可证、运行环境和回退路线。"
        action={
          <button
            type="button"
            onClick={() => notify("组件清单已同步到当前工作区")}
            className="inline-flex h-9 items-center gap-2 rounded-md border border-[#d4d7cf] bg-white px-3 text-xs font-medium text-[#4f5752] hover:border-[#bfc3ba]"
          >
            <RefreshCw size={13} />
            同步注册表
          </button>
        }
      />

      <div className="mb-4 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {modelCards.map((model) => (
          <a
            key={model.name}
            href={`https://github.com/${model.repository}`}
            target="_blank"
            rel="noreferrer"
            className="group overflow-hidden rounded-lg border border-[#dfe1da] bg-white transition hover:-translate-y-0.5 hover:border-[#c6cac1] hover:shadow-[0_10px_30px_rgba(20,30,25,0.07)]"
          >
            <div className={cn("border-b bg-gradient-to-br p-4", colorClasses[model.color])}>
              <div className="flex items-start justify-between">
                <span className="grid h-9 w-9 place-items-center rounded-md border border-white/70 bg-white/70">
                  <Box size={17} />
                </span>
                <ArrowUpRight
                  size={15}
                  className="opacity-45 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-80"
                />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-[#24302b]">{model.name}</h3>
              <p className="mt-1 text-[10px] opacity-75">{model.vendor}</p>
            </div>
            <div className="p-4">
              <p className="text-[11px] font-medium text-[#3f4944]">{model.capability}</p>
              <p className="mt-1 font-mono text-[9px] text-[#8c918a]">{model.version}</p>
              <div className="mt-4 flex items-center justify-between border-t border-[#ecece7] pt-3">
                {model.status === "online" && <StatusDot tone="green" label="在线" />}
                {model.status === "offline" && <StatusDot tone="red" label="等待 GPU" />}
                {model.status === "adapter" && <StatusDot tone="blue" label="适配器" />}
                <span className="inline-flex items-center gap-1 text-[9px] text-[#8b9089]">
                  <GitFork size={11} />
                  {model.repository.split("/")[0]}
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
            description="按功能边界筛选 GitHub 项目，优先考虑维护活跃度、许可证、可替换性与生产验证。"
            action={<StatusDot tone="amber" label="6 个适配层待启用" />}
          />
          <div className="overflow-x-auto">
            <table className="w-full min-w-[740px] border-collapse text-left">
              <thead>
                <tr className="border-b border-[#e8e9e4] bg-[#f7f7f3] text-[9px] font-semibold uppercase tracking-[0.12em] text-[#8b9089]">
                  <th className="px-4 py-2.5 font-medium">能力层</th>
                  <th className="px-4 py-2.5 font-medium">上游项目</th>
                  <th className="px-4 py-2.5 font-medium">平台职责</th>
                  <th className="px-4 py-2.5 font-medium">许可证</th>
                  <th className="px-4 py-2.5 text-right font-medium">状态</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#ecece7]">
                {integrations.map((item) => (
                  <tr key={item.category} className="transition hover:bg-[#fafbf7]">
                    <td className="px-4 py-3 text-[11px] font-medium text-[#3d4742]">{item.category}</td>
                    <td className="px-4 py-3">
                      <a
                        href={`https://github.com/${item.project}`}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 font-mono text-[9px] text-[#0b776e] hover:underline"
                      >
                        <GitFork size={11} />
                        {item.project}
                        <ExternalLink size={9} className="opacity-60" />
                      </a>
                    </td>
                    <td className="px-4 py-3 text-[10px] text-[#717770]">{item.role}</td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1 text-[9px] text-[#777d76]">
                        <Scale size={10} />
                        {item.license}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {item.state === "在线" || item.state === "适配器" ? (
                        <span className="inline-flex items-center gap-1 text-[9px] font-medium text-[#08786f]">
                          <Check size={10} />
                          {item.state}
                        </span>
                      ) : item.state === "待 GPU" ? (
                        <span className="inline-flex items-center gap-1 text-[9px] font-medium text-[#a66a27]">
                          <CircleAlert size={10} />
                          {item.state}
                        </span>
                      ) : (
                        <span className="text-[9px] text-[#92968f]">{item.state}</span>
                      )}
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
              <div className="flex items-center justify-between">
                <span className="text-[10px] text-[#737a73]">依赖锁定</span>
                <StatusDot tone="green" label="通过" />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[10px] text-[#737a73]">许可证审查</span>
                <StatusDot tone="amber" label="2 项待定" />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[10px] text-[#737a73]">SBOM 生成</span>
                <StatusDot tone="slate" label="待接入" />
              </div>
            </div>
          </Panel>

          <Panel>
            <div className="p-4">
              <div className="flex items-center gap-2">
                <ServerCog size={14} className="text-[#6c756f]" />
                <p className="text-[11px] font-semibold text-[#37413c]">运行环境</p>
              </div>
              <div className="mt-3 space-y-2 font-mono text-[9px] text-[#7c827b]">
                <div className="flex justify-between">
                  <span>python</span>
                  <span className="text-[#a66a27]">3.8.6 · 不兼容</span>
                </div>
                <div className="flex justify-between">
                  <span>node</span>
                  <span>24.24.0</span>
                </div>
                <div className="flex justify-between">
                  <span>cuda</span>
                  <span className="text-[#b15e4e]">未安装</span>
                </div>
                <div className="flex justify-between">
                  <span>docker</span>
                  <span className="text-[#b15e4e]">未安装</span>
                </div>
              </div>
            </div>
          </Panel>
        </div>
      </div>
    </section>
  );
}
