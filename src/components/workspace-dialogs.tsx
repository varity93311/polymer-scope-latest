"use client";

import {
  ArrowRight,
  Check,
  FileImage,
  FlaskConical,
  Search,
  LoaderCircle,
  TriangleAlert,
  UploadCloud,
  X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { datasets } from "@/lib/demo-data";
import { workspaceSections } from "@/lib/sections";
import type { WorkspaceSection } from "@/lib/types";
import { cn } from "@/lib/utils";

function Modal({
  open,
  onClose,
  title,
  description,
  children,
  width = "max-w-lg",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: ReactNode;
  width?: string;
}) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-[#0b1512]/55 p-4 backdrop-blur-[2px]"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      role="presentation"
    >
      <div
        className={cn(
          "w-full overflow-hidden rounded-lg border border-[#d8dad3] bg-[#fbfbf8] shadow-[0_28px_90px_rgba(8,18,14,0.28)]",
          width,
        )}
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="flex items-start justify-between border-b border-[#e4e5df] px-5 py-4">
          <div>
            <h2 className="text-[16px] font-semibold text-[#17201d]">{title}</h2>
            {description && <p className="mt-1 text-xs leading-5 text-[#777c75]">{description}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="关闭"
            className="grid h-8 w-8 place-items-center rounded-md text-[#6f746e] transition hover:bg-[#ebede7] hover:text-[#18201d]"
          >
            <X size={17} />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

function PrimaryButton({
  children,
  onClick,
  disabled,
  type = "button",
}: {
  children: ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  type?: "button" | "submit";
}) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className="inline-flex h-9 items-center justify-center gap-2 rounded-md bg-[#102b26] px-3.5 text-xs font-semibold text-white transition hover:bg-[#17423a] disabled:cursor-not-allowed disabled:opacity-40"
    >
      {children}
    </button>
  );
}

export function ImportDialog({
  open,
  onClose,
  onImported,
}: {
  open: boolean;
  onClose: () => void;
  onImported: (files: File[]) => Promise<void>;
}) {
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);


  const chooseFiles = (nextFiles: FileList | null) => {
    if (!nextFiles) return;
    setFiles(Array.from(nextFiles));
  };
  const handleSubmit = async () => {
    if (!files.length || submitting) return;
    setSubmitting(true);
    setError("");
    try {
      await onImported(files);
      onClose();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "导入失败，请检查算法服务状态");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="导入原始数据"
      description="图像、视频和显微镜元数据会保留来源、校验值与处理链记录。"
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void handleSubmit();
        }}
      >
        <div className="space-y-4 p-5">
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault();
              setDragging(false);
              chooseFiles(event.dataTransfer.files);
            }}
            className={cn(
              "flex min-h-44 w-full flex-col items-center justify-center rounded-md border border-dashed px-6 text-center transition",
              dragging
                ? "border-[#0f8b80] bg-[#eaf6f2]"
                : "border-[#c9cdc4] bg-[#f5f6f1] hover:border-[#8fa49a] hover:bg-[#f1f4ee]",
            )}
          >
            <span className="grid h-11 w-11 place-items-center rounded-md border border-[#d6d9d1] bg-white text-[#0b776e] shadow-sm">
              <UploadCloud size={20} strokeWidth={1.7} />
            </span>
            <span className="mt-3 text-sm font-semibold text-[#23302b]">拖入 TIFF、PNG、MP4 或数据清单</span>
            <span className="mt-1 max-w-sm text-xs leading-5 text-[#7c817a]">
              支持多文件选择；导入后自动提取 EXIF、时间序列和工艺参数。
            </span>
          </button>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept="image/*,video/*,.csv,.json,.txt,.ome.tiff,.tif,.tiff"
            className="sr-only"
            onChange={(event) => chooseFiles(event.target.files)}
          />

          {files.length > 0 ? (
            <div className="space-y-2">
              {files.slice(0, 4).map((file) => (
                <div
                  key={`${file.name}-${file.size}`}
                  className="flex items-center gap-3 rounded-md border border-[#e0e1dc] bg-white px-3 py-2.5"
                >
                  <FileImage size={16} className="text-[#0b776e]" />
                  <span className="min-w-0 flex-1 truncate text-xs font-medium text-[#313a35]">
                    {file.name}
                  </span>
                  <span className="text-[10px] text-[#8b8f89]">
                    {(file.size / 1024 / 1024).toFixed(1)} MB
                  </span>
                </div>
              ))}
              {files.length > 4 && (
                <p className="text-[11px] text-[#7e837c]">另有 {files.length - 4} 个文件</p>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-3 gap-2 text-[10px] text-[#777d76]">
              <span className="rounded-md bg-[#f1f2ee] px-2.5 py-2">SHA-256 校验</span>
              <span className="rounded-md bg-[#f1f2ee] px-2.5 py-2">自动分组</span>
              <span className="rounded-md bg-[#f1f2ee] px-2.5 py-2">元数据解析</span>
            </div>
          )}
          {error && (
            <div className="flex items-start gap-2 rounded-md border border-[#ead3ce] bg-[#fbf1ef] p-3 text-[10px] leading-5 text-[#9b5146]">
              <TriangleAlert size={13} className="mt-0.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}
        </div>
        <div className="flex items-center justify-between border-t border-[#e3e4df] bg-[#f5f5f1] px-5 py-3">
          <span className="text-[11px] text-[#858982]">本地存储 · 不离开当前工作区</span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="h-9 rounded-md px-3 text-xs font-medium text-[#646a64] hover:bg-[#e8e9e4]"
            >
              取消
            </button>
            <PrimaryButton type="submit" disabled={!files.length || submitting}>
              {submitting ? <LoaderCircle size={14} className="animate-spin" /> : <Check size={14} />}
              {submitting ? "正在导入" : "创建导入任务"}
            </PrimaryButton>
          </div>
        </div>
      </form>
    </Modal>
  );
}

export function AnalysisDialog({
  open,
  onClose,
  onStarted,
}: {
  open: boolean;
  onClose: () => void;
  onStarted: (dataset: string, pipeline: string) => void;
}) {
  const [dataset, setDataset] = useState(datasets[0].sample);
  const [pipeline, setPipeline] = useState("孔隙分割与形态测量");
  const [model, setModel] = useState("SAM 2.1 Hiera-L");

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="新建分析运行"
      description="配置会被写入实验记录，模型、数据版本和结果均可回溯。"
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onStarted(dataset, pipeline);
          onClose();
        }}
      >
        <div className="grid gap-4 p-5 sm:grid-cols-2">
          <label className="space-y-2 text-xs font-medium text-[#3d4641]">
            数据集
            <select
              value={dataset}
              onChange={(event) => setDataset(event.target.value)}
              className="h-10 w-full rounded-md border border-[#d7d9d2] bg-white px-3 text-xs text-[#1e2924] outline-none focus:border-[#0c8579]"
            >
              {datasets.map((item) => (
                <option key={item.id} value={item.sample}>
                  {item.sample} · {item.frames.toLocaleString()} 帧
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-2 text-xs font-medium text-[#3d4641]">
            模型
            <select
              value={model}
              onChange={(event) => setModel(event.target.value)}
              className="h-10 w-full rounded-md border border-[#d7d9d2] bg-white px-3 text-xs text-[#1e2924] outline-none focus:border-[#0c8579]"
            >
              <option>SAM 2.1 Hiera-L</option>
              <option>SAM 2.1 Hiera-B+</option>
              <option>Small-Data Ensemble</option>
            </select>
          </label>
          <label className="space-y-2 text-xs font-medium text-[#3d4641] sm:col-span-2">
            分析流水线
            <select
              value={pipeline}
              onChange={(event) => setPipeline(event.target.value)}
              className="h-10 w-full rounded-md border border-[#d7d9d2] bg-white px-3 text-xs text-[#1e2924] outline-none focus:border-[#0c8579]"
            >
              <option>孔隙分割与形态测量</option>
              <option>多目标轨迹一致性校正</option>
              <option>孔洞等效直径回归</option>
              <option>全链路微观结构决策</option>
            </select>
          </label>
          <div className="sm:col-span-2 rounded-md border border-[#e0e2dc] bg-[#f4f5f1] p-3">
            <div className="grid grid-cols-3 divide-x divide-[#dcdfd8] text-center">
              <div>
                <p className="text-[10px] uppercase tracking-[0.12em] text-[#8b9089]">预处理</p>
                <p className="mt-1 text-xs font-medium text-[#38423d]">自动</p>
              </div>
              <div>
                <p className="text-[10px] uppercase tracking-[0.12em] text-[#8b9089]">设备</p>
                <p className="mt-1 text-xs font-medium text-[#38423d]">自动路由</p>
              </div>
              <div>
                <p className="text-[10px] uppercase tracking-[0.12em] text-[#8b9089]">输出</p>
                <p className="mt-1 text-xs font-medium text-[#38423d]">掩膜 + 指标</p>
              </div>
            </div>
          </div>
        </div>
        <div className="flex items-center justify-end gap-2 border-t border-[#e3e4df] bg-[#f5f5f1] px-5 py-3">
          <button
            type="button"
            onClick={onClose}
            className="h-9 rounded-md px-3 text-xs font-medium text-[#646a64] hover:bg-[#e8e9e4]"
          >
            取消
          </button>
          <PrimaryButton type="submit">
            <FlaskConical size={14} />
            启动运行
          </PrimaryButton>
        </div>
      </form>
    </Modal>
  );
}

export function CommandPalette({
  open,
  onClose,
  onNavigate,
}: {
  open: boolean;
  onClose: () => void;
  onNavigate: (section: WorkspaceSection) => void;
}) {
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;

    const focusTimer = window.setTimeout(() => inputRef.current?.focus(), 40);
    return () => window.clearTimeout(focusTimer);
  }, [open]);

  const results = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return workspaceSections;
    return workspaceSections.filter((item) => item.label.toLowerCase().includes(normalized));
  }, [query]);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="导航与命令"
      description="快速切换工作区模块。"
      width="max-w-xl"
    >
      <div className="p-3">
        <div className="flex h-11 items-center gap-2 rounded-md border border-[#d4d7cf] bg-white px-3 focus-within:border-[#0d8579]">
          <Search size={16} className="text-[#7a8079]" />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索模块..."
            className="min-w-0 flex-1 bg-transparent text-sm text-[#202b26] outline-none placeholder:text-[#9a9e98]"
          />
          <kbd className="rounded border border-[#dfe1db] bg-[#f4f5f1] px-1.5 py-0.5 font-mono text-[9px] text-[#858a83]">
            ESC
          </kbd>
        </div>
        <div className="mt-2 max-h-80 overflow-y-auto py-1">
          {results.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onNavigate(item.id);
                  onClose();
                }}
                className="group flex w-full items-center gap-3 rounded-md px-3 py-2.5 text-left transition hover:bg-[#edf1eb]"
              >
                <span className="grid h-8 w-8 place-items-center rounded-md bg-[#f2f3ef] text-[#53605a] group-hover:bg-white">
                  <Icon size={15} />
                </span>
                <span className="flex-1 text-xs font-medium text-[#303a35]">{item.label}</span>
                <ArrowRight size={14} className="text-[#a0a49e]" />
              </button>
            );
          })}
          {!results.length && (
            <div className="px-3 py-8 text-center text-xs text-[#858a83]">没有匹配的模块</div>
          )}
        </div>
        <div className="flex items-center gap-4 border-t border-[#ecece7] px-2 pt-3 text-[10px] text-[#8c918a]">
          <span>↑↓ 选择</span>
          <span>Enter 打开</span>
          <span>Esc 关闭</span>
        </div>
      </div>
    </Modal>
  );
}
