"""Revised statistical report (Phase 5, deliverable 5).

Recomputes every paired comparison on the identical 300 held-out task ids from the raw replies, with its own scorer and
its own tests (shared with `independent_audit.py`; nothing is imported from the `visiprobe` package), and adds the
sensitivity analyses the audit showed to be necessary.

Pre-specified (frozen in the protocols' analysis plan before the held-out replies were read):
  * the pooled, chance-corrected recognition-minus-reasoning difference per system, with a scene-bootstrap interval;
  * paired differences between systems with scene-bootstrap intervals; "higher" only if the interval excludes zero.

Exploratory (added in Phase 5, after the results were known; labelled as such in the report):
  * Holm adjustment over the capability family, matched odds ratios, Cohen's g;
  * sensitivity to how replies are read, to one question type at a time, and to single-reply behaviour;
  * balanced accuracy on yes/no questions.

Usage: python scripts/phase5_statistics.py [--out experiments/phase5_validation/statistics]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent_audit as A  # noqa: E402

ROOT = A.ROOT
CAPS = [A.CONTROL] + A.REASONING
FAMILY = CAPS + ["abstention_on_unobservable"]  # the family over which Holm is applied within a pair
CONFIG = {  # what each label is: a model run under one inference configuration
    "claude-opus-5-5": "Claude Opus 5.5, hosted API, protocol v1",
    "qwen2.5-vl-7b-instruct": "Qwen2.5-VL-7B-Instruct, local, NF4 4-bit weights, bfloat16 compute, protocol v3",
    "gemma-3-4b-it": "Gemma 3 4B IT, local, NF4 4-bit weights, float32 compute, protocol v4",
    "gemma-3-4b-it-unquantized": "Gemma 3 4B IT, local, bfloat16 weights and compute (no quantization), protocol v5",
}
BALANCED_TYPES = ["in_contact", "left_of", "on_floor", "passage_numeric", "robot_passage"]  # yes/no types with both references present


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, k + 1))


def clopper_pearson(k, n, alpha=0.05):
    if n == 0:
        return [0.0, 1.0]

    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return (lo + hi) / 2
    lower = 0.0 if k == 0 else solve(lambda p: 1 - binom_cdf(k - 1, n, p) < alpha / 2)
    upper = 1.0 if k == n else solve(lambda p: binom_cdf(k, n, p) > alpha / 2)
    return [lower, upper]


def holm(pvalues):
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    adj, running = [0.0] * len(pvalues), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvalues) - rank) * pvalues[i]))
        adj[i] = running
    return adj


def score_all(tasks, ids, runs, reading="rules", null_as_abstention=False):
    """-> {label: {task_id: row}} for the image runs."""
    out = {}
    for label in A.RUNS:
        rows = {}
        for i in ids:
            t = tasks[i]
            text = runs[(label, False)]["raw"][i].get("response_text") or ""
            s = (A.lenient_score if reading == "rules" else A.strict_score)(text, t)
            if null_as_abstention and text.strip().lower() == "null":
                s = {"status": "ok", "abstain": True, "answer": None, "correct": t["expected_behavior"] == "abstain", "confidence": None}
            rows[i] = {"correct": float(bool(s["correct"])), "abstain": bool(s["abstain"]), "answer": s["answer"], "scene": t["base_scene_id"],
                       "category": t["category"], "expect": t["expected_behavior"], "template": t["template"], "n_options": len(t["options"]),
                       "reference": str(t["reference_answer"]).lower()}
        out[label] = rows
    return out


def scope_ids(ids, rows, scope):
    if scope == "overall":
        return list(ids)
    if scope == "answerable":
        return [i for i in ids if rows[i]["expect"] == "answer"]
    if scope == "reasoning_pooled":
        return [i for i in ids if rows[i]["expect"] == "answer" and rows[i]["category"] in A.REASONING]
    if scope == "abstention_on_unobservable":
        return [i for i in ids if rows[i]["expect"] == "abstain"]
    return [i for i in ids if rows[i]["expect"] == "answer" and rows[i]["category"] == scope]


def compare(ra, rb, tid, rng):
    xa, xb = [ra[i]["correct"] for i in tid], [rb[i]["correct"] for i in tid]
    cl = [ra[i]["scene"] for i in tid]
    b = int(sum(1 for p, q in zip(xa, xb) if p and not q))
    c = int(sum(1 for p, q in zip(xa, xb) if q and not p))
    cp = clopper_pearson(b, b + c) if b + c else None
    odds = lambda p: (p / (1 - p) if p < 1 else float("inf"))  # noqa: E731
    return {"n": len(tid), "scenes": len(set(cl)), "a_correct": int(sum(xa)), "b_correct": int(sum(xb)), "difference": (sum(xa) - sum(xb)) / len(tid),
            "ci95": A.cluster_boot_diff(xa, xb, cl, rng), "only_a": b, "only_b": c, "mcnemar_exact_p": A.mcnemar_exact(b, c),
            "permutation_p": A.sign_flip_p(xa, xb, cl, rng),
            "matched_odds_ratio": (b / c if c else None), "matched_odds_ratio_ci95": ([odds(cp[0]), odds(cp[1])] if cp else None),
            "cohens_g": (abs(b / (b + c) - 0.5) if b + c else None)}


def verdict(r, adjusted_p=None):
    lo, hi = r["ci95"]
    if lo > 0 or hi < 0:
        if adjusted_p is not None and adjusted_p >= 0.05:
            return "not distinguishable after adjustment"
        return "first higher" if lo > 0 else "second higher"
    return "not distinguishable"


def chance_corrected_gap(rows, ids, rng, n_boot=2000):
    ctrl = [rows[i] for i in ids if rows[i]["expect"] == "answer" and rows[i]["category"] == A.CONTROL]
    reas = [rows[i] for i in ids if rows[i]["expect"] == "answer" and rows[i]["category"] in A.REASONING]

    def kappa(rs):
        acc = sum(r["correct"] for r in rs) / len(rs)
        ch = sum(1 / r["n_options"] for r in rs) / len(rs)
        return (acc - ch) / (1 - ch)
    scenes = sorted({r["scene"] for r in ctrl + reas})
    by = {s: ([r for r in ctrl if r["scene"] == s], [r for r in reas if r["scene"] == s]) for s in scenes}
    boots = []
    for _ in range(n_boot):
        pick = rng.integers(0, len(scenes), size=len(scenes))
        cc = [r for j in pick for r in by[scenes[j]][0]]
        rr = [r for j in pick for r in by[scenes[j]][1]]
        if cc and rr:
            boots.append(kappa(cc) - kappa(rr))
    return {"recognition": kappa(ctrl), "reasoning": kappa(reas), "difference": kappa(ctrl) - kappa(reas),
            "ci95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))], "n_recognition": len(ctrl), "n_reasoning": len(reas)}


def balanced_accuracy(rows, ids, rng, n_boot=2000):
    sub = [rows[i] for i in ids if rows[i]["template"] in BALANCED_TYPES and rows[i]["expect"] == "answer"]

    def bal(rs):
        yes = [r["correct"] for r in rs if r["reference"] == "yes"]
        no = [r["correct"] for r in rs if r["reference"] == "no"]
        return None if not yes or not no else (sum(yes) / len(yes) + sum(no) / len(no)) / 2
    scenes = sorted({r["scene"] for r in sub})
    by = {s: [r for r in sub if r["scene"] == s] for s in scenes}
    boots = []
    for _ in range(n_boot):
        pick = rng.integers(0, len(scenes), size=len(scenes))
        v = bal([r for j in pick for r in by[scenes[j]]])
        if v is not None:
            boots.append(v)
    yes = [r for r in sub if r["reference"] == "yes"]
    no = [r for r in sub if r["reference"] == "no"]
    return {"n": len(sub), "reference_yes": len(yes), "reference_no": len(no), "correct_when_yes": int(sum(r["correct"] for r in yes)),
            "correct_when_no": int(sum(r["correct"] for r in no)), "plain_accuracy": sum(r["correct"] for r in sub) / len(sub),
            "balanced_accuracy": bal(sub), "ci95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]}


def analyse():
    tasks, ids, runs = A.load()
    rng = np.random.default_rng(20261122)
    labels = list(A.RUNS)
    rows = score_all(tasks, ids, runs)
    out = {"n_tasks": len(ids), "scenes": len({tasks[i]["base_scene_id"] for i in ids}), "bootstrap_resamples": A.N_BOOT, "permutations": A.N_PERM,
           "configurations": CONFIG, "holm_family": FAMILY, "systems": {}, "pairs": {}, "sensitivity": {}}

    for m in labels:
        r = rows[m]
        x = [r[i]["correct"] for i in ids]
        cl = [r[i]["scene"] for i in ids]
        geo = [i for i in ids if r[i]["category"] == "geometric_reasoning" and r[i]["expect"] == "answer"]
        passab = [i for i in geo if r[i]["template"] in ("robot_passage", "passage_numeric")]
        other = [i for i in geo if i not in passab]
        out["systems"][m] = {
            "overall": {"k": int(sum(x)), "n": len(x), "wilson95": A.wilson(int(sum(x)), len(x)), "scene_bootstrap95": A.cluster_boot_rate(x, cl, rng)},
            "primary_chance_corrected_gap": chance_corrected_gap(r, ids, rng),
            "yes_no_balanced_accuracy": balanced_accuracy(r, ids, rng),
            "geometric_split": {"passability_yes_no": [int(sum(r[i]["correct"] for i in passab)), len(passab)],
                                "gap_size_and_comparison": [int(sum(r[i]["correct"] for i in other)), len(other)]},
            "icc": A.icc(x, cl)}

    for ia, a in enumerate(labels):
        for b in labels[ia + 1:]:
            pair = {}
            for scope in ["overall", "answerable", "reasoning_pooled"] + FAMILY:
                pair[scope] = compare(rows[a], rows[b], scope_ids(ids, rows[a], scope), rng)
            adj = holm([pair[s]["permutation_p"] for s in FAMILY])
            for s, p in zip(FAMILY, adj):
                pair[s]["holm_adjusted_p"] = p
            for scope in pair:
                pair[scope]["verdict"] = verdict(pair[scope], pair[scope].get("holm_adjusted_p"))
            # leave one question type out (exploratory): how far the overall difference moves
            loo = []
            for tpl in sorted({rows[a][i]["template"] for i in ids}):
                keep = [i for i in ids if rows[a][i]["template"] != tpl]
                d = sum(rows[a][i]["correct"] - rows[b][i]["correct"] for i in keep) / len(keep)
                net = sum(rows[a][i]["correct"] - rows[b][i]["correct"] for i in ids if rows[a][i]["template"] == tpl)
                loo.append({"left_out": tpl, "tasks_left_out": len(ids) - len(keep), "net_tasks_in_that_type": int(net), "difference_without_it": d})
            most = max(loo, key=lambda e: abs(e["net_tasks_in_that_type"]))
            keep = [i for i in ids if rows[a][i]["template"] != most["left_out"]]
            pair["leave_one_question_type_out"] = {
                "overall_difference": pair["overall"]["difference"], "net_tasks": pair["overall"]["only_a"] - pair["overall"]["only_b"],
                "range_of_difference": [min(e["difference_without_it"] for e in loo), max(e["difference_without_it"] for e in loo)],
                "most_influential_type": most, "comparison_without_most_influential_type": compare(rows[a], rows[b], keep, rng)}
            pair["leave_one_question_type_out"]["comparison_without_most_influential_type"]["verdict"] = verdict(pair["leave_one_question_type_out"]["comparison_without_most_influential_type"])
            out["pairs"][f"{a}__vs__{b}"] = pair

    # sensitivity to how replies are read
    for name, kw in {"strict_reading_no_rules": {"reading": "strict"}, "bare_null_read_as_abstention": {"null_as_abstention": True}}.items():
        alt = score_all(tasks, ids, runs, **kw)
        entry = {"overall_correct": {m: int(sum(alt[m][i]["correct"] for i in ids)) for m in labels},
                 "recognition_correct": {m: int(sum(alt[m][i]["correct"] for i in scope_ids(ids, alt[m], A.CONTROL))) for m in labels},
                 "abstention_correct": {m: int(sum(alt[m][i]["correct"] for i in scope_ids(ids, alt[m], "abstention_on_unobservable"))) for m in labels},
                 "primary_gap": {m: chance_corrected_gap(alt[m], ids, rng) for m in labels}, "pairs_overall": {}}
        for ia, a in enumerate(labels):
            for b in labels[ia + 1:]:
                c = compare(alt[a], alt[b], list(ids), rng)
                c["verdict"] = verdict(c)
                entry["pairs_overall"][f"{a}__vs__{b}"] = c
        out["sensitivity"][name] = entry
    out["reference_balance"] = {tpl: dict(Counter(rows[labels[0]][i]["reference"] for i in ids if rows[labels[0]][i]["template"] == tpl and rows[labels[0]][i]["expect"] == "answer"))
                                for tpl in sorted({rows[labels[0]][i]["template"] for i in ids}) if tasks[next(i for i in ids if tasks[i]["template"] == tpl)]["answer_type"] == "yesno"}
    return out


def write_markdown(s, path):
    L = []
    add = L.append
    pts = lambda v: f"{100 * v:+.1f}"  # noqa: E731
    ci = lambda v: f"[{100 * v[0]:+.1f}, {100 * v[1]:+.1f}]"  # noqa: E731
    pv = lambda v: "<0.0001" if v < 0.0001 else f"{v:.4f}" if v < 0.01 else f"{v:.3f}"  # noqa: E731
    labels = list(s["systems"])
    add("# Revised statistical report\n")
    add("_Written by `scripts/phase5_statistics.py` from the raw replies, with the independent audit's scorer and tests. It replaces no earlier file: the frozen "
        "protocols, predictions and Phase 2 to 4 reports are unchanged._\n")
    add("## 1. Design\n")
    add(f"- **Unit of comparison:** the same {s['n_tasks']} held-out task ids for every system (verified in the metric audit), from {s['scenes']} base scenes.")
    add("- **What a \"system\" is:** a model run under one inference configuration. Differences between systems are differences between these configurations as run, "
        "not between architectures, sizes or training methods.\n")
    add("| Label | Configuration |\n|---|---|")
    for k, v in s["configurations"].items():
        add(f"| {k} | {v} |")
    add(f"\n- **Interval:** 95% percentile interval from resampling base scenes with replacement ({s['bootstrap_resamples']:,} draws), so tasks from one scene stay together.")
    add(f"- **Tests:** exact McNemar on discordant tasks; sign-flip permutation over scenes ({s['permutations']:,} draws), which respects the clustering.")
    add("- **Effect sizes:** difference in percentage points; matched odds ratio (tasks only the first got right over tasks only the second got right) with an exact interval; Cohen's g.")
    add("- **Decision rule, fixed before the held-out replies were read:** one system is called higher only if the scene-bootstrap interval of the paired difference excludes zero.")
    add(f"- **Added here:** Holm adjustment of the permutation p-values over the six capability-level comparisons within each pair ({', '.join(x.replace('_', ' ') for x in s['holm_family'])}). "
        "A capability-level difference whose adjusted p is 0.05 or more is reported as not distinguishable even if its interval excludes zero.\n")

    add("## 1a. What this revision changes\n")
    P = s["pairs"]
    gq = P["gemma-3-4b-it__vs__gemma-3-4b-it-unquantized"]
    loo = gq["leave_one_question_type_out"]
    strict_q = s["sensitivity"]["strict_reading_no_rules"]["primary_gap"]["qwen2.5-vl-7b-instruct"]
    cg = P["claude-opus-5-5__vs__gemma-3-4b-it-unquantized"]["geometric_reasoning"]
    ba = {m: s["systems"][m]["yes_no_balanced_accuracy"] for m in labels}
    add("1. **The reference model scores higher than each open-weight configuration, overall and on pooled reasoning, under every reading and with any one question type left out.** "
        "Smallest overall difference across all sensitivity analyses: "
        f"{min(100 * min(P[k]['leave_one_question_type_out']['range_of_difference'][0], s['sensitivity']['strict_reading_no_rules']['pairs_overall'][k]['difference'], s['sensitivity']['bare_null_read_as_abstention']['pairs_overall'][k]['difference']) for k in P if k.startswith('claude')):.1f} points.")
    add(f"2. **The two Gemma configurations are not shown to differ in any stable way.** The overall difference is {pts(-gq['overall']['difference'])} points {ci([-gq['overall']['ci95'][1], -gq['overall']['ci95'][0]])} "
        f"for the unquantized run, a net of {-loo['net_tasks']} tasks, of which {-loo['most_influential_type']['net_tasks_in_that_type']} are one question type ({loo['most_influential_type']['left_out']}) in which every reference "
        f"answer is the same and each configuration gives one reply throughout. Without that type the difference is {pts(-loo['comparison_without_most_influential_type']['difference'])} "
        f"{ci([-loo['comparison_without_most_influential_type']['ci95'][1], -loo['comparison_without_most_influential_type']['ci95'][0]])}. The earlier statement that the unquantized run was better \"mostly on occlusion\" "
        "described this one flipped reply. The pair also differs in more than quantization (section 1), so it is an inference-configuration comparison.")
    add(f"3. **Geometric accuracy is not a usable basis for comparing systems that give one reply per question type.** The reference model against unquantized Gemma on the geometric category is "
        f"{pts(cg['difference'])} {ci(cg['ci95'])}, {cg['verdict']}; but most of Gemma's correct geometric answers are \"yes\" to every robot-passage question. On yes/no questions scored so that one reply "
        f"throughout earns nothing (section 4), the reference model reaches {ba['claude-opus-5-5']['balanced_accuracy']:.2f} and no open-weight configuration is above 0.50.")
    add(f"4. **The pre-specified recognition-minus-reasoning difference is positive in all four systems, but for Qwen it rests on a reading rule.** With answers accepted only as exact option text, "
        f"Qwen's difference is {strict_q['difference']:+.2f} [{strict_q['ci95'][0]:+.2f}, {strict_q['ci95'][1]:+.2f}], because it gave most recognition answers as option numbers. The rule was in the parser "
        "before any held-out task was run and the model's own stated reasons agree with it in every such reply, so the frozen reading stands; the dependence is reported.")
    add("5. **One reported count was off by one** (false confident answers, unquantized Gemma: 184, not 183), and **three Qwen replies of a bare `null` were on unobservable tasks**, not answerable ones as an "
        "earlier note said. Neither changes a conclusion; both are corrected here.\n")
    add("## 2. Pre-specified primary result: recognition against reasoning, per system\n")
    add("Accuracy is rescaled so that guessing among the listed options scores 0 and a perfect score is 1, then recognition minus pooled reasoning is taken.\n")
    add("| System | Recognition | Reasoning | Difference | 95% CI | Interval excludes zero |\n|---|---:|---:|---:|---|---|")
    for m in labels:
        g = s["systems"][m]["primary_chance_corrected_gap"]
        add(f"| {m} | {g['recognition']:.2f} | {g['reasoning']:.2f} | {g['difference']:+.2f} | [{g['ci95'][0]:+.2f}, {g['ci95'][1]:+.2f}] | {'yes' if g['ci95'][0] > 0 or g['ci95'][1] < 0 else 'no'} |")
    add("\nThe hypothesis this benchmark was built to test is that recognition does not imply reliable reasoning. In every system the difference is positive and its interval "
        "excludes zero. Two cautions follow from the audit: the recognition score of a system that answers with option numbers depends on the reading rule (section 5), and the "
        "reasoning score of a system that gives one reply per question type is partly a base rate (section 6).\n")

    add("## 3. Paired comparisons\n")
    for key, pair in s["pairs"].items():
        a, b = key.split("__vs__")
        add(f"### {a} against {b}\n")
        add("| Scope | Tasks (scenes) | First | Second | Difference (points) | 95% CI | Only first / only second | McNemar p | Permutation p | Holm p | Odds ratio (95% CI) | Cohen's g | Reading |\n|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---|")
        for scope in ["overall", "answerable", "reasoning_pooled"] + s["holm_family"]:
            r = pair[scope]
            orr = "n/a" if r["matched_odds_ratio_ci95"] is None else (
                f"{'inf' if r['matched_odds_ratio'] is None else format(r['matched_odds_ratio'], '.1f')} ({r['matched_odds_ratio_ci95'][0]:.1f} to "
                f"{'inf' if math.isinf(r['matched_odds_ratio_ci95'][1]) else format(r['matched_odds_ratio_ci95'][1], '.1f')})")
            add(f"| {scope.replace('_', ' ')} | {r['n']} ({r['scenes']}) | {r['a_correct']} | {r['b_correct']} | {pts(r['difference'])} | {ci(r['ci95'])} | {r['only_a']} / {r['only_b']} | "
                f"{pv(r['mcnemar_exact_p'])} | {pv(r['permutation_p'])} | {pv(r['holm_adjusted_p']) if 'holm_adjusted_p' in r else ''} | {orr} | "
                f"{'n/a' if r['cohens_g'] is None else format(r['cohens_g'], '.2f')} | {r['verdict']} |")
        add("")

    add("## 4. Yes/no questions scored so that one reply throughout earns nothing (exploratory)\n")
    add(f"Balanced accuracy over the answerable yes/no question types in which both references occur ({', '.join(BALANCED_TYPES)}): the mean of accuracy on reference-yes tasks and accuracy "
        "on reference-no tasks. A system that always says \"yes\", or always \"no\", scores 0.50. Abstaining on an answerable task counts as wrong.\n")
    add("| System | Tasks (reference yes / no) | Correct when yes | Correct when no | Plain accuracy | Balanced accuracy | 95% CI | Above 0.50 |\n|---|---|---:|---:|---:|---:|---|---|")
    for m in labels:
        q = s["systems"][m]["yes_no_balanced_accuracy"]
        add(f"| {m} | {q['n']} ({q['reference_yes']} / {q['reference_no']}) | {q['correct_when_yes']} | {q['correct_when_no']} | {q['plain_accuracy']:.2f} | {q['balanced_accuracy']:.2f} | "
            f"[{q['ci95'][0]:.2f}, {q['ci95'][1]:.2f}] | {'yes' if q['ci95'][0] > 0.5 else 'no'} |")
    add("\nGeometric category split by kind of question:\n")
    add("| System | Passability, yes/no (robot_passage, passage_numeric) | Gap size and comparison (gap_bin, wider_gap) |\n|---|---|---|")
    for m in labels:
        g = s["systems"][m]["geometric_split"]
        add(f"| {m} | {g['passability_yes_no'][0]} of {g['passability_yes_no'][1]} | {g['gap_size_and_comparison'][0]} of {g['gap_size_and_comparison'][1]} |")
    add("\nReference answers per yes/no question type in the subset (answerable tasks): " + "; ".join(f"{k}: {', '.join(f'{a} {n}' for a, n in sorted(v.items()))}" for k, v in s["reference_balance"].items()) + ".\n")

    add("## 5. Sensitivity to how replies are read (exploratory)\n")
    st, nu = s["sensitivity"]["strict_reading_no_rules"], s["sensitivity"]["bare_null_read_as_abstention"]
    add("| System | Overall correct, as frozen | Exact option text only | Bare `null` read as abstention | Recognition, as frozen / exact only | Correct abstention, as frozen / `null` as abstention | Primary difference, as frozen / exact only |\n|---|---:|---:|---:|---|---|---|")
    for m in labels:
        base = s["systems"][m]
        rec = next(p[A.CONTROL] for k, p in s["pairs"].items() if m in k.split("__vs__"))
        rec_k = rec["a_correct"] if next(k for k in s["pairs"] if m in k.split("__vs__")).split("__vs__")[0] == m else rec["b_correct"]
        ab = next(p["abstention_on_unobservable"] for k, p in s["pairs"].items() if m in k.split("__vs__"))
        ab_k = ab["a_correct"] if next(k for k in s["pairs"] if m in k.split("__vs__")).split("__vs__")[0] == m else ab["b_correct"]
        add(f"| {m} | {base['overall']['k']} | {st['overall_correct'][m]} | {nu['overall_correct'][m]} | {rec_k} / {st['recognition_correct'][m]} | {ab_k} / {nu['abstention_correct'][m]} | "
            f"{base['primary_chance_corrected_gap']['difference']:+.2f} / {st['primary_gap'][m]['difference']:+.2f} [{st['primary_gap'][m]['ci95'][0]:+.2f}, {st['primary_gap'][m]['ci95'][1]:+.2f}] |")
    add("\nOverall paired differences under each reading:\n")
    add("| Pair | As frozen | Exact option text only | Bare `null` as abstention |\n|---|---|---|---|")
    for key, pair in s["pairs"].items():
        f = lambda r: f"{pts(r['difference'])} {ci(r['ci95'])}, {r['verdict']}"  # noqa: E731
        add(f"| {key.replace('__vs__', ' against ')} | {f(pair['overall'])} | {f(st['pairs_overall'][key])} | {f(nu['pairs_overall'][key])} |")
    add("\nThe frozen reading is the primary one. The alternatives are shown so that a reader can see which conclusions depend on it.\n")

    add("## 6. Sensitivity to one question type at a time (exploratory)\n")
    add("For each pair, the overall difference was recomputed 22 times, each time leaving out one question type. This removes nothing from the benchmark; it shows how much of a "
        "difference rests on a single type.\n")
    add("| Pair | Overall difference, net tasks | Range when one type is left out | Type that moves it most (net tasks) | Difference without that type | 95% CI | Reading |\n|---|---|---|---|---:|---|---|")
    for key, pair in s["pairs"].items():
        q = pair["leave_one_question_type_out"]
        w = q["comparison_without_most_influential_type"]
        add(f"| {key.replace('__vs__', ' against ')} | {pts(q['overall_difference'])}, {q['net_tasks']:+d} | {pts(q['range_of_difference'][0])} to {pts(q['range_of_difference'][1])} | "
            f"{q['most_influential_type']['left_out']} ({q['most_influential_type']['net_tasks_in_that_type']:+d}) | {pts(w['difference'])} | {ci(w['ci95'])} | {w['verdict']} |")
    add("")

    add("## 7. Clustering by scene\n")
    add("| System | Wilson 95% (tasks independent) | Scene-bootstrap 95% | Within-scene correlation |\n|---|---|---|---:|")
    for m in labels:
        o = s["systems"][m]["overall"]
        add(f"| {m} | [{100 * o['wilson95'][0]:.1f}, {100 * o['wilson95'][1]:.1f}] | [{100 * o['scene_bootstrap95'][0]:.1f}, {100 * o['scene_bootstrap95'][1]:.1f}] | {s['systems'][m]['icc']:+.2f} |")
    add("\nWith a median of two tasks per scene and little within-scene correlation, the two kinds of interval nearly coincide. All comparisons above use the scene-level procedure regardless.\n")
    Path(path).write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="experiments/phase5_validation/statistics")
    args = ap.parse_args()
    out_dir = ROOT / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    result = analyse()
    (out_dir / "statistics.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    write_markdown(result, out_dir / "STATISTICAL_REPORT.md")
    for k, p in result["pairs"].items():
        q = p["leave_one_question_type_out"]
        print(k, "| overall", round(100 * p["overall"]["difference"], 1), [round(100 * x, 1) for x in p["overall"]["ci95"]], p["overall"]["verdict"],
              "| most influential:", q["most_influential_type"]["left_out"], q["most_influential_type"]["net_tasks_in_that_type"],
              "->", round(100 * q["comparison_without_most_influential_type"]["difference"], 1), [round(100 * x, 1) for x in q["comparison_without_most_influential_type"]["ci95"]])
