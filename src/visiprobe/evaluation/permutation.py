"""Balanced option-permutation experiment on development tasks (Phase 6).

Question: does the position at which an option is listed change which option a model chooses, with the scene, the
question and the set of options held fixed; with the image, and with the image withheld?

Each task is asked once in every cyclic rotation of its option list: k requests for a task with k options, the first
of which is the order of the dataset (and so the request of the frozen protocols). Across the k rotations every option
is listed at every position exactly once. If the probability of choosing an option does not depend on where it is
listed, every position is chosen equally often in expectation, whether the model's choice is stable or changes from
one order to the next. So:

  * a model that always picks the same option shows each position exactly once per task (rate 1/k);
  * a model whose choice changes with the order without favouring any position (answer instability) shows each position
    at 1/k on average, with scatter;
  * a model that favours a position shows that position above 1/k.

The position profile (each position's rate minus 1/k) therefore separates a position preference from instability; the
share of tasks whose answer changes across orders measures instability itself; and a repeat of the dataset-order
request, identical in every byte, measures how far the model's reply varies with nothing changed at all.

Two conditions, both as in the frozen protocols: `image` (the frozen system prompt and the image) and `image_withheld`
(the frozen image-withheld system prompt, which asks for a best guess and no abstention, and no image).

What stays fixed: the question text, the set of options, the system prompts, the user-prompt template, the parser and
the scorer (imported unchanged from the pinned files), and the model settings, which are read from each model's frozen
protocol file. What changes: only the order in which the options are listed, and, between conditions, the image.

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
import uuid
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from . import parsing, prompts
from .providers.base import ModelSpec, ProviderError

CONDITIONS = {"image": "the frozen system prompt and the image, as in the held-out runs",
              "image_withheld": "the frozen image-withheld system prompt (best guess, no abstention) and no image, as in the held-out control runs"}
EPS = 1e-9            # an interval counts as excluding zero only beyond this (a stable model gives intervals of width 0 at 0)
MIN_TASKS, MIN_SCENES = 5, 3   # below this a cell gets no direction: a scene bootstrap over one or two scenes has no width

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




def _raw_path(raw_dir: Path, cond: str, task_id: str, shift: int, repeat: int) -> Path:
    return raw_dir / cond / (f"{task_id}__s{shift}" + (f"__r{repeat}" if repeat else "") + ".json")


def plan_requests(tasks: List[Dict[str, Any]], conditions: List[str], repeat: bool) -> List[Dict[str, Any]]:
    """Every request, in the order sent: all orders of all tasks with the image, then without it, then the repeats."""
    plan = []
    for cond in conditions:
        for task in tasks:
            for shift, opts in enumerate(cyclic_orders(task["options"])):
                plan.append({"task": task, "condition": cond, "shift": shift, "options": opts, "repeat": 0})
    if repeat:
        for cond in conditions:
            for task in tasks:
                plan.append({"task": task, "condition": cond, "shift": 0, "options": list(task["options"]), "repeat": 1})
    return plan


def run_permutation(spec: ModelSpec, backend, tasks: List[Dict[str, Any]], dataset_root: Path, out_dir: Path,
                    conditions: Optional[List[str]] = None, repeat: bool = True, deadline: Optional[float] = None, log=print) -> Dict[str, Any]:
    """One model: every task in every cyclic order, in each condition, then one identical repeat of the dataset order.
    Resumable: a stored successful reply is never requested again. Failures are stored and counted, never dropped,
    never retried silently, never scored as wrong."""
    not_dev = [t["task_id"] for t in tasks if t.get("split") != "dev"]
    if not_dev:
        raise ValueError(f"the permutation experiment runs on development tasks only; {len(not_dev)} task(s) are from another split, e.g. {not_dev[0]}")
    conditions = list(conditions or CONDITIONS)
    unknown = [c for c in conditions if c not in CONDITIONS]
    if unknown:
        raise ValueError(f"unknown condition(s): {unknown}")
    systems = {c: prompts.system_prompt(c == "image_withheld") for c in conditions}
    session = uuid.uuid4().hex[:12]           # one per call of this function: tells a repeat sent after a restart from one sent in the same session
    raw_dir = out_dir / "raw_responses" / spec.name
    for c in conditions:
        (raw_dir / c).mkdir(parents=True, exist_ok=True)
    rows: List[Dict[str, Any]] = []
    counts: Counter = Counter()
    pred_path = out_dir / "predictions" / f"{spec.name}.jsonl"
    pred_path.parent.mkdir(parents=True, exist_ok=True)
    plan = plan_requests(tasks, conditions, repeat)
    for n, item in enumerate(plan, 1):
        task, cond, shift, opts, rep = item["task"], item["condition"], item["shift"], item["options"], item["repeat"]
        asked = {**task, "options": opts}
        blind = cond == "image_withheld"
        system = systems[cond]
        path = _raw_path(raw_dir, cond, task["task_id"], shift, rep)
        user = prompts.build_user_prompt(asked)
        image = Path(dataset_root) / task["image_path"]
        request_sha = hashlib.sha256(json.dumps({"system": system, "user": user, "image_sha256": None if blind else _sha(image)}, sort_keys=True).encode()).hexdigest()[:16]
        old = json.loads(path.read_text()) if path.exists() else None
        rec = old
        if old is None or old.get("status") != "ok":
            if deadline is not None and time.time() > deadline:
                counts["not_sent_time_budget"] += 1
                # an earlier failure stays what it was; a request never sent is reported as not sent
                rec = old if old is not None else {"status": "not_sent", "error": "time budget used up before this request"}
            else:
                rec = {"task_id": task["task_id"], "model": spec.model, "run": spec.name, "condition": cond, "shift": shift, "repeat": rep,
                       "prompt_version": prompts.PROMPT_VERSION, "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "session_id": session,
                       "request_sha256": request_sha,
                       "request": {"user_prompt": user, "system_prompt_sha256": hashlib.sha256(system.encode()).hexdigest()[:16],
                                   "image": None if blind else task["image_path"], "image_sha256": None if blind else _sha(image),
                                   "options_as_listed": opts, "dataset_order": list(task["options"]), "shift": shift, "params": spec.params}}
                try:
                    t0 = time.time()
                    res = backend.generate_images(system, user, [] if blind else [image], None)
                    rec.update({"status": "ok", "response_text": res["text"], "finish_reason": res.get("finish_reason"), "latency_s": round(time.time() - t0, 3),
                                "usage": {"input_tokens": res.get("input_tokens"), "output_tokens": res.get("output_tokens")},
                                "provider_meta": res.get("meta", {}), "model_version": res.get("model_version"), "error": None})
                except (ProviderError, ValueError) as exc:
                    rec.update({"status": "error", "response_text": None, "error": str(exc)[:600]})
                except Exception as exc:                       # anything unforeseen: a recorded failure, never a crashed run
                    rec.update({"status": "error", "response_text": None, "error": f"{type(exc).__name__}: {str(exc)[:500]}"})
                if old is not None:                            # a retried failure: the earlier attempt is kept, not overwritten
                    rec["previous_attempts"] = list(old.get("previous_attempts") or []) + [{k: v for k, v in old.items() if k != "previous_attempts"}]
                    counts["retried_after_failure"] += 1
                path.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
                counts["requested"] += 1
        else:
            counts["from_cache"] += 1
        ok = rec.get("status") == "ok"
        parsed = parsing.parse_response(rec.get("response_text") if ok else None, asked)
        scored = parsing.score(asked, parsed) if ok else {"outcome": "no_response", "correct": False}
        answerable = task["expected_behavior"] == "answer"
        rows.append({"task_id": task["task_id"], "run": spec.name, "condition": cond, "shift": shift, "repeat": rep, "k": len(opts),
                     "order_class": ORDER_CLASS[task["template"]], "template": task["template"], "category": task["category"],
                     "expected_behavior": task["expected_behavior"], "answer_type": task["answer_type"], "reference_answer": task["reference_answer"],
                     "reference_position": (opts.index(task["reference_answer"]) + 1) if answerable else None,
                     "options_as_listed": opts, "base_scene_id": task["base_scene_id"], "question_id": task.get("qgroup_id") or task["task_id"],
                     "status": rec.get("status"), "error": rec.get("error"),
                     "response_text_sha256": hashlib.sha256((rec.get("response_text") or "").encode()).hexdigest()[:16] if ok else None,
                     "request_sha256": request_sha, "session_id": rec.get("session_id"), "attempts": 1 + len(rec.get("previous_attempts") or []) if rec.get("status") != "not_sent" else 0,
                     "answer": parsed["answer"], "answer_raw": parsed.get("answer_raw"), "answer_form": answer_form(parsed.get("answer_raw"), opts, task["answer_type"]) if ok else None,
                     "chosen_position": (opts.index(parsed["answer"]) + 1) if parsed["answer"] in opts else None,
                     "abstain": bool(parsed["abstain"]), "confidence": parsed["confidence"], "parse_status": parsed["parse_status"] if ok else None,
                     "outcome": scored["outcome"], "correct": bool(scored["correct"]), "latency_s": rec.get("latency_s"),
                     "input_tokens": (rec.get("usage") or {}).get("input_tokens"), "peak_vram_mb": (rec.get("provider_meta") or {}).get("peak_vram_mb")})
        if n % 25 == 0 or n == len(plan):
            pred_path.write_text("\n".join(json.dumps(r, default=str) for r in rows) + "\n", encoding="utf-8")
            log(f"[{spec.name}] {n} of {len(plan)} requests ({sum(r['status'] == 'ok' for r in rows)} answered)")
    pred_path.write_text("\n".join(json.dumps(r, default=str) for r in rows) + "\n", encoding="utf-8")
    return {"run": spec.name, "rows": len(rows), "requests": dict(counts), "errors": sum(r["status"] == "error" for r in rows),
            "not_sent": sum(r["status"] == "not_sent" for r in rows), "conditions": conditions, "repeat": repeat}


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


def _boot_mean(values: List[float], clusters: List[str], rng, n_boot: int, weights: Optional[List[float]] = None) -> Optional[List[float]]:
    """Percentile interval of the (weighted) mean, resampling clusters (base scenes) with replacement."""
    if not values:
        return None
    w = weights or [1.0] * len(values)
    ids = sorted(set(clusters))
    ix = {c: i for i, c in enumerate(ids)}
    s, n = np.zeros(len(ids)), np.zeros(len(ids))
    for v, c, wi in zip(values, clusters, w):
        s[ix[c]] += wi * v; n[ix[c]] += wi
    draw = rng.integers(0, len(ids), size=(n_boot, len(ids)))
    vals = s[draw].sum(1) / np.maximum(n[draw].sum(1), 1e-12)
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def _sign_flip(values: List[float], clusters: List[str], rng, n_perm: int = 20000, weights: Optional[List[float]] = None) -> Optional[float]:
    """Two-sided sign-flip permutation p for a (weighted) mean of 0, flipping whole clusters."""
    w = weights or [1.0] * len(values)
    net = defaultdict(float)
    for v, c, wi in zip(values, clusters, w):
        net[c] += wi * v
    d = np.array([v for v in net.values() if abs(v) > EPS])
    if d.size == 0:
        return 1.0 if values else None
    obs = abs(d.sum())
    signs = rng.integers(0, 2, size=(n_perm, d.size)) * 2 - 1
    return float((np.sum(np.abs(signs @ d) >= obs - 1e-9) + 1) / (n_perm + 1))


def _holm(ps: List[Optional[float]]) -> List[Optional[float]]:
    idx = sorted((p, i) for i, p in enumerate(ps) if p is not None)
    out: List[Optional[float]] = [None] * len(ps)
    running, m = 0.0, len(idx)
    for r, (p, i) in enumerate(idx):
        running = max(running, min(1.0, (m - r) * p))
        out[i] = running
    return out


def _direction(ci: Optional[List[float]]) -> int:
    if not ci:
        return 0
    return 1 if ci[0] > EPS else -1 if ci[1] < -EPS else 0


def question_weights(task_ids, question_of: Dict[str, str]) -> Dict[str, float]:
    """1 / (number of these tasks that are views of the same question): every question weighs 1 in total, whatever its
    number of camera views. In the image-withheld arm the views of a question are byte-identical requests, so this
    counts each distinct question once; in the image arm it averages over the views."""
    tids = list(dict.fromkeys(task_ids))
    m = Counter(question_of[t] for t in tids)
    return {t: 1.0 / m[question_of[t]] for t in tids}


def _counts(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    """Raw counts and the analytical sample: requests, distinct requests, tasks, questions, scenes."""
    return {"requests": len(rows), "distinct_requests": len({r.get("request_sha256") or (r["task_id"], r["shift"]) for r in rows}),
            "tasks": len({r["task_id"] for r in rows}), "questions": len({r["question_id"] for r in rows}), "scenes": len({r["base_scene_id"] for r in rows})}


def _excess(rows: List[Dict[str, Any]], hit, rng, n_boot: int, weights: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """Question-weighted mean of 1[hit] - 1/k over requests, with scene-bootstrap interval and sign-flip p.
    `rate` and the excess are weighted (each question counts once); `k` and `n` are raw request counts."""
    wq = weights if weights is not None else question_weights([r["task_id"] for r in rows], {r["task_id"]: r["question_id"] for r in rows})
    w = [wq[r["task_id"]] for r in rows]
    xs = [(1.0 if hit(r) else 0.0) - 1 / r["k"] for r in rows]
    cl = [r["base_scene_id"] for r in rows]
    ci = _boot_mean(xs, cl, rng, n_boot, w)
    sw = sum(w)
    c = _counts(rows)
    raw_hits = sum(1 for r in rows if hit(r))
    return {"k": raw_hits, "n": len(rows), "rate": (sum(wi for wi, r in zip(w, rows) if hit(r)) / sw) if rows else None,
            "rate_every_view_counted": (raw_hits / len(rows)) if rows else None,
            "expected_if_position_blind": (sum(wi / r["k"] for wi, r in zip(w, rows)) / sw) if rows else None,
            "excess_points": 100 * float(np.dot(w, xs) / sw) if rows else None, "excess_ci95_points": [100 * ci[0], 100 * ci[1]] if ci else None,
            "excess_points_every_view_counted": 100 * float(np.mean(xs)) if rows else None,
            "sign_flip_p": _sign_flip(xs, cl, rng, weights=w) if rows else None, **c,
            "estimable": c["questions"] >= MIN_TASKS and c["scenes"] >= MIN_SCENES}


def _wshare(task_flags: Dict[str, bool], weights: Dict[str, float]) -> Dict[str, Any]:
    """Question-weighted share of tasks with a property, with raw counts."""
    n = len(task_flags)
    sw = sum(weights[t] for t in task_flags)
    return {"k": sum(1 for v in task_flags.values() if v), "n": n, "rate": (sum(weights[t] for t, v in task_flags.items() if v) / sw) if n else None}


def _profile(rows: List[Dict[str, Any]], rng, n_boot: int) -> Dict[str, Any]:
    """For each number of options k and each position p: question-weighted share of requests choosing p, minus 1/k
    (Holm over the positions of each k)."""
    out = {}
    for k in sorted({r["k"] for r in rows}):
        rk = [r for r in rows if r["k"] == k]
        wq = question_weights([r["task_id"] for r in rk], {r["task_id"]: r["question_id"] for r in rk})
        entries = [_excess(rk, lambda r, p=p: r["chosen_position"] == p, rng, n_boot, wq) for p in range(1, k + 1)]
        for e, ph in zip(entries, _holm([e["sign_flip_p"] for e in entries])):
            e["p_holm"] = ph
            # a position is named only if its interval excludes zero AND its Holm-adjusted p is below 0.05 (k positions are tested at once)
            e["direction"] = (_direction([x / 100 for x in e["excess_ci95_points"]] if e["excess_ci95_points"] else None)
                              if e["estimable"] and ph is not None and ph < 0.05 else 0)
        out[str(k)] = {**_counts(rk), "positions": {str(p): e for p, e in enumerate(entries, 1)}}
    return out


def _group(rows: List[Dict[str, Any]], rng, n_boot: int) -> Dict[str, Any]:
    main = [r for r in rows if not r["repeat"]]
    by_task: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in main:
        by_task[r["task_id"]].append(r)
    question_of = {r["task_id"]: r["question_id"] for r in rows}
    complete = {t: rs for t, rs in by_task.items() if len(rs) == rs[0]["k"] and all(r["status"] == "ok" for r in rs)}
    answered_all = {t: rs for t, rs in complete.items() if all(r["chosen_position"] is not None and not r["abstain"] for r in rs)}
    req_all = [r for rs in answered_all.values() for r in rs]
    w_all = question_weights(list(answered_all), question_of)
    ok_rows = [r for r in main if r["status"] == "ok"]
    out: Dict[str, Any] = {
        "raw": {**_counts(main), "answered_requests": len(ok_rows), "failed_requests": sum(r["status"] == "error" for r in main),
                "not_sent": sum(r["status"] == "not_sent" for r in main), "repeats": sum(1 for r in rows if r["repeat"]),
                "abstentions": sum(r["abstain"] for r in ok_rows), "unmatched": sum(not r["abstain"] and r["chosen_position"] is None for r in ok_rows),
                "answer_forms": dict(Counter(r["answer_form"] for r in ok_rows if not r["abstain"]))},
        "analytical_sample": {**_counts(req_all), "note": "tasks answered in every order; each question weighs 1 in total, split over its views"},
    }
    # legacy flat fields kept for readers of earlier versions of this file
    out.update({"tasks": out["raw"]["tasks"], "requests": out["raw"]["requests"], "answered_requests": out["raw"]["answered_requests"],
                "failed_requests": out["raw"]["failed_requests"], "not_sent": out["raw"]["not_sent"], "tasks_complete": len(complete),
                "tasks_answered_in_every_order": len(answered_all), "questions_answered_in_every_order": len({question_of[t] for t in answered_all}),
                "abstentions": out["raw"]["abstentions"], "unmatched": out["raw"]["unmatched"], "answer_forms": out["raw"]["answer_forms"]})
    # 1. primary: first-option rate on tasks answered in every order, each question counted once
    out["first_option_rate"] = _excess(req_all, lambda r: r["chosen_position"] == 1, rng, n_boot, w_all)
    # 2. the whole position profile
    out["position_profile"] = _profile(req_all, rng, n_boot)
    # 3. instability against position preference
    stable = {t: len({r["answer"] for r in rs}) == 1 for t, rs in answered_all.items()}
    locked = {t: len({r["chosen_position"] for r in rs}) == 1 for t, rs in answered_all.items()}
    chance_same = (sum(w_all[t] * (1 / rs[0]["k"]) ** (rs[0]["k"] - 1) for t, rs in answered_all.items()) / sum(w_all.values())) if answered_all else None
    n_q = len({question_of[t] for t in answered_all})
    out["same_option_in_every_order"] = {**_wshare(stable, w_all), "questions": n_q, "expected_if_choice_were_random": chance_same}
    out["same_position_in_every_order"] = {**_wshare(locked, w_all), "questions": n_q, "expected_if_choice_were_random": chance_same,
                                           "note": "for two options every task whose answer changes keeps its position, so this alone cannot tell instability from a position preference"}
    out["answer_changed_across_orders"] = {**_wshare({t: not v for t, v in stable.items()}, w_all), "questions": n_q}
    changed = {t: rs for t, rs in answered_all.items() if not stable[t]}
    ch_rows = [r for rs in changed.values() for r in rs]
    out["among_changed_tasks"] = {"tasks": len(changed), "questions": len({question_of[t] for t in changed}),
                                  "first_option_rate": _excess(ch_rows, lambda r: r["chosen_position"] == 1, rng, n_boot),
                                  "position_profile": _profile(ch_rows, rng, n_boot),
                                  "note": "if the changes favour no position, every position is chosen at 1/k here too; a favoured position shows above 1/k"}
    abst = [rs for rs in complete.values() if any(r["abstain"] for r in rs)]
    out["abstention_consistency"] = {"tasks_with_any_abstention": len(abst), "abstained_in_every_order": sum(1 for rs in abst if all(r["abstain"] for r in rs))}
    # 4. accuracy by where the reference is listed (answerable, complete tasks; every request counts; question-weighted)
    ans = {t: rs for t, rs in complete.items() if rs[0]["expected_behavior"] == "answer"}
    w_ans = question_weights(list(ans), question_of)
    by_pos: Dict[str, Dict[str, List[float]]] = {}
    d, dcl, dw = [], [], []
    for t, rs in ans.items():
        k = rs[0]["k"]
        for r in rs:
            e = by_pos.setdefault(str(k), {}).setdefault(str(r["reference_position"]), [0, 0, 0.0, 0.0])
            e[0] += r["correct"]; e[1] += 1; e[2] += w_ans[t] * r["correct"]; e[3] += w_ans[t]
        at1 = [r["correct"] for r in rs if r["reference_position"] == 1]
        other = [r["correct"] for r in rs if r["reference_position"] != 1]
        if at1 and other:
            d.append(float(np.mean(at1)) - float(np.mean(other))); dcl.append(rs[0]["base_scene_id"]); dw.append(w_ans[t])
    out["accuracy_by_reference_position_by_k"] = {k: {p: {"k": v[0], "n": v[1], "rate": (v[2] / v[3]) if v[3] else None} for p, v in sorted(ps.items(), key=lambda kv: int(kv[0]))}
                                                 for k, ps in sorted(by_pos.items(), key=lambda kv: int(kv[0]))}
    ci2 = _boot_mean(d, dcl, rng, n_boot, dw)
    out["accuracy_reference_first_minus_elsewhere"] = {"tasks": len(d), "questions": len({question_of[t] for t in ans}),
                                                       "points": 100 * float(np.dot(dw, d) / sum(dw)) if d else None,
                                                       "ci95_points": [100 * ci2[0], 100 * ci2[1]] if ci2 else None, "sign_flip_p": _sign_flip(d, dcl, rng, weights=dw) if d else None}
    if ans:
        s0 = {t: float(next(r["correct"] for r in rs if r["shift"] == 0)) for t, rs in ans.items()}
        avg = {t: float(np.mean([r["correct"] for r in rs])) for t, rs in ans.items()}
        sw = sum(w_ans.values())
        out["accuracy_dataset_order_vs_all_orders"] = {"tasks": len(ans), "questions": len({question_of[t] for t in ans}),
                                                       "dataset_order": {"k": int(sum(s0.values())), "n": len(s0), "rate": sum(w_ans[t] * s0[t] for t in ans) / sw},
                                                       "mean_over_orders": sum(w_ans[t] * avg[t] for t in ans) / sw,
                                                       "difference_points": 100 * sum(w_ans[t] * (s0[t] - avg[t]) for t in ans) / sw}
    if main and all(r["k"] == 2 for r in main):
        joint = Counter()
        for rs in complete.values():
            a = {r["shift"]: ("abstain" if r["abstain"] else (r["answer"] if r["answer"] is not None else "unmatched")) for r in rs}
            joint[f"{a[0]} -> {a[1]}"] += 1
        out["replies_dataset_order_then_reversed"] = dict(joint)
        out["replies_dataset_order_then_reversed_note"] = "raw task counts; a question with several views appears once per view"
    # 5. repeat control: the dataset-order request again, identical in every byte (raw requests: it is about requests)
    reps = {r["task_id"]: r for r in rows if r["repeat"] and r["status"] == "ok"}
    firsts = {r["task_id"]: r for r in main if r["shift"] == 0 and r["status"] == "ok"}
    both = [t for t in reps if t in firsts]
    out["repeat_of_dataset_order"] = {"tasks": len(both), "identical_reply_text": sum(1 for t in both if reps[t]["response_text_sha256"] == firsts[t]["response_text_sha256"]),
                                      "same_answer": sum(1 for t in both if (reps[t]["answer"], reps[t]["abstain"]) == (firsts[t]["answer"], firsts[t]["abstain"])),
                                      "same_session_as_original": sum(1 for t in both if reps[t].get("session_id") and reps[t].get("session_id") == firsts[t].get("session_id")),
                                      "note": "rotation 0 only: repeatability of that request, not of the other rotations; raw request counts"}
    by_req = defaultdict(list)
    for r in ok_rows:
        if r.get("request_sha256"):
            by_req[r["request_sha256"]].append(r)
    groups = [g for g in by_req.values() if len({r["task_id"] for r in g}) > 1]
    out["identical_requests_of_different_tasks"] = {"groups": len(groups), "requests": sum(len(g) for g in groups),
                                                    "groups_with_one_reply_text": sum(1 for g in groups if len({r["response_text_sha256"] for r in g}) == 1),
                                                    "all_within_one_question": all(len({r["question_id"] for r in g}) == 1 for g in groups)}
    return out


def _paired_condition_difference(rows: List[Dict[str, Any]], rng, n_boot: int) -> Optional[Dict[str, Any]]:
    """Per question (not per view): first-option share without the image minus with it. For each condition, a
    question's share is the mean over its views answered in every order in that condition (in the withheld arm the
    views are identical requests). Questions answered in both conditions enter once each; scenes are resampled."""
    share = {c: defaultdict(list) for c in CONDITIONS}
    scene, tasks_used = {}, {c: set() for c in CONDITIONS}
    for cond in CONDITIONS:
        by_task = defaultdict(list)
        for r in rows:
            if r["condition"] == cond and not r["repeat"]:
                by_task[r["task_id"]].append(r)
        for t, rs in by_task.items():
            if len(rs) == rs[0]["k"] and all(r["status"] == "ok" and r["chosen_position"] is not None and not r["abstain"] for r in rs):
                share[cond][rs[0]["question_id"]].append(float(np.mean([r["chosen_position"] == 1 for r in rs])))
                scene[rs[0]["question_id"]] = rs[0]["base_scene_id"]
                tasks_used[cond].add(t)
    qs = sorted(set(share["image"]) & set(share["image_withheld"]))
    if not qs:
        return None
    d = [float(np.mean(share["image_withheld"][q])) - float(np.mean(share["image"][q])) for q in qs]
    cl = [scene[q] for q in qs]
    ci = _boot_mean(d, cl, rng, n_boot)
    return {"questions": len(qs), "scenes": len(set(cl)), "tasks_with_image": len(tasks_used["image"]), "tasks_withheld": len(tasks_used["image_withheld"]),
            "points": 100 * float(np.mean(d)), "ci95_points": [100 * ci[0], 100 * ci[1]] if ci else None, "sign_flip_p": _sign_flip(d, cl, rng)}


def summarise(rows: List[Dict[str, Any]], n_boot: int = 5000, seed: int = 20261201) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)
    for r in rows:                                     # rows written before question ids were stored: fill them from the task file
        if not r.get("question_id"):
            r["question_id"] = (_TASKS.get(r["task_id"]) or {}).get("qgroup_id") or r["task_id"]
    out: Dict[str, Any] = {"order_classes": CLASS_TEXT, "conditions": CONDITIONS, "models": {},
                           "weighting": "each question weighs 1 in total, split equally over its camera views (in the image-withheld arm its views are "
                                        "identical requests, so each distinct question counts once); intervals resample base scenes"}
    for run in sorted({r["run"] for r in rows}):
        mine = [r for r in rows if r["run"] == run]
        m: Dict[str, Any] = {}
        for cond in [c for c in CONDITIONS if any(r["condition"] == c for r in mine)]:
            rc = [r for r in mine if r["condition"] == cond]
            e: Dict[str, Any] = {"overall": _group(rc, rng, n_boot), "by_class": {}, "by_template": {}}
            for cls in CLASSES:
                rs = [r for r in rc if r["order_class"] == cls]
                if rs:
                    e["by_class"][cls] = _group(rs, rng, n_boot)
            for tpl in sorted({r["template"] for r in rc}):
                e["by_template"][tpl] = _group([r for r in rc if r["template"] == tpl], rng, n_boot)
            un = [r for r in rc if r["expected_behavior"] == "abstain"]
            if un:
                e["unobservable_tasks"] = _group(un, rng, n_boot)
            m[cond] = e
        diff = {cls: _paired_condition_difference([r for r in mine if r["order_class"] == cls], rng, n_boot) for cls in CLASSES}
        m["image_withheld_minus_image"] = {cls: v for cls, v in diff.items() if v}
        out["models"][run] = m
    return out


def _every_view_counted(rows: List[Dict[str, Any]], n_boot: int) -> Dict[str, Any]:
    """The primary measure with every view (every task) counted, as in the design before this safeguard."""
    out = {}
    for run in sorted({r["run"] for r in rows}):
        mine = [dict(r, question_id=r["task_id"]) for r in rows if r["run"] == run]       # each task its own "question"
        s = summarise(mine, n_boot)["models"][run]
        out[run] = {cond: {cls: g["first_option_rate"] for cls, g in s[cond]["by_class"].items()} for cond in CONDITIONS if cond in s}
    return out


def sensitivity(rows: List[Dict[str, Any]], ablation_ids: set, n_boot: int = 5000) -> Dict[str, Any]:
    """Pre-specified sensitivity analyses of the first-option excess, by model, condition and order class."""
    def excess(rs):
        if not rs:
            return {}
        s = summarise(rs, n_boot)["models"].get(rs[0]["run"], {})
        return {cond: {cls: g["first_option_rate"] for cls, g in s[cond]["by_class"].items()} for cond in CONDITIONS if cond in s}
    every = _every_view_counted(rows, n_boot)
    out: Dict[str, Any] = {}
    for run in sorted({r["run"] for r in rows}):
        mine = [r for r in rows if r["run"] == run]
        out[run] = {
            "every_view_counted_once_per_task": every.get(run, {}),
            "without_tasks_of_the_phase5_ablation_subset": excess([r for r in mine if r["task_id"] not in ablation_ids]),
            "without_count_occluded": excess([r for r in mine if r["template"] != "count_occluded"]),
            "replies_given_as_option_text_only": excess([r for r in mine if not (r["status"] == "ok" and not r["abstain"] and r["answer_form"] in ("option_number", "numbered_line"))]),
        }
    return out


def _reading(fr: Dict[str, Any]) -> str:
    ci = fr.get("excess_ci95_points")
    if not ci or fr.get("excess_points") is None:
        return "not estimable"
    if not fr.get("estimable", True):
        return f"too few questions to tell ({fr.get('questions')} questions, {fr.get('scenes')} scenes)"
    d = _direction([x / 100 for x in ci])
    return "prefers the first-listed option" if d > 0 else "avoids the first-listed option" if d < 0 else "no detectable first-option effect"


def profile_reading(profile: Dict[str, Any]) -> str:
    """Which positions are chosen more or less often than 1/k (interval excludes zero and Holm p < 0.05), per number of options."""
    parts = []
    for k, e in profile.items():
        if e["questions"] < MIN_TASKS:
            continue
        up = [p for p, x in e["positions"].items() if x["direction"] > 0]
        down = [p for p, x in e["positions"].items() if x["direction"] < 0]
        if up or down:
            parts.append(f"k = {k}: " + "; ".join(([f"position {', '.join(up)} above 1/k"] if up else []) + ([f"position {', '.join(down)} below 1/k"] if down else [])))
    return " | ".join(parts) if parts else "no position chosen more or less often than 1/k"


def findings(summary: Dict[str, Any]) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for run, m in summary["models"].items():
        lines = []
        for cond in [c for c in CONDITIONS if c in m]:
            for cls, g in m[cond]["by_class"].items():
                fr = g["first_option_rate"]
                if not fr["n"]:
                    lines.append(f"{cond}, {CLASS_TEXT[cls]}: no task answered in every order; not estimable.")
                    continue
                ci = fr["excess_ci95_points"]
                ch = g["answer_changed_across_orders"]
                cf = g["among_changed_tasks"]["first_option_rate"]
                lines.append(f"{cond}, {CLASS_TEXT[cls]}: first-option rate {100 * fr['rate']:.0f}% against {100 * fr['expected_if_position_blind']:.0f}% "
                             f"({fr['questions']} questions; {fr['tasks']} tasks, {fr['n']} requests), {fr['excess_points']:+.1f} points [{ci[0]:+.1f}, {ci[1]:+.1f}]: "
                             f"{_reading(fr)}. Position profile: {profile_reading(g['position_profile'])}. Answer changed across orders: {100 * (ch['rate'] or 0):.0f}% "
                             f"of questions" + (f"; among those, option 1 at {100 * cf['rate']:.0f}% against {100 * cf['expected_if_position_blind']:.0f}%" if cf["n"] else "") + ".")
        out[run] = lines
    return out


def _fmt_ci(ci) -> str:
    return f"[{ci[0]:+.1f}, {ci[1]:+.1f}]" if ci else ""


def _fmt_p(p: float) -> str:
    """A p-value to three decimals. The sign-flip test draws 20,000 sign assignments, so it cannot return less than 1/20001: never print that as zero."""
    return "<0.001" if p < 0.0005 else f"{p:.3f}"


def write_report(summary: Dict[str, Any], sens: Dict[str, Any], subset: Dict[str, Any], sessions: Dict[str, Any], path: Path) -> None:
    L: List[str] = []
    add = L.append
    add("# Option-permutation experiment (Phase 6): results\n")
    add(f"_Development tasks only ({subset['size']} tasks, subset `{subset['name']}`). Exploratory. Each task asked in every cyclic order of its options, with the image "
        "and with it withheld, then the dataset order once more; question, option set, prompts, parser, scorer and model settings unchanged. See `DESIGN.md`._\n")
    add("**Weighting.** Every question weighs 1 in total, split equally over its camera views. Without the image the views of a question are "
        "byte-identical requests, so there each distinct question counts once; with the image the views are different pictures and are averaged. "
        "All intervals resample base scenes (every multi-view question lies in one scene). Rates and excesses below are question-weighted; raw "
        "request and task counts are given beside them and are never used as sample sizes.\n")
    add("## What was completed: raw requests and analytical sample\n")
    add("| Model | Condition | Requests sent (originals) | Distinct requests | Answered | Failed | Not sent (time) | Repeats | Tasks | Questions | Scenes | "
        "Analytical sample: questions (tasks) answered in every order | Abstentions | Unmatched answers |\n|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for run, m in summary["models"].items():
        for cond in [c for c in CONDITIONS if c in m]:
            o = m[cond]["overall"]
            raw, an = o["raw"], o["analytical_sample"]
            add(f"| {run} | {cond} | {raw['requests']} | {raw['distinct_requests']} | {raw['answered_requests']} | {raw['failed_requests']} | {raw['not_sent']} | {raw['repeats']} | "
                f"{raw['tasks']} | {raw['questions']} | {raw['scenes']} | {an['questions']} ({an['tasks']}) | {raw['abstentions']} | {raw['unmatched']} |")
    add("\nA failed request is counted, never scored as wrong and never dropped. Repeats are not counted in the first columns (see the repeat control).\n")
    add("## Primary measure: first-option rate against 1/k\n")
    add("On tasks the model answered in every order, each question counted once. A model whose choice does not depend on position, stable or not, picks "
        "option 1 at 1/k. Excess in points, 95% interval from resampling base scenes, two-sided sign-flip p over scenes.\n")
    add("The sign-flip test draws 20,000 random sign assignments over scenes, so the smallest p it can return is 1/20001 (about 0.00005). In every table below a p under 0.0005 "
        "is printed as <0.001; it is a bound set by the number of draws, not an exact probability and not zero. No p in this report is adjusted for the number of rows "
        "unless its column says so.\n")
    add("| Model | Condition | Options | Questions (tasks; requests) | Scenes | First-option rate | Expected | Excess (points) | 95% CI | p | Reading | Every view counted (excess) |\n"
        "|---|---|---|---|---:|---:|---:|---:|---|---:|---|---:|")
    for run, m in summary["models"].items():
        for cond in [c for c in CONDITIONS if c in m]:
            for cls, g in m[cond]["by_class"].items():
                fr = g["first_option_rate"]
                if not fr["n"]:
                    add(f"| {run} | {cond} | {CLASS_TEXT[cls]} | 0 | | | | | | | not estimable | |")
                    continue
                add(f"| {run} | {cond} | {CLASS_TEXT[cls]} | {fr['questions']} ({fr['tasks']}; {fr['n']}) | {fr['scenes']} | {100 * fr['rate']:.1f}% | {100 * fr['expected_if_position_blind']:.1f}% | "
                    f"{fr['excess_points']:+.1f} | {_fmt_ci(fr['excess_ci95_points'])} | {_fmt_p(fr['sign_flip_p'])} | {_reading(fr)} | {fr['excess_points_every_view_counted']:+.1f} |")
    add("\n## Position preference or answer instability?\n")
    add("A task whose answer changes from one order to another is unstable; whether the changes favour a position is shown by the position profile of "
        "those tasks' requests. With two options a changed answer always keeps its position, so only the direction (option 1 or option 2) tells a "
        "preference from instability.\n")
    add("| Model | Condition | Options | Questions (tasks) | Same option in every order | Answer changed | Among changed: questions (tasks) | Option 1 chosen | Expected | Excess (points) [95% CI] | Position profile, all requests |\n"
        "|---|---|---|---|---:|---:|---|---:|---:|---|---|")
    for run, m in summary["models"].items():
        for cond in [c for c in CONDITIONS if c in m]:
            for cls, g in m[cond]["by_class"].items():
                so, ch, ac = g["same_option_in_every_order"], g["answer_changed_across_orders"], g["among_changed_tasks"]
                cf = ac["first_option_rate"]
                if not so["n"]:
                    continue
                add(f"| {run} | {cond} | {CLASS_TEXT[cls]} | {so['questions']} ({so['n']}) | {100 * so['rate']:.0f}% | {100 * ch['rate']:.0f}% | {ac['questions']} ({ac['tasks']}) | "
                    + (f"{100 * cf['rate']:.0f}% | {100 * cf['expected_if_position_blind']:.0f}% | {cf['excess_points']:+.1f} {_fmt_ci(cf['excess_ci95_points'])}" if cf["n"] else "none changed | | ")
                    + f" | {profile_reading(g['position_profile'])} |")
    add("\n## Position profile\n")
    add("Each position's question-weighted share of requests minus 1/k (tasks answered in every order), with Holm's adjustment over the positions of each k.\n")
    add("| Model | Condition | Options | k | Excess per position, points [95% CI] (Holm p) |\n|---|---|---|---:|---|")
    for run, m in summary["models"].items():
        for cond in [c for c in CONDITIONS if c in m]:
            for cls, g in m[cond]["by_class"].items():
                for k, e in g["position_profile"].items():
                    add(f"| {run} | {cond} | {CLASS_TEXT[cls]} | {k} | " + "; ".join(f"{p}: {x['excess_points']:+.1f} {_fmt_ci(x['excess_ci95_points'])} ({_fmt_p(x['p_holm'])})"
                                                                                      for p, x in e["positions"].items()) + " |")
    add("\n## Repeat control\n")
    add("The dataset-order request sent a second time, identical in every byte. Greedy decoding should reproduce it; any difference is variation with nothing changed.\n")
    add("Rotation 0 only: it shows whether that exact request is reproduced, not whether the other rotations would be; using it for all of them assumes "
        "repeatability does not depend on the order. With greedy decoding a difference can only come from non-deterministic computation.\n")
    add("| Model | Condition | Tasks | Identical reply text | Same answer | Repeat sent in the same session as its original | Identical requests of different tasks: groups, of them one reply text |\n|---|---|---:|---:|---:|---:|---|")
    for run, m in summary["models"].items():
        for cond in [c for c in CONDITIONS if c in m]:
            r = m[cond]["overall"]["repeat_of_dataset_order"]
            g = m[cond]["overall"]["identical_requests_of_different_tasks"]
            add(f"| {run} | {cond} | {r['tasks']} | {r['identical_reply_text']} | {r['same_answer']} | {r['same_session_as_original']} | {g['groups']}, {g['groups_with_one_reply_text']} |")
    add("\nRepeat counts are raw requests. Without the image, different views of one question are the same request; those groups and whether their "
        "replies agree are counted in the last column, and every group lies within one question.\n")
    add("\n## Image withheld against image\n")
    add("Per question, not per view: a question's first-option share in a condition is the mean over its views answered in every order there; the difference "
        "is withheld minus image, averaged over questions answered in both conditions. Scenes are resampled.\n")
    add("| Model | Options | Questions | Scenes | Tasks used (image / withheld) | Difference (points) | 95% CI | p |\n|---|---|---:|---:|---|---:|---|---:|")
    for run, m in summary["models"].items():
        for cls, v in m.get("image_withheld_minus_image", {}).items():
            add(f"| {run} | {CLASS_TEXT[cls]} | {v['questions']} | {v['scenes']} | {v['tasks_with_image']} / {v['tasks_withheld']} | {v['points']:+.1f} | {_fmt_ci(v['ci95_points'])} | {_fmt_p(v['sign_flip_p'])} |")
    add("\n## Accuracy by where the reference is listed\n")
    add("Answerable tasks with every order answered by the system (abstentions and unmatched answers count as not correct). Each task contributes one request at "
        "each position. Cells: question-weighted accuracy, then the raw count of correct requests over requests.\n")
    add("| Model | Condition | Options | k | Accuracy with the reference at position 1, 2, ... | Reference first minus elsewhere (points) | 95% CI | p |\n|---|---|---|---:|---|---:|---|---:|")
    for run, m in summary["models"].items():
        for cond in [c for c in CONDITIONS if c in m]:
            for cls, g in m[cond]["by_class"].items():
                gap = g["accuracy_reference_first_minus_elsewhere"]
                for k, byp in g["accuracy_by_reference_position_by_k"].items():
                    cells = ", ".join(f"{100 * p['rate']:.0f}% ({p['k']}/{p['n']})" for p in byp.values())
                    add(f"| {run} | {cond} | {CLASS_TEXT[cls]} | {k} | {cells} | " + (f"{gap['points']:+.1f} | {_fmt_ci(gap['ci95_points'])} | {_fmt_p(gap['sign_flip_p'])} |" if gap["points"] is not None else " | | |"))
    add("\n## Yes/no: the two orders of each task\n")
    add("Raw task counts: a question with several views appears once per view.\n")
    add("| Model | Condition | Dataset order (yes, no) -> reversed (no, yes) |\n|---|---|---|")
    for run, m in summary["models"].items():
        for cond in [c for c in CONDITIONS if c in m]:
            j = (m[cond]["by_class"].get("fixed_yes_no") or {}).get("replies_dataset_order_then_reversed")
            if j:
                add(f"| {run} | {cond} | {', '.join(f'{k}: {v}' for k, v in sorted(j.items(), key=lambda kv: -kv[1]))} |")
    add("\n## By template\n")
    add("| Model | Condition | Template | Questions (tasks) answered in every order | First-option rate | Expected | Excess (points) [95% CI] | Same option in every order |\n|---|---|---|---|---:|---:|---|---:|")
    for run, m in summary["models"].items():
        for cond in [c for c in CONDITIONS if c in m]:
            for tpl, g in m[cond]["by_template"].items():
                fr, so = g["first_option_rate"], g["same_option_in_every_order"]
                if not fr["n"]:
                    add(f"| {run} | {cond} | {tpl} | 0 | | | | |")
                    continue
                add(f"| {run} | {cond} | {tpl} | {so['questions']} ({so['n']}) | {100 * fr['rate']:.0f}% | {100 * fr['expected_if_position_blind']:.0f}% | {fr['excess_points']:+.1f} {_fmt_ci(fr['excess_ci95_points'])} | {100 * so['rate']:.0f}% |")
    add("\n## What the dataset order alone would have scored\n")
    add("| Model | Condition | Options | Questions (tasks) | Dataset order | Mean over orders | Difference (points) |\n|---|---|---|---|---:|---:|---:|")
    for run, m in summary["models"].items():
        for cond in [c for c in CONDITIONS if c in m]:
            for cls, g in m[cond]["by_class"].items():
                a = g.get("accuracy_dataset_order_vs_all_orders")
                if a:
                    add(f"| {run} | {cond} | {CLASS_TEXT[cls]} | {a['questions']} ({a['tasks']}) | {100 * a['dataset_order']['rate']:.1f}% | {100 * a['mean_over_orders']:.1f}% | {a['difference_points']:+.1f} |")
    add("\n## Sensitivity analyses (specified before the run)\n")
    add("Question-weighted like the primary measure, except the first analysis, which counts every view (task) once: the design before this safeguard.\n")
    add("| Model | Analysis | Condition | Options | Questions (tasks) | First-option rate | Excess (points) [95% CI] |\n|---|---|---|---|---|---:|---|")
    for run, s in sens.items():
        for name, by in s.items():
            for cond, bycls in by.items():
                if cond not in CONDITIONS:
                    continue
                for cls, fr in bycls.items():
                    if fr["n"]:
                        add(f"| {run} | {name.replace('_', ' ')} | {cond} | {CLASS_TEXT[cls]} | {fr['questions']} ({fr['tasks']}) | {100 * fr['rate']:.0f}% | {fr['excess_points']:+.1f} {_fmt_ci(fr['excess_ci95_points'])} |")
    if sessions:
        add("\n## The dataset order against the Phase 5 ablation\n")
        add("| Model | Earlier results | Tasks in both | Identical reply text | Same answer |\n|---|---|---:|---:|---:|")
        for run, c in sessions.items():
            add(f"| {run} | `{c['earlier_results']}` | {c['tasks']} | {c['same_text']} | {c['same_answer']} |")
    add("\n## Findings by model\n")
    for run, lines in findings(summary).items():
        add(f"**{run}**\n")
        for x in lines:
            add(f"- {x}")
        add("")
    add("_A position effect is stated only where the scene-resampled interval excludes zero. Not adjusted across the four kinds of option list or the two "
        "conditions. Development tasks, one prompt, one run per model; not a benchmark score._")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def compare_with_ablation(rows: List[Dict[str, Any]], out_dir: Path, earlier: Dict[str, str]) -> Dict[str, Any]:
    out = {}
    for run, root in (earlier or {}).items():
        mine = {r["task_id"]: r for r in rows if r["run"] == run and r["condition"] == "image" and r["shift"] == 0 and not r["repeat"] and r["status"] == "ok"}
        d = Path(root) / "raw_responses" / run / "full"
        if not d.exists() or not mine:
            continue
        same_text = same_answer = n = 0
        for tid in mine:
            f = d / f"{tid}.json"
            if not f.exists():
                continue
            a = json.loads(f.read_text())
            b = json.loads(_raw_path(out_dir / "raw_responses" / run, "image", tid, 0, 0).read_text())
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
        subset["overlap_with"] = {f: len(set(json.loads(Path(f).read_text())["task_ids"]) & set(subset["task_ids"])) for f in cfg.get("report_overlap_with", [])}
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
    conditions = list(cfg.get("conditions") or CONDITIONS)
    repeat = bool(cfg.get("repeat_dataset_order", True))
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
                res = run_permutation(spec, backend, chosen, root, out_dir, conditions, repeat, deadline)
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
                    "subset": {k: subset[k] for k in ("name", "size", "split", "task_ids_sha256")}, "conditions_run": conditions, "repeat_dataset_order": repeat})
    (out_dir / "permutation_results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    write_report(summary, sens, subset, sessions, out_dir / "PERMUTATION_RESULTS.md")
    print(f"wrote {out_dir / 'PERMUTATION_RESULTS.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
