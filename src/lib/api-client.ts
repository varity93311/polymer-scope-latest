import { z } from "zod";
import type { AnalysisRun, Dataset } from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "/backend";

const runSchema = z.object({
  id: z.string(),
  name: z.string(),
  model: z.string(),
  dataset: z.string(),
  status: z.enum(["running", "queued", "completed", "failed"]),
  progress: z.number(),
  elapsed: z.string(),
  owner: z.string(),
});

const datasetSchema = z.object({
  id: z.string(),
  sample: z.string(),
  material: z.string(),
  condition: z.string(),
  frames: z.number(),
  size: z.string(),
  status: z.enum(["ready", "processing"]),
  updated_at: z.string(),
});

const capabilitiesSchema = z.object({
  gpu_available: z.boolean(),
  docker_available: z.boolean(),
  python_version: z.string(),
  integrations: z.array(
    z.object({
      id: z.string(),
      name: z.string(),
      category: z.string(),
      status: z.enum(["online", "adapter", "offline", "planned"]),
      version: z.string().nullable().optional(),
      repository: z.string(),
    }),
  ),
});

export type ApiCapabilities = z.infer<typeof capabilitiesSchema>;

function toRun(value: z.infer<typeof runSchema>): AnalysisRun {
  return {
    id: value.id,
    name: value.name,
    model: value.model,
    dataset: value.dataset,
    status: value.status,
    progress: value.progress,
    elapsed: value.elapsed,
    owner: value.owner,
  };
}

async function request(path: string, init?: RequestInit) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    signal: init?.signal ?? AbortSignal.timeout(8_000),
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`API ${response.status}: ${detail.slice(0, 240)}`);
  }

  return response;
}

export async function checkApiHealth(): Promise<void> {
  const response = await request("/health");
  const body = (await response.json()) as { status?: string };
  if (body.status !== "ok") throw new Error("API health check failed");
}

export async function fetchRuns(): Promise<AnalysisRun[]> {
  const response = await request("/api/v1/runs");
  const body = await response.json();
  return z.array(runSchema).parse(body).map(toRun);
}

export async function createRun(payload: {
  name: string;
  dataset: string;
  model: string;
  config?: Record<string, unknown>;
}): Promise<AnalysisRun> {
  const response = await request("/api/v1/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return toRun(runSchema.parse(await response.json()));
}

export async function uploadDataset(files: File[]): Promise<Dataset> {
  const formData = new FormData();
  files.forEach((file) => formData.append("files", file));
  formData.append("sample", `IMPORT-${new Date().toISOString().slice(11, 19).replaceAll(":", "")}`);
  formData.append("material", "待分类材料");
  formData.append("condition", "待补充");

  const response = await request("/api/v1/imports", {
    method: "POST",
    body: formData,
    signal: AbortSignal.timeout(120_000),
  });
  const value = datasetSchema.parse(await response.json());
  return {
    id: value.id,
    sample: value.sample,
    material: value.material,
    condition: value.condition,
    frames: value.frames,
    size: value.size,
    status: value.status,
    updatedAt: "刚刚",
  };
}

export async function fetchCapabilities(): Promise<ApiCapabilities> {
  const response = await request("/api/v1/capabilities");
  return capabilitiesSchema.parse(await response.json());
}
