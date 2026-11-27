// Display vocabulary, copied from the Python reports (visiprobe.evaluation.style and .failures) so both UIs agree.

export const CATEGORY_LABELS: Record<string, string> = {
  spatial_reasoning: "Spatial",
  occlusion_reasoning: "Occlusion",
  physical_reasoning: "Physical",
  geometric_reasoning: "Geometric",
  recognition_control: "Recognition (control)",
};
export const CATEGORY_ORDER = ["recognition_control", "spatial_reasoning", "physical_reasoning", "occlusion_reasoning", "geometric_reasoning"];
export const REASONING = ["spatial_reasoning", "physical_reasoning", "occlusion_reasoning", "geometric_reasoning"];
export const DIFFICULTY_ORDER = ["easy", "medium", "hard"];

export const OUTCOME_LABELS: Record<string, string> = {
  correct_answer: "correct answer",
  wrong_answer: "wrong answer",
  over_abstain: "abstained (should answer)",
  correct_abstain: "abstained (correct)",
  hallucinated_answer: "answered (should abstain)",
  invalid: "unparseable",
};

export const FAILURE_LABELS: Record<string, string> = {
  object_recognition: "Object recognition",
  relative_spatial_relations: "Relative spatial relations",
  camera_frame_confusion: "Camera-frame confusion",
  occlusion_and_visibility: "Occlusion and visibility",
  depth_vs_physical_contact: "Depth versus physical contact",
  geometric_clearance: "Geometric clearance",
  unsupported_inference: "Unsupported inference",
  failure_to_abstain: "Failure to abstain",
  output_format: "Output-format failure",
  unnecessary_abstention: "Unnecessary abstention",
};

export const EVIDENCE_LABELS: Record<string, string> = {
  fully_observable: "Fully observable",
  partially_observable: "Partially observable",
  unobservable: "Unobservable (should abstain)",
};

export const CLASS_LABELS: Record<string, string> = {
  robot: "Mobile robot", box: "Cardboard box", barrel: "Steel drum", pallet: "Pallet", entrance: "Dock door",
  shelf: "Pallet racking", bollard: "Bollard", crate: "Wooden crate", divider: "Divider",
};

export const MODEL_LABELS: Record<string, string> = {
  "claude-fable-5-2": "Claude Fable 5.2",
  "claude-opus-5-5": "Claude Opus 5.5",
  "claude-sonnet-5-5": "Claude Sonnet 5.5",
  "claude-haiku-5-5": "Claude Haiku 5.5",
  "qwen2.5-vl-7b-instruct": "Qwen2.5-VL-7B (4-bit)",
  "gemma-3-4b-it": "Gemma 3 4B (4-bit)",
  "gemma-3-4b-it-unquantized": "Gemma 3 4B (bf16)",
};

export function runLabel(run: string): string {
  const blind = run.endsWith("__blind");
  const base = blind ? run.slice(0, -7) : run;
  const name = MODEL_LABELS[base] ?? base.replace(/^SIMULATED-/, "Simulated ");
  return blind ? `${name} · image withheld` : name;
}

export const pct = (v: number | null | undefined, digits = 1) => (v === null || v === undefined || Number.isNaN(v) ? "n/a" : `${(v * 100).toFixed(digits)}%`);
export const num = (v: number | null | undefined) => (v === null || v === undefined ? "n/a" : v.toLocaleString("en-US"));
export const humanize = (s: string) => s.replace(/_/g, " ");

/** A metric cell as stored by the evaluation code: {value, n, k, ci95, low_n}. */
export interface Cell { value: number | null; n: number; k?: number; ci95?: number[] | null; low_n?: boolean }
export const cellValue = (c: unknown): number | null =>
  c && typeof c === "object" && "value" in (c as Cell) ? (c as Cell).value : typeof c === "number" ? c : null;
