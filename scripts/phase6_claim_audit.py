"""Checks behind docs/PHASE6_CLAIM_AUDIT.md. Reads stored files only; contacts no model.

Recomputes the option-permutation experiment's headline figures from the prediction rows and the raw replies with code
that shares nothing with `visiprobe.evaluation.permutation`, and derives the facts the claim audit quotes:

  python scripts/phase6_claim_audit.py
      -> experiments/phase6_order_and_review/claim_audit/claim_audit_checks.json
"""
from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P6 = ROOT / "experiments/phase6_order_and_review"
R = P6 / "permutation/results"
OUT = P6 / "claim_audit"
RUNS = ("gemma-3-4b-it", "gemma-3-4b-it-unquantized", "qwen2.5-vl-7b-instruct")
HELD_OUT = {"claude-opus-5-5": "results_real/predictions", "qwen2.5-vl-7b-instruct": "experiments/phase4_open_weight/results/predictions",
            "gemma-3-4b-it": "experiments/phase4_open_weight/results/predictions",
            "gemma-3-4b-it-unquantized": "experiments/phase4_open_weight/results/predictions"}
CLASSES = ("fixed_yes_no", "fixed_scale", "shuffled", "question_order")
PASSAGE = ("robot_passage", "passage_numeric")


def jl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def answered(rs):
    return all((not r["abstain"]) and r["chosen_position"] for r in rs)


def weights(full):
    qn = Counter(rs[0]["question_id"] for rs in full.values())
    return {t: 1 / qn[rs[0]["question_id"]] for t, rs in full.items()}


def pooled(full, w, tasks=None):
    """Question-weighted, requests pooled: the report's definition. Returns rate, expected (both 0-1)."""
    tasks = list(full) if tasks is None else tasks
    num = sum(w[t] * sum(r["chosen_position"] == 1 for r in full[t]) for t in tasks)
    den = sum(w[t] * len(full[t]) for t in tasks)
    return (num / den, sum(w[t] for t in tasks) / den) if den else (None, None)


def per_task(full, w, tasks=None):
    """Question-weighted mean of each task's own first-option share against the mean of 1/k (every task weighs the same
    whatever its number of options)."""
    tasks = list(full) if tasks is None else tasks
    W = sum(w[t] for t in tasks)
    if not W:
        return None, None
    return (sum(w[t] * sum(r["chosen_position"] == 1 for r in full[t]) / len(full[t]) for t in tasks) / W,
            sum(w[t] / len(full[t]) for t in tasks) / W)


def scene_interval(full, w, stat, seed=11, draws=5000):
    scenes = defaultdict(list)
    for t, rs in full.items():
        scenes[rs[0]["base_scene_id"]].append(t)
    S, rng, ex = sorted(scenes), random.Random(seed), []
    for _ in range(draws):
        pick = [t for s in (rng.choice(S) for _ in S) for t in scenes[s]]
        a, b = stat(full, w, pick)
        if a is not None:
            ex.append(100 * (a - b))
    ex.sort()
    return [round(ex[int(0.025 * len(ex))], 1), round(ex[int(0.975 * len(ex)) - 1], 1)]


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = run
    return adj


def permutation_checks():
    rep = json.loads((R / "permutation_results.json").read_text())
    cells, counts, passage, repeat = [], {}, {}, {}
    for run in RUNS:
        rows = jl(R / "predictions" / f"{run}.jsonl")
        counts[run] = {"rows": len(rows), "status": dict(Counter(r["status"] for r in rows)), "originals": sum(r["repeat"] == 0 for r in rows),
                       "repeats": sum(r["repeat"] == 1 for r in rows)}
        for cond in ("image", "image_withheld"):
            by = defaultdict(list)
            for r in rows:
                if r["condition"] == cond and r["repeat"] == 0:
                    by[r["task_id"]].append(r)
            same = sum(json.loads((R / "raw_responses" / run / cond / f"{t}__s0.json").read_text())["response_text"]
                       == json.loads((R / "raw_responses" / run / cond / f"{t}__s0__r1.json").read_text())["response_text"] for t in by)
            stored = rep["models"][run][cond]["overall"]["repeat_of_dataset_order"]
            repeat[f"{run}/{cond}"] = {"tasks": len(by), "identical_reply_text_recomputed": same, "identical_reply_text_in_report": stored["identical_reply_text"]}
            for cls in CLASSES:
                full = {t: rs for t, rs in by.items() if rs[0]["order_class"] == cls and len(rs) == rs[0]["k"] and answered(rs)}
                f = rep["models"][run][cond]["by_class"][cls]["first_option_rate"]
                if not full:
                    cells.append({"run": run, "condition": cond, "list": cls, "estimable": False, "report_n": f.get("n", 0)})
                    continue
                w = weights(full)
                a, b = pooled(full, w)
                a2, b2 = per_task(full, w)
                ci, ci2 = scene_interval(full, w, pooled), scene_interval(full, w, per_task)
                rec = {"run": run, "condition": cond, "list": cls, "estimable": True, "questions": round(sum(w.values())), "tasks": len(full),
                       "requests": sum(len(rs) for rs in full.values()), "scenes": len({rs[0]["base_scene_id"] for rs in full.values()}),
                       "options_per_task": dict(Counter(len(rs) for rs in full.values())),
                       "recomputed": {"rate": round(100 * a, 1), "expected": round(100 * b, 1), "excess": round(100 * (a - b), 1), "ci95": ci},
                       "report": {"rate": round(100 * f["rate"], 1), "expected": round(100 * f["expected_if_position_blind"], 1), "excess": round(f["excess_points"], 1),
                                  "ci95": [round(x, 1) for x in f["excess_ci95_points"]], "sign_flip_p": f["sign_flip_p"], "questions": f["questions"], "tasks": f["tasks"],
                                  "requests": f["n"], "scenes": f["scenes"]},
                       "every_task_weighted_equally": {"rate": round(100 * a2, 1), "expected": round(100 * b2, 1), "excess": round(100 * (a2 - b2), 1), "ci95": ci2}}
                # Compared before rounding: two roundings of a tie (6.25 -> 6.2 or 6.3) are the same number, not a discrepancy.
                raw = {"rate": (100 * a, 100 * f["rate"]), "expected": (100 * b, 100 * f["expected_if_position_blind"]), "excess": (100 * (a - b), f["excess_points"])}
                rec["unrounded"] = {k: {"recomputed": v[0], "report": v[1], "difference": abs(v[0] - v[1])} for k, v in raw.items()}
                rec["point_estimates_equal"] = all(abs(v[0] - v[1]) < 1e-9 for v in raw.values()) and \
                    all(rec[k] == rec["report"][k] for k in ("questions", "tasks", "requests", "scenes"))
                rec["printed_to_one_decimal_equal"] = all(rec["recomputed"][k] == rec["report"][k] for k in ("rate", "expected", "excess"))
                rec["interval_within_1_point"] = all(abs(x - y) <= 1.0 for x, y in zip(ci, rec["report"]["ci95"]))
                rec["report_interval_excludes_zero"] = rec["report"]["ci95"][0] > 0 or rec["report"]["ci95"][1] < 0
                rec["equal_task_interval_excludes_zero"] = ci2[0] > 0 or ci2[1] < 0
                cells.append(rec)
            for tpl in PASSAGE:
                tasks = {t: rs for t, rs in by.items() if rs[0]["template"] == tpl}
                full = {t: rs for t, rs in tasks.items() if answered(rs)}
                pairs = Counter()
                for rs in tasks.values():
                    d = {r["shift"]: ("abstain" if r["abstain"] else r["answer"]) for r in rs}
                    pairs[f"{d[0]} -> {d[1]}"] += 1
                passage[f"{run}/{cond}/{tpl}"] = {
                    "tasks": len(tasks), "answered_in_both_orders": len(full), "questions_answered_in_both_orders": len({rs[0]["question_id"] for rs in full.values()}),
                    "first_listed_chosen": sum(r["chosen_position"] == 1 for rs in full.values() for r in rs), "requests": sum(len(rs) for rs in full.values()),
                    "same_answer_in_both_orders": sum(len({r["answer"] for r in rs}) == 1 for rs in full.values()),
                    "reply_with_yes_no_then_with_no_yes": dict(pairs)}
    est = [c for c in cells if c["estimable"]]
    for c, h in zip(est, holm([c["report"]["sign_flip_p"] for c in est])):
        c["holm_over_all_estimable_cells"] = round(h, 4)
        # Three tiers, never merged: the design's own rule is the interval alone; the test and the adjustment are stricter readings.
        c["strength"] = ("no detectable effect" if not c["report_interval_excludes_zero"] else "interval, test and Holm" if h < 0.05
                         else "interval and test, not Holm" if c["report"]["sign_flip_p"] < 0.05 else "interval only")
    return {"request_counts": counts, "requests_in_all": sum(c["rows"] for c in counts.values()), "repeat_control": repeat, "primary_cells": cells,
            "cells_estimable": len(est), "cells_point_estimates_equal": sum(c["point_estimates_equal"] for c in est),
            "cells_printed_to_one_decimal_equal": sum(c["printed_to_one_decimal_equal"] for c in est),
            "cells_by_strength": dict(Counter(c["strength"] for c in est)),
            "cells_interval_within_1_point": sum(c["interval_within_1_point"] for c in est),
            "cells_report_interval_excludes_zero": sum(c["report_interval_excludes_zero"] for c in est),
            "of_them_sign_flip_p_below_0.05": sum(c["report_interval_excludes_zero"] and c["report"]["sign_flip_p"] < 0.05 for c in est),
            "of_them_holm_below_0.05": sum(c["report_interval_excludes_zero"] and c["holm_over_all_estimable_cells"] < 0.05 for c in est),
            "smallest_attainable_sign_flip_p_note": ("the test draws 20,000 sign assignments and returns (count + 1) / 20001; the stored values 4.99975e-05 and 9.9995e-05 are 1/20001 and 2/20001, "
                                                     "bounds set by the number of draws. The results report prints them as <0.001 (as 0.000 in the file the Kaggle run wrote)"),
            "holm_note": "Holm's adjustment over all estimable cells was computed for the claim audit after the run; the design specifies unadjusted intervals",
            "passage_templates_development": passage}


def held_out_checks():
    tasks = {t["task_id"]: t for t in jl(ROOT / "dataset_v3/questions/tasks.jsonl")}
    ids = json.loads((ROOT / "protocol/subsets/test_pilot_300_seed7.json").read_text())["task_ids"]
    geo = [i for i in ids if tasks[i]["category"] == "geometric_reasoning"]
    ans = [i for i in geo if tasks[i]["expected_behavior"] == "answer"]
    out = {"geometric_tasks": len(geo), "answerable": len(ans), "answerable_by_template": dict(Counter(tasks[i]["template"] for i in ans)),
           "passage_reference_by_template": {tpl: dict(Counter(tasks[i]["reference_answer"] for i in ans if tasks[i]["template"] == tpl)) for tpl in PASSAGE},
           "yes_listed_first_in_every_passage_task": all(tasks[i]["options"] == ["yes", "no"] for i in geo if tasks[i]["template"] in PASSAGE)}
    for pos, name in ((0, "a_reply_that_always_takes_the_first_listed_option"), (-1, "a_reply_that_always_takes_the_last_listed_option")):
        c = Counter(tasks[i]["template"] for i in ans if tasks[i]["options"][pos] in tasks[i]["acceptable_answers"])
        out[name] = {"correct": sum(c.values()), "of": len(ans), "by_template": dict(c)}
    per = {}
    for run, folder in HELD_OUT.items():
        correct, n, first, given, words = Counter(), Counter(), Counter(), Counter(), defaultdict(Counter)
        for p in jl(ROOT / folder / f"{run}.jsonl"):
            if p["task_id"] not in ans:
                continue
            t = tasks[p["task_id"]]
            tpl = t["template"]
            n[tpl] += 1
            correct[tpl] += bool(p.get("correct"))
            if not p.get("abstain") and p.get("answer") in t["options"]:
                given[tpl] += 1
                first[tpl] += t["options"].index(p["answer"]) == 0
            if tpl in PASSAGE:
                words[tpl][f"reference {t['reference_answer']}: " + ("abstain" if p.get("abstain") else str(p.get("answer")))] += 1
        per[run] = {"geometric_correct": sum(correct.values()), "of": sum(n.values()),
                    "by_template": {k: {"correct": correct[k], "of": n[k], "first_listed_chosen": first[k], "answered": given[k]} for k in sorted(n)},
                    "passage_replies": {k: dict(v) for k, v in words.items()}}
    out["held_out_runs"] = per
    return out


def separation_checks():
    probe = P6 / "permutation/agent_probe"
    reqs = json.loads((probe / "requests.json").read_text())["requests"] if (probe / "requests.json").exists() else []
    perm_files = sum(1 for _ in (R / "raw_responses").rglob("*.json"))
    return {"permutation_raw_reply_files": perm_files, "agent_probe_requests": len(reqs),
            "agent_probe_folder_is_outside_the_results_folder": R not in probe.parents and probe not in R.parents and probe != R,
            "any_agent_probe_reply_among_the_permutation_predictions": any("claude" in f.name for f in (R / "predictions").glob("*.jsonl")),
            "tasks_jsonl_sha256": hashlib.sha256((ROOT / "dataset_v3/questions/tasks.jsonl").read_bytes()).hexdigest(),
            "subset_tasks_all_development": all(t["split"] == "dev" for t in jl(ROOT / "dataset_v3/questions/tasks.jsonl")
                                                if t["task_id"] in set(json.loads((P6 / "permutation/dev_permutation_subset.json").read_text())["task_ids"])),
            "subset_tasks_in_the_held_out_subset": len(set(json.loads((P6 / "permutation/dev_permutation_subset.json").read_text())["task_ids"])
                                                         & set(json.loads((ROOT / "protocol/subsets/test_pilot_300_seed7.json").read_text())["task_ids"]))}


def main() -> int:
    res = {"what": "checks behind docs/PHASE6_CLAIM_AUDIT.md, from stored files only", "permutation_experiment": permutation_checks(),
           "held_out_geometric_tasks": held_out_checks(), "separation": separation_checks()}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "claim_audit_checks.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    p = res["permutation_experiment"]
    print(f"requests {p['requests_in_all']}; estimable cells {p['cells_estimable']}; point estimates equal {p['cells_point_estimates_equal']}; "
          f"intervals within 1 point {p['cells_interval_within_1_point']}; interval excludes zero {p['cells_report_interval_excludes_zero']} "
          f"(sign-flip p < 0.05: {p['of_them_sign_flip_p_below_0.05']}; Holm over all cells < 0.05: {p['of_them_holm_below_0.05']})")
    print(f"wrote {OUT / 'claim_audit_checks.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
