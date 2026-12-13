export type WorkspaceSection =
  | "overview"
  | "studio"
  | "datasets"
  | "runs"
  | "models"
  | "pipelines"
  | "decisions";

export type RunStatus = "running" | "queued" | "completed" | "failed";

export type Dataset = {
  id: string;
  sample: string;
  material: string;
  condition: string;
  frames: number;
  size: string;
  status: "ready" | "processing";
  updatedAt: string;
};

export type AnalysisRun = {
  id: string;
  name: string;
  model: string;
  dataset: string;
  status: RunStatus;
  progress: number;
  elapsed: string;
  owner: string;
};

export type ModelCard = {
  name: string;
  vendor: string;
  repository: string;
  capability: string;
  version: string;
  status: "online" | "offline" | "adapter";
  color: "teal" | "amber" | "blue" | "rose";
};

export type Decision = {
  title: string;
  description: string;
  confidence: number;
  impact: string;
  evidence: string[];
};
