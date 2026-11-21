"""Several models against one reference model on the same task ids.

Each model is compared with the reference pairwise (`compare.compare_runs`), so every statistic is paired and
clustered by base scene. This module adds what a table of several models needs: one summary row per model, the
false-confident-answer comparison, each model's provenance (checkpoint, commit, quantization, hardware, library
versions) and an explicit record of how complete each run is.

Nothing here ranks models by an unpaired difference, and nothing attributes a difference to a property of a model
such as its size: the models differ in many ways at once (training, size, quantization, image preprocessing,
reasoning budget), and this design cannot separate them.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .compare import compare_runs, paired
from .metrics import CATEGORIES, CONTROL_CATEGORY, prop
from .runner import load_predictions, load_runs

NO_CAUSAL_CLAIM = ("The models differ in training data, architecture, parameter count, numerical precision and quantization, image "
                   "preprocessing and reasoning budget, all at once. A difference between two rows is a difference between two "
                   "systems as configured here; this design cannot attribute it to any single one of those properties, model size included.")


def false_confident(row: Dict[str, Any], threshold: float) -> bool:
    """Same definition as the frozen metrics: a wrong answer (any answer to an unobservable task is wrong) given with
    stated confidence at or above the threshold."""
    return row["outcome"] in ("wrong_answer", "hallucinated_answer") and (row.get("confidence") or 0) >= threshold


def summary_row(label: str, preds: Optional[List[Dict[str, Any]]], blind: Optional[List[Dict[str, Any]]], threshold: float) -> Dict[str, Any]:
    preds = preds or []
    scored = [r for r in preds if r["outcome"] != "no_response"]
    answerable = [r for r in scored if r["expected_behavior"] == "answer"]
    unobs = [r for r in scored if r["expected_behavior"] == "abstain"]
    acc = lambda rows: prop(sum(1 for r in rows if r["correct"]), len(rows))  # noqa: E731
    row = {
        "label": label, "n_tasks": len(preds), "n_scored": len(scored), "n_failed": len(preds) - len(scored),
        "complete": bool(preds) and len(scored) == len(preds),
        "overall": acc(scored), "answerable": acc(answerable),
        "recognition": acc([r for r in answerable if r["category"] == CONTROL_CATEGORY]),
        "reasoning": acc([r for r in answerable if r["category"] in CATEGORIES]),
        **{c: acc([r for r in answerable if r["category"] == c]) for c in CATEGORIES},
        "correct_abstention": prop(sum(1 for r in unobs if r.get("abstain")), len(unobs)),
        "abstained_on_answerable": prop(sum(1 for r in answerable if r.get("abstain")), len(answerable)),
        "false_confident": {**prop(sum(1 for r in scored if false_confident(r, threshold)), len(scored)),
                            "definition": f"wrong answers given with stated confidence >= {threshold}; lower is better"},
        "confidence_reported": prop(sum(1 for r in scored if r.get("confidence") is not None), len(scored)),
        "unreadable_replies": sum(1 for r in scored if r.get("parse_status") not in ("ok", None)),
        "truncated_replies": sum(1 for r in preds if r.get("failure_type") == "truncated"),
    }
    if blind:
        b = [r for r in blind if r["outcome"] != "no_response" and r["expected_behavior"] == "answer"]
        row["image_withheld_answerable"] = acc(b)
        row["image_withheld_n_scored"] = len([r for r in blind if r["outcome"] != "no_response"])
        row["image_withheld_n_tasks"] = len(blind)
        row["image_withheld_abstained_on_answerable"] = prop(sum(1 for r in b if r.get("abstain")), len(b))
        answered = [r for r in b if not r.get("abstain")]
        row["image_withheld_accuracy_when_answering"] = acc(answered)
        row["image_withheld_abstained_on_unobservable"] = prop(
            sum(1 for r in blind if r["outcome"] != "no_response" and r["expected_behavior"] == "abstain" and r.get("abstain")),
            sum(1 for r in blind if r["outcome"] != "no_response" and r["expected_behavior"] == "abstain"))
    return row


def provenance(results_root: Path, run_id: str) -> Dict[str, Any]:
    """Where a run came from: its manifest, the provider check that preceded it, and the protocol it ran under."""
    root = Path(results_root)
    man = load_runs(root).get(run_id) or {}
    out = {k: man.get(k) for k in ("status", "provider", "model", "model_versions_reported", "params", "prompt_version", "prompt_fingerprint",
                                   "task_ids_sha256", "split", "n_tasks", "n_scored", "n_failed", "failures", "tokens", "started", "finished",
                                   "visiprobe_version", "python")}
    out["results_root"], out["run_id"] = str(root), run_id
    out["protocol_file"] = (man.get("dataset") or {}).get("protocol")
    if out["protocol_file"] and Path(out["protocol_file"]).exists():
        proto = json.loads(Path(out["protocol_file"]).read_text(encoding="utf-8"))
        out["protocol_sha256"], out["protocol_frozen_at"] = proto.get("protocol_sha256"), proto.get("frozen_at")
    check_path = root / "provider_checks.json"
    if check_path.exists():
        rec = json.loads(check_path.read_text(encoding="utf-8")).get("checks", {}).get(run_id) or {}
        det = (rec.get("steps", {}).get("model_identifier") or {}).get("detail")
        out["provider_check"] = {"passed": rec.get("passed"), "checked_at": rec.get("checked_at"),
                                 "failed_steps": [k for k, v in rec.get("steps", {}).items() if not v.get("ok")]}
        if isinstance(det, dict):
            keep = ("repo_id", "commit_sha", "gated", "license", "license_name", "model_class", "processor_class", "dtype_requested", "quantization",
                    "quantized_linear_layers", "parameters", "parameter_dtypes", "all_parameters_on_gpu", "gpu_name", "load_seconds",
                    "vram_after_load_mb", "image_preprocessing", "processor_call_arguments", "chat_template_sha256", "generation", "versions",
                    "id", "display_name", "name", "displayName")
            out["model_details"] = {k: det[k] for k in keep if k in det}
    raw_dir = root / "raw_responses" / run_id
    if raw_dir.exists():
        secs, vram = [], []
        for path in raw_dir.glob("*.json"):
            meta = (json.loads(path.read_text(encoding="utf-8")).get("provider_meta") or {})
            if meta.get("generation_seconds") is not None:
                secs.append(meta["generation_seconds"])
            if meta.get("peak_vram_mb"):
                vram.append(meta["peak_vram_mb"])
        if secs:
            secs.sort()
            out["local_inference"] = {"median_seconds_per_request": round(secs[len(secs) // 2], 2), "p90_seconds": round(secs[int(0.9 * (len(secs) - 1))], 2),
                                      "total_generation_minutes": round(sum(secs) / 60, 1), "peak_vram_mb": max(vram) if vram else None}
    return out


def cross_model(reference: Dict[str, str], others: List[Dict[str, str]], n_boot: int = 2000, threshold: float = 0.8) -> Dict[str, Any]:
    """`reference` and each of `others`: {"label", "root", "run"}. Pairs are always (reference, other)."""
    def preds(m, blind=False):
        return load_predictions(Path(m["root"])).get(m["run"] + ("__blind" if blind else ""))
    out: Dict[str, Any] = {"reference": reference["label"], "threshold": threshold, "bootstrap_samples": n_boot, "no_causal_claim": NO_CAUSAL_CLAIM,
                           "models": [], "summary": [], "pairs": {}, "not_compared": {}}
    ref_preds = preds(reference)
    for m in [reference] + list(others):
        p = preds(m)
        out["models"].append({"label": m["label"], **provenance(Path(m["root"]), m["run"]), "has_results": bool(p),
                              "image_withheld": {k: v for k, v in provenance(Path(m["root"]), m["run"] + "__blind").items()
                                                 if k in ("status", "n_tasks", "n_scored", "n_failed", "failures", "tokens")}})
        out["summary"].append(summary_row(m["label"], p, preds(m, True), threshold))
    for m in others:
        p = preds(m)
        if not ref_preds or not p:
            out["not_compared"][m["label"]] = "no predictions for " + (m["label"] if not p else reference["label"])
            continue
        comp = compare_runs(Path(reference["root"]), reference["run"], Path(m["root"]), m["run"], n_boot, reference["label"], m["label"])
        by_id = {r["task_id"]: r for r in p}
        rows = [{"base_scene_id": a["base_scene_id"], "a": float(false_confident(a, threshold)), "b": float(false_confident(by_id[a["task_id"]], threshold))}
                for a in ref_preds if a["task_id"] in by_id and a["outcome"] != "no_response" and by_id[a["task_id"]]["outcome"] != "no_response"]
        comp["false_confident"] = {**paired(rows, n_boot), "definition": "paired on the indicator 'wrong answer with stated confidence at or above the "
                                                                          "threshold'; a positive difference means the reference made more of them"}
        comp["n_tasks_reference"], comp["n_tasks_model"] = len(ref_preds), len(p)
        out["pairs"][m["label"]] = comp
    return out
