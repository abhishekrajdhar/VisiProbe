"""Read-only access to datasets, results and stored reports for the JSON API.

Everything here reads files the pipeline already wrote, or calls existing functions. Nothing is estimated, filled in
or recomputed with different definitions: the numbers are the ones the evaluation code stored.
"""
from __future__ import annotations

import io
import json
import os
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .. import catalog
from ..analysis_views import REASONS

REPO = catalog.REPO
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}

# stored reports the analysis pages read (repository-relative; missing files are reported as missing, never faked)
REPORTS = {
    "cross_model": "experiments/phase4_open_weight/comparison/cross_model.json",
    "clearance": "experiments/phase4_open_weight/comparison/clearance.json",
    "geometric_gallery": "experiments/phase4_open_weight/comparison/geometric_gallery/index.json",
    "quantization_clearance": "experiments/phase4_open_weight/gemma_quantization/clearance.json",
    "independent_audit": "experiments/phase5_validation/metric_audit/independent_audit.json",
    "statistics": "experiments/phase5_validation/statistics/statistics.json",
    "clearance_validation": "experiments/phase5_validation/clearance/clearance_validation.json",
    "verification": "experiments/phase5_validation/raw_response_verification/verification.json",
    "ablation": "experiments/phase5_validation/ablation/results/ablation_results.json",
    "ablation_hires": "experiments/phase5_validation/ablation/results_hires/ablation_results.json",
    "human_review": "experiments/phase5_validation/human_review/human_review_scores.json",
    "option_order_audit": "experiments/phase6_order_and_review/option_order_audit/option_order_audit.json",
    "integrity_audit": "experiments/phase6_order_and_review/integrity/integrity_audit.json",
    "permutation_results": "experiments/phase6_order_and_review/permutation/results/permutation_results.json",
    "permutation_subset": "experiments/phase6_order_and_review/permutation/dev_permutation_subset.json",
    # exploratory, through Claude Code agents: never merged with the permutation experiment's results
    "claude_agent_probe": "experiments/phase6_order_and_review/permutation/agent_probe/probe_results.json",
    "permutation_manifest_audit": "experiments/phase6_order_and_review/permutation/manifest/manifest_audit.json",
    # where scripts/score_human_review_v2.py writes (its default --out is the kit folder's results/)
    "human_review_v2": "experiments/phase6_order_and_review/human_review_v2/results/human_review_scores.json",
    # recomputation of the permutation cells, with Holm's adjustment over all estimable cells (scripts/phase6_claim_audit.py)
    "phase6_claim_audit": "experiments/phase6_order_and_review/claim_audit/claim_audit_checks.json",
}


# The cross-model comparison is rebuilt whenever models are added. The Phase 7 folder holds every system of the Phase 4
# one plus the other Claude models, so once it exists its three files are the ones shown (always all three from one folder).
COMPARISON_REPORTS = ("cross_model", "clearance", "geometric_gallery")
PHASE4_COMPARISON = "experiments/phase4_open_weight/comparison"
PHASE7_COMPARISON = "experiments/phase7_frontier_family/comparison"


def report_path(name: str) -> str:
    rel = REPORTS[name]
    if name in COMPARISON_REPORTS and (REPO / PHASE7_COMPARISON / "cross_model.json").is_file():
        return rel.replace(PHASE4_COMPARISON, PHASE7_COMPARISON)
    return rel


class NotFound(Exception):
    pass


# ------------------------------------------------------------------------------------------------ cached file access
def _stamp(p: Path) -> Tuple[str, float, int]:
    st = p.stat()
    return str(p), st.st_mtime, st.st_size


@lru_cache(maxsize=256)
def _json_cached(path: str, mtime: float, size: int):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@lru_cache(maxsize=64)
def _jsonl_cached(path: str, mtime: float, size: int) -> Tuple[Dict[str, Any], ...]:
    return tuple(json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip())


def read_json(p: Path, default=None):
    try:
        return _json_cached(*_stamp(p))
    except (OSError, ValueError):
        return default


def read_jsonl(p: Path) -> List[Dict[str, Any]]:
    try:
        return list(_jsonl_cached(*_stamp(p)))
    except (OSError, ValueError):
        return []


def rel(p: Path) -> str:
    """Repository-relative path when inside the repository (URLs never carry a home directory)."""
    try:
        return str(Path(p).resolve().relative_to(REPO))
    except ValueError:
        return str(p)


# ------------------------------------------------------------------------------------------------ allowed files
def allowed_roots() -> List[Path]:
    roots = [REPO / "experiments", REPO / "demo" / "workspace"]
    from ..factory import store
    roots.append(store.workspace())
    roots += [catalog._abs(d["key"]) for d in catalog.datasets()]
    roots += [catalog._abs(r["key"]) for r in catalog.results_folders()]
    return [r.resolve() for r in roots if r.exists()]


def safe_image(path: str) -> Path:
    """Resolve a repository-relative (or workspace) image path, refusing anything outside the allowed folders."""
    p = Path(path)
    p = (p if p.is_absolute() else REPO / p).resolve()
    if p.suffix.lower() not in IMAGE_SUFFIXES or not p.is_file():
        raise NotFound(path)
    if not any(p == r or r in p.parents for r in allowed_roots()):
        raise NotFound(path)
    return p


@lru_cache(maxsize=128)
def _render_cached(path: str, mtime: float, size: int, kind: str) -> bytes:
    import cv2
    from PIL import Image
    from ..render import overlay
    arr = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if arr is None:
        raise NotFound(path)
    img = overlay.colorize_mask(arr) if kind == "mask" else overlay.colorize_depth(arr.astype("float32"))
    buf = io.BytesIO()
    Image.fromarray(img).save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def colorized(path: str, kind: str) -> bytes:
    if kind not in ("mask", "depth"):
        raise NotFound(kind)
    p = safe_image(path)
    return _render_cached(*_stamp(p), kind)


# ------------------------------------------------------------------------------------------------ datasets
def _root(dataset_id: str) -> Path:
    root = catalog.dataset_root(dataset_id)
    if root is None or not root.exists():
        raise NotFound(dataset_id)
    return root


def tasks(dataset_id: str) -> List[Dict[str, Any]]:
    return read_jsonl(_root(dataset_id) / "questions" / "tasks.jsonl")


def task_index(dataset_id: str) -> Dict[str, Dict[str, Any]]:
    return {t["task_id"]: t for t in tasks(dataset_id)}


def dataset_list() -> List[Dict[str, Any]]:
    out = []
    for d in catalog.datasets():
        root = catalog._abs(d["key"])
        card = read_json(root / "dataset_card.json", {}) or {}
        out.append({**{k: v for k, v in d.items() if k != "key"}, "path": rel(root), "base_scenes": card.get("base_scenes"),
                    "images": card.get("images"), "tasks": card.get("tasks"), "seed": card.get("base_seed"),
                    "config_hash": card.get("config_hash")})
    return out


def dataset_summary(dataset_id: str) -> Dict[str, Any]:
    d = catalog.dataset(dataset_id)
    if d is None:
        raise NotFound(dataset_id)
    root = _root(dataset_id)
    ts = tasks(dataset_id)
    count = lambda key: dict(Counter(t.get(key) for t in ts).most_common())  # noqa: E731
    rejected = read_jsonl(root / "questions" / "rejected.jsonl")
    return {
        **{k: v for k, v in d.items() if k != "key"}, "path": rel(root),
        "card": read_json(root / "dataset_card.json"),
        "validation_report": read_json(root / "validation_report.json"),
        "selftest": read_json(root / "validator_selftest.json"),
        "factory_summary": read_json(root / "factory_summary.json"),
        "counts": {"tasks": len(ts), "rejected": len(rejected), "by_category": count("category"), "by_difficulty": count("difficulty"),
                   "by_evidence": count("evidence_condition"), "by_expected": count("expected_behavior"), "by_split": count("split"),
                   "by_template": count("template"), "by_variant": count("variant")},
        "rejection_reasons": dict(Counter(r for x in rejected for r in (x.get("rejection_reasons") or [])).most_common()),
        "reason_texts": REASONS,
        "results": [{k: r[k] for k in ("id", "label", "has_real", "has_simulated", "source")} for r in catalog.results_for_dataset(dataset_id)],
    }


TASK_FIELDS = ("task_id", "template", "category", "difficulty", "evidence_condition", "expected_behavior", "split", "question",
               "options", "image_path", "scene_id", "base_scene_id", "view", "variant", "qgroup_id", "answer_type")


def task_list(dataset_id: str, q: Dict[str, str], offset: int = 0, limit: int = 60) -> Dict[str, Any]:
    ts = tasks(dataset_id)
    for key in ("category", "difficulty", "evidence_condition", "expected_behavior", "split", "template", "variant", "base_scene_id", "scene_id"):
        if q.get(key):
            ts = [t for t in ts if str(t.get(key)) == q[key]]
    if q.get("q"):
        needle = q["q"].lower()
        ts = [t for t in ts if needle in t["question"].lower() or needle in t["task_id"]]
    return {"total": len(ts), "offset": offset, "items": [{k: t.get(k) for k in TASK_FIELDS} for t in ts[offset:offset + limit]]}


def annotation(dataset_id: str, scene_id: str) -> Dict[str, Any]:
    if not re.fullmatch(r"s\d{4}_[A-Za-z0-9_]+", scene_id):
        raise NotFound(scene_id)
    root = _root(dataset_id)
    a = read_json(root / "annotations" / scene_id.split("_")[0] / f"{scene_id}.json")
    if a is None:
        raise NotFound(scene_id)
    return a


def _view_payload(dataset_id: str, root: Path, a: Dict[str, Any]) -> Dict[str, Any]:
    img = a["image"]
    return {"scene_id": a["scene_id"], "view": a["view"], "variant": a["variant"], "difficulty": a.get("difficulty"),
            "image": rel(root / img["path"]), "mask": rel(root / img["mask_path"]), "depth": rel(root / img["depth_path"]),
            "width": img["width"], "height": img["height"], "camera": a["camera"], "room": a["room"], "light": a.get("light"),
            "objects": a["objects"], "relations": a.get("relations"), "ablation": a.get("ablation")}


def task_detail(dataset_id: str, task_id: str) -> Dict[str, Any]:
    t = task_index(dataset_id).get(task_id)
    if t is None:
        raise NotFound(task_id)
    root = _root(dataset_id)
    a = annotation(dataset_id, t["scene_id"])
    named = {v["uid"] for v in (t.get("evidence", {}).get("objects") or {}).values() if isinstance(v, dict) and v.get("uid")}
    return {"task": t, "view": _view_payload(dataset_id, root, a), "evidence_uids": sorted(named), "image": rel(root / t["image_path"])}


def rejected_list(dataset_id: str, q: Dict[str, str], offset: int = 0, limit: int = 40) -> Dict[str, Any]:
    root = _root(dataset_id)
    rs = read_jsonl(root / "questions" / "rejected.jsonl")
    if q.get("reason"):
        rs = [r for r in rs if q["reason"] in (r.get("rejection_reasons") or [])]
    if q.get("template"):
        rs = [r for r in rs if r.get("template") == q["template"]]
    items = []
    for r in rs[offset:offset + limit]:
        items.append({**r, "image": rel(root / "images" / f"{r['scene_id']}.png"),
                      "reason_texts": {x: REASONS.get(x, x.replace("_", " ")) for x in r.get("rejection_reasons") or []}})
    return {"total": len(rs), "offset": offset, "items": items}


def rejected_detail(dataset_id: str, source_id: str) -> Dict[str, Any]:
    root = _root(dataset_id)
    r = next((x for x in read_jsonl(root / "questions" / "rejected.jsonl") if x.get("source_id") == source_id), None)
    if r is None:
        raise NotFound(source_id)
    a = annotation(dataset_id, r["scene_id"])
    tags = set(re.findall(r"\b[A-Z]\d{2}\b", r.get("question") or ""))
    concerned = sorted(o["uid"] for o in a["objects"] if o.get("label") in tags)
    return {"candidate": {**r, "reason_texts": {x: REASONS.get(x, x.replace("_", " ")) for x in r.get("rejection_reasons") or []}},
            "view": _view_payload(dataset_id, root, a), "concerned_uids": concerned, "image": rel(root / "images" / f"{r['scene_id']}.png")}


def scene_list(dataset_id: str) -> List[Dict[str, Any]]:
    root = _root(dataset_id)
    out = []
    for d in sorted((root / "annotations").glob("s*")):
        m = read_json(d / "manifest.json", {}) or {}
        out.append({"base_scene_id": d.name, "difficulty": m.get("difficulty"), "object_count": m.get("object_count"),
                    "split": m.get("split"), "views": m.get("scene_ids") or sorted(p.stem for p in d.glob(f"{d.name}_*.json")),
                    "n_candidates": m.get("n_candidates"), "n_passed": m.get("n_passed"), "n_selected": m.get("n_selected")})
    return out


def scene_detail(dataset_id: str, base_scene_id: str) -> Dict[str, Any]:
    if not re.fullmatch(r"s\d{4}", base_scene_id):
        raise NotFound(base_scene_id)
    root = _root(dataset_id)
    d = root / "annotations" / base_scene_id
    if not d.is_dir():
        raise NotFound(base_scene_id)
    views = [_view_payload(dataset_id, root, read_json(p)) for p in sorted(d.glob(f"{base_scene_id}_*.json")) if p.name != "scene_validation.json"
             and read_json(p) and "camera" in read_json(p)]
    per_view = Counter(t["scene_id"] for t in tasks(dataset_id) if t["base_scene_id"] == base_scene_id)
    for v in views:
        v["tasks"] = per_view.get(v["scene_id"], 0)
    return {"base_scene_id": base_scene_id, "manifest": read_json(d / "manifest.json"), "validation": read_json(d / "scene_validation.json"),
            "views": views}


# ------------------------------------------------------------------------------------------------ results
def _rroot(results_id: str) -> Tuple[Dict[str, Any], Path]:
    r = catalog.results_folder(results_id)
    if r is None:
        raise NotFound(results_id)
    return r, catalog._abs(r["key"])


def _dataset_id_of(root: Optional[str]) -> Optional[str]:
    if not root:
        return None
    return next((d["id"] for d in catalog.datasets() if str(catalog._abs(d["key"]).resolve()) == root), None)


def results_list() -> List[Dict[str, Any]]:
    return [{**{k: v for k, v in r.items() if k not in ("key", "dataset_root")}, "path": rel(catalog._abs(r["key"])),
             "dataset_id": _dataset_id_of(r["dataset_root"])} for r in catalog.results_folders()]


def results_summary(results_id: str) -> Dict[str, Any]:
    r, root = _rroot(results_id)
    summary = read_json(root / "metrics" / "summary.json", {}) or {}
    runs = {}
    for f in sorted((root / "runs").glob("*.json")):
        m = read_json(f) or {}
        runs[f.stem] = {k: m.get(k) for k in ("run_id", "model", "provider", "simulated", "blind", "status", "split", "n_tasks", "counts",
                                               "tokens", "started", "finished", "params", "model_versions_reported", "prompt_version",
                                               "task_ids_sha256", "image_policy", "visiprobe_version", "n_failed", "n_scored")}
    metrics = {row["run_id"]: read_json(root / "metrics" / f"{row['run_id']}.json") for row in summary.get("leaderboard", [])}
    return {**{k: v for k, v in r.items() if k not in ("key", "dataset_root")}, "path": rel(root), "dataset_id": _dataset_id_of(r["dataset_root"]),
            "summary": summary, "metrics": metrics, "primary_analysis": read_json(root / "metrics" / "primary_analysis.json"), "runs": runs,
            "provider_checks": read_json(root / "provider_checks.json")}


def predictions(results_id: str, run: str, q: Dict[str, str], offset: int = 0, limit: int = 100) -> Dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9_.\-]+", run):
        raise NotFound(run)
    _, root = _rroot(results_id)
    rows = read_jsonl(root / "predictions" / f"{run}.jsonl")
    for key in ("category", "outcome", "template", "difficulty", "task_id"):
        if q.get(key):
            rows = [x for x in rows if str(x.get(key)) == q[key]]
    if q.get("correct") in ("true", "false"):
        rows = [x for x in rows if bool(x.get("correct")) == (q["correct"] == "true")]
    return {"total": len(rows), "offset": offset, "items": rows[offset:offset + limit]}


def replies_for_task(results_id: str, dataset_id: str, task_id: str) -> Dict[str, Any]:
    """Every run's reply to one task, only when the results were made on that dataset (task ids repeat across datasets)."""
    r, root = _rroot(results_id)
    target = catalog.dataset_root(dataset_id)
    if target is None or r["dataset_root"] != str(target.resolve()):
        return {"matched": False, "replies": [],
                "reason": "These results were made on another dataset; task ids repeat across datasets, so replies are not matched."}
    sim = {x["run_id"]: x.get("simulated") for x in (read_json(root / "metrics" / "summary.json", {}) or {}).get("leaderboard", [])}
    out = []
    for f in sorted((root / "predictions").glob("*.jsonl")):
        p = next((x for x in read_jsonl(f) if x["task_id"] == task_id), None)
        if p is None:
            continue
        raw = read_json(root / "raw_responses" / f.stem / f"{task_id}.json", {}) or {}
        out.append({"run": f.stem, "simulated": bool(sim.get(f.stem) or raw.get("simulated")), "prediction": p,
                    "response_text": raw.get("response_text"), "error": raw.get("error"), "latency_s": raw.get("latency_s"),
                    "usage": raw.get("usage"), "model_version": raw.get("model_version")})
    return {"matched": True, "replies": out}


def failures(results_id: str) -> Dict[str, Any]:
    _, root = _rroot(results_id)
    return {f.parent.name: read_json(f) for f in sorted((root / "failures").glob("*/index.json"))}


def reliability(dataset_id: str, results_id: str) -> Dict[str, Any]:
    from ..analysis_views import option_order_observational, passage_error_direction, unobservable_behaviour, view_consistency
    audit = read_json(REPO / REPORTS["option_order_audit"])
    perm = (REPO / REPORTS["permutation_results"]).exists()
    out = {"option_order_observational": option_order_observational(audit), "permutation_run": perm}
    r, root = _rroot(results_id)
    target = catalog.dataset_root(dataset_id)
    if target is None or r["dataset_root"] != str(target.resolve()):
        return {**out, "matched": False}
    idx = task_index(dataset_id)
    preds = {}
    for f in sorted((root / "predictions").glob("*.jsonl")):
        rs = [x for x in read_jsonl(f) if x["task_id"] in idx]
        if rs:
            preds[f.stem] = rs
    sim = {x["run_id"]: x.get("simulated") for x in (read_json(root / "metrics" / "summary.json", {}) or {}).get("leaderboard", [])}
    return {**out, "matched": True, "unobservable": unobservable_behaviour(preds, idx, sim), "view_consistency": view_consistency(preds, idx, sim),
            "passage_error_direction": passage_error_direction(preds, idx, sim)}


def report(name: str):
    if name not in REPORTS:
        raise NotFound(name)
    rel = report_path(name)
    p = REPO / rel
    return {"name": name, "path": rel, "present": p.exists(), "data": read_json(p) if p.exists() else None}


def protocols() -> Dict[str, Any]:
    out = []
    for f in sorted((REPO / "protocol").glob("eval_protocol_*.json")):
        p = read_json(f) or {}
        out.append({"file": rel(f), "protocol_sha256": p.get("protocol_sha256"), "frozen_at": p.get("frozen_at") or p.get("created"),
                    "models": [m.get("name") if isinstance(m, dict) else m for m in (p.get("models") or [])],
                    "subset": (p.get("subset") or {}).get("name"), "dataset": (p.get("dataset") or {}).get("tasks_sha256"),
                    "code_files": sorted((p.get("code") or p.get("code_sha256") or {}).keys()),
                    "code_sha256": p.get("code") or p.get("code_sha256") or {}, "protocol": p})
    subsets = [{"file": rel(f), **{k: (read_json(f) or {}).get(k) for k in ("name", "split", "size", "seed", "task_ids_sha256", "design", "composition")}}
               for f in sorted((REPO / "protocol" / "subsets").glob("*.json"))]
    return {"protocols": out, "subsets": subsets}


# ------------------------------------------------------------------------------------------------ written reports
# The Markdown reports the pipeline and the audits wrote. Only the files named here (and each dataset's and results
# folder's own generated report) can be read through the API; a missing file is listed as absent.
DOCUMENTS: List[Tuple[str, str, str, str, str]] = [
    ("final", "Start here", "Final report", "docs/FINAL_REPORT.md", "The whole study: design, results for every model, the independent audit, limits and corrections."),
    ("application", "Start here", "The application, and why errors matter", "docs/APPLICATION.md", "What the benchmark is for: the warehouse robot's questions, what a wrong answer costs, and how the synthetic scenes stand for them."),
    ("claim-audit", "Start here", "Claim audit after the option-order experiment", "docs/PHASE6_CLAIM_AUDIT.md", "Which statements hold, which are confounded with option position, and what was corrected."),
    ("readiness", "Start here", "Readiness audit", "docs/READINESS_AUDIT.md", "What was verified before submission, and the defects found and fixed."),
    ("record", "Start here", "Technical and research record", "docs/TECHNICAL_RECORD.md", "Status tables, every result with its limits, dataset format, reproducibility, cost and the full list of limitations."),
    ("architecture", "Start here", "Architecture and decisions", "docs/ARCHITECTURE.md", "How the system is built, milestone by milestone, and why."),
    ("claude-pilot", "Model results", "Claude Opus 5.5 on 300 held-out tasks", "results_real/report/VISIPROBE_REPORT.md", "Generated report of the frozen-protocol pilot, with figures."),
    ("frontier-design", "Model results", "Claude Fable 5.2, Sonnet 5.5, Haiku 5.5: design (Phase 7)", "experiments/phase7_frontier_family/README.md", "Questions fixed before the run, what is held constant, cost and limits."),
    ("frontier-report", "Model results", "Claude Fable 5.2, Sonnet 5.5, Haiku 5.5 on the same 300 tasks", "experiments/phase7_frontier_family/results/report/VISIPROBE_REPORT.md", "Generated report of the Phase 7 run, with figures."),
    ("frontier-cross-model", "Model results", "Cross-model comparison: seven systems", "experiments/phase7_frontier_family/comparison/CROSS_MODEL_REPORT.md", "All evaluated systems against Claude Opus 5.5 on the same task ids."),
    ("open-weight", "Model results", "Open-weight models on the same 300 tasks", "experiments/phase4_open_weight/results/report/VISIPROBE_REPORT.md", "Generated report for Qwen2.5-VL-7B and Gemma 3 4B on a Kaggle T4."),
    ("cross-model", "Model results", "Cross-model comparison", "experiments/phase4_open_weight/comparison/CROSS_MODEL_REPORT.md", "Paired statistics against the reference model and the geometric clearance investigation. Written before the option-order experiment: read its clearance sections with the claim audit."),
    ("gemma-configurations", "Model results", "Gemma 3 4B: two inference configurations", "experiments/phase4_open_weight/gemma_quantization/COMPARISON_REPORT.md", "4-bit against bfloat16 on identical tasks."),
    ("precision", "Model results", "What the Gemma comparison can and cannot show", "experiments/phase5_validation/PRECISION.md", "Why it is an inference-configuration comparison, not a quantization effect."),
    ("open-weight-audit", "Model results", "Open-weight run audit", "experiments/phase4_open_weight/AUDIT.md", "How the local-inference runs were set up, checked and corrected."),
    ("metric-audit", "Independent audit (Phase 5)", "Metric audit", "experiments/phase5_validation/metric_audit/AUDIT_METRICS.md", "Reported numbers reproduced from stored replies by code that shares nothing with the pipeline."),
    ("raw-responses", "Independent audit (Phase 5)", "Raw-response verification", "experiments/phase5_validation/raw_response_verification/RAW_RESPONSE_VERIFICATION.md", "Yes/no behaviour and passage answers checked reply by reply."),
    ("statistics", "Independent audit (Phase 5)", "Statistical report", "experiments/phase5_validation/statistics/STATISTICAL_REPORT.md", "Paired tests, intervals, effect sizes and multiplicity."),
    ("clearance", "Independent audit (Phase 5)", "Geometric clearance validation", "experiments/phase5_validation/clearance/CLEARANCE_VALIDATION.md", "Every geometric reference re-derived; which items are borderline or ambiguous."),
    ("ablation", "Independent audit (Phase 5)", "Image ablation results", "experiments/phase5_validation/ablation/results/ABLATION_RESULTS.md", "Crop, full plus crop and option-order control on development tasks."),
    ("ablation-hires", "Independent audit (Phase 5)", "Image ablation: higher-resolution follow-up", "experiments/phase5_validation/ablation/results_hires/ABLATION_RESULTS.md", "The condition that ran out of memory, in configurations that fit."),
    ("proposed-v4", "Independent audit (Phase 5)", "Proposed changes for a v4 benchmark", "experiments/phase5_validation/PROPOSED_V4.md", "A proposal only: v3 is unchanged."),
    ("option-order", "Answer order and integrity (Phase 6)", "Option-order audit", "experiments/phase6_order_and_review/option_order_audit/OPTION_ORDER_AUDIT.md", "How every template orders its options, and what the stored replies show."),
    ("integrity", "Answer order and integrity (Phase 6)", "Integrity report", "experiments/phase6_order_and_review/integrity/INTEGRITY_REPORT.md", "Hashes, task ids, leakage and denominators: checks, findings and notes."),
    ("permutation-design", "Answer order and integrity (Phase 6)", "Permutation experiment: design", "experiments/phase6_order_and_review/permutation/DESIGN.md", "The balanced experiment as it was specified before any request."),
    ("permutation-results", "Answer order and integrity (Phase 6)", "Permutation experiment: results", "experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md", "Every task in every order of its options, with the image and without it: what position does to the answers."),
    ("claude-probe-design", "Answer order and integrity (Phase 6)", "Claude agent probe: design (exploratory, separate)", "experiments/phase6_order_and_review/permutation/agent_probe/DESIGN.md", "Why a probe through Claude Code agents is not the Claude arm of the experiment, fixed before the first request."),
    ("claude-probe-results", "Answer order and integrity (Phase 6)", "Claude agent probe: results (exploratory, separate)", "experiments/phase6_order_and_review/permutation/agent_probe/PROBE_RESULTS.md", "22 development robot questions in both option orders through the agent harness; not a benchmark result."),
    ("permutation-manifest", "Answer order and integrity (Phase 6)", "Permutation experiment: request accounting", "experiments/phase6_order_and_review/permutation/manifest/MANIFEST_AUDIT.md", "Every planned request counted before launch."),
    ("phase2-audit", "Engineering", "Pre-evaluation audit", "docs/AUDIT_PHASE2.md", "The evaluation stack audited before any real request."),
    ("engineering-audit", "Engineering", "Engineering audit", "docs/ENGINEERING_AUDIT.md", "What existed before the product work, and what was built."),
    ("security", "Engineering", "Security and reliability", "docs/SECURITY_AND_RELIABILITY.md", "Each safeguard, how it was checked and the test that keeps it."),
    ("gemini", "Engineering", "Gemini: why it was not evaluated", "experiments/phase3_cross_model/AUDIT.md", "Blocked at the smoke test by a zero free-tier quota; nothing was substituted."),
]


# reports of an experiment that is prepared but may not have been run: listed once they exist, never as a broken entry
LISTED_ONLY_WHEN_PRESENT = {"frontier-report", "frontier-cross-model"}


def document_list() -> List[Dict[str, Any]]:
    out = []
    for doc_id, group, title, path, blurb in DOCUMENTS:
        f = REPO / path
        if doc_id in LISTED_ONLY_WHEN_PRESENT and not f.is_file():
            continue
        out.append({"id": doc_id, "group": group, "title": title, "path": path, "about": blurb, "present": f.is_file(),
                    "bytes": f.stat().st_size if f.is_file() else None})
    for d in catalog.datasets():                       # each dataset's own generated validation report
        f = catalog._abs(d["key"]) / "VALIDATION_REPORT.md"
        if f.is_file():
            out.append({"id": f"dataset--{d['id']}", "group": "Dataset validation", "title": f"Validation report: {d['label']}", "path": rel(f),
                        "about": "Generated when the dataset was assembled: checks, rejections, fault injection.", "present": True, "bytes": f.stat().st_size})
    return out


def document(doc_id: str) -> Dict[str, Any]:
    entry = next((d for d in document_list() if d["id"] == doc_id), None)
    if entry is None:
        raise NotFound(doc_id)
    f = REPO / entry["path"] if not Path(entry["path"]).is_absolute() else Path(entry["path"])
    if not entry["present"]:
        return {**entry, "markdown": None}
    return {**entry, "markdown": f.read_text(encoding="utf-8"), "dir": rel(f.parent)}


def environment() -> Dict[str, Any]:
    from .. import __version__
    from ..factory import store
    return {"version": __version__, "workspace": rel(store.workspace()), "demo_workspace": rel(store.demo_workspace()),
            "cwd_is_repo": Path.cwd().resolve() == REPO, "max_jobs": int(os.environ.get("VISIPROBE_MAX_JOBS", "2"))}
