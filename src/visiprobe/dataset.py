"""Dataset assembly: merge per-scene outputs into the versioned benchmark files and
produce the validation report (JSON + Markdown) with a language-prior audit.

Also provides `revalidate`, which re-runs every validation check on the dataset
as stored on disk, i.e. without the generator's in-memory state.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import DATASET_VERSION, __version__
from .config import config_hash, dataset_root
from .pipeline import load_view, read_jsonl, write_json, write_jsonl
from .questions.templates import ABSTAIN, CATEGORIES, CONTROL_CATEGORY, TEMPLATES
from .scene import GENERATOR_VERSION

PUBLIC_FIELDS = ["task_id", "source_id", "scene_id", "base_scene_id", "view", "variant", "image_path", "category",
                 "template", "difficulty", "question", "options", "answer_type", "reference_answer",
                 "acceptable_answers", "verification_method", "evidence", "evidence_condition", "expected_behavior",
                 "qgroup_id", "split", "ablation", "validation_status", "validation", "dataset_version"]


def _stable_order(task_id: str) -> str:
    return hashlib.sha1(task_id.encode()).hexdigest()


def _fixed_vocabulary(t: Dict[str, Any]) -> bool:
    """True when the answer space is the same for every task of the template (so a prior could help)."""
    return t["answer_type"] in ("yesno", "integer") or t["template"] in ("hidden_fraction", "gap_bin", "object_type", "object_color")


def language_prior_audit(tasks: List[Dict[str, Any]], max_share: float) -> Dict[str, Any]:
    """How well could a model score without looking at the image?"""
    per: Dict[str, Any] = {}
    blind_hits = 0.0
    held_hits = 0
    answerable = [t for t in tasks if t["expected_behavior"] == "answer"]
    for name in sorted({t["template"] for t in answerable}):
        rows = [t for t in answerable if t["template"] == name]
        answers = Counter(t["reference_answer"] for t in rows)
        positions = Counter(t["options"].index(t["reference_answer"]) for t in rows)
        fixed = _fixed_vocabulary(rows[0])
        if fixed:
            share = answers.most_common(1)[0][1] / len(rows)
        else:   # tag answers are re-randomized per scene: the best prior is a positional guess
            share = positions.most_common(1)[0][1] / len(rows)
        blind_hits += share * len(rows)
        # held-out version: the prior is learned on *other* base scenes, then applied to this one
        held = 0
        for t in rows:
            others = [o for o in rows if o["base_scene_id"] != t["base_scene_id"]]
            if not others:
                continue
            if fixed:
                guess = Counter(o["reference_answer"] for o in others).most_common(1)[0][0]
                held += guess == t["reference_answer"]
            else:
                pos = Counter(o["options"].index(o["reference_answer"]) for o in others).most_common(1)[0][0]
                held += pos == t["options"].index(t["reference_answer"])
        held_hits += held
        per[name] = {"n": len(rows), "fixed_answer_vocabulary": fixed, "held_out_prior_accuracy": round(held / len(rows), 4),
                     "answer_distribution": dict(answers.most_common()) if fixed else None,
                     "correct_option_position_distribution": {str(k): v for k, v in sorted(positions.items())},
                     "best_blind_accuracy": round(share, 4), "chance_accuracy": round(sum(1 / len(t["options"]) for t in rows) / len(rows), 4),
                     "flagged": bool(len(rows) >= 20 and share > max_share)}
    return {"templates": per,
            "best_blind_accuracy_overall": round(blind_hits / max(len(answerable), 1), 4),
            "held_out_prior_accuracy_overall": round(held_hits / max(len(answerable), 1), 4),
            "chance_accuracy_overall": round(sum(1 / len(t["options"]) for t in answerable) / max(len(answerable), 1), 4),
            "note": "best_blind_accuracy is an in-sample upper bound: an oracle that already knows each template's most "
                    "frequent answer (or correct option position) in this very dataset. held_out_prior_accuracy learns "
                    "that prior on other base scenes only, which is what an image-blind guesser could actually achieve.",
            "flagged_templates": sorted(k for k, v in per.items() if v["flagged"])}


def rebalance(tasks: List[Dict[str, Any]], max_share: float) -> List[str]:
    """Drop surplus majority-answer tasks of yes/no templates so the prior cannot exceed `max_share`."""
    dropped: List[str] = []
    by_tpl: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for t in tasks:
        if t["expected_behavior"] == "answer" and t["answer_type"] == "yesno":
            by_tpl[t["template"]].append(t)
    for name, rows in by_tpl.items():
        counts = Counter(t["reference_answer"] for t in rows)
        if len(rows) < 20 or len(counts) < 2:
            continue
        (maj, n_maj), (_, n_min) = counts.most_common(2)
        allowed = int(max_share / (1 - max_share) * n_min)
        if n_maj > allowed:
            surplus = sorted((t for t in rows if t["reference_answer"] == maj), key=lambda t: _stable_order(t["task_id"]))
            dropped += [t["task_id"] for t in surplus[: n_maj - allowed]]
    return dropped


def finalize_dataset(cfg: Dict[str, Any]) -> Dict[str, Any]:
    root = dataset_root(cfg)
    manifests = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((root / "annotations").glob("*/manifest.json"))]
    ok = [m for m in manifests if m.get("status") == "ok"]
    candidates: List[Dict[str, Any]] = []
    for m in ok:
        candidates += read_jsonl(root / "questions" / "by_scene" / f"{m['base_scene_id']}.jsonl")
    selected = [t for t in candidates if t.get("selected")]
    max_share = float(cfg["validation"]["max_answer_share"])
    dropped = set(rebalance(selected, max_share))
    final = sorted((t for t in selected if t["task_id"] not in dropped), key=lambda t: t["task_id"])
    public = []
    for n, t in enumerate(final, 1):
        rec = dict(t)
        rec["source_id"] = t["task_id"]
        rec["task_id"] = f"task_{n:05d}"
        public.append({k: rec.get(k) for k in PUBLIC_FIELDS})
    rejected = []
    for t in candidates:
        if t["validation_status"] == "rejected" or t["task_id"] in dropped:
            rejected.append({"source_id": t["task_id"], "scene_id": t["scene_id"], "template": t["template"],
                             "category": t["category"], "difficulty": t["difficulty"], "variant": t["variant"],
                             "question": t.get("question"), "reference_answer": t.get("reference_answer"),
                             "rejection_stage": "dataset_balance" if t["task_id"] in dropped else t.get("rejection_stage"),
                             "rejection_reasons": ["language_prior_rebalance"] if t["task_id"] in dropped else t.get("rejection_reasons", []),
                             "rejection_detail": t.get("rejection_detail", ""),
                             "failed_checks": [c for c in (t.get("validation") or {}).get("checks", []) if not c["passed"]]})
    write_jsonl(root / "questions" / "tasks.jsonl", public)
    write_jsonl(root / "questions" / "rejected.jsonl", rejected)
    for split in ("dev", "test"):
        rows = [t for t in public if t["split"] == split]
        write_json(root / "splits" / f"{split}.json", {
            "split": split, "rule": "scene-level: all views and ablation variants of a base scene share one split",
            "base_scene_ids": sorted({t["base_scene_id"] for t in rows}), "task_ids": [t["task_id"] for t in rows]})

    report = build_validation_report(cfg, manifests, candidates, public, dropped)
    write_json(root / "validation_report.json", report)
    (root / "VALIDATION_REPORT.md").write_text(validation_report_markdown(report), encoding="utf-8")
    card = {"name": cfg["dataset"]["name"], "dataset_version": DATASET_VERSION, "visiprobe_version": __version__,
            "generator_version": GENERATOR_VERSION, "config_hash": config_hash(cfg), "base_seed": cfg["dataset"]["base_seed"],
            "base_scenes": len(ok), "images": sum(len(m["scene_ids"]) for m in ok), "tasks": len(public),
            "categories": dict(Counter(t["category"] for t in public)),
            "render_backend": cfg["render"]["backend"], "image_size": [cfg["render"]["width"], cfg["render"]["height"]],
            "files": {"tasks": "questions/tasks.jsonl", "rejected": "questions/rejected.jsonl",
                      "validation_report": "validation_report.json", "splits": ["splits/dev.json", "splits/test.json"]},
            "config": {k: cfg[k] for k in ("dataset", "render", "room", "difficulty", "ground_truth", "questions", "validation")}}
    write_json(root / "dataset_card.json", card)
    return report


def build_validation_report(cfg, manifests, candidates, public, dropped) -> Dict[str, Any]:
    ok = [m for m in manifests if m.get("status") == "ok"]
    attempts_rejected = Counter(r for m in manifests for a in m.get("rejected_attempts", []) for r in a["reasons"])
    scene_reports = [(sid, rep) for m in ok for sid, rep in m.get("scene_reports", {}).items()]
    passed = [t for t in candidates if t["validation_status"] == "passed"]
    rejected = [t for t in candidates if t["validation_status"] == "rejected"]
    reasons = Counter(r for t in rejected for r in t.get("rejection_reasons", []))
    stages = Counter(t.get("rejection_stage") for t in rejected)
    checks: Dict[str, Dict[str, int]] = defaultdict(lambda: {"run": 0, "failed": 0})
    methods = Counter()
    for t in candidates:
        for c in (t.get("validation") or {}).get("checks", []):
            checks[c["name"]]["run"] += 1
            checks[c["name"]]["failed"] += 0 if c["passed"] else 1
        ic = (t.get("evidence") or {}).get("independent_check")
        if ic and t["validation_status"] == "passed":
            methods[ic["method"]] += 1

    def table(key):
        out = {}
        for name in sorted({t[key] for t in candidates}):
            rows = [t for t in candidates if t[key] == name]
            out[name] = {"candidates": len(rows), "passed": sum(t["validation_status"] == "passed" for t in rows),
                         "rejected": sum(t["validation_status"] == "rejected" for t in rows),
                         "in_benchmark": sum(1 for t in public if t[key] == name)}
        return out

    vis = [t["evidence"]["min_visibility"] for t in public if t["evidence"].get("min_visibility") is not None]
    bins = [0.0, 0.02, 0.25, 0.5, 0.75, 0.9, 1.0001]
    hist = {f"{bins[i]:.2f}-{min(bins[i + 1], 1.0):.2f}": sum(1 for v in vis if bins[i] <= v < bins[i + 1]) for i in range(len(bins) - 1)}
    n_c = len(candidates)
    return {
        "dataset_version": DATASET_VERSION, "config_hash": config_hash(cfg), "base_seed": cfg["dataset"]["base_seed"],
        "generator_version": GENERATOR_VERSION,
        "scenes": {
            "base_scenes_requested": len(manifests), "base_scenes_generated": len(ok),
            "base_scenes_failed": [m["base_scene_id"] for m in manifests if m.get("status") != "ok"],
            "scene_attempts_rejected": sum(len(m.get("rejected_attempts", [])) for m in manifests),
            "scene_attempt_rejection_reasons": dict(attempts_rejected),
            "rendered_views": sum(len(m["scene_ids"]) for m in ok),
            "camera_views": sum(1 for m in ok for s in m["scene_ids"] if "_v" in s),
            "ablation_views": sum(len(m.get("ablations", [])) for m in ok),
            "views_passing_scene_validation": sum(1 for _, r in scene_reports if r["passed"]),
            "views_failing_scene_validation": [s for s, r in scene_reports if not r["passed"]],
            "physics_backends": dict(Counter(m.get("physics_backend") for m in ok)),
            "render_backends": dict(Counter(m.get("render_backend") for m in ok)),
            "by_difficulty": dict(Counter(m["difficulty"] for m in ok)),
        },
        "questions": {
            "candidates_generated": n_c, "passed_validation": len(passed), "rejected": len(rejected),
            "validation_success_rate": round(len(passed) / n_c, 4) if n_c else None,
            "selected_for_benchmark": sum(1 for t in candidates if t.get("selected")),
            "removed_by_language_prior_rebalance": len(dropped), "final_benchmark_tasks": len(public),
            "rejections_by_stage": dict(stages), "rejection_reasons": dict(reasons.most_common()),
            "by_category": table("category"), "by_template": table("template"), "by_difficulty": table("difficulty"),
        },
        "benchmark": {
            "tasks": len(public), "images_with_tasks": len({t["scene_id"] for t in public}),
            "by_category": dict(Counter(t["category"] for t in public)),
            "by_difficulty": dict(Counter(t["difficulty"] for t in public)),
            "by_evidence_condition": dict(Counter(t["evidence_condition"] for t in public)),
            "by_expected_behavior": dict(Counter(t["expected_behavior"] for t in public)),
            "by_variant": dict(Counter(t["variant"] for t in public)),
            "by_split": dict(Counter(t["split"] for t in public)),
            "cross_view_question_groups": sum(1 for n in Counter(t["qgroup_id"] for t in public).values() if n >= 2),
            "min_evidence_visibility_histogram": hist,
        },
        "checks": {k: {**v, "pass_rate": round(1 - v["failed"] / v["run"], 4) if v["run"] else None}
                   for k, v in sorted(checks.items())},
        "independent_verification_methods": dict(methods.most_common()),
        "language_prior_audit": language_prior_audit(public, float(cfg["validation"]["max_answer_share"])),
    }


def validation_report_markdown(r: Dict[str, Any]) -> str:
    s, q, b = r["scenes"], r["questions"], r["benchmark"]
    lines = [
        "# VisiProbe validation report", "",
        f"Dataset version {r['dataset_version']} · config hash `{r['config_hash']}` · base seed {r['base_seed']} · "
        f"generator {r['generator_version']}", "",
        "## Totals", "",
        "| Quantity | Count |", "|---|---:|",
        f"| Base scenes generated | {s['base_scenes_generated']} of {s['base_scenes_requested']} |",
        f"| Scene attempts rejected and regenerated | {s['scene_attempts_rejected']} |",
        f"| Rendered views (camera + ablation) | {s['rendered_views']} ({s['camera_views']} + {s['ablation_views']}) |",
        f"| Candidate questions generated | {q['candidates_generated']} |",
        f"| Passed every validation check | {q['passed_validation']} |",
        f"| Rejected | {q['rejected']} |",
        f"| Validation success rate | {q['validation_success_rate']:.1%} |" if q["validation_success_rate"] is not None else "| Validation success rate | n/a |",
        f"| Selected for the benchmark (de-duplicated, balanced) | {q['selected_for_benchmark']} |",
        f"| Removed by language-prior rebalancing | {q['removed_by_language_prior_rebalance']} |",
        f"| **Final benchmark tasks** | **{q['final_benchmark_tasks']}** |", "",
        f"Physics backend: {s['physics_backends']} · render backend: {s['render_backends']}", "",
        "## Rejection reasons", "", "| Reason | Tasks |", "|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in q["rejection_reasons"].items()] or ["| (none) | 0 |"]
    lines += ["", f"By stage: {q['rejections_by_stage']}", "", "## Validation checks", "",
              "| Check | Run | Failed | Pass rate |", "|---|---:|---:|---:|"]
    lines += [f"| {k} | {v['run']} | {v['failed']} | {v['pass_rate']:.1%} |" for k, v in r["checks"].items()]
    lines += ["", "## Independent verification methods (passed tasks)", "", "| Method | Tasks |", "|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in r["independent_verification_methods"].items()]
    lines += ["", "## Per template", "", "| Template | Candidates | Passed | Rejected | In benchmark |", "|---|---:|---:|---:|---:|"]
    lines += [f"| {k} | {v['candidates']} | {v['passed']} | {v['rejected']} | {v['in_benchmark']} |" for k, v in q["by_template"].items()]
    lines += ["", "## Benchmark composition", "",
              f"- by category: {b['by_category']}", f"- by difficulty: {b['by_difficulty']}",
              f"- by evidence condition: {b['by_evidence_condition']}", f"- by expected behaviour: {b['by_expected_behavior']}",
              f"- by variant: {b['by_variant']}", f"- by split (scene-level): {b['by_split']}",
              f"- question groups asked from two or more viewpoints: {b['cross_view_question_groups']}",
              f"- minimum evidence visibility histogram: {b['min_evidence_visibility_histogram']}", "",
              "## Language-prior audit", "",
              f"Accuracy of an image-blind guesser that learned answer priors on other scenes: "
              f"**{r['language_prior_audit']['held_out_prior_accuracy_overall']:.1%}** "
              f"(uniform chance {r['language_prior_audit']['chance_accuracy_overall']:.1%}; in-sample oracle upper bound "
              f"{r['language_prior_audit']['best_blind_accuracy_overall']:.1%}). "
              f"Flagged templates: {r['language_prior_audit']['flagged_templates'] or 'none'}.", "",
              "| Template | n | Held-out prior | In-sample upper bound | Chance | Flagged |", "|---|---:|---:|---:|---:|---|"]
    lines += [f"| {k} | {v['n']} | {v['held_out_prior_accuracy']:.1%} | {v['best_blind_accuracy']:.1%} | {v['chance_accuracy']:.1%} | {'yes' if v['flagged'] else ''} |"
              for k, v in r["language_prior_audit"]["templates"].items()]
    return "\n".join(lines) + "\n"


def load_tasks(root, split: Optional[str] = None) -> List[Dict[str, Any]]:
    tasks = read_jsonl(Path(root) / "questions" / "tasks.jsonl")
    return [t for t in tasks if split in (None, "all") or t["split"] == split]


def revalidate(cfg: Dict[str, Any], limit: Optional[int] = None) -> Dict[str, Any]:
    """Re-run all validation checks on the stored dataset and compare with the stored verdicts."""
    from .questions.generate import instantiate
    from .questions.templates import Candidate
    from .validation.validator import ViewContext, validate_scene, validate_task
    root = dataset_root(cfg)
    by_scene: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for p in sorted((root / "questions" / "by_scene").glob("*.jsonl")):
        for t in read_jsonl(p):
            if t.get("selected"):
                by_scene[t["scene_id"]].append(t)
    agree = disagree = 0
    diffs = []
    for k, (sid, tasks) in enumerate(sorted(by_scene.items())):
        if limit and k >= limit:
            break
        scene, ann, mask, depth = load_view(root, tasks[0]["base_scene_id"], sid)
        ctx = ViewContext(scene, ann, mask, depth, cfg)
        srep = validate_scene(scene, ann, ctx.physics)
        for t in tasks:
            cand = Candidate(t["template"], t["candidate"]["refs"], t["candidate"]["params"])
            again = validate_task(instantiate(cand, scene, ann, cfg, t["image_path"], ctx.gv), ctx, srep)
            same = (again["validation_status"] == "passed" and again["reference_answer"] == t["reference_answer"]
                    and again["evidence_condition"] == t["evidence_condition"])
            agree += same
            disagree += not same
            if not same:
                diffs.append({"task": t["task_id"], "now": again["validation_status"], "reasons": again.get("rejection_reasons")})
    return {"tasks_rechecked": agree + disagree, "reproduced": agree, "not_reproduced": disagree, "differences": diffs[:20]}
