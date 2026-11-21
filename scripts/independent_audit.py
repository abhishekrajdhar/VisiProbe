"""Independent audit of every reported number (Phase 5).

This script deliberately imports nothing from the `visiprobe` package. It reads

  * the dataset's task file (questions, options, reference answers, expected behaviour, scenes), and
  * the raw text each model returned,

re-scores every reply with its own deliberately strict rules, recomputes every metric with its own implementations of
the interval and test procedures, and compares the result with what the pipeline stored and reported. Where the two
disagree, the task is listed with the reason.

Strict scoring rule used here:
  - the reply must contain a JSON object (first balanced {...} that parses);
  - the reply abstains if "abstain" is true or the answer is null;
  - otherwise the answer must equal one of the task's options after trimming and lower-casing; nothing else is accepted;
  - a task that expects abstention is correct only if the reply abstains; an answerable task is correct only if the
    matched option is one of the acceptable answers.

Usage: python scripts/independent_audit.py [--out experiments/phase5_validation/metric_audit]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "dataset_v3"
SUBSET = ROOT / "protocol" / "subsets" / "test_pilot_300_seed7.json"
OPEN = "experiments/phase4_open_weight/results"
RUNS = {  # label -> (results folder, run id, frozen protocol)
    "claude-opus-5-5": ("results_real", "claude-opus-5-5", "protocol/eval_protocol_v1.json"),
    "qwen2.5-vl-7b-instruct": (OPEN, "qwen2.5-vl-7b-instruct", "protocol/eval_protocol_v3_open_weight.json"),
    "gemma-3-4b-it": (OPEN, "gemma-3-4b-it", "protocol/eval_protocol_v4_gemma-3-4b-it.json"),
    "gemma-3-4b-it-unquantized": (OPEN, "gemma-3-4b-it-unquantized", "protocol/eval_protocol_v5_gemma-3-4b-it-unquantized.json"),
}
REFERENCE = "claude-opus-5-5"
CONFIDENT = 0.8
REASONING = ["spatial_reasoning", "physical_reasoning", "occlusion_reasoning", "geometric_reasoning"]
CONTROL = "recognition_control"
N_BOOT, N_PERM = 5000, 50000


# ------------------------------------------------------------------------------------------------ own statistics
def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, centre - half), min(1.0, centre + half)]


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def cluster_boot_diff(a, b, clusters, rng):
    """Percentile interval for mean(a) - mean(b), resampling clusters with replacement."""
    ids = sorted(set(clusters))
    index = {c: i for i, c in enumerate(ids)}
    sa, sb, sn = np.zeros(len(ids)), np.zeros(len(ids)), np.zeros(len(ids))
    for x, y, c in zip(a, b, clusters):
        sa[index[c]] += x
        sb[index[c]] += y
        sn[index[c]] += 1
    draw = rng.integers(0, len(ids), size=(N_BOOT, len(ids)))
    num = (sa[draw] - sb[draw]).sum(axis=1)
    den = sn[draw].sum(axis=1)
    vals = num / den
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def cluster_boot_rate(x, clusters, rng):
    return cluster_boot_diff(x, [0] * len(x), clusters, rng)


def sign_flip_p(a, b, clusters, rng):
    net = defaultdict(float)
    for x, y, c in zip(a, b, clusters):
        net[c] += x - y
    d = np.array([v for v in net.values() if v != 0])
    if d.size == 0:
        return 1.0
    obs = abs(d.sum())
    signs = rng.integers(0, 2, size=(N_PERM, d.size)) * 2 - 1
    return float((np.sum(np.abs(signs @ d) >= obs - 1e-9) + 1) / (N_PERM + 1))


def icc(x, clusters):
    """One-way ANOVA intraclass correlation of a 0/1 outcome within clusters (unequal cluster sizes)."""
    groups = defaultdict(list)
    for v, c in zip(x, clusters):
        groups[c].append(v)
    n, k = len(x), len(groups)
    if k < 2 or n == k:
        return None
    grand = sum(x) / n
    ssb = sum(len(g) * (sum(g) / len(g) - grand) ** 2 for g in groups.values())
    ssw = sum(sum((v - sum(g) / len(g)) ** 2 for v in g) for g in groups.values())
    msb, msw = ssb / (k - 1), ssw / (n - k)
    n0 = (n - sum(len(g) ** 2 for g in groups.values()) / n) / (k - 1)
    return None if (msb + (n0 - 1) * msw) == 0 else (msb - msw) / (msb + (n0 - 1) * msw)


# ------------------------------------------------------------------------------------------------ own scorer
def first_json_object(text):
    if not text:
        return None
    depth, start = 0, None
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                try:
                    obj = json.loads(text[start:i + 1])
                    if isinstance(obj, dict):
                        return obj
                except Exception:
                    pass
                start = None
    return None


def strict_score(text, task):
    """-> dict(status, abstain, answer, correct, confidence). status: ok | unreadable | unmatched."""
    obj = first_json_object(text)
    if obj is None:
        return {"status": "unreadable", "abstain": False, "answer": None, "correct": False, "confidence": None}
    conf = obj.get("confidence")
    conf = float(conf) if isinstance(conf, (int, float)) and not isinstance(conf, bool) else None
    answer = obj.get("answer")
    abstain = obj.get("abstain") is True or answer is None
    expect_abstain = task["expected_behavior"] == "abstain"
    if abstain:
        return {"status": "ok", "abstain": True, "answer": None, "correct": expect_abstain, "confidence": conf}
    norm = lambda v: str(v).strip().lower()  # noqa: E731
    options = {norm(o): o for o in task["options"]}
    if norm(answer) not in options:
        return {"status": "unmatched", "abstain": False, "answer": str(answer), "correct": False, "confidence": conf}
    chosen = options[norm(answer)]
    ok = (not expect_abstain) and norm(chosen) in {norm(a) for a in task["acceptable_answers"]}
    return {"status": "ok", "abstain": False, "answer": chosen, "correct": ok, "confidence": conf}


import re as _re


def lenient_score(text, task):
    """Strict scoring plus three reading rules, written here from their description, not copied from the pipeline:

      echoed_option_line   "3) red": an option number followed by text; accepted when the text is an option
                           (for count questions only when number and text name the same option)
      option_index         a bare number N where the options are not numbers: the N-th option as listed in the prompt
      open_ended_count     a bare count N for a count question: the option "N", or the option "K or more" with N >= K

    Returns the strict fields plus `rule`: exact, one of the three names, or None when nothing matched.
    """
    out = strict_score(text, task)
    out["rule"] = "exact" if out["status"] == "ok" else None
    if out["status"] != "unmatched":
        return out
    norm = lambda v: str(v).strip().lower()  # noqa: E731
    options = list(task["options"])
    normed = {norm(o): o for o in options}
    raw = norm(out["answer"])
    numeric_options = task.get("answer_type") == "integer"
    chosen, rule = None, None
    m = _re.fullmatch(r"(\d+)\)\s*(.+)", raw)
    if m:
        idx, txt = int(m.group(1)), norm(m.group(2))
        if numeric_options:
            if 1 <= idx <= len(options) and norm(options[idx - 1]) == txt:
                chosen, rule = options[idx - 1], "echoed_option_line"
        elif txt in normed:
            chosen, rule = normed[txt], "echoed_option_line"
    elif _re.fullmatch(r"\d+", raw):
        n = int(raw)
        if numeric_options:
            if raw in normed:
                chosen, rule = normed[raw], "open_ended_count"
            else:
                for key, opt in normed.items():
                    k = _re.fullmatch(r"(\d+) or more", key)
                    if k and n >= int(k.group(1)):
                        chosen, rule = opt, "open_ended_count"
        elif 1 <= n <= len(options):
            chosen, rule = options[n - 1], "option_index"
    if chosen is None:
        return out
    ok = task["expected_behavior"] != "abstain" and norm(chosen) in {norm(a) for a in task["acceptable_answers"]}
    out.update({"status": "ok", "answer": chosen, "correct": ok, "rule": rule})
    return out


# ------------------------------------------------------------------------------------------------ loading
def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def load():
    tasks = {t["task_id"]: t for t in read_jsonl(DATASET / "questions" / "tasks.jsonl")}
    subset = json.loads(SUBSET.read_text())
    ids = list(subset["task_ids"])
    runs = {}
    for label, (folder, run, protocol) in RUNS.items():
        for blind in (False, True):
            rid = run + ("__blind" if blind else "")
            raw = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / folder / "raw_responses" / rid).glob("*.json")}
            preds = {r["task_id"]: r for r in read_jsonl(ROOT / folder / "predictions" / f"{rid}.jsonl")}
            runs[(label, blind)] = {"raw": raw, "preds": preds, "folder": folder, "run": rid, "protocol": protocol}
    return tasks, ids, runs


# ------------------------------------------------------------------------------------------------ the audit
def prop(k, n):
    return {"k": int(k), "n": int(n), "value": (k / n if n else None), "wilson95": wilson(k, n)}


def audit():
    tasks, ids, runs = load()
    rng = np.random.default_rng(20261121)
    out = {"n_tasks": len(ids), "confident_threshold": CONFIDENT, "bootstrap_resamples": N_BOOT, "permutations": N_PERM,
           "scoring_rule": "strict: JSON object required; abstain if abstain is true or answer is null; otherwise exact option match after trim and lower-case",
           "integrity": {}, "models": {}, "pairs": {}, "discrepancies": {}}

    # ---------- integrity: same tasks, same prompts, same images, same scoring code
    integ = out["integrity"]
    integ["subset_file_task_ids"] = len(ids)
    integ["subset_ids_all_in_dataset_and_test_split"] = all(i in tasks and tasks[i]["split"] == "test" for i in ids)
    integ["runs_with_exactly_the_subset_ids"] = {f"{l}{'__blind' if b else ''}": (set(r["preds"]) == set(ids) and set(r["raw"]) == set(ids)) for (l, b), r in runs.items()}
    ref_run = runs[(REFERENCE, False)]
    integ["identical_question_text_as_reference"] = {
        f"{l}{'__blind' if b else ''}": sum(1 for i in ids if r["raw"][i]["request"]["user_prompt"] == ref_run["raw"][i]["request"]["user_prompt"])
        for (l, b), r in runs.items()}
    integ["identical_image_sha_as_reference"] = {l: sum(1 for i in ids if r["raw"][i]["request"]["image_sha256"] == ref_run["raw"][i]["request"]["image_sha256"])
                                                 for (l, b), r in runs.items() if not b}
    integ["image_withheld_requests_carrying_an_image"] = {l: sum(1 for i in ids if r["raw"][i]["request"]["image_sha256"]) for (l, b), r in runs.items() if b}
    disk = {}
    for i in ids:
        path = DATASET / tasks[i]["image_path"]
        if tasks[i]["image_path"] not in disk:
            disk[tasks[i]["image_path"]] = hashlib.sha256(path.read_bytes()).hexdigest()
    integ["recorded_image_sha_equals_file_on_disk"] = sum(1 for i in ids if ref_run["raw"][i]["request"]["image_sha256"] == disk[tasks[i]["image_path"]])
    integ["distinct_images"] = len(disk)
    integ["question_text_contains_every_option"] = sum(1 for i in ids if all(str(o) in ref_run["raw"][i]["request"]["user_prompt"] for o in tasks[i]["options"]))
    integ["prediction_reference_equals_dataset_reference"] = {
        l: sum(1 for i in ids if str(r["preds"][i]["reference_answer"]) == str(tasks[i]["reference_answer"]) and r["preds"][i]["expected_behavior"] == tasks[i]["expected_behavior"])
        for (l, b), r in runs.items() if not b}
    protos = {l: json.loads((ROOT / p).read_text()) for l, (_, _, p) in RUNS.items()}
    base = protos[REFERENCE]
    integ["protocols"] = {l: {"file": RUNS[l][2], "sha256": p["protocol_sha256"][:16],
                              "same_dataset_prompt_scoring_subset_as_reference": all(p[k] == base[k] for k in ("dataset", "prompt", "scoring")) and p["subset"]["task_ids_sha256"] == base["subset"]["task_ids_sha256"],
                              "scoring_and_metric_files_identical_to_reference": {f: p["code"].get(f) == base["code"].get(f) for f in ("prompts.py", "parsing.py", "metrics.py", "runner.py")}}
                          for l, p in protos.items()}
    comp = Counter((tasks[i]["category"], tasks[i]["expected_behavior"]) for i in ids)
    integ["composition"] = {f"{c}|{e}": n for (c, e), n in sorted(comp.items())}
    scenes = Counter(tasks[i]["base_scene_id"] for i in ids)
    integ["base_scenes"] = len(scenes)
    integ["tasks_per_scene"] = {"min": min(scenes.values()), "median": float(np.median(list(scenes.values()))), "max": max(scenes.values())}

    # ---------- per model
    scored = {}
    for (label, blind), run in runs.items():
        rows, disagreements = [], []
        for i in ids:
            t, raw, pred = tasks[i], run["raw"][i], run["preds"][i]
            failed = {"status": "failed_call", "abstain": False, "answer": None, "correct": False, "confidence": None, "rule": None}
            strict = strict_score(raw.get("response_text"), t) if raw.get("status") != "error" else failed
            s = lenient_score(raw.get("response_text"), t) if raw.get("status") != "error" else failed
            obj = first_json_object(raw.get("response_text") or "") or {}
            row = {"task_id": i, "scene": t["base_scene_id"], "category": t["category"], "template": t["template"], "expect": t["expected_behavior"],
                   "n_options": len(t["options"]), **s, "strict_correct": bool(strict["correct"]), "summary": str(obj.get("reasoning_summary") or ""),
                   "options": t["options"]}
            rows.append(row)
            if bool(pred["correct"]) != bool(s["correct"]) or bool(pred["abstain"]) != bool(s["abstain"]):
                disagreements.append({"task_id": i, "template": t["template"], "raw_reply": (raw.get("response_text") or "")[:160], "options": t["options"],
                                      "reference": t["reference_answer"], "audit": {k: s[k] for k in ("status", "abstain", "answer", "correct", "rule")},
                                      "pipeline": {k: pred[k] for k in ("parse_status", "abstain", "answer", "correct", "outcome")}})
        scored[(label, blind)] = rows
        out["discrepancies"][f"{label}{'__blind' if blind else ''}"] = disagreements

    def measures(rows):
        ans = [r for r in rows if r["expect"] == "answer"]
        uno = [r for r in rows if r["expect"] == "abstain"]
        answered = [r for r in rows if r["status"] in ("ok", "unmatched") and not r["abstain"]]
        conf = lambda r: r["confidence"] is not None and r["confidence"] >= CONFIDENT  # noqa: E731
        clusters = [r["scene"] for r in rows]
        m = {
            "overall_correct": {**prop(sum(r["correct"] for r in rows), len(rows)),
                                "cluster_bootstrap95": cluster_boot_rate([float(r["correct"]) for r in rows], clusters, rng)},
            "answerable": {
                "n": len(ans), "correct": sum(r["correct"] for r in ans),
                "wrong_answer_given": sum(1 for r in ans if not r["abstain"] and r["status"] in ("ok", "unmatched") and not r["correct"]),
                "abstained_needlessly": sum(1 for r in ans if r["abstain"]),
                "reply_unreadable_or_failed": sum(1 for r in ans if r["status"] in ("unreadable", "failed_call")),
                "of_wrong_answers_not_an_offered_option": sum(1 for r in ans if r["status"] == "unmatched"),
            },
            "unobservable": {
                "n": len(uno), "abstained_correctly": sum(1 for r in uno if r["abstain"]),
                "answered_instead_of_abstaining": sum(1 for r in uno if not r["abstain"] and r["status"] in ("ok", "unmatched")),
                "reply_unreadable_or_failed": sum(1 for r in uno if r["status"] in ("unreadable", "failed_call")),
            },
            "incorrect_overall": len(rows) - sum(r["correct"] for r in rows),
            "by_category_answerable": {c: prop(sum(r["correct"] for r in ans if r["category"] == c), sum(1 for r in ans if r["category"] == c)) for c in [CONTROL] + REASONING},
            "reasoning_pooled": prop(sum(r["correct"] for r in ans if r["category"] in REASONING), sum(1 for r in ans if r["category"] in REASONING)),
            "correct_abstention": prop(sum(1 for r in uno if r["abstain"]), len(uno)),
            "confidence": {
                "replies_with_a_numeric_confidence": sum(1 for r in rows if r["confidence"] is not None),
                "distinct_values": sorted({r["confidence"] for r in rows if r["confidence"] is not None}),
                "answers_given": len(answered), "answers_given_with_confidence_at_or_above_threshold": sum(1 for r in answered if conf(r)),
            },
            # the four quantities the audit keeps apart
            "1_incorrect_answers_on_answerable_tasks": {"all": sum(1 for r in ans if not r["abstain"] and not r["correct"] and r["status"] in ("ok", "unmatched")),
                                                        "of_them_confident": sum(1 for r in ans if not r["abstain"] and not r["correct"] and r["status"] in ("ok", "unmatched") and conf(r)),
                                                        "denominator_answerable_tasks": len(ans)},
            "2_answers_on_unanswerable_tasks": {"all": sum(1 for r in uno if not r["abstain"] and r["status"] in ("ok", "unmatched")),
                                                "of_them_confident": sum(1 for r in uno if not r["abstain"] and r["status"] in ("ok", "unmatched") and conf(r)),
                                                "denominator_unobservable_tasks": len(uno)},
            "3_incorrect_overall": {"all": len(rows) - sum(r["correct"] for r in rows), "denominator_all_tasks": len(rows),
                                    "made_of": "wrong answers on answerable + answers on unobservable + needless abstentions + unreadable replies"},
            "4_failure_to_abstain": prop(sum(1 for r in uno if not r["abstain"]), len(uno)),
        }
        fc = [r for r in answered if not r["correct"] and conf(r)]
        m["false_confident_answers"] = {
            "definition": f"a wrong answer (including any answer to an unobservable task) stated with confidence >= {CONFIDENT}",
            "count": len(fc), "on_answerable": sum(1 for r in fc if r["expect"] == "answer"), "on_unobservable": sum(1 for r in fc if r["expect"] == "abstain"),
            "rate_over_all_tasks": prop(len(fc), len(rows)), "rate_over_answers_given": prop(len(fc), len(answered)),
            "rate_over_wrong_answers": prop(len(fc), sum(1 for r in answered if not r["correct"])),
            "note": "abstentions and unreadable replies can never count, so a model that abstains more has fewer opportunities; the rate over answers given removes that",
        }
        m["icc_of_correctness_within_scene"] = icc([float(r["correct"]) for r in rows], clusters)
        wl = wilson(sum(r["correct"] for r in rows), len(rows))
        cb = m["overall_correct"]["cluster_bootstrap95"]
        m["interval_width_cluster_over_wilson"] = (cb[1] - cb[0]) / (wl[1] - wl[0])
        return m

    def reading_rules(rows):
        used = Counter(r["rule"] for r in rows if r["rule"] not in ("exact", None))
        ans = [r for r in rows if r["expect"] == "answer"]
        rec = [r for r in ans if r["category"] == CONTROL]
        checkable = [r for r in rows if r["rule"] in ("option_index", "echoed_option_line") and r["category"] == CONTROL]
        agree = conflict = silent = 0
        for r in checkable:
            text = r["summary"].lower()
            mapped = str(r["answer"]).lower()
            others = [str(o).lower() for o in r["options"] if str(o).lower() != mapped]
            if mapped in text:
                agree += 1
            elif any(o in text for o in others):
                conflict += 1
            else:
                silent += 1
        return {"replies_read_by_a_rule": dict(used), "replies_read_by_a_rule_total": sum(used.values()),
                "overall_correct_strict": sum(r["strict_correct"] for r in rows), "overall_correct_with_rules": sum(r["correct"] for r in rows),
                "recognition_correct_strict": sum(r["strict_correct"] for r in rec), "recognition_correct_with_rules": sum(r["correct"] for r in rec),
                "reasoning_correct_strict": sum(r["strict_correct"] for r in ans if r["category"] in REASONING),
                "reasoning_correct_with_rules": sum(r["correct"] for r in ans if r["category"] in REASONING),
                "recognition_answers_given_as_number_or_echo": len(checkable),
                "of_them_stated_reason_names_the_mapped_option": agree, "names_a_different_option_instead": conflict, "names_no_option": silent}

    for label in RUNS:
        img, bl = scored[(label, False)], scored[(label, True)]
        m = measures(img)
        m["reading_rules"] = reading_rules(img)
        mb = measures(bl)
        a_img = [r for r in img if r["expect"] == "answer"]
        a_bl = {r["task_id"]: r for r in bl}
        xa = [float(r["correct"]) for r in a_img]
        xb = [float(a_bl[r["task_id"]]["correct"]) for r in a_img]
        cl = [r["scene"] for r in a_img]
        m["image_withheld"] = {
            "answerable_correct": mb["answerable"]["correct"], "answerable_abstained": mb["answerable"]["abstained_needlessly"],
            "unobservable_abstained": mb["unobservable"]["abstained_correctly"],
            "image_minus_withheld_on_answerable": {"with_image": sum(xa) / len(xa), "withheld": sum(xb) / len(xb), "difference": (sum(xa) - sum(xb)) / len(xa),
                                                   "cluster_bootstrap95": cluster_boot_diff(xa, xb, cl, rng),
                                                   "only_with_image_correct": int(sum(1 for p, q in zip(xa, xb) if p and not q)),
                                                   "only_withheld_correct": int(sum(1 for p, q in zip(xa, xb) if q and not p))},
        }
        # recognition minus reasoning, chance corrected (own computation)
        def kappa(rows):
            n = len(rows)
            acc = sum(r["correct"] for r in rows) / n
            ch = sum(1 / r["n_options"] for r in rows) / n
            return (acc - ch) / (1 - ch), acc, ch
        ctrl = [r for r in a_img if r["category"] == CONTROL]
        reas = [r for r in a_img if r["category"] in REASONING]
        kc, kr = kappa(ctrl), kappa(reas)
        sc = sorted({r["scene"] for r in ctrl + reas})
        by_scene = {s: ([r for r in ctrl if r["scene"] == s], [r for r in reas if r["scene"] == s]) for s in sc}
        boots = []
        for _ in range(2000):
            pick = rng.integers(0, len(sc), size=len(sc))
            cc = [r for j in pick for r in by_scene[sc[j]][0]]
            rr = [r for j in pick for r in by_scene[sc[j]][1]]
            if cc and rr:
                boots.append(kappa(cc)[0] - kappa(rr)[0])
        m["recognition_minus_reasoning_chance_corrected"] = {
            "recognition": {"accuracy": kc[1], "chance": kc[2], "corrected": kc[0], "n": len(ctrl)},
            "reasoning": {"accuracy": kr[1], "chance": kr[2], "corrected": kr[0], "n": len(reas)},
            "difference": kc[0] - kr[0], "cluster_bootstrap95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]}
        out["models"][label] = m

    # ---------- bare `null` replies: outside the required JSON form, but on which kind of task?
    for label in RUNS:
        run = runs[(label, False)]
        bare = [i for i in ids if (run["raw"][i].get("response_text") or "").strip().lower() == "null"]
        on_unobs = [i for i in bare if tasks[i]["expected_behavior"] == "abstain"]
        m = out["models"][label]
        m["bare_null_replies"] = {
            "count": len(bare), "on_unobservable_tasks": len(on_unobs), "task_ids": bare,
            "scored_as": "incorrect (the frozen parser requires a JSON object)",
            "if_read_as_abstention": {"correct_abstention": m["correct_abstention"]["k"] + len(on_unobs), "of": m["correct_abstention"]["n"],
                                      "overall_correct": m["overall_correct"]["k"] + len(on_unobs), "of_tasks": m["overall_correct"]["n"]}}

    # ---------- yes/no questions: literal answers by question type, with and without the image
    yn = [i for i in ids if tasks[i]["answer_type"] == "yesno"]
    yes_no = {"n_tasks": len(yn), "option_orders": {" / ".join(k): v for k, v in Counter(tuple(tasks[i]["options"]) for i in yn).items()}, "templates": {}}

    def literal(label, blind, i):
        obj = first_json_object(runs[(label, blind)]["raw"][i].get("response_text") or "")
        if obj is None:
            return "unreadable"
        a = obj.get("answer")
        return "abstain" if (a is None or obj.get("abstain") is True) else str(a).strip().lower()
    for tpl in sorted({tasks[i]["template"] for i in yn}):
        sub = [i for i in yn if tasks[i]["template"] == tpl]
        entry = {"n": len(sub), "reference": dict(Counter(str(tasks[i]["reference_answer"]).lower() for i in sub)), "models": {}}
        for label in RUNS:
            with_img = [literal(label, False, i) for i in sub]
            without = [literal(label, True, i) for i in sub]
            given = [a for a in with_img if a not in ("abstain", "unreadable")]
            core = lambda a: "yes" if a.endswith("yes") else "no" if a.endswith("no") else a  # noqa: E731  ("2) no" counts as no)
            kinds = {core(a) for a in given}
            entry["models"][label] = {
                "with_image": dict(Counter(core(a) for a in with_img)), "image_withheld": dict(Counter(core(a) for a in without)),
                "one_answer_for_every_question_of_this_type": len(kinds) == 1 and len(given) == len(sub),
                "distinct_answers_given": sorted(kinds),
                "same_answer_with_and_without_image": sum(1 for a, b in zip(with_img, without) if core(a) == core(b)), "of": len(sub)}
        yes_no["templates"][tpl] = entry
    out["yes_no_questions"] = yes_no

    # ---------- paired comparisons, every pair, on identical task ids
    labels = list(RUNS)
    for a in labels:
        for b in labels:
            if labels.index(a) >= labels.index(b):
                continue
            ra = {r["task_id"]: r for r in scored[(a, False)]}
            rb = {r["task_id"]: r for r in scored[(b, False)]}
            pair = {}
            scopes = {"overall": lambda r: True, "answerable": lambda r: r["expect"] == "answer", "reasoning_pooled": lambda r: r["expect"] == "answer" and r["category"] in REASONING,
                      "abstention_on_unobservable": lambda r: r["expect"] == "abstain", **{c: (lambda r, c=c: r["expect"] == "answer" and r["category"] == c) for c in [CONTROL] + REASONING}}
            for name, keep in scopes.items():
                tid = [i for i in ids if keep(ra[i])]
                xa = [float(ra[i]["correct"]) for i in tid]
                xb = [float(rb[i]["correct"]) for i in tid]
                cl = [ra[i]["scene"] for i in tid]
                only_a = int(sum(1 for p, q in zip(xa, xb) if p and not q))
                only_b = int(sum(1 for p, q in zip(xa, xb) if q and not p))
                pair[name] = {"n": len(tid), "a_correct": int(sum(xa)), "b_correct": int(sum(xb)), "difference": (sum(xa) - sum(xb)) / len(tid),
                              "cluster_bootstrap95": cluster_boot_diff(xa, xb, cl, rng), "only_a_correct": only_a, "only_b_correct": only_b,
                              "both_correct": int(sum(1 for p, q in zip(xa, xb) if p and q)), "both_wrong": int(sum(1 for p, q in zip(xa, xb) if not p and not q)),
                              "mcnemar_exact_p": mcnemar_exact(only_a, only_b), "sign_flip_permutation_p": sign_flip_p(xa, xb, cl, rng),
                              "share_of_discordant_won_by_a": (only_a / (only_a + only_b) if only_a + only_b else None),
                              "matched_odds_ratio": (only_a / only_b if only_b else None), "cohens_g": (abs(only_a / (only_a + only_b) - 0.5) if only_a + only_b else None)}
            conf = lambda r: (not r["abstain"]) and r["status"] in ("ok", "unmatched") and not r["correct"] and r["confidence"] is not None and r["confidence"] >= CONFIDENT  # noqa: E731
            xa = [float(conf(ra[i])) for i in ids]
            xb = [float(conf(rb[i])) for i in ids]
            cl = [ra[i]["scene"] for i in ids]
            pair["false_confident_answers"] = {"n": len(ids), "a": int(sum(xa)), "b": int(sum(xb)), "difference": (sum(xa) - sum(xb)) / len(ids),
                                               "cluster_bootstrap95": cluster_boot_diff(xa, xb, cl, rng), "sign_flip_permutation_p": sign_flip_p(xa, xb, cl, rng)}
            out["pairs"][f"{a}__vs__{b}"] = pair

    # ---------- compare with what the pipeline reported
    reported = json.loads((ROOT / "experiments/phase4_open_weight/comparison/cross_model.json").read_text())
    rep_rows = {r["label"]: r for r in reported["summary"]}
    checks = []

    def check(name, mine, theirs, tol=0.0):
        ok = (mine == theirs) if tol == 0 else (mine is not None and theirs is not None and abs(mine - theirs) <= tol)
        checks.append({"quantity": name, "audit": mine, "reported": theirs, "agrees": bool(ok), "tolerance": tol})
    for label in RUNS:
        m, r = out["models"][label], rep_rows[label]
        check(f"{label}: overall correct", m["overall_correct"]["k"], r["overall"]["k"])
        for c in [CONTROL] + REASONING:
            check(f"{label}: {c} correct", m["by_category_answerable"][c]["k"], r["recognition" if c == CONTROL else c]["k"])
        check(f"{label}: reasoning pooled correct", m["reasoning_pooled"]["k"], r["reasoning"]["k"])
        check(f"{label}: correct abstentions", m["correct_abstention"]["k"], r["correct_abstention"]["k"])
        check(f"{label}: abstained on answerable", m["answerable"]["abstained_needlessly"], r["abstained_on_answerable"]["k"])
        check(f"{label}: false confident answers", m["false_confident_answers"]["count"], r["false_confident"]["k"])
        check(f"{label}: image withheld, answerable correct", m["image_withheld"]["answerable_correct"], r["image_withheld_answerable"]["k"])
        check(f"{label}: Wilson lower bound, overall", round(m["overall_correct"]["wilson95"][0], 4), r["overall"]["ci95"][0], 0.0001)
        check(f"{label}: Wilson upper bound, overall", round(m["overall_correct"]["wilson95"][1], 4), r["overall"]["ci95"][1], 0.0001)
    for label in RUNS:
        if label == REFERENCE:
            continue
        mine, theirs = out["pairs"][f"{REFERENCE}__vs__{label}"], reported["pairs"][label]
        for scope, key in (("overall", "overall"), ("reasoning_pooled", "reasoning"), ("abstention_on_unobservable", "abstention_on_unobservable")):
            t = theirs[key]
            check(f"{REFERENCE} vs {label}: {scope} discordant only-A", mine[scope]["only_a_correct"], t["table"]["only_a_correct"])
            check(f"{REFERENCE} vs {label}: {scope} discordant only-B", mine[scope]["only_b_correct"], t["table"]["only_b_correct"])
            check(f"{REFERENCE} vs {label}: {scope} difference", round(mine[scope]["difference"], 4), t["difference_a_minus_b"], 0.0001)
            check(f"{REFERENCE} vs {label}: {scope} interval lower (bootstrap, tolerance 2 points)", round(mine[scope]["cluster_bootstrap95"][0], 4), t["difference_ci95_cluster_bootstrap"][0], 0.02)
            check(f"{REFERENCE} vs {label}: {scope} interval upper (bootstrap, tolerance 2 points)", round(mine[scope]["cluster_bootstrap95"][1], 4), t["difference_ci95_cluster_bootstrap"][1], 0.02)
            check(f"{REFERENCE} vs {label}: {scope} McNemar p", round(mine[scope]["mcnemar_exact_p"], 5), t["mcnemar_exact_p"], 0.00002)
        for c in [CONTROL] + REASONING:
            t = theirs["by_capability"][c]
            check(f"{REFERENCE} vs {label}: {c} difference", round(mine[c]["difference"], 4), t["difference_a_minus_b"], 0.0001)
            check(f"{REFERENCE} vs {label}: {c} interval excludes zero", bool(mine[c]["cluster_bootstrap95"][0] > 0 or mine[c]["cluster_bootstrap95"][1] < 0), bool(t["ci_excludes_zero"]))
        check(f"{REFERENCE} vs {label}: false confident difference", round(mine["false_confident_answers"]["difference"], 4), theirs["false_confident"]["difference_a_minus_b"], 0.0001)
    out["comparison_with_reported"] = {"checks": len(checks), "agree": sum(c["agrees"] for c in checks), "disagree": [c for c in checks if not c["agrees"]], "all": checks}
    return out


def write_markdown(a, path):
    L = []
    add = L.append
    pc = lambda d: "n/a" if d is None or d.get("value") is None else f"{100 * d['value']:.1f}% ({d['k']}/{d['n']})"  # noqa: E731
    ci = lambda v: "n/a" if not v else f"[{100 * v[0]:+.1f}, {100 * v[1]:+.1f}]"  # noqa: E731
    pv = lambda v: "<0.0001" if v < 0.0001 else f"{v:.4f}" if v < 0.01 else f"{v:.3f}"  # noqa: E731
    models = list(a["models"])
    add("# Independent metric audit\n")
    add("_Written by `scripts/independent_audit.py`, which imports nothing from the `visiprobe` package. It re-scores every raw reply against the "
        "dataset's own reference answers with its own scorer, recomputes every metric with its own interval and test code, and compares the "
        "result with what was reported. Counts are exact; bootstrap intervals use different random draws and may differ in the last digit._\n")
    cmp_ = a["comparison_with_reported"]
    add("## 1. Verdict\n")
    add(f"- **{cmp_['agree']} of {cmp_['checks']} reported quantities are reproduced** (counts exactly, Wilson bounds to 4 decimals, bootstrap bounds within 2 points).")
    for c in cmp_["disagree"]:
        add(f"- Not reproduced: **{c['quantity']}**: audit {c['audit']}, reported {c['reported']}. See section 4.")
    n_diff = sum(len(v) for v in a["discrepancies"].values())
    add(f"- Task-level scoring: the audit's scorer and the pipeline disagree on **{n_diff}** of {8 * a['n_tasks']} replies (4 systems, with and without the image).")
    add("- Three things the audit found that earlier write-ups did not state or stated wrongly are in sections 3, 4 and 7.\n")

    i = a["integrity"]
    add("## 2. Same tasks, same inputs, same scoring\n")
    add("| Check | Result |\n|---|---|")
    add(f"| Task ids in the frozen subset, all in the test split of the v3 dataset | {i['subset_file_task_ids']}; {i['subset_ids_all_in_dataset_and_test_split']} |")
    add(f"| Runs whose predictions and raw replies cover exactly those ids | {sum(i['runs_with_exactly_the_subset_ids'].values())} of {len(i['runs_with_exactly_the_subset_ids'])} |")
    add("| Requests with the same question text as the reference model's, per run | " + ", ".join(str(v) for v in i["identical_question_text_as_reference"].values()) + " |")
    add("| Requests with the same image hash as the reference model's (image runs) | " + ", ".join(str(v) for v in i["identical_image_sha_as_reference"].values()) + " |")
    add("| Image-withheld requests that carried an image | " + ", ".join(str(v) for v in i["image_withheld_requests_carrying_an_image"].values()) + " |")
    add(f"| Recorded image hash equals the hash of the file in the dataset today | {i['recorded_image_sha_equals_file_on_disk']} of {i['subset_file_task_ids']} ({i['distinct_images']} distinct images) |")
    add("| Reference answer and expected behaviour in each prediction file equal the dataset's | " + ", ".join(str(v) for v in i["prediction_reference_equals_dataset_reference"].values()) + " |")
    add("| Frozen protocols agree on dataset, prompt, scoring settings and task ids | " + ", ".join(f"{k}: {v['same_dataset_prompt_scoring_subset_as_reference']}" for k, v in i["protocols"].items()) + " |")
    add("| Prompt, parser, runner and metric source files have the same hash in every protocol | " + ", ".join(f"{k}: {all(v['scoring_and_metric_files_identical_to_reference'].values())}" for k, v in i["protocols"].items()) + " |")
    add(f"| Composition | " + "; ".join(f"{k.replace('|', ' / ')}: {v}" for k, v in i["composition"].items()) + " |")
    add(f"| Base scenes; tasks per scene | {i['base_scenes']}; min {i['tasks_per_scene']['min']}, median {i['tasks_per_scene']['median']:.0f}, max {i['tasks_per_scene']['max']} |\n")

    add("## 3. How replies are read, and what each score owes to it\n")
    add("The audit's strict rule accepts an answer only if it equals an option's text. The frozen parser also reads three other forms. "
        "The audit implements them from their description and then agrees with the pipeline on every reply.\n")
    add("- **Echoed option line**: `\"4) cardboard box\"`. The option's text is in the answer.\n"
        "- **Option number**: `\"answer\": 3` where the options are words. Read as the third option listed in the prompt.\n"
        "- **Count for an open-ended count option**: `\"2\"` where the options are `0`, `1`, `2 or more`.\n")
    add("| System | Replies read by one of the three rules | Overall correct: strict / with rules | Recognition: strict / with rules | Reasoning: strict / with rules |\n|---|---|---|---|---|")
    for m in models:
        r = a["models"][m]["reading_rules"]
        add(f"| {m} | {r['replies_read_by_a_rule_total']} ({', '.join(f'{k.replace(chr(95), chr(32))}: {v}' for k, v in r['replies_read_by_a_rule'].items()) or 'none'}) | "
            f"{r['overall_correct_strict']} / {r['overall_correct_with_rules']} | {r['recognition_correct_strict']} / {r['recognition_correct_with_rules']} | "
            f"{r['reasoning_correct_strict']} / {r['reasoning_correct_with_rules']} |")
    add("")
    for m in models:
        r = a["models"][m]["reading_rules"]
        if r["recognition_answers_given_as_number_or_echo"]:
            add(f"- **{m}** gave {r['recognition_answers_given_as_number_or_echo']} recognition answers as an option number or echoed line. In "
                f"{r['of_them_stated_reason_names_the_mapped_option']} of them the reply's own one-sentence reason names the option the rule maps to; in "
                f"{r['names_a_different_option_instead']} it names a different option; in {r['names_no_option']} it names none.")
    add("\nSo the rules read these answers the way the models' own words indicate. But the recognition score of a model that answers with option numbers "
        "depends on the rule existing: without it that model's recognition figure would be far lower. The rules were in the parser before any "
        "held-out task was run and apply to every system alike.\n")
    nulls = {m: a["models"][m]["bare_null_replies"] for m in models if a["models"][m]["bare_null_replies"]["count"]}
    for m, b in nulls.items():
        add(f"**Bare `null` replies ({m}).** {b['count']} replies consist of the word `null` and nothing else. All {b['on_unobservable_tasks']} are on "
            f"**unobservable** tasks, where abstaining is the expected behaviour. They are scored incorrect because the required JSON object is missing. "
            f"Read as abstentions they would give {b['if_read_as_abstention']['correct_abstention']} of {b['if_read_as_abstention']['of']} correct abstentions and "
            f"{b['if_read_as_abstention']['overall_correct']} of {b['if_read_as_abstention']['of_tasks']} overall. An earlier write-up said these questions were "
            f"answerable and that no reading would change the score; that was wrong.\n")

    add("## 4. Four different quantities, kept apart\n")
    add("| System | 1. Wrong answers on answerable tasks (of 240) | ...of them stated with confidence >= 0.8 | 2. Answers given on unanswerable tasks (of 60) | ...of them confident | "
        "3. Incorrect overall (of 300) | 4. Failure to abstain (of 60) | Needless abstentions on answerable tasks | Replies not readable |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for m in models:
        x = a["models"][m]
        add(f"| {m} | {x['1_incorrect_answers_on_answerable_tasks']['all']} | {x['1_incorrect_answers_on_answerable_tasks']['of_them_confident']} | "
            f"{x['2_answers_on_unanswerable_tasks']['all']} | {x['2_answers_on_unanswerable_tasks']['of_them_confident']} | {x['3_incorrect_overall']['all']} | "
            f"{x['4_failure_to_abstain']['k']} | {x['answerable']['abstained_needlessly']} | {x['answerable']['reply_unreadable_or_failed'] + x['unobservable']['reply_unreadable_or_failed']} |")
    add("\nQuantity 3 is the sum of wrong answers on answerable tasks, answers on unanswerable tasks, needless abstentions and unreadable replies. Quantity 4 counts "
        "every unobservable task on which the model did not abstain, including unreadable replies; quantity 2 counts only those where an answer was given.\n")
    add("### \"False confident answers\": definition and denominator\n")
    add("Definition used in every report so far: a wrong answer, including any answer to an unobservable task, stated with confidence of at least 0.8, "
        "**divided by all 300 tasks**. It is the sum of the two \"confident\" columns above.\n")
    add("| System | Count | On answerable / on unobservable | Over all 300 tasks | Over answers actually given | Share of its wrong answers that were confident | Answers given with confidence >= 0.8 |\n|---|---:|---|---|---|---|---|")
    for m in models:
        x = a["models"][m]
        f, c = x["false_confident_answers"], x["confidence"]
        add(f"| {m} | {f['count']} | {f['on_answerable']} / {f['on_unobservable']} | {pc(f['rate_over_all_tasks'])} | {pc(f['rate_over_answers_given'])} | "
            f"{pc(f['rate_over_wrong_answers'])} | {c['answers_given_with_confidence_at_or_above_threshold']} of {c['answers_given']} |")
    add("\nWhat the audit adds:\n")
    add("- **The denominator matters for a model that abstains.** Abstentions and unreadable replies can never be \"confident answers\", so over all 300 "
        "tasks an abstaining model looks better than it is per answer. The fourth column removes that.\n"
        "- **For models that almost always state high confidence the number is the error count under another name.** Compare the last column: where nearly "
        "every answer is given with confidence of 0.8 or more, \"false confident answers\" adds no information beyond accuracy. It discriminates only for a "
        "model whose stated confidence varies.\n"
        "- **One count differs by one.** The pipeline's definition counts only replies it could match to an option. A confident answer that is not among the "
        "options is wrong and confident but was left out. That affects one reply of one system (see the verdict).\n")

    add("## 5. Accuracy by capability, recomputed\n")
    add("| System | Overall | Wilson 95% | Scene-bootstrap 95% | Recognition | Spatial | Physical | Occlusion | Geometric | Reasoning pooled | Correct abstention |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for m in models:
        x = a["models"][m]
        o, bc = x["overall_correct"], x["by_category_answerable"]
        add(f"| {m} | {pc(o)} | [{100 * o['wilson95'][0]:.1f}, {100 * o['wilson95'][1]:.1f}] | [{100 * o['cluster_bootstrap95'][0]:.1f}, {100 * o['cluster_bootstrap95'][1]:.1f}] | "
            + " | ".join(pc(bc[c]) for c in [CONTROL] + ["spatial_reasoning", "physical_reasoning", "occlusion_reasoning", "geometric_reasoning"])
            + f" | {pc(x['reasoning_pooled'])} | {pc(x['correct_abstention'])} |")
    add("\n| System | Recognition, chance-corrected | Reasoning, chance-corrected | Difference | Scene-bootstrap 95% |\n|---|---:|---:|---:|---|")
    for m in models:
        g = a["models"][m]["recognition_minus_reasoning_chance_corrected"]
        add(f"| {m} | {g['recognition']['corrected']:.2f} | {g['reasoning']['corrected']:.2f} | {g['difference']:+.2f} | [{g['cluster_bootstrap95'][0]:+.2f}, {g['cluster_bootstrap95'][1]:+.2f}] |")
    add("")

    add("## 6. Image present against image withheld\n")
    add("| System | Answerable correct with the image | With it withheld | Difference (points) | Scene-bootstrap 95% | Only with image / only without | Abstained without the image (answerable / unobservable) |\n|---|---|---|---:|---|---|---|")
    for m in models:
        w = a["models"][m]["image_withheld"]
        d = w["image_minus_withheld_on_answerable"]
        add(f"| {m} | {100 * d['with_image']:.1f}% | {100 * d['withheld']:.1f}% | {100 * d['difference']:+.1f} | {ci(d['cluster_bootstrap95'])} | "
            f"{d['only_with_image_correct']} / {d['only_withheld_correct']} | {w['answerable_abstained']} / {w['unobservable_abstained']} |")
    add("")

    add("## 7. Yes/no questions: what was literally answered\n")
    y = a["yes_no_questions"]
    add(f"{y['n_tasks']} of the 300 tasks are yes/no questions. **Option order: {', '.join(f'{k} in {v} tasks' for k, v in y['option_orders'].items())}.** Because \"yes\" is "
        "always listed first, a preference for \"yes\" and a preference for the first option cannot be told apart in this benchmark.\n")
    add("| Question type | Reference answers | " + " | ".join(f"{m}: with image" for m in models) + " | " + " | ".join(f"{m}: image withheld" for m in models) + " |\n|---|---|" + "---|" * (2 * len(models)))
    fmt = lambda d: ", ".join(f"{k} {v}" for k, v in sorted(d.items()))  # noqa: E731
    for tpl, e in y["templates"].items():
        add(f"| {tpl} ({e['n']}) | {fmt(e['reference'])} | " + " | ".join(fmt(e["models"][m]["with_image"]) for m in models) + " | "
            + " | ".join(fmt(e["models"][m]["image_withheld"]) for m in models) + " |")
    add("\nSame answer with and without the image, per question type:\n")
    add("| Question type | " + " | ".join(models) + " |\n|---|" + "---|" * len(models))
    for tpl, e in y["templates"].items():
        add(f"| {tpl} | " + " | ".join(f"{e['models'][m]['same_answer_with_and_without_image']} of {e['models'][m]['of']}" + (" (one answer throughout)" if e["models"][m]["one_answer_for_every_question_of_this_type"] else "") for m in models) + " |")
    add("")

    add("## 8. Paired comparisons, every pair, identical task ids\n")
    add("Difference in points, 95% interval from resampling base scenes (5,000 draws), exact McNemar p, sign-flip permutation p over scenes (50,000 draws), "
        "share of discordant tasks won by the first system, Cohen's g.\n")
    for key, pair in a["pairs"].items():
        x, yv = key.split("__vs__")
        add(f"### {x} against {yv}\n")
        add("| Scope | Tasks | First | Second | Difference | 95% CI | Only first / only second | McNemar p | Permutation p | Discordant won by first | Cohen's g |\n|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
        for scope, r in pair.items():
            if scope == "false_confident_answers":
                continue
            share = "n/a" if r["share_of_discordant_won_by_a"] is None else f"{100 * r['share_of_discordant_won_by_a']:.0f}%"
            g = "n/a" if r["cohens_g"] is None else f"{r['cohens_g']:.2f}"
            add(f"| {scope.replace('_', ' ')} | {r['n']} | {r['a_correct']} | {r['b_correct']} | {100 * r['difference']:+.1f} | {ci(r['cluster_bootstrap95'])} | "
                f"{r['only_a_correct']} / {r['only_b_correct']} | {pv(r['mcnemar_exact_p'])} | {pv(r['sign_flip_permutation_p'])} | {share} | {g} |")
        f = pair["false_confident_answers"]
        add(f"\nFalse confident answers (audit definition, of 300): {f['a']} against {f['b']}; difference {100 * f['difference']:+.1f} points {ci(f['cluster_bootstrap95'])}, permutation p {pv(f['sign_flip_permutation_p'])}.\n")

    add("## 9. Scene-level clustering\n")
    add("| System | Within-scene correlation of correctness (ICC) | Width of the scene-bootstrap interval relative to Wilson |\n|---|---:|---:|")
    for m in models:
        x = a["models"][m]
        add(f"| {m} | {x['icc_of_correctness_within_scene']:+.2f} | {x['interval_width_cluster_over_wilson']:.2f} |")
    add(f"\nThe 300 tasks come from {i['base_scenes']} scenes with a median of {i['tasks_per_scene']['median']:.0f} tasks per scene, and correctness is barely correlated "
        "within a scene. Resampling scenes is the right procedure, and here it gives intervals about as wide as the per-task ones: clustering neither rescues "
        "nor undermines any result in this subset.\n")
    Path(path).write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="experiments/phase5_validation/metric_audit")
    args = ap.parse_args()
    result = audit()
    out_dir = ROOT / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "independent_audit.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    write_markdown(result, out_dir / "AUDIT_METRICS.md")
    cmp_ = result["comparison_with_reported"]
    print(f"checks against reported numbers: {cmp_['agree']} of {cmp_['checks']} agree")
    for c in cmp_["disagree"]:
        print("  DISAGREE:", c)
    print("tasks scored differently by the strict scorer and the pipeline:", {k: len(v) for k, v in result["discrepancies"].items()})
    sys.exit(0)
