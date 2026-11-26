// The only way the frontend reaches the backend: the VisiProbe JSON API (src/visiprobe/api).
// Every number shown in the app comes from these calls; nothing is invented when a call fails.

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { headers: { "content-type": "application/json" }, ...init });
  } catch {
    throw new ApiError(0, "The VisiProbe API is not reachable. Start it with `visiprobe web` (port 8787).");
  }
  const text = await res.text();
  let body: unknown = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    throw new ApiError(res.status, `Unexpected reply from the API (${res.status}).`);
  }
  if (!res.ok) throw new ApiError(res.status, (body as { error?: string })?.error ?? `HTTP ${res.status}`);
  return body as T;
}

const get = <T>(path: string) => request<T>(path);
const post = <T>(path: string, payload: unknown) => request<T>(path, { method: "POST", body: JSON.stringify(payload) });

export const imageUrl = (path: string) => `/api/image?path=${encodeURIComponent(path)}`;
export const renderUrl = (path: string, kind: "mask" | "depth") => `/api/render?kind=${kind}&path=${encodeURIComponent(path)}`;
export const downloadUrl = (file: string) => `/api/exports/${encodeURIComponent(file)}`;

// ------------------------------------------------------------------------------------------------ types
export type DatasetKind = "frozen" | "sample" | "generated" | "demo" | "external";

export interface DatasetBrief {
  id: string; label: string; kind: DatasetKind; path: string; job_id?: string; status?: string;
  base_scenes: number | null; images: number | null; tasks: number | null; seed: number | null; config_hash: string | null;
}

export interface ResultsBrief {
  id: string; label: string; source: "stored" | "job" | "demo" | "external"; path: string; dataset_id: string | null;
  has_real: boolean; has_simulated: boolean; job_id?: string;
}

export interface Benchmark {
  base_scenes: number; images: number; tasks: number; seed: number; candidates: number; passed: number; rejected: number;
  validation_success_rate: number; by_category: Record<string, number> | null; faults_injected: number | null;
  faults_detected: number | null; blind_prior: number | null; chance: number | null;
}

export interface LeaderboardRow {
  run_id: string; model?: string; simulated: boolean; blind: boolean; kind?: string; status?: string; n_scored?: number; n_failed?: number | null;
  overall: number | null; answer_accuracy?: number | null; recognition_control?: number | null; reasoning_accuracy?: number | null;
  spatial_reasoning?: number | null; physical_reasoning?: number | null; occlusion_reasoning?: number | null; geometric_reasoning?: number | null;
  abstention_recall?: number | null; false_confident_rate?: number | null; results_id?: string; [k: string]: unknown;
}

export interface JobBrief {
  id: string; kind: "generation" | "evaluation"; title: string; status: string; created_at: string; updated_at?: string;
  progress: { stage: string | null; done: number; total: number; message: string } | null; error: string | null;
  config: Record<string, unknown> | null; result: Record<string, any> | null; sessions: { started_at: string; ended_at?: string; seconds?: number; exit?: number }[];
  precomputed: boolean; paths: Record<string, string>; log?: string;
}

export interface Overview {
  benchmark: Benchmark | null; real_results: LeaderboardRow[]; datasets: DatasetBrief[]; results: ResultsBrief[];
  jobs: { total: number; running: number; recent: JobBrief[] };
}

export interface Camera { position: number[]; target: number[]; fov_y_deg: number; fx: number; fy: number; cx: number; cy: number }
export interface Room { x_min: number; x_max: number; y_min: number; y_max: number; wall_height: number }

export interface SceneObject {
  uid: string; label: string; cls: string; class_name: string; role: string; shape: "box" | "cyl"; color_name: string | null;
  center: number[]; size: number[]; yaw: number; bottom_z: number; top_z: number; footprint: number[][];
  visibility?: number; pixels_visible?: number; bbox_visible?: number[] | null; bbox_amodal?: number[] | null;
  occluded_by?: Record<string, number> | string[] | null; distance_to_camera?: number; in_frame_fraction?: number; label_tag?: unknown;
}

export interface ViewPayload {
  scene_id: string; view: string; variant: string; difficulty?: string; image: string; mask: string; depth: string;
  width: number; height: number; camera: Camera; room: Room; light?: unknown; objects: SceneObject[];
  relations?: Record<string, any>; ablation?: unknown; tasks?: number;
}

export interface Task {
  task_id: string; template: string; category: string; difficulty: string; evidence_condition: string; expected_behavior: string;
  split: string; question: string; options: string[]; image_path: string; scene_id: string; base_scene_id: string; view: string;
  variant: string; qgroup_id?: string; answer_type?: string; reference_answer?: string; acceptable_answers?: string[];
  verification_method?: string; validation?: Record<string, any>; validation_status?: string; evidence?: Record<string, any>;
  [k: string]: unknown;
}

export interface DatasetSummary extends DatasetBrief {
  card: Record<string, any> | null; validation_report: Record<string, any> | null; selftest: Record<string, any> | null;
  factory_summary: Record<string, any> | null;
  counts: { tasks: number; rejected: number; by_category: Record<string, number>; by_difficulty: Record<string, number>;
    by_evidence: Record<string, number>; by_expected: Record<string, number>; by_split: Record<string, number>;
    by_template: Record<string, number>; by_variant: Record<string, number> };
  rejection_reasons: Record<string, number>; reason_texts: Record<string, string>;
  results: { id: string; label: string; has_real: boolean; has_simulated: boolean; source: string }[];
}

export interface RejectedCandidate {
  source_id: string; scene_id: string; template: string; category: string; difficulty: string; variant: string; question: string | null;
  reference_answer: unknown; rejection_stage: string; rejection_reasons: string[]; rejection_detail?: string; failed_checks?: unknown;
  image: string; reason_texts: Record<string, string>;
}

export interface Paged<T> { total: number; offset: number; items: T[] }

export interface ResultsSummary extends ResultsBrief {
  summary: { leaderboard: LeaderboardRow[]; comparisons?: unknown; contains_real_model_results?: boolean; all_simulated?: boolean; warning?: string; [k: string]: unknown };
  metrics: Record<string, Record<string, any> | null>; primary_analysis: Record<string, any> | null;
  runs: Record<string, Record<string, any>>; provider_checks: Record<string, any> | null;
}

export interface Reply {
  run: string; simulated: boolean; prediction: Record<string, any>; response_text: string | null; error: string | null;
  latency_s?: number | null; usage?: unknown; model_version?: string | null;
}

export interface ModelInfo {
  name: string; label: string; provider: string; model?: string; simulated: boolean; available: boolean; why_not: string | null;
  note?: string; estimated_cost_usd: number | null;
}

export interface FactoryOptions {
  families: Record<string, string>; difficulties: string[]; defaults: Record<string, any>; limits: Record<string, any>;
}

export interface Report<T = any> { name: string; path: string; present: boolean; data: T | null }

export interface DocumentBrief { id: string; group: string; title: string; path: string; about: string; present: boolean; bytes: number | null }

// ------------------------------------------------------------------------------------------------ calls
export const api = {
  health: () => get<{ ok: boolean; version: string; workspace: string; demo_workspace: string; max_jobs: number }>("/health"),
  overview: () => get<Overview>("/overview"),
  datasets: () => get<DatasetBrief[]>("/datasets"),
  dataset: (id: string) => get<DatasetSummary>(`/datasets/${id}`),
  tasks: (id: string, q: Record<string, string | number | undefined> = {}) => get<Paged<Task>>(`/datasets/${id}/tasks?${qs(q)}`),
  task: (id: string, taskId: string) => get<{ task: Task; view: ViewPayload; evidence_uids: string[]; image: string }>(`/datasets/${id}/tasks/${taskId}`),
  rejected: (id: string, q: Record<string, string | number | undefined> = {}) => get<Paged<RejectedCandidate>>(`/datasets/${id}/rejected?${qs(q)}`),
  rejectedOne: (id: string, sourceId: string) =>
    get<{ candidate: RejectedCandidate; view: ViewPayload; concerned_uids: string[]; image: string }>(`/datasets/${id}/rejected/${encodeURIComponent(sourceId)}`),
  scenes: (id: string) => get<{ base_scene_id: string; difficulty: string; object_count: number; split: string; views: string[]; n_candidates?: number; n_passed?: number; n_selected?: number }[]>(`/datasets/${id}/scenes`),
  scene: (id: string, sceneId: string) => get<{ base_scene_id: string; manifest: Record<string, any> | null; validation: Record<string, any> | null; views: ViewPayload[] }>(`/datasets/${id}/scenes/${sceneId}`),
  results: () => get<ResultsBrief[]>("/results"),
  resultsOne: (id: string) => get<ResultsSummary>(`/results/${id}`),
  predictions: (id: string, run: string, q: Record<string, string | number | undefined> = {}) => get<Paged<Record<string, any>>>(`/results/${id}/predictions/${run}?${qs(q)}`),
  replies: (resultsId: string, datasetId: string, taskId: string) =>
    get<{ matched: boolean; replies: Reply[]; reason?: string }>(`/results/${resultsId}/replies/${taskId}?dataset=${datasetId}`),
  failures: (id: string) => get<Record<string, Record<string, any> | null>>(`/results/${id}/failures`),
  reliability: (datasetId: string, resultsId: string) => get<Record<string, any>>(`/reliability?dataset=${datasetId}&results=${resultsId}`),
  report: <T = any>(name: string) => get<Report<T>>(`/reports/${name}`),
  protocols: () => get<{ protocols: Record<string, any>[]; subsets: Record<string, any>[] }>("/protocols"),
  documents: () => get<DocumentBrief[]>("/documents"),
  document: (id: string) => get<DocumentBrief & { markdown: string | null; dir?: string }>(`/documents/${encodeURIComponent(id)}`),
  models: (tasks = 20, imageWithheld = false) => get<ModelInfo[]>(`/models?tasks=${tasks}&image_withheld=${imageWithheld}`),
  factoryOptions: () => get<FactoryOptions>("/factory/options"),
  factoryPlan: (form: Record<string, unknown>) => post<{ ok: boolean; problems?: string[]; plan?: Record<string, any>; form?: Record<string, any> }>("/factory/plan", form),
  evalDatasets: () => get<{ key: string; label: string; splits: string[]; frozen: boolean; precomputed?: boolean; note?: string }[]>("/eval-datasets"),
  jobs: (kind?: string) => get<JobBrief[]>(`/jobs${kind ? `?kind=${kind}` : ""}`),
  job: (id: string) => get<JobBrief>(`/jobs/${id}`),
  createGeneration: (form: Record<string, unknown>) => post<JobBrief>("/jobs/generation", form),
  createEvaluation: (form: Record<string, unknown>) => post<JobBrief>("/jobs/evaluation", form),
  cancelJob: (id: string) => post<JobBrief>(`/jobs/${id}/cancel`, {}),
  resumeJob: (id: string) => post<JobBrief>(`/jobs/${id}/resume`, {}),
  exportArchive: (kind: "dataset" | "results", key: string) =>
    post<{ file: string; files: number; bytes?: number; size?: number; verified: boolean | Record<string, any>; [k: string]: unknown }>(`/export/${kind}/${key}`, {}),
  sceneLab: (seed: number, difficulty: string) => post<Record<string, any>>("/scene-lab", { seed, difficulty }),
};

function qs(q: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) if (v !== undefined && v !== "") p.set(k, String(v));
  return p.toString();
}
