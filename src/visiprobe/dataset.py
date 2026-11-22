"""Dataset assembly: merge per-scene outputs into the versioned benchmark files and
produce the validation report (JSON + Markdown) with a language-prior audit.

Also provides `revalidate`, which re-runs every validation check on the dataset
as stored on disk, i.e. without the generator's in-memory state.
"""
from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import DATASET_VERSION, __version__
from .config import config_hash, dataset_root
from .pipeline import load_view, read_jsonl, write_json, write_jsonl
from .questions.templates import ABSTAIN, BALANCE, CATEGORIES, CONTROL_CATEGORY, TEMPLATES, answer_class
from .scene import GENERATOR_VERSION

PUBLIC_FIELDS = ["task_id", "source_id", "scene_id", "base_scene_id", "view", "variant", "image_path", "category",
                 "template", "difficulty", "question", "options", "answer_type", "reference_answer",
                 "acceptable_answers", "verification_method", "evidence", "evidence_condition", "expected_behavior",
                 "qgroup_id", "split", "ablation", "validation_status", "validation", "dataset_version"]


def _stable_order(task_id: str) -> str:
    return hashlib.sha1(task_id.encode()).hexdigest()


def _blind_cross_validation(rows: List[Dict[str, Any]], splits: int = 20, seed: int = 0):
    """Accuracy of two image-blind strategies under repeated two-fold cross-validation by base scene.

    Half of the scenes teach the prior, the other half test it, both ways, over `splits` random halvings.
    (Leave-one-scene-out is not used: on a balanced template, removing a scene's answers tilts the majority
    towards the opposite answer and scores the prior far below chance, which would flatter the benchmark.)
    """
    scenes = sorted({t["base_scene_id"] for t in rows})
    if len(scenes) < 4:
        return None
    rng = random.Random(seed)
    hit_answer = hit_position = total = 0
    for _ in range(splits):
        order = scenes[:]
        rng.shuffle(order)
        half = set(order[: len(order) // 2])
        for flag in (True, False):
            train = [t for t in rows if (t["base_scene_id"] in half) == flag]
            test = [t for t in rows if (t["base_scene_id"] in half) != flag]
            if not train or not test:
                continue
            answer = sorted(Counter(t["reference_answer"] for t in train).items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            pos = sorted(Counter(t["options"].index(t["reference_answer"]) for t in train).items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            for t in test:
                by_position = t["options"][pos] if pos < len(t["options"]) else t["options"][0]
                hit_answer += (answer if answer in t["options"] else by_position) == t["reference_answer"]
                hit_position += by_position == t["reference_answer"]
                total += 1
    return (hit_answer / total, hit_position / total) if total else None


def language_prior_audit(tasks: List[Dict[str, Any]], flag_gain: float = 0.12) -> Dict[str, Any]:
    """How well could a model score without looking at the image?

    Two image-blind strategies are tried per template, each learned on one half of the base scenes and tested on
    the other half:
      * "answer": always give the most frequent answer string (falls back to a position when that string is not
        among the options, which is the normal case for random tags but not for "yes", "the floor", "nothing"...);
      * "position": always pick the most frequent correct option position.
    The better of the two is reported, so the audit errs towards overstating what a prior can do.
    """
    per: Dict[str, Any] = {}
    answerable = [t for t in tasks if t["expected_behavior"] == "answer"]
    held_total = upper_total = 0.0
    for name in sorted({t["template"] for t in answerable}):
        rows = [t for t in answerable if t["template"] == name]
        answers = Counter(t["reference_answer"] for t in rows)
        positions = Counter(t["options"].index(t["reference_answer"]) for t in rows)
        upper = max(answers.most_common(1)[0][1], positions.most_common(1)[0][1]) / len(rows)
        cv = _blind_cross_validation(rows)
        by_answer, by_position = cv if cv else (upper, upper)
        chance = sum(1 / len(t["options"]) for t in rows) / len(rows)
        # a blind guesser can always fall back on uniform guessing, so the estimate is never below chance
        # (on a near-balanced template the halves anti-correlate slightly and would otherwise read below it)
        held = max(by_answer, by_position, chance)
        frequent = {a: n for a, n in answers.items() if n >= max(3, 0.05 * len(rows))}
        held_total += held * len(rows)
        upper_total += upper * len(rows)
        per[name] = {"n": len(rows), "held_out_prior_accuracy": round(held, 4),
                     "best_strategy": "answer" if by_answer >= by_position else "position",
                     "chance_accuracy": round(chance, 4), "gain_over_chance": round(held - chance, 4),
                     "best_blind_accuracy": round(upper, 4),
                     "frequent_answers": dict(sorted(frequent.items(), key=lambda kv: -kv[1])[:6]),
                     "correct_option_position_distribution": {str(k): v for k, v in sorted(positions.items())},
                     "flagged": bool(len(rows) >= 30 and held - chance > flag_gain)}
    n = max(len(answerable), 1)
    return {"templates": per,
            "best_blind_accuracy_overall": round(upper_total / n, 4),
            "held_out_prior_accuracy_overall": round(held_total / n, 4),
            "chance_accuracy_overall": round(sum(1 / len(t["options"]) for t in answerable) / n, 4),
            "note": "held_out_prior_accuracy is what an image-blind guesser achieves after learning each template's "
                    "most frequent answer, or most frequent correct option position (the better of the two), on half "
                    "of the base scenes and applying it to the other half (20 random halvings). best_blind_accuracy "
                    "is the in-sample upper bound of the same idea.",
            "flagged_templates": sorted(k for k, v in per.items() if v["flagged"])}


def rebalance(tasks: List[Dict[str, Any]], max_gain: float = 0.10, min_keep: float = 0.5) -> List[str]:
    """Drop surplus tasks so that no answer exceeds its target share by more than `max_gain`.

    Works on every template that has a target answer mix (questions.templates.BALANCE). View-invariant questions are
    dropped as whole groups (all cameras and ablation variants together) so that cross-view analyses stay paired.
    Never removes more than (1 - min_keep) of a template: when the scenes simply do not contain the rarer answers,
    the remaining skew is left in place and shows up in the language-prior audit instead of being hidden.
    """
    dropped: List[str] = []
    for name, (mix, _) in BALANCE.items():
        mine = [t for t in tasks if t["template"] == name]
        answerable = [t for t in mine if t["expected_behavior"] == "answer"]
        if len(answerable) < 30:
            continue
        units: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for t in mine:
            units[t["qgroup_id"] if t.get("scope") == "base" else t["task_id"]].append(t)
        counts = Counter(answer_class(t) for t in answerable)
        present = [c for c in dict.fromkeys(mix) if counts.get(c)]
        weight = Counter(c for c in mix if c in present)
        target = {c: weight[c] / sum(weight.values()) for c in present}
        floor = min_keep * len(answerable)
        order = sorted(units, key=_stable_order)
        while sum(counts.values()) > floor:
            total = sum(counts.values())
            over = {c: counts[c] / total - (target.get(c, 0.0) + max_gain) for c in counts}
            worst = max(over, key=lambda c: (over[c], c))
            if over[worst] <= 0:
                break
            unit = next((u for u in order if any(answer_class(t) == worst and t["expected_behavior"] == "answer"
                                                  for t in units[u])), None)
            if unit is None:
                break
            for t in units.pop(unit):
                dropped.append(t["task_id"])
                if t["expected_behavior"] == "answer":
                    counts[answer_class(t)] -= 1
            order.remove(unit)
    return dropped


def finalize_dataset(cfg: Dict[str, Any]) -> Dict[str, Any]:
    root = dataset_root(cfg)
    manifests = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((root / "annotations").glob("*/manifest.json"))]
    ok = [m for m in manifests if m.get("status") == "ok"]
    candidates: List[Dict[str, Any]] = []
    for m in ok:
        candidates += read_jsonl(root / "questions" / "by_scene" / f"{m['base_scene_id']}.jsonl")
    # Task Factory: keep only the task families a job asked for. Absent for every dataset built from a plain config
    # (v3 included), in which case nothing changes. Candidates of other families are listed, not counted as rejected.
    selection = cfg.get("factory") or {}
    families, with_unobservable = selection.get("families"), selection.get("include_unobservable", True)
    excluded: List[Dict[str, Any]] = []
    if families is not None or not with_unobservable:
        def wanted(t):
            return (families is None or t["category"] in families) and (with_unobservable or t.get("expected_behavior") != "abstain")
        excluded = [t for t in candidates if not wanted(t)]
        candidates = [t for t in candidates if wanted(t)]
        write_jsonl(root / "questions" / "excluded_by_configuration.jsonl",
                    [{"source_id": t["task_id"], "scene_id": t["scene_id"], "template": t["template"], "category": t["category"],
                      "expected_behavior": t.get("expected_behavior"), "validation_status": t["validation_status"]} for t in excluded])
    selected, seen_ids = [], set()
    for t in candidates:                 # a task id identifies (image, template, objects): never keep two copies
        if t.get("selected") and t["task_id"] not in seen_ids:
            seen_ids.add(t["task_id"])
            selected.append(t)
    dropped = set(rebalance(selected, float(cfg["validation"].get("max_prior_gain", 0.10))))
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
    if selection:
        report["factory_selection"] = {"families": families, "include_unobservable": with_unobservable,
                                       "candidates_of_other_families_or_unobservable": len(excluded)}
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
        "language_prior_audit": language_prior_audit(public, float(cfg["validation"].get("prior_flag_gain", 0.12))),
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
              "| Template | n | Held-out prior | Chance | Gain | Best strategy | Flagged |", "|---|---:|---:|---:|---:|---|---|"]
    lines += [f"| {k} | {v['n']} | {v['held_out_prior_accuracy']:.1%} | {v['chance_accuracy']:.1%} | {100 * v['gain_over_chance']:+.1f} | {v['best_strategy']} | {'yes' if v['flagged'] else ''} |"
              for k, v in sorted(r["language_prior_audit"]["templates"].items(), key=lambda kv: -kv[1]["gain_over_chance"])]
    return "\n".join(lines) + "\n"


def load_tasks(root, split: Optional[str] = None) -> List[Dict[str, Any]]:
    tasks, seen = [], set()
    for t in read_jsonl(Path(root) / "questions" / "tasks.jsonl"):
        key = t.get("source_id") or t["task_id"]
        if key in seen:                  # datasets built before duplicate proposals were filtered contain a few
            continue
        seen.add(key)
        tasks.append(t)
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
