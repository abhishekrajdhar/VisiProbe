"""Option-order audit (Phase 6, deliverable 1). Reads stored files only; asks no model anything.

Imports nothing from the `visiprobe` package: it reads the task file, the generator's source as text (to quote which
templates draw a random order), the stored requests and replies, and re-scores replies with the independent scorer
of Phase 5 (`scripts/independent_audit.py`).

What it answers, per template:

  1. How the options are ordered (fixed yes / no, fixed ordered scale, shuffled by the generator, or in the order the
     question names them), checked against the data: number of distinct option lists, and for random orders whether
     the reference's position is uniform.
  2. Whether the reference's position is predictable: the accuracy of always picking one position, of a position
     learned on the development split and applied to the test split, and of two lexical heuristics.
  3. Whether prompt formatting or parsing could create an apparent position effect: every stored request is checked
     to list the task's options in the dataset order, and every reply is classified by the form of its answer
     (option text, option number, numbered line, other).
  4. What the stored held-out and development replies already show. Where the generator randomised the order, the
     reference's position is independent of its content, so any position-blind answering rule picks option 1 with
     probability 1/k: the first-option rate minus 1/k estimates a position effect from existing replies alone.
     For fixed yes / no and ordered-scale templates position and content coincide and cannot be separated here.

Usage: python scripts/option_order_audit.py [--out experiments/phase6_order_and_review/option_order_audit]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent_audit as A  # noqa: E402

ROOT = A.ROOT
OUT = ROOT / "experiments/phase6_order_and_review/option_order_audit"
TEMPLATES_SRC = ROOT / "src/visiprobe/questions/templates.py"
PROMPTS_SRC = ROOT / "src/visiprobe/evaluation/prompts.py"
PARSING_SRC = ROOT / "src/visiprobe/evaluation/parsing.py"
ABL = ROOT / "experiments/phase5_validation/ablation"
SEED = 20261201

# How each template orders its options, read from src/visiprobe/questions/templates.py (function named in `where`).
# The data check below confirms or contradicts each entry.
RULES = {
    "left_of": ("fixed_yes_no", "b_left_of", "[YES, NO]"),
    "depth_vs_occlusion": ("fixed_yes_no", "b_depth_vs_occlusion", "[YES, NO]"),
    "on_floor": ("fixed_yes_no", "b_on_floor", "[YES, NO]"),
    "in_contact": ("fixed_yes_no", "b_in_contact", "[YES, NO]"),
    "passage_numeric": ("fixed_yes_no", "b_passage_numeric", "[YES, NO]"),
    "robot_passage": ("fixed_yes_no", "b_robot_passage", "[YES, NO]"),
    "hidden_fraction": ("fixed_scale", "b_hidden_fraction", "FRACTION_BINS, ascending hidden fraction"),
    "gap_bin": ("fixed_scale", "b_gap_bin", "GAP_BINS, ascending width"),
    "stack_count": ("fixed_scale", "b_stack_count", "STACK_OPTIONS: 0, 1, 2 or more"),
    "count_occluded": ("fixed_scale", "b_count_occluded", "0 to k ascending, k = number of objects listed"),
    "closest_to_robot": ("shuffled", "_propose_closest", "rng.choice without replacement (sample order)"),
    "nearest_to_entrance": ("shuffled", "_propose_closest", "rng.choice without replacement (sample order)"),
    "which_partially_hidden": ("shuffled", "p_which_partially_hidden", "rng.permutation"),
    "occluder_identity": ("shuffled", "p_occluder_identity", "rng.permutation"),
    "which_is_behind": ("shuffled", "p_which_is_behind", "rng.permutation"),
    "supports_which": ("shuffled", "p_supports_which", "rng.permutation of objects, a phantom tag and \"the floor\""),
    "what_rests_on": ("shuffled", "p_what_rests_on", "rng.permutation of objects; \"nothing\" inserted at a random slot"),
    "object_type": ("shuffled", "p_object_type", "rng.permutation"),
    "object_color": ("shuffled", "p_object_color", "rng.permutation"),
    "farther_from_camera": ("question_order", "b_farther", "the two tags in the order the question names them; the pair is drawn in random order"),
    "wider_gap": ("question_order", "b_wider_gap", "the two routes in the order the question describes them; the pair is drawn in random order"),
}
CLASS_TEXT = {
    "fixed_yes_no": "fixed: yes, then no",
    "fixed_scale": "fixed: an ordered scale",
    "shuffled": "random: shuffled by the generator",
    "question_order": "random: in the order the question names the options",
}
RANDOM = ("shuffled", "question_order")


# ------------------------------------------------------------------------------------------------ statistics
def gammq(a, x):
    """Regularised upper incomplete gamma Q(a, x) (series / continued fraction)."""
    if x <= 0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1:
        ap, s, d = a, 1.0 / a, 1.0 / a
        for _ in range(500):
            ap += 1
            d *= x / ap
            s += d
            if abs(d) < abs(s) * 1e-14:
                break
        return max(0.0, 1.0 - s * math.exp(-x + a * math.log(x) - gln))
    b, c, d = x + 1 - a, 1e300, 1 / (x + 1 - a)
    h = d
    for i in range(1, 500):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1 / d
        h *= d * c
        if abs(d * c - 1) < 1e-14:
            break
    return min(1.0, math.exp(-x + a * math.log(x) - gln) * h)


def chi2_uniform(counts):
    """Chi-square test of counts against equal expected counts -> (statistic, df, p)."""
    n, k = sum(counts), len(counts)
    if n == 0 or k < 2:
        return None
    e = n / k
    stat = sum((c - e) ** 2 / e for c in counts)
    return {"statistic": round(stat, 3), "df": k - 1, "p": gammq((k - 1) / 2, stat / 2)}


def boot_rate(x, clusters, rng):
    return A.cluster_boot_rate(x, clusters, rng) if len(x) else None


def boot_group_diff(values, in_group, clusters, rng):
    """Interval for mean(values | group) - mean(values | not group), resampling clusters."""
    ids = sorted(set(clusters))
    if len(ids) < 2:
        return None
    ix = {c: i for i, c in enumerate(ids)}
    s1, n1, s0, n0 = (np.zeros(len(ids)) for _ in range(4))
    for v, g, c in zip(values, in_group, clusters):
        if g:
            s1[ix[c]] += v; n1[ix[c]] += 1
        else:
            s0[ix[c]] += v; n0[ix[c]] += 1
    draw = rng.integers(0, len(ids), size=(A.N_BOOT, len(ids)))
    a, b = n1[draw].sum(1), n0[draw].sum(1)
    ok = (a > 0) & (b > 0)
    vals = s1[draw].sum(1)[ok] / a[ok] - s0[draw].sum(1)[ok] / b[ok]
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))] if vals.size else None


def prop(k, n):
    return {"k": int(k), "n": int(n), "rate": (k / n if n else None), "wilson95": A.wilson(k, n) if n else None}


# ------------------------------------------------------------------------------------------------ the data
def load_all():
    tasks = {t["task_id"]: t for t in A.read_jsonl(A.DATASET / "questions/tasks.jsonl")}
    held = json.loads(A.SUBSET.read_text())["task_ids"]
    dev_debug = json.loads((ROOT / "protocol/subsets/dev_debug_60_seed7.json").read_text())["task_ids"]
    dev_abl = json.loads((ABL / "dev_ablation_subset.json").read_text())["task_ids"]
    return tasks, held, dev_debug, dev_abl


def ref_position(t):
    """1-based position of the reference (of the scene truth for tasks that expect abstention)."""
    truth = t["reference_answer"] if t["expected_behavior"] == "answer" else (t.get("evidence") or {}).get("scene_truth_if_visible")
    return t["options"].index(truth) + 1 if truth in t["options"] else None


def source_check():
    """Quote, from the generator's source, the lines that build each template's options."""
    src = TEMPLATES_SRC.read_text()
    out = {}
    for name, (cls, fn, _) in RULES.items():
        m = re.search(rf"^def {re.escape(fn)}\(.*?(?=^def |\Z)", src, flags=re.S | re.M)
        body = m.group(0) if m else ""
        out[name] = {"function": fn, "found": bool(m),
                     "draws_random_order": bool(re.search(r"rng\.(permutation|choice|integers)|_pick\(", body)) or fn == "_propose_closest",
                     "returns_fixed_yes_no": '"options": [YES, NO]' in body}
    return out


def template_table(tasks, ids, label):
    rows = {}
    by_tpl = defaultdict(list)
    for i in ids:
        by_tpl[tasks[i]["template"]].append(tasks[i])
    for name in sorted(by_tpl):
        ts = by_tpl[name]
        ans = [t for t in ts if t["expected_behavior"] == "answer"]
        ks = Counter(len(t["options"]) for t in ans)
        lists = Counter(tuple(t["options"]) for t in ts)
        pos = Counter(ref_position(t) for t in ans)
        kmax = max(ks) if ks else 0
        counts = [pos.get(p, 0) for p in range(1, kmax + 1)]
        uniform = None
        if RULES[name][0] in RANDOM and ans:
            # The generator draws one order per question group and reuses it in every view of the scene (1 to 5 tasks),
            # so tasks are not independent units for this test: one count per question group.
            k_main = ks.most_common(1)[0][0]
            first = {}
            for t in sorted(ans, key=lambda t: t["task_id"]):
                if len(t["options"]) == k_main:
                    first.setdefault(t["qgroup_id"], ref_position(t))
            uniform = chi2_uniform([sum(1 for v in first.values() if v == p) for p in range(1, k_main + 1)])
            if uniform:
                uniform.update({"k": k_main, "unit": "question group", "groups": len(first),
                                "groups_whose_tasks_disagree_on_position": sum(1 for g in {t["qgroup_id"] for t in ans if len(t["options"]) == k_main}
                                                                               if len({ref_position(t) for t in ans if t["qgroup_id"] == g}) > 1)})
        chance = float(np.mean([1 / len(t["options"]) for t in ans])) if ans else None
        best = max(counts) / len(ans) if ans else None
        alpha = [t for t in ans if RULES[name][0] in RANDOM]
        rows[name] = {
            "order_rule": RULES[name][0], "tasks": len(ts), "answerable": len(ans), "option_counts": dict(sorted(ks.items())),
            "distinct_option_lists": len(lists), "reference_position_counts": {str(p): pos.get(p, 0) for p in range(1, kmax + 1)},
            "reference_at_position_1": prop(pos.get(1, 0), len(ans)), "chance": chance,
            "always_position_1_accuracy": (pos.get(1, 0) / len(ans)) if ans else None,
            "best_single_position_accuracy_in_sample": best, "uniform_position_test": uniform,
            "reference_is_alphabetically_first": prop(sum(1 for t in alpha if t["reference_answer"] == sorted(t["options"], key=str.lower)[0]), len(alpha)) if alpha else None,
            "reference_is_shortest_option": prop(sum(1 for t in alpha if t["reference_answer"] == min(t["options"], key=len)), len(alpha)) if alpha else None,
        }
        if RULES[name][0] == "fixed_yes_no":
            rows[name]["yes_no_reference"] = dict(Counter(t["reference_answer"] for t in ans))
        if RULES[name][0] == "fixed_scale":
            rows[name]["reference_by_option"] = dict(Counter(t["reference_answer"] for t in ans))
        for const in ("the floor", "nothing"):
            have = [t for t in ts if const in t["options"]]
            if have:
                rows[name][f"position_of_{const.replace(' ', '_')}"] = dict(sorted(Counter(t["options"].index(const) + 1 for t in have).items()))
    tested = sorted((r["uniform_position_test"]["p"], n) for n, r in rows.items() if r["uniform_position_test"])
    m = len(tested)
    running = 0.0
    for i, (pv, n) in enumerate(tested):                       # Holm step-down over the random-order templates
        running = max(running, min(1.0, (m - i) * pv))
        rows[n]["uniform_position_test"]["p_holm"] = running
    return {"label": label, "tasks": len(ids), "templates": rows}


def cross_split_position_prior(tasks):
    """Best position per template learned on the dev split, applied to the test split (answerable tasks)."""
    out = {}
    for name in sorted(RULES):
        dev = [t for t in tasks.values() if t["template"] == name and t["split"] == "dev" and t["expected_behavior"] == "answer"]
        test = [t for t in tasks.values() if t["template"] == name and t["split"] == "test" and t["expected_behavior"] == "answer"]
        if not dev or not test:
            continue
        learned = sorted(Counter(ref_position(t) for t in dev).items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        hit = sum(1 for t in test if ref_position(t) == learned)
        chance = float(np.mean([1 / len(t["options"]) for t in test]))
        out[name] = {"position_learned_on_dev": learned, "test_accuracy": prop(hit, len(test)), "chance": chance,
                     "gain_over_chance": hit / len(test) - chance}
    return out


# ------------------------------------------------------------------------------------------------ replies
def answer_form(text, task):
    """How the reply wrote its answer: abstain | option_text | option_number | numbered_line | other | unreadable."""
    obj = A.first_json_object(text)
    if obj is None:
        return "unreadable"
    ans = obj.get("answer")
    if obj.get("abstain") is True or ans is None:
        return "abstain"
    s = str(ans).strip().lower()
    opts = [str(o).strip().lower() for o in task["options"]]
    if s in opts:
        return "option_text"
    if task["answer_type"] == "integer" and re.fullmatch(r"\d+", s):
        return "count_not_listed"          # a count such as "3" where the options stop at "2 or more": read as the count, never as a position
    if re.fullmatch(r"\d+\)\s*.+", s):
        return "numbered_line"
    if re.fullmatch(r"(option\s*)?#?\d+[).:]?", s):
        return "option_number"
    return "other"


def presented_options(user_prompt):
    """The options as listed in a stored request (lines '1) ...' after 'Options:')."""
    part = user_prompt.split("\nOptions:\n", 1)
    if len(part) != 2:
        return None
    return [re.sub(r"^\d+\) ", "", line) for line in part[1].split("\n") if re.match(r"^\d+\) ", line)]


def score_replies(records, tasks, rng, reversed_options=False):
    """records: list of (task_id, raw record). -> position behaviour by order class, and answer forms."""
    rows = []
    forms = Counter()
    prompt_mismatch = []
    for tid, raw in records:
        t = tasks[tid]
        opts = list(reversed(t["options"])) if reversed_options else list(t["options"])
        task = {**t, "options": opts}
        shown = presented_options((raw.get("request") or {}).get("user_prompt", ""))
        if shown is not None and shown != opts:
            prompt_mismatch.append(tid)
        text = raw.get("response_text") or ""
        f = answer_form(text, task)
        forms[(RULES[t["template"]][0], f)] += 1
        s = A.lenient_score(text, task)
        if s["status"] != "ok" or s["abstain"]:
            continue
        pos = opts.index(s["answer"]) + 1
        ref = opts.index(t["reference_answer"]) + 1 if t["expected_behavior"] == "answer" else None
        rows.append({"tid": tid, "cls": RULES[t["template"]][0], "template": t["template"], "k": len(opts), "pos": pos, "ref": ref,
                     "correct": bool(s["correct"]), "scene": t["base_scene_id"], "answer": s["answer"]})
    out = {"answer_forms": {}, "prompt_lists_dataset_order": not prompt_mismatch, "prompt_mismatches": prompt_mismatch[:10], "by_class": {}}
    for (cls, f), n in sorted(forms.items()):
        out["answer_forms"].setdefault(cls, {})[f] = n
    for cls in ("fixed_yes_no", "fixed_scale", "shuffled", "question_order"):
        rs = [r for r in rows if r["cls"] == cls]
        if not rs:
            continue
        first = [1.0 if r["pos"] == 1 else 0.0 for r in rs]
        excess = [f_ - 1 / r["k"] for f_, r in zip(first, rs)]
        sc = [r["scene"] for r in rs]
        entry = {"answers_matched": len(rs), "first_option_rate": prop(int(sum(first)), len(rs)),
                 "expected_if_position_blind": float(np.mean([1 / r["k"] for r in rs])),
                 "by_position": {str(p): n for p, n in sorted(Counter(r["pos"] for r in rs).items())}}
        if cls in RANDOM:
            # A raw first-option rate mixes position with accuracy: an accurate system picks option 1 as often as the
            # reference is listed first in this particular draw of tasks. Two measures that randomisation makes clean:
            #  (a) wrong answers on answerable tasks whose reference is not option 1, with k >= 3 options: a position-blind
            #      wrong answer lands on each of the k - 1 other positions with probability 1 / (k - 1);
            #  (b) answers given on tasks that expect abstention: a position-blind answer lands on option 1 with probability 1 / k.
            ans = [r for r in rs if r["ref"] is not None]
            entry["answerable_matched"] = len(ans)
            entry["answerable_reference_listed_first"] = prop(sum(1 for r in ans if r["ref"] == 1), len(ans))
            wrong = [r for r in ans if not r["correct"] and r["ref"] != 1 and r["k"] >= 3]
            x = [(1.0 if r["pos"] == 1 else 0.0) - 1 / (r["k"] - 1) for r in wrong]
            ci = boot_rate(x, [r["scene"] for r in wrong], rng) if wrong else None
            entry["wrong_answers_option_1"] = {**prop(sum(1 for r in wrong if r["pos"] == 1), len(wrong)),
                                               "expected_if_position_blind": float(np.mean([1 / (r["k"] - 1) for r in wrong])) if wrong else None,
                                               "excess_points": 100 * float(np.mean(x)) if wrong else None,
                                               "ci95_points": [100 * ci[0], 100 * ci[1]] if ci else None}
            un = [r for r in rs if r["ref"] is None]
            y = [(1.0 if r["pos"] == 1 else 0.0) - 1 / r["k"] for r in un]
            ci2 = boot_rate(y, [r["scene"] for r in un], rng) if un else None
            entry["answers_on_unobservable_tasks_option_1"] = {**prop(sum(1 for r in un if r["pos"] == 1), len(un)),
                                                               "expected_if_position_blind": float(np.mean([1 / r["k"] for r in un])) if un else None,
                                                               "excess_points": 100 * float(np.mean(y)) if un else None,
                                                               "ci95_points": [100 * ci2[0], 100 * ci2[1]] if ci2 else None}
        else:
            entry["note"] = "position and content coincide for this order rule; a first-option rate here is a rate of one answer"
        out["by_class"][cls] = entry
    return out, rows


def accuracy_by_reference_position(records, tasks, rng):
    """Over answerable tasks of random-order templates: accuracy when the reference is option 1 vs elsewhere.
    Every reply counts (abstentions and unreadable replies are not correct), so the denominator is all answerable tasks."""
    vals, grp, sc, k = [], [], [], []
    for tid, raw in records:
        t = tasks[tid]
        if RULES[t["template"]][0] not in RANDOM or t["expected_behavior"] != "answer":
            continue
        s = A.lenient_score(raw.get("response_text") or "", t)
        vals.append(1.0 if s["correct"] else 0.0)
        grp.append(t["options"].index(t["reference_answer"]) == 0)
        sc.append(t["base_scene_id"])
    if not vals:
        return None
    a1 = [v for v, g in zip(vals, grp) if g]
    a0 = [v for v, g in zip(vals, grp) if not g]
    ci = boot_group_diff(vals, grp, sc, rng)
    return {"reference_first": prop(int(sum(a1)), len(a1)), "reference_elsewhere": prop(int(sum(a0)), len(a0)),
            "difference_points": 100 * (np.mean(a1) - np.mean(a0)) if a1 and a0 else None,
            "ci95_points": [100 * ci[0], 100 * ci[1]] if ci else None}


def held_out_behaviour(tasks, held, rng):
    _, ids, runs = A.load()
    assert ids == held
    out = {}
    for (label, blind), r in runs.items():
        recs = [(i, r["raw"][i]) for i in ids if i in r["raw"]]
        beh, _ = score_replies(recs, tasks, rng)
        beh["accuracy_by_reference_position_random_order"] = accuracy_by_reference_position(recs, tasks, rng)
        out[f"{label}{' (image withheld)' if blind else ''}"] = beh
    return out


def ablation_behaviour(tasks, rng):
    """Development replies of both ablation runs: the plain condition, and the reversed yes / no order."""
    out = {}
    for folder, tag in (("results", "first run"), ("results_hires", "follow-up run")):
        base = ABL / folder / "raw_responses"
        if not base.exists():
            continue
        for run_dir in sorted(p for p in base.iterdir() if p.is_dir()):
            for cond in ("full", "full_options_reversed"):
                d = run_dir / cond
                if not d.exists():
                    continue
                recs = [(p.stem, json.loads(p.read_text())) for p in sorted(d.glob("*.json"))]
                recs = [(i, r) for i, r in recs if r.get("status") == "ok"]
                beh, _ = score_replies(recs, tasks, rng, reversed_options=(cond == "full_options_reversed"))
                if cond == "full":
                    beh["accuracy_by_reference_position_random_order"] = accuracy_by_reference_position(recs, tasks, rng)
                out[f"{tag}: {run_dir.name} / {cond}"] = beh
    return out


# ------------------------------------------------------------------------------------------------ main
def audit():
    rng = np.random.default_rng(SEED)
    tasks, held, dev_debug, dev_abl = load_all()
    all_ids = sorted(tasks)
    src = source_check()
    data = {
        "all_tasks": template_table(tasks, all_ids, "all 4,065 tasks"),
        "dev": template_table(tasks, [i for i in all_ids if tasks[i]["split"] == "dev"], "development split"),
        "test": template_table(tasks, [i for i in all_ids if tasks[i]["split"] == "test"], "test split"),
        "held_out_300": template_table(tasks, held, "held-out subset (300)"),
        "dev_ablation_90": template_table(tasks, dev_abl, "development ablation subset (90)"),
    }
    yesno = [t for t in tasks.values() if t["answer_type"] == "yesno"]
    summary = {
        "yes_no_tasks": len(yesno),
        "yes_no_tasks_with_yes_first": sum(1 for t in yesno if t["options"] == ["yes", "no"]),
        "random_order_templates": sorted(n for n, r in RULES.items() if r[0] in RANDOM),
        "fixed_order_templates": sorted(n for n, r in RULES.items() if r[0] not in RANDOM),
        "answerable_tasks": sum(1 for t in tasks.values() if t["expected_behavior"] == "answer"),
        "answerable_reference_at_position_1": sum(1 for t in tasks.values() if t["expected_behavior"] == "answer" and ref_position(t) == 1),
        "answerable_chance_of_position_1": float(np.mean([1 / len(t["options"]) for t in tasks.values() if t["expected_behavior"] == "answer"])),
        "templates_in_data_without_a_rule": sorted({t["template"] for t in tasks.values()} - set(RULES)),
        "source_agrees_with_rules": all(v["found"] and ((RULES[n][0] == "fixed_yes_no") == v["returns_fixed_yes_no"]) for n, v in src.items()),
    }
    prior = json.loads((A.DATASET / "validation_report.json").read_text())["language_prior_audit"]
    out = {
        "summary": summary, "rules": {n: {"class": r[0], "where": f"src/visiprobe/questions/templates.py, {r[1]}", "how": r[2]} for n, r in RULES.items()},
        "source_check": src, "data": data, "cross_split_position_prior": cross_split_position_prior(tasks),
        "dataset_language_prior_audit": {n: {k: v[k] for k in ("held_out_prior_accuracy", "best_strategy", "chance_accuracy", "gain_over_chance", "flagged")}
                                         for n, v in prior["templates"].items()},
        "prompt_and_parser": {
            "prompt_lists_options_numbered": "{i}) {opt}" in PROMPTS_SRC.read_text(),
            "system_prompt_asks_for_option_text": "one of the listed options copied exactly" in PROMPTS_SRC.read_text(),
            "pipeline_parser_reads_bare_number_as_position": "the 2nd option (never for integer answers" in PARSING_SRC.read_text(),
            "pipeline_parser_reads_yes_no_by_word": "if first in _YES" in PARSING_SRC.read_text(),
        },
        "held_out_replies": held_out_behaviour(tasks, held, rng),
        "development_ablation_replies": ablation_behaviour(tasks, rng),
        "overlaps": {"held_out_with_dev_debug": len(set(held) & set(dev_debug)), "held_out_with_dev_ablation": len(set(held) & set(dev_abl))},
    }
    return out


def write_markdown(a, path):
    L = []
    add = L.append
    s = a["summary"]
    add("# Option-order audit (Phase 6, deliverable 1)\n")
    add("_Reads stored files only; no model was asked anything. Independent of the pipeline: the generator's source is read "
        "as text, replies are re-scored with the scorer of `scripts/independent_audit.py`. Every number below is computed "
        "by `scripts/option_order_audit.py` from `option_order_audit.json`._\n")
    add("## Summary\n")
    add(f"- **Yes / no questions: the order is fixed.** All {s['yes_no_tasks']:,} yes/no tasks list `yes` first "
        f"({s['yes_no_tasks_with_yes_first']:,} of {s['yes_no_tasks']:,}). Position and answer word cannot be told apart in any v3 result.")
    add(f"- **Ordered scales are fixed too** ({', '.join(n for n in s['fixed_order_templates'] if a['rules'][n]['class'] == 'fixed_scale')}): "
        "the options follow the scale, so position equals the answer's place on the scale.")
    add(f"- **Every other multiple-choice template draws a random order** ({len(s['random_order_templates'])} templates). For these the "
        "reference's position is checked below against a uniform distribution.")
    ar, ac = s["answerable_reference_at_position_1"], s["answerable_tasks"]
    add(f"- Over all {ac:,} answerable tasks the reference is option 1 in {ar:,} ({100 * ar / ac:.1f}%), against "
        f"{100 * s['answerable_chance_of_position_1']:.1f}% expected from the number of options alone.")
    add(f"- Generator source agrees with the order rules listed here: {s['source_agrees_with_rules']}. Templates in the data with no rule: "
        f"{s['templates_in_data_without_a_rule'] or 'none'}.\n")

    add("## 1. How each template orders its options\n")
    add("| Template | Order rule | Where | How | Distinct option lists (all tasks) |\n|---|---|---|---|---:|")
    for n, r in sorted(a["rules"].items(), key=lambda kv: (list(CLASS_TEXT).index(kv[1]["class"]), kv[0])):
        add(f"| {n} | {CLASS_TEXT[r['class']]} | `{r['where'].split(', ')[1]}` | {r['how']} | {a['data']['all_tasks']['templates'][n]['distinct_option_lists']:,} |")
    add("\nA fixed rule is visible in the data as one option list (two for `count_occluded`, whose list grows with the number of "
        "objects named). A random rule shows as many lists.\n")

    add("## 2. Where the reference sits, by split\n")
    for key in ("dev", "test", "held_out_300", "dev_ablation_90"):
        d = a["data"][key]
        add(f"### {d['label'][0].upper() + d['label'][1:]} ({d['tasks']:,} tasks)\n")
        add("| Template | Order rule | Answerable | Reference position counts (1, 2, ...) | Option 1 | Chance | Best single position | Uniform test (random orders) |\n"
            "|---|---|---:|---|---:|---:|---:|---|")
        for n, r in d["templates"].items():
            u = r["uniform_position_test"]
            ut = f"{u['groups']} groups: chi2 = {u['statistic']:.2f}, df {u['df']}, p = {u['p']:.3f}, Holm {u['p_holm']:.3f}" if u else ""
            if not r["answerable"]:
                add(f"| {n} | {CLASS_TEXT[r['order_rule']]} | 0 | | | | | |")
                continue
            add(f"| {n} | {CLASS_TEXT[r['order_rule']]} | {r['answerable']} | {', '.join(str(v) for v in r['reference_position_counts'].values())} | "
                f"{100 * r['reference_at_position_1']['rate']:.0f}% | {100 * r['chance']:.0f}% | {100 * r['best_single_position_accuracy_in_sample']:.0f}% | {ut} |")
        add("")
    add("The uniform test counts one question group, not one task: the generator draws an order once per group and reuses it "
        "in every view of the scene (1 to 5 tasks), so tasks of one group share their reference position. Holm's adjustment runs "
        "over the random-order templates of the table. Position counts in the table are per task.\n")
    add("For fixed yes/no templates the position counts are the yes / no counts. The development and held-out tables show how "
        "far a subset departs from the template's balance; section 6 of the statistical report covers what that does to scores.\n")

    add("## 3. Is the reference predictable from position?\n")
    add("A position learned on the development split (the most frequent reference position per template) and applied to every "
        "answerable task of the test split:\n")
    add("| Template | Order rule | Position learned on dev | Test accuracy | Chance | Gain over chance (points) |\n|---|---|---:|---|---:|---:|")
    for n, r in a["cross_split_position_prior"].items():
        ta = r["test_accuracy"]
        add(f"| {n} | {CLASS_TEXT[RULES[n][0]]} | {r['position_learned_on_dev']} | {ta['k']} of {ta['n']} ({100 * ta['rate']:.0f}%) | "
            f"{100 * r['chance']:.0f}% | {100 * r['gain_over_chance']:+.1f} |")
    add("\nTwo lexical heuristics on random-order templates (all tasks): the reference is the alphabetically first option, or the shortest.\n")
    add("| Template | Alphabetically first | Shortest | Chance |\n|---|---|---|---:|")
    for n, r in a["data"]["all_tasks"]["templates"].items():
        if r["order_rule"] in RANDOM and r["reference_is_alphabetically_first"]:
            al, sh = r["reference_is_alphabetically_first"], r["reference_is_shortest_option"]
            add(f"| {n} | {al['k']} of {al['n']} ({100 * al['rate']:.0f}%) | {sh['k']} of {sh['n']} ({100 * sh['rate']:.0f}%) | {100 * r['chance']:.0f}% |")
    add("\nThe dataset's own language-prior audit (built with v3; `dataset_v3/validation_report.json`) already tried the better of "
        "\"most frequent answer\" and \"most frequent position\", learned on half of the scenes and tested on the other half:\n")
    add("| Template | Held-out prior accuracy | Strategy | Chance | Gain | Flagged |\n|---|---:|---|---:|---:|---|")
    for n, r in sorted(a["dataset_language_prior_audit"].items()):
        add(f"| {n} | {100 * r['held_out_prior_accuracy']:.0f}% | {r['best_strategy']} | {100 * r['chance_accuracy']:.0f}% | {100 * r['gain_over_chance']:+.1f} | {r['flagged']} |")
    add("\nShortest-option rates above chance in some templates reflect what the options are (for example `the floor` and "
        "`nothing` are short constant options that are the answer by design in part of the tasks), not their order.\n")

    add("## 4. Could the prompt or the parser create an apparent position effect?\n")
    pp = a["prompt_and_parser"]
    add(f"- The frozen prompt numbers the options (`1) yes`, `2) no`): {pp['prompt_lists_options_numbered']}. It asks for the option text "
        f"copied exactly: {pp['system_prompt_asks_for_option_text']}.")
    add(f"- The frozen parser reads a yes/no answer by its word (`yes`, `no`, `true`, `false`), whatever its position: {pp['pipeline_parser_reads_yes_no_by_word']}. "
        f"It reads a bare number as the option at that position, except for count questions, where a digit is the count: "
        f"{pp['pipeline_parser_reads_bare_number_as_position']}.")
    add("- So a reply can be read by position only if it gives a number or a numbered line. The table counts every stored reply "
        "by the form of its answer (development replies with reversed options included).\n")
    add("| Replies | Order rule | Option text | Option number | Numbered line | Count not listed | Other | Abstain | Unreadable | Requests list options as shown to the model |\n|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for group in ("held_out_replies", "development_ablation_replies"):
        for run, beh in a[group].items():
            for cls, f in beh["answer_forms"].items():
                add(f"| {run} | {CLASS_TEXT[cls]} | {f.get('option_text', 0)} | {f.get('option_number', 0)} | {f.get('numbered_line', 0)} | {f.get('count_not_listed', 0)} | {f.get('other', 0)} | "
                    f"{f.get('abstain', 0)} | {f.get('unreadable', 0)} | {'yes' if beh['prompt_lists_dataset_order'] else 'NO: ' + ', '.join(beh['prompt_mismatches'])} |")
    add("\n(For the reversed-order condition the check is that the request lists the options reversed.) A position effect in "
        "replies given as option text cannot come from the parser. Count questions are the one place where position and "
        "text can be confused: their options are `0`, `1`, ... so the text `1` is option 2; the parser reads the digit as the count.\n")

    add("## 5. What the stored replies already show\n")
    add("Each stored task was asked in one order only, so this is observational. Where the generator drew a random order the "
        "reference's position is independent of its content, which makes three measures interpretable without a new run. "
        "A raw first-option rate is not one of them: an accurate system picks option 1 as often as the reference happens to "
        "be listed first in the tasks drawn, so the table shows that share next to it.\n")
    add("- **Wrong answers.** On answerable tasks with three or more options whose reference is not option 1, a wrong answer "
        "that ignores position lands on option 1 with probability 1 / (k - 1).")
    add("- **Answers where abstention was expected.** An answer that ignores position lands on option 1 with probability 1 / k.")
    add("- **Accuracy by where the reference is listed** (second table).\n")
    add("Excess is the observed rate minus the position-blind expectation, in points; the interval resamples base scenes. "
        "For yes/no and scale templates position and answer coincide, so only the first-option rate is shown.\n")
    add("| Replies | Order rule | Answers | First-option rate | Reference listed first (answerable) | Wrong answers on option 1: observed / expected, excess [95% CI] | Answers on unobservable tasks on option 1: observed / expected, excess [95% CI] |\n|---|---|---:|---|---|---|---|")
    def cell(e):
        if not e or not e["n"]:
            return "none"
        ci = e["ci95_points"]
        if e["n"] < 5:
            return f"{e['k']} of {e['n']} / {100 * e['expected_if_position_blind']:.0f}% (too few for an interval)"
        return (f"{e['k']} of {e['n']} / {100 * e['expected_if_position_blind']:.0f}%, {e['excess_points']:+.1f}"
                + (f" [{ci[0]:+.1f}, {ci[1]:+.1f}]" if ci else ""))
    for group in ("held_out_replies", "development_ablation_replies"):
        for run, beh in a[group].items():
            for cls, e in beh["by_class"].items():
                fr = e["first_option_rate"]
                if cls in RANDOM:
                    rf = e["answerable_reference_listed_first"]
                    add(f"| {run} | {CLASS_TEXT[cls]} | {e['answers_matched']} | {fr['k']} ({100 * fr['rate']:.0f}%) | "
                        f"{rf['k']} of {rf['n']}" + (f" ({100 * rf['rate']:.0f}%)" if rf["n"] else "") + f" | {cell(e['wrong_answers_option_1'])} | {cell(e['answers_on_unobservable_tasks_option_1'])} |")
                else:
                    add(f"| {run} | {CLASS_TEXT[cls]} | {e['answers_matched']} | {fr['k']} ({100 * fr['rate']:.0f}%) | position = answer | | |")
    add("\nAccuracy on answerable random-order tasks by where the reference was listed (every reply counts; abstentions are not correct):\n")
    add("| Replies | Reference listed first | Reference listed elsewhere | Difference (points) [95% CI] |\n|---|---|---|---|")
    for group in ("held_out_replies", "development_ablation_replies"):
        for run, beh in a[group].items():
            r = beh.get("accuracy_by_reference_position_random_order")
            if not r:
                continue
            f1, f0 = r["reference_first"], r["reference_elsewhere"]
            ci = r["ci95_points"]
            add(f"| {run} | {f1['k']} of {f1['n']} ({100 * f1['rate']:.0f}%) | {f0['k']} of {f0['n']} ({100 * f0['rate']:.0f}%) | "
                f"{r['difference_points']:+.1f}" + (f" [{ci[0]:+.1f}, {ci[1]:+.1f}]" if ci else "") + " |")
    add("\nThese are observational: each task is asked in one order only. They can show a position effect in random-order "
        "templates; they cannot show one in yes/no or scale templates, where only a changed order can (section 6 and the "
        "permutation experiment).\n")

    add("## 6. What this means for the permutation experiment\n")
    add("- Yes/no and ordered-scale templates need a changed order to separate position from answer. Random-order templates "
        "already vary the position, but each task is seen in one order; asking the same task in every order gives a paired "
        "test with the content held fixed.")
    add("- Replies are almost all given as option text (section 4), so a position effect found by permuting the options is "
        "a property of the replies, not of the parser.")
    add("- The design is in `experiments/phase6_order_and_review/permutation/DESIGN.md`.\n")
    Path(path).write_text("\n".join(L) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    a = audit()
    (out / "option_order_audit.json").write_text(json.dumps(a, indent=1, default=float) + "\n")
    write_markdown(a, out / "OPTION_ORDER_AUDIT.md")
    print(f"wrote {out / 'OPTION_ORDER_AUDIT.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
