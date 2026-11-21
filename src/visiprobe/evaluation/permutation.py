"""Balanced option-permutation experiment on development tasks (Phase 6).

Question: does the position at which an option is listed change which option a model chooses, with the scene, the
image, the question and the set of options held fixed?

Each task is asked once in every cyclic rotation of its option list: k requests for a task with k options, the first
of which is the order of the dataset (and so the request of the frozen protocols). Across the k rotations every option
is listed at every position exactly once, so a model whose choice ignores position picks option 1 in exactly one of the
k requests of a task it answers every time: its first-option rate is 1/k by construction. The excess over 1/k is the
position effect; it needs no assumption about what the model gets right.

What stays fixed: the image file, the question text, the set of options, the system prompt, the user-prompt template,
the parser and the scorer (imported unchanged from the frozen evaluation code), and the model settings, which are read
from each model's frozen protocol file. What changes: only the order in which the options are listed.

Development tasks only; the runner refuses anything else. Nothing here reads or writes a frozen protocol or a held-out
result. Exploratory: not a benchmark score.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from . import parsing, prompts
from .providers.base import ModelSpec, ProviderError

# How each template orders its options in v3 (see experiments/phase6_order_and_review/option_order_audit/).
ORDER_CLASS = {
    **{t: "fixed_yes_no" for t in ("left_of", "depth_vs_occlusion", "on_floor", "in_contact", "passage_numeric", "robot_passage")},
    **{t: "fixed_scale" for t in ("hidden_fraction", "gap_bin", "stack_count", "count_occluded")},
    **{t: "shuffled" for t in ("closest_to_robot", "nearest_to_entrance", "which_partially_hidden", "occluder_identity", "which_is_behind",
                                "supports_which", "what_rests_on", "object_type", "object_color")},
    **{t: "question_order" for t in ("farther_from_camera", "wider_gap")},
}
CLASS_TEXT = {"fixed_yes_no": "yes/no (dataset order: yes, no)", "fixed_scale": "ordered scale (dataset order: the scale)",
              "shuffled": "shuffled options (dataset order: random)", "question_order": "two options named in the question (dataset order: as named)"}
CLASSES = list(CLASS_TEXT)


def cyclic_orders(options: List[str]) -> List[List[str]]:
    """Every cyclic rotation of the list, the dataset order first. Each option takes each position once."""
    k = len(options)
    return [list(options[s:]) + list(options[:s]) for s in range(k)]


def _ids_sha(ids: List[str]) -> str:
    return hashlib.sha256("\n".join(ids).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ selection
def select_tasks(tasks: List[Dict[str, Any]], design: Dict[str, Any], seed: int = 23, exclude: Optional[set] = None) -> Dict[str, Any]:
    """Development tasks for the experiment, by template quota. Deterministic for a seed.

    design = {"yes_no": {"templates": [...], "per_reference": n}, "scale": {...,"per_template": n},
              "shuffled": {...}, "question_order": {...}, "unobservable": {"templates": [...], "per_template": n}}
    At most one task per question group (tasks of a group share their option order), and base scenes are spread.
    """
    exclude = exclude or set()
    rng = np.random.default_rng(seed)
    pool = [t for t in tasks if t["split"] == "dev" and t["task_id"] not in exclude and t.get("template") in ORDER_CLASS]
    chosen: List[Dict[str, Any]] = []
    roles: Dict[str, str] = {}
    shortfalls: Dict[str, Any] = {}
    used_groups: set = set()

    def draw(cands: List[Dict[str, Any]], n: int, key: str) -> List[Dict[str, Any]]:
        cands = sorted(cands, key=lambda t: t["task_id"])
        order = [cands[i] for i in rng.permutation(len(cands))]
        out, scenes = [], Counter()
        # pass 0: new base scene and new question group; pass 1: new question group; pass 2: anything left. Tasks of one
        # question group are different views (different images) of one question; intervals resample base scenes anyway.
        for relax in (0, 1, 2):
            for t in order:
                if len(out) >= n:
                    break
                if t in out or (relax < 2 and t["qgroup_id"] in used_groups) or (relax < 1 and scenes[t["base_scene_id"]]):
                    continue
                out.append(t); scenes[t["base_scene_id"]] += 1; used_groups.add(t["qgroup_id"])
        if len(out) < n:
            shortfalls[key] = {"wanted": n, "got": len(out)}
        return out

    answerable = lambda tpl: [t for t in pool if t["template"] == tpl and t["expected_behavior"] == "answer"]  # noqa: E731
    yn = design.get("yes_no", {})
    for tpl in yn.get("templates", []):
        for ref in ("yes", "no"):
            for t in draw([t for t in answerable(tpl) if t["reference_answer"] == ref], int(yn["per_reference"]), f"{tpl}:{ref}"):
                chosen.append(t); roles[t["task_id"]] = "answerable"
    sc = design.get("scale", {})
    for tpl in sc.get("templates", []):
        by_ref: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for t in answerable(tpl):
            by_ref[t["reference_answer"]].append(t)
        want, got = int(sc["per_template"]), []
        refs = sorted(by_ref)
        while len(got) < want and any(by_ref[r] for r in refs):     # one per reference class in turn, so the scale is spread
            for r in refs:
                if len(got) >= want:
                    break
                take = draw([t for t in by_ref[r] if t not in got], 1, f"{tpl}:{r}")
                shortfalls.pop(f"{tpl}:{r}", None)
                if take:
                    got += take
                by_ref[r] = [t for t in by_ref[r] if t not in got and t["qgroup_id"] not in used_groups]
        if len(got) < want:
            shortfalls[tpl] = {"wanted": want, "got": len(got)}
        for t in got:
            chosen.append(t); roles[t["task_id"]] = "answerable"
    for cls in ("shuffled", "question_order"):
        d = design.get(cls, {})
        for tpl in d.get("templates", []):
            for t in draw(answerable(tpl), int(d["per_template"]), tpl):
                chosen.append(t); roles[t["task_id"]] = "answerable"
    un = design.get("unobservable", {})
    for tpl in un.get("templates", []):
        for t in draw([t for t in pool if t["template"] == tpl and t["expected_behavior"] == "abstain"], int(un["per_template"]), f"{tpl}:unobservable"):
            chosen.append(t); roles[t["task_id"]] = "unobservable"
    ids = sorted(t["task_id"] for t in chosen)
    by_id = {t["task_id"]: t for t in chosen}
    comp = {"by_order_class": dict(Counter(ORDER_CLASS[by_id[i]["template"]] for i in ids)),
            "by_template": dict(sorted(Counter(by_id[i]["template"] for i in ids).items())),
            "by_role": dict(Counter(roles.values())),
            "yes_no_references": dict(Counter(f"{by_id[i]['template']}:{by_id[i]['reference_answer']}" for i in ids if by_id[i]["answer_type"] == "yesno")),
            "base_scenes": len({by_id[i]["base_scene_id"] for i in ids}),
            "requests_per_model": sum(len(by_id[i]["options"]) for i in ids)}
    return {"name": f"dev_permutation_{len(ids)}_seed{seed}", "split": "dev", "seed": seed, "size": len(ids), "design": design,
            "task_ids": ids, "roles": {i: roles[i] for i in ids}, "composition": comp, "shortfalls": shortfalls,
            "task_ids_sha256": _ids_sha(ids)}


# ------------------------------------------------------------------------------------------------ running
def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def answer_form(raw: Optional[str], options: List[str], answer_type: str) -> str:
    """How the reply wrote its answer: option_text | option_number | numbered_line | other | none."""
    if raw is None:
        return "none"
    s = str(raw).strip().lower().rstrip(".")
    if s in {str(o).strip().lower() for o in options}:
        return "option_text"
    if re.fullmatch(r"(option\s*)?#?\d+[).:]?", s):
        return "count_not_listed" if answer_type == "integer" else "option_number"
    if re.fullmatch(r"\d+\)\s*.+", s):
        return "numbered_line"
    return "other"


def run_permutation(spec: ModelSpec, backend, tasks: List[Dict[str, Any]], dataset_root: Path, out_dir: Path,
                    deadline: Optional[float] = None, log=print) -> Dict[str, Any]:
    """One model, every task in every cyclic order. Resumable: a stored successful reply is never requested again.
    Failures are stored and counted, never dropped, never retried silently."""
    not_dev = [t["task_id"] for t in tasks if t.get("split") != "dev"]
    if not_dev:
        raise ValueError(f"the permutation experiment runs on development tasks only; {len(not_dev)} task(s) are from another split, e.g. {not_dev[0]}")
    system = prompts.system_prompt(False)
    sys_sha = hashlib.sha256(system.encode()).hexdigest()[:16]
    raw_dir = out_dir / "raw_responses" / spec.name
    raw_dir.mkdir(parents=True, exist_ok=True)
    rows: List[Dict[str, Any]] = []
    counts: Counter = Counter()
    pred_path = out_dir / "predictions" / f"{spec.name}.jsonl"
    pred_path.parent.mkdir(parents=True, exist_ok=True)
    for n_task, task in enumerate(tasks, 1):
        image = Path(dataset_root) / task["image_path"]
        for shift, opts in enumerate(cyclic_orders(task["options"])):
            asked = {**task, "options": opts}
            path = raw_dir / f"{task['task_id']}__s{shift}.json"
            rec = json.loads(path.read_text()) if path.exists() else None
            if rec is None or rec.get("status") != "ok":
                if deadline is not None and time.time() > deadline:
                    counts["not_sent_time_budget"] += 1
                    rec = {"status": "not_sent", "error": "time budget used up before this request"}
                else:
                    user = prompts.build_user_prompt(asked)
                    rec = {"task_id": task["task_id"], "model": spec.model, "run": spec.name, "shift": shift, "prompt_version": prompts.PROMPT_VERSION,
                           "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                           "request": {"user_prompt": user, "system_prompt_sha256": sys_sha, "image": task["image_path"], "image_sha256": _sha(image),
                                       "options_as_listed": opts, "dataset_order": list(task["options"]), "shift": shift, "params": spec.params}}
                    try:
                        t0 = time.time()
                        res = backend.generate_images(system, user, [image], None)
                        rec.update({"status": "ok", "response_text": res["text"], "finish_reason": res.get("finish_reason"), "latency_s": round(time.time() - t0, 3),
                                    "usage": {"input_tokens": res.get("input_tokens"), "output_tokens": res.get("output_tokens")},
                                    "provider_meta": res.get("meta", {}), "model_version": res.get("model_version"), "error": None})
                    except (ProviderError, ValueError) as exc:
                        rec.update({"status": "error", "response_text": None, "error": str(exc)[:600]})
                    except Exception as exc:                       # anything unforeseen: a recorded failure, never a crashed run
                        rec.update({"status": "error", "response_text": None, "error": f"{type(exc).__name__}: {str(exc)[:500]}"})
                    path.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
                    counts["requested"] += 1
            else:
                counts["from_cache"] += 1
            ok = rec.get("status") == "ok"
            parsed = parsing.parse_response(rec.get("response_text") if ok else None, asked)
            scored = parsing.score(asked, parsed) if ok else {"outcome": "no_response", "correct": False}
            answerable = task["expected_behavior"] == "answer"
            rows.append({"task_id": task["task_id"], "run": spec.name, "shift": shift, "k": len(opts), "order_class": ORDER_CLASS[task["template"]],
                         "template": task["template"], "category": task["category"], "expected_behavior": task["expected_behavior"],
                         "reference_answer": task["reference_answer"], "reference_position": (opts.index(task["reference_answer"]) + 1) if answerable else None,
                         "options_as_listed": opts, "base_scene_id": task["base_scene_id"], "status": rec.get("status"), "error": rec.get("error"),
                         "answer": parsed["answer"], "answer_raw": parsed.get("answer_raw"), "answer_form": answer_form(parsed.get("answer_raw"), opts, task["answer_type"]) if ok else None,
                         "chosen_position": (opts.index(parsed["answer"]) + 1) if parsed["answer"] in opts else None,
                         "abstain": bool(parsed["abstain"]), "confidence": parsed["confidence"], "parse_status": parsed["parse_status"] if ok else None,
                         "outcome": scored["outcome"], "correct": bool(scored["correct"]), "latency_s": rec.get("latency_s"),
                         "input_tokens": (rec.get("usage") or {}).get("input_tokens"), "peak_vram_mb": (rec.get("provider_meta") or {}).get("peak_vram_mb")})
        if n_task % 10 == 0 or n_task == len(tasks):
            pred_path.write_text("\n".join(json.dumps(r, default=str) for r in rows) + "\n", encoding="utf-8")
            done = [r for r in rows if r["status"] == "ok"]
            log(f"[{spec.name}] {n_task} of {len(tasks)} tasks, {len(done)} of {len(rows)} requests answered")
    pred_path.write_text("\n".join(json.dumps(r, default=str) for r in rows) + "\n", encoding="utf-8")
    return {"run": spec.name, "rows": len(rows), "requests": dict(counts), "errors": sum(r["status"] == "error" for r in rows),
            "not_sent": sum(r["status"] == "not_sent" for r in rows)}


# ------------------------------------------------------------------------------------------------ analysis
def _wilson(k: int, n: int, z: float = 1.959963984540054) -> Optional[List[float]]:
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def _prop(k: int, n: int) -> Dict[str, Any]:
    return {"k": int(k), "n": int(n), "rate": (k / n) if n else None, "wilson95": _wilson(k, n)}


def _boot_mean(values: List[float], clusters: List[str], rng, n_boot: int) -> Optional[List[float]]:
    """Percentile interval of the mean, resampling clusters (base scenes) with replacement."""
    if not values:
        return None
    ids = sorted(set(clusters))
    ix = {c: i for i, c in enumerate(ids)}
    s, n = np.zeros(len(ids)), np.zeros(len(ids))
    for v, c in zip(values, clusters):
        s[ix[c]] += v; n[ix[c]] += 1
    draw = rng.integers(0, len(ids), size=(n_boot, len(ids)))
    vals = s[draw].sum(1) / np.maximum(n[draw].sum(1), 1)
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def _sign_flip(values: List[float], clusters: List[str], rng, n_perm: int = 20000) -> Optional[float]:
    """Two-sided sign-flip permutation p for mean(values) = 0, flipping whole clusters."""
    net = defaultdict(float)
    for v, c in zip(values, clusters):
        net[c] += v
    d = np.array([v for v in net.values() if v != 0])
    if d.size == 0:
        return 1.0 if values else None
    obs = abs(d.sum())
    signs = rng.integers(0, 2, size=(n_perm, d.size)) * 2 - 1
    return float((np.sum(np.abs(signs @ d) >= obs - 1e-9) + 1) / (n_perm + 1))


def _group(rows: List[Dict[str, Any]], rng, n_boot: int) -> Dict[str, Any]:
    by_task: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_task[r["task_id"]].append(r)
    complete = {t: rs for t, rs in by_task.items() if len(rs) == rs[0]["k"] and all(r["status"] == "ok" for r in rs)}
    answered_all = {t: rs for t, rs in complete.items() if all(r["chosen_position"] is not None and not r["abstain"] for r in rs)}
    out: Dict[str, Any] = {"tasks": len(by_task), "requests": len(rows), "answered_requests": sum(r["status"] == "ok" for r in rows),
                           "failed_requests": sum(r["status"] == "error" for r in rows), "not_sent": sum(r["status"] == "not_sent" for r in rows),
                           "tasks_complete": len(complete), "tasks_answered_in_every_order": len(answered_all),
                           "abstentions": sum(r["abstain"] for r in rows if r["status"] == "ok"),
                           "unmatched": sum(r["status"] == "ok" and not r["abstain"] and r["chosen_position"] is None for r in rows),
                           "answer_forms": dict(Counter(r["answer_form"] for r in rows if r["status"] == "ok" and not r["abstain"]))}
    # 1. first-option rate on tasks answered in every order: exactly 1/k for a position-blind model
    xs, cl, first = [], [], 0
    for t, rs in answered_all.items():
        for r in rs:
            hit = r["chosen_position"] == 1
            first += hit
            xs.append((1.0 if hit else 0.0) - 1 / r["k"]); cl.append(r["base_scene_id"])
    n_req = len(xs)
    ci = _boot_mean(xs, cl, rng, n_boot)
    out["first_option_rate"] = {**_prop(first, n_req), "expected_if_position_blind": (float(np.mean([1 / rs[0]["k"] for rs in answered_all.values() for _ in rs])) if n_req else None),
                                "excess_points": 100 * float(np.mean(xs)) if xs else None, "excess_ci95_points": [100 * ci[0], 100 * ci[1]] if ci else None,
                                "sign_flip_p": _sign_flip(xs, cl, rng)}
    # selection by position, per number of options
    sel: Dict[str, Dict[str, int]] = {}
    for rs in answered_all.values():
        for r in rs:
            sel.setdefault(str(r["k"]), Counter())[str(r["chosen_position"])] += 1
    out["chosen_position_counts_by_k"] = {k: {p: v[p] for p in sorted(v, key=int)} for k, v in sorted(sel.items(), key=lambda kv: int(kv[0]))}
    # 2. consistency across orders
    n_all = len(answered_all)
    same_content = sum(1 for rs in answered_all.values() if len({r["answer"] for r in rs}) == 1)
    same_position = sum(1 for rs in answered_all.values() if len({r["chosen_position"] for r in rs}) == 1)
    chance_same = float(np.mean([(1 / rs[0]["k"]) ** (rs[0]["k"] - 1) for rs in answered_all.values()])) if n_all else None
    out["same_option_in_every_order"] = {**_prop(same_content, n_all), "expected_if_choice_were_random": chance_same}
    out["same_position_in_every_order"] = {**_prop(same_position, n_all), "expected_if_choice_were_random": chance_same}
    abst = [rs for rs in complete.values() if any(r["abstain"] for r in rs)]
    out["abstention_consistency"] = {"tasks_with_any_abstention": len(abst), "abstained_in_every_order": sum(1 for rs in abst if all(r["abstain"] for r in rs))}
    # 3. accuracy by where the reference is listed (answerable, complete tasks; every request counts)
    ans = {t: rs for t, rs in complete.items() if rs[0]["expected_behavior"] == "answer"}
    by_pos: Dict[str, Counter] = {}
    d, dcl = [], []
    for rs in ans.values():
        k = rs[0]["k"]
        for r in rs:
            c = by_pos.setdefault(str(k), Counter())
            c[f"{r['reference_position']}_n"] += 1
            c[f"{r['reference_position']}_correct"] += r["correct"]
        at1 = [r["correct"] for r in rs if r["reference_position"] == 1]
        other = [r["correct"] for r in rs if r["reference_position"] != 1]
        if at1 and other:
            d.append(float(np.mean(at1)) - float(np.mean(other))); dcl.append(rs[0]["base_scene_id"])
    out["accuracy_by_reference_position_by_k"] = {k: {str(p): _prop(c[f"{p}_correct"], c[f"{p}_n"]) for p in range(1, int(k) + 1)} for k, c in sorted(by_pos.items(), key=lambda kv: int(kv[0]))}
    ci2 = _boot_mean(d, dcl, rng, n_boot)
    out["accuracy_reference_first_minus_elsewhere"] = {"tasks": len(d), "points": 100 * float(np.mean(d)) if d else None,
                                                       "ci95_points": [100 * ci2[0], 100 * ci2[1]] if ci2 else None, "sign_flip_p": _sign_flip(d, dcl, rng)}
    # 4. what the dataset order alone would have scored, against the average over all orders (answerable, complete tasks)
    if ans:
        s0 = [next(r["correct"] for r in rs if r["shift"] == 0) for rs in ans.values()]
        avg = [float(np.mean([r["correct"] for r in rs])) for rs in ans.values()]
        out["accuracy_dataset_order_vs_all_orders"] = {"tasks": len(ans), "dataset_order": _prop(int(sum(s0)), len(s0)), "mean_over_orders": float(np.mean(avg)),
                                                       "difference_points": 100 * (float(np.mean(s0)) - float(np.mean(avg)))}
    # yes / no: the two orders of each task
    if rows and all(r["k"] == 2 for r in rows):
        joint = Counter()
        for rs in complete.values():
            a = {r["shift"]: ("abstain" if r["abstain"] else (r["answer"] if r["answer"] is not None else "unmatched")) for r in rs}
            joint[f"{a[0]} -> {a[1]}"] += 1
        out["replies_dataset_order_then_reversed"] = dict(joint)
    return out


def summarise(rows: List[Dict[str, Any]], n_boot: int = 5000, seed: int = 20261201, exclude_tasks: Optional[set] = None) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)
    exclude_tasks = exclude_tasks or set()
    out: Dict[str, Any] = {"order_classes": CLASS_TEXT, "models": {}}
    for run in sorted({r["run"] for r in rows}):
        mine = [r for r in rows if r["run"] == run and r["task_id"] not in exclude_tasks]
        m: Dict[str, Any] = {"overall": _group(mine, rng, n_boot), "by_class": {}, "by_template": {}}
        for cls in CLASSES:
            rs = [r for r in mine if r["order_class"] == cls]
            if rs:
                m["by_class"][cls] = _group(rs, rng, n_boot)
        for tpl in sorted({r["template"] for r in mine}):
            m["by_template"][tpl] = _group([r for r in mine if r["template"] == tpl], rng, n_boot)
        un = [r for r in mine if r["expected_behavior"] == "abstain"]
        if un:
            m["unobservable_tasks"] = _group(un, rng, n_boot)
        out["models"][run] = m
    return out


def sensitivity(rows: List[Dict[str, Any]], ablation_ids: set, n_boot: int = 5000) -> Dict[str, Any]:
    """Pre-specified sensitivity analyses of the first-option excess, by model and order class."""
    def excess(rs):
        return {cls: g["first_option_rate"] for cls, g in summarise(rs, n_boot)["models"].get(rs[0]["run"], {}).get("by_class", {}).items()} if rs else {}
    out: Dict[str, Any] = {}
    for run in sorted({r["run"] for r in rows}):
        mine = [r for r in rows if r["run"] == run]
        out[run] = {
            "without_tasks_of_the_phase5_ablation_subset": excess([r for r in mine if r["task_id"] not in ablation_ids]),
            "without_count_occluded": excess([r for r in mine if r["template"] != "count_occluded"]),
            "replies_given_as_option_text_only": excess([r for r in mine if not (r["status"] == "ok" and not r["abstain"] and r["answer_form"] in ("option_number", "numbered_line"))]),
        }
    return out


def _reading(fr: Dict[str, Any]) -> str:
    ci = fr.get("excess_ci95_points")
    if not ci or fr.get("excess_points") is None:
        return "not estimable"
    if ci[0] > 0:
        return "prefers the first-listed option"
    if ci[1] < 0:
        return "avoids the first-listed option"
    return "no detectable first-option effect"


def findings(summary: Dict[str, Any]) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for run, m in summary["models"].items():
        lines = []
        for cls, g in m["by_class"].items():
            fr = g["first_option_rate"]
            if not fr["n"]:
                lines.append(f"{CLASS_TEXT[cls]}: no task was answered in every order; not estimable.")
                continue
            ci = fr["excess_ci95_points"]
            so, sp = g["same_option_in_every_order"], g["same_position_in_every_order"]
            lines.append(f"{CLASS_TEXT[cls]}: first-option rate {fr['k']} of {fr['n']} ({100 * fr['rate']:.0f}%) against {100 * fr['expected_if_position_blind']:.0f}% "
                         f"if position were ignored, {fr['excess_points']:+.1f} points [{ci[0]:+.1f}, {ci[1]:+.1f}]: {_reading(fr)}. "
                         f"Same option in every order {so['k']} of {so['n']}; same position in every order {sp['k']} of {sp['n']}.")
        out[run] = lines
    return out


def _fmt_ci(ci) -> str:
    return f"[{ci[0]:+.1f}, {ci[1]:+.1f}]" if ci else ""


def write_report(summary: Dict[str, Any], sens: Dict[str, Any], subset: Dict[str, Any], sessions: Dict[str, Any], path: Path) -> None:
    L: List[str] = []
    add = L.append
    add("# Option-permutation experiment (Phase 6): results\n")
    add(f"_Development tasks only ({subset['size']} tasks, subset `{subset['name']}`, {subset['composition']['requests_per_model']} requests per model). "
        "Exploratory. Each task asked in every cyclic order of its options; image, question, option set, prompts, parser, scorer and "
        "model settings unchanged. See `DESIGN.md`._\n")
    add("## What was completed\n")
    add("| Model | Requests | Answered | Failed | Not sent (time) | Tasks with every order answered by the model | Abstentions | Unmatched answers |\n|---|---:|---:|---:|---:|---:|---:|---:|")
    for run, m in summary["models"].items():
        o = m["overall"]
        add(f"| {run} | {o['requests']} | {o['answered_requests']} | {o['failed_requests']} | {o['not_sent']} | {o['tasks_answered_in_every_order']} of {o['tasks']} | {o['abstentions']} | {o['unmatched']} |")
    add("\nA model with no answered request has no result below; a failed request is counted, never scored as wrong and never dropped.\n")
    add("## Primary measure: first-option rate against 1/k\n")
    add("On tasks the model answered in every order. A model that ignores position picks option 1 in exactly 1/k of these "
        "requests. Excess in points, 95% interval from resampling base scenes, two-sided sign-flip p over scenes.\n")
    add("| Model | Options | Tasks | First-option rate | Expected | Excess (points) | 95% CI | p | Reading |\n|---|---|---:|---|---:|---:|---|---:|---|")
    for run, m in summary["models"].items():
        for cls, g in m["by_class"].items():
            fr = g["first_option_rate"]
            if not fr["n"]:
                add(f"| {run} | {CLASS_TEXT[cls]} | 0 | | | | | | not estimable |")
                continue
            add(f"| {run} | {CLASS_TEXT[cls]} | {g['tasks_answered_in_every_order']} | {fr['k']} of {fr['n']} ({100 * fr['rate']:.0f}%) | {100 * fr['expected_if_position_blind']:.0f}% | "
                f"{fr['excess_points']:+.1f} | {_fmt_ci(fr['excess_ci95_points'])} | {fr['sign_flip_p']:.3f} | {_reading(fr)} |")
    add("\n## Consistency across orders\n")
    add("| Model | Options | Tasks answered in every order | Same option in every order | Same position in every order | Expected for a random choice | Abstained in some orders: in all of them |\n|---|---|---:|---|---|---:|---|")
    for run, m in summary["models"].items():
        for cls, g in m["by_class"].items():
            so, sp, ab = g["same_option_in_every_order"], g["same_position_in_every_order"], g["abstention_consistency"]
            pct = lambda p: f"{p['k']} ({100 * p['rate']:.0f}%)" if p["n"] else "n/a"  # noqa: E731
            add(f"| {run} | {CLASS_TEXT[cls]} | {so['n']} | {pct(so)} | {pct(sp)} | {100 * (so['expected_if_choice_were_random'] or 0):.1f}% | "
                f"{ab['abstained_in_every_order']} of {ab['tasks_with_any_abstention']} |")
    add("\n## Accuracy by where the reference is listed\n")
    add("Answerable tasks with every order answered by the system (abstentions and unmatched answers count as not correct). "
        "Each task contributes one request at each position.\n")
    add("| Model | Options | k | Accuracy with the reference at position 1, 2, ... | Reference first minus elsewhere (points) | 95% CI | p |\n|---|---|---:|---|---:|---|---:|")
    for run, m in summary["models"].items():
        for cls, g in m["by_class"].items():
            gap = g["accuracy_reference_first_minus_elsewhere"]
            for k, byp in g["accuracy_by_reference_position_by_k"].items():
                cells = ", ".join(f"{p['k']}/{p['n']}" for p in byp.values())
                add(f"| {run} | {CLASS_TEXT[cls]} | {k} | {cells} | " + (f"{gap['points']:+.1f} | {_fmt_ci(gap['ci95_points'])} | {gap['sign_flip_p']:.3f} |" if gap["points"] is not None else " | | |"))
    add("\n(The difference column is per order class, pooled over k; it repeats on each k row.)\n")
    add("## Chosen position, by number of options\n")
    add("| Model | Options | k | Times each position was chosen (1, 2, ...) |\n|---|---|---:|---|")
    for run, m in summary["models"].items():
        for cls, g in m["by_class"].items():
            for k, c in g["chosen_position_counts_by_k"].items():
                add(f"| {run} | {CLASS_TEXT[cls]} | {k} | {', '.join(str(c.get(str(p), 0)) for p in range(1, int(k) + 1))} |")
    add("\n## Yes/no: the two orders of each task\n")
    add("| Model | Dataset order (yes, no) -> reversed (no, yes) |\n|---|---|")
    for run, m in summary["models"].items():
        j = (m["by_class"].get("fixed_yes_no") or {}).get("replies_dataset_order_then_reversed")
        if j:
            add(f"| {run} | {', '.join(f'{k}: {v}' for k, v in sorted(j.items(), key=lambda kv: -kv[1]))} |")
    add("\n## By template\n")
    add("| Model | Template | Tasks answered in every order | First-option rate | Expected | Excess (points) [95% CI] | Same option in every order |\n|---|---|---:|---|---:|---|---|")
    for run, m in summary["models"].items():
        for tpl, g in m["by_template"].items():
            fr, so = g["first_option_rate"], g["same_option_in_every_order"]
            if not fr["n"]:
                add(f"| {run} | {tpl} | 0 | | | | |")
                continue
            add(f"| {run} | {tpl} | {so['n']} | {fr['k']} of {fr['n']} | {100 * fr['expected_if_position_blind']:.0f}% | {fr['excess_points']:+.1f} {_fmt_ci(fr['excess_ci95_points'])} | {so['k']} of {so['n']} |")
    add("\n## What the dataset order alone would have scored\n")
    add("The first order of each task is the order of the dataset, i.e. the request of the frozen protocols. Against the mean over all orders (answerable tasks):\n")
    add("| Model | Options | Tasks | Dataset order | Mean over orders | Difference (points) |\n|---|---|---:|---|---:|---:|")
    for run, m in summary["models"].items():
        for cls, g in m["by_class"].items():
            a = g.get("accuracy_dataset_order_vs_all_orders")
            if a:
                add(f"| {run} | {CLASS_TEXT[cls]} | {a['tasks']} | {a['dataset_order']['k']} of {a['dataset_order']['n']} | {100 * a['mean_over_orders']:.1f}% | {a['difference_points']:+.1f} |")
    add("\n## Sensitivity analyses (specified before the run)\n")
    add("| Model | Analysis | Options | First-option rate | Excess (points) [95% CI] |\n|---|---|---|---|---|")
    for run, s in sens.items():
        for name, by in s.items():
            for cls, fr in by.items():
                if fr["n"]:
                    add(f"| {run} | {name.replace('_', ' ')} | {CLASS_TEXT[cls]} | {fr['k']} of {fr['n']} | {fr['excess_points']:+.1f} {_fmt_ci(fr['excess_ci95_points'])} |")
    if sessions:
        add("\n## The dataset order against the Phase 5 ablation\n")
        add("Tasks that were also in the Phase 5 ablation subset were asked in the dataset order there too (condition `full`), by the same configuration:\n")
        add("| Model | Earlier results | Tasks in both | Identical reply text | Same scored answer |\n|---|---|---:|---:|---:|")
        for run, c in sessions.items():
            add(f"| {run} | `{c['earlier_results']}` | {c['tasks']} | {c['same_text']} | {c['same_answer']} |")
    add("\n## Answer forms\n")
    add("| Model | Option text | Option number | Numbered line | Other |\n|---|---:|---:|---:|---:|")
    for run, m in summary["models"].items():
        f = m["overall"]["answer_forms"]
        add(f"| {run} | {f.get('option_text', 0)} | {f.get('option_number', 0)} | {f.get('numbered_line', 0)} | {f.get('other', 0) + f.get('count_not_listed', 0)} |")
    add("\nAn answer given as an option number is read by position by the frozen parser; the sensitivity analysis above leaves such replies out.\n")
    add("## Findings by model\n")
    for run, lines in findings(summary).items():
        add(f"**{run}**\n")
        for x in lines:
            add(f"- {x}")
        add("")
    add("_A position effect is stated only where the scene-resampled interval of the excess excludes zero. Classes are not adjusted "
        "for multiple comparisons; there are four per model. Development tasks, one prompt, one run per model; not a benchmark score._")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def compare_with_ablation(rows: List[Dict[str, Any]], out_dir: Path, earlier: Dict[str, str]) -> Dict[str, Any]:
    out = {}
    for run, root in (earlier or {}).items():
        mine = {r["task_id"]: r for r in rows if r["run"] == run and r["shift"] == 0 and r["status"] == "ok"}
        d = Path(root) / "raw_responses" / run / "full"
        if not d.exists() or not mine:
            continue
        same_text = same_answer = n = 0
        for tid in mine:
            f = d / f"{tid}.json"
            if not f.exists():
                continue
            a = json.loads(f.read_text())
            b = json.loads((out_dir / "raw_responses" / run / f"{tid}__s0.json").read_text())
            if a.get("status") != "ok":
                continue
            n += 1
            same_text += (a.get("response_text") == b.get("response_text"))
            task0 = _TASKS[tid]                                     # both requests list the options in the dataset order
            same_answer += (parsing.parse_response(a.get("response_text"), task0)["answer"] == parsing.parse_response(b.get("response_text"), task0)["answer"])
        if n:
            out[run] = {"earlier_results": root, "tasks": n, "same_text": same_text, "same_answer": same_answer}
    return out


_TASKS: Dict[str, Dict[str, Any]] = {}


def _load_tasks(dataset_root: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in (Path(dataset_root) / "questions" / "tasks.jsonl").read_text().splitlines() if line.strip()]


def model_specs(cfg: Dict[str, Any]) -> List[ModelSpec]:
    """Model settings are read from each model's frozen protocol file, so they cannot drift from the held-out runs."""
    specs = []
    for m in cfg["models"]:
        if not m.get("enabled", True):
            continue
        proto = json.loads(Path(m["protocol"]).read_text())
        entry = proto["models"][m["name"]]
        specs.append(ModelSpec(name=m["name"], provider=entry["provider"], model=entry["model"], params=dict(entry["params"])))
    return specs


def main(argv: Optional[List[str]] = None) -> int:
    import yaml
    ap = argparse.ArgumentParser(description="Balanced option-permutation experiment on development tasks.")
    ap.add_argument("command", choices=["select", "run", "report"])
    ap.add_argument("--config", default="experiments/phase6_order_and_review/permutation/permutation.yaml")
    ap.add_argument("--dataset", default="dataset_v3")
    ap.add_argument("--models", default=None, help="comma-separated run names (default: every enabled model)")
    ap.add_argument("--limit", type=int, default=None, help="first N tasks of each order class only (smoke test)")
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(Path(args.config).read_text())
    root, out_dir = Path(args.dataset), Path(cfg["results_root"])
    subset_path = Path(cfg["subset_file"])
    tasks = _load_tasks(root)
    _TASKS.update({t["task_id"]: t for t in tasks})
    if args.command == "select":
        exclude = set()
        for f in cfg.get("exclude_subsets", []):
            exclude |= set(json.loads(Path(f).read_text())["task_ids"])
        subset = select_tasks(tasks, cfg["design"], seed=int(cfg.get("seed", 23)), exclude=exclude)
        subset["dataset_tasks_sha256"] = hashlib.sha256((root / "questions" / "tasks.jsonl").read_bytes()).hexdigest()
        subset["excluded_subsets"] = cfg.get("exclude_subsets", [])
        overlap = {}
        for f in cfg.get("report_overlap_with", []):
            overlap[f] = len(set(json.loads(Path(f).read_text())["task_ids"]) & set(subset["task_ids"]))
        subset["overlap_with"] = overlap
        subset_path.parent.mkdir(parents=True, exist_ok=True)
        subset_path.write_text(json.dumps(subset, indent=1), encoding="utf-8")
        print(json.dumps({k: subset[k] for k in ("name", "size", "composition", "shortfalls", "overlap_with", "task_ids_sha256")}, indent=1))
        return 0
    subset = json.loads(subset_path.read_text())
    by_id = {t["task_id"]: t for t in tasks}
    chosen = [by_id[i] for i in subset["task_ids"]]
    if args.limit:
        seen: Counter = Counter()
        chosen = [t for t in chosen if (seen.update([ORDER_CLASS[t["template"]]]) or seen[ORDER_CLASS[t["template"]]] <= args.limit)]
    if args.command == "run":
        from .ablation_backends import make_backend
        only = set(args.models.split(",")) if args.models else None
        deadline = float(os.environ["VISIPROBE_LOCAL_DEADLINE"]) if os.environ.get("VISIPROBE_LOCAL_DEADLINE") else None
        results = []
        for spec in model_specs(cfg):
            if only and spec.name not in only:
                continue
            try:
                backend = make_backend(spec)
                res = run_permutation(spec, backend, chosen, root, out_dir, deadline)
            except ProviderError as exc:
                res = {"run": spec.name, "not_run": str(exc)[:500]}
            results.append(res)
            print(json.dumps(res))
        summary_path = out_dir / "run_summary.json"
        kept = [r for r in (json.loads(summary_path.read_text()) if summary_path.exists() else []) if r.get("run") not in {x["run"] for x in results}]
        out_dir.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(json.dumps(kept + results, indent=1), encoding="utf-8")
        return 0
    rows = []
    for f in sorted((out_dir / "predictions").glob("*.jsonl")):
        rows += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    rows = [r for r in rows if r["task_id"] in set(subset["task_ids"])]
    if not rows:
        print("No replies found: the permutation experiment has not been run.")
        return 0
    n_boot = int(cfg.get("bootstrap_samples", 5000))
    summary = summarise(rows, n_boot)
    abl_ids = set()
    for f in cfg.get("report_overlap_with", []):
        abl_ids |= set(json.loads(Path(f).read_text())["task_ids"])
    sens = sensitivity(rows, abl_ids, n_boot)
    sessions = compare_with_ablation(rows, out_dir, cfg.get("compare_dataset_order_with", {}))
    summary.update({"findings": findings(summary), "sensitivity": sens, "dataset_order_against_phase5_ablation": sessions,
                    "subset": {k: subset[k] for k in ("name", "size", "split", "task_ids_sha256")}})
    (out_dir / "permutation_results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    write_report(summary, sens, subset, sessions, out_dir / "PERMUTATION_RESULTS.md")
    print(f"wrote {out_dir / 'PERMUTATION_RESULTS.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
