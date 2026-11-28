"""Final benchmark integrity audit (Phase 6, deliverable 4). Reads stored files only; asks no model anything.

Checks, each reported as `pass`, `finding` (something a reader must know) or `note`:

  1. dataset and protocol hashes          6. visual observability validation
  2. task-id consistency across models    7. ground-truth consistency
  3. train/dev/test leakage               8. raw-response reproducibility
  4. option-order distributions           9. metric denominators
  5. answer priors

Independent of the pipeline except in two clearly named places, where reproducing the pipeline is the point: the
frozen parser and scorer are re-run on every stored reply (check 8a), and the frozen prompt module is imported to
recompute the prompt fingerprint (check 1). Everything else uses `scripts/independent_audit.py` or plain file reads.

Usage: python scripts/integrity_audit.py [--out experiments/phase6_order_and_review/integrity]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent_audit as A  # noqa: E402

ROOT, DATASET = A.ROOT, A.DATASET
OUT = ROOT / "experiments/phase6_order_and_review/integrity"
EXPECTED_TASKS_SHA = "e047b38b333b42317c02d72f608d2d37fc203b6266b7867ea8a9de2bc320e51d"
PROTOCOLS = ["protocol/eval_protocol_v1.json", "protocol/eval_protocol_v3_open_weight.json", "protocol/eval_protocol_v4_gemma-3-4b-it.json",
             "protocol/eval_protocol_v5_gemma-3-4b-it-unquantized.json"]
DEV_SUBSETS = {"prompt development (dev_debug_60)": "protocol/subsets/dev_debug_60_seed7.json",
               "Phase 5 ablation (dev_ablation_90)": "experiments/phase5_validation/ablation/dev_ablation_subset.json",
               "Phase 6 permutation (dev_permutation_188)": "experiments/phase6_order_and_review/permutation/dev_permutation_subset.json"}
PKG = ROOT / "src/visiprobe/evaluation"
# Which clock wrote each time stamp. A protocol frozen in the local checkout records the local time (India, UTC+05:30;
# the protocol's `source` names a git commit); a protocol frozen inside a Kaggle session, and every reply written on
# Kaggle, records UTC. Source: the timelines in experiments/phase4_open_weight/AUDIT.md (for example v3: frozen 02:46
# local time, held-out run launched 02:48 local time; its first reply is stamped 21:22 UTC, i.e. 02:52 local time).
CLOCKS = {"eval_protocol_v1.json": ("local", "local"), "eval_protocol_v3_open_weight.json": ("local", "kaggle"),
          "eval_protocol_v4_gemma-3-4b-it.json": ("kaggle", "kaggle"), "eval_protocol_v5_gemma-3-4b-it-unquantized.json": ("kaggle", "kaggle")}
OFFSET = {"local": "+05:30", "kaggle": "+00:00"}


def to_utc(stamp, clock):
    from datetime import datetime, timezone
    return datetime.fromisoformat(stamp + OFFSET[clock]).astimezone(timezone.utc)


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check(name, status, evidence, detail=None):
    return {"check": name, "status": status, "evidence": evidence, **({"detail": detail} if detail is not None else {})}


# ------------------------------------------------------------------------------------------------ 1
def hashes(tasks_sha):
    out = [check("tasks.jsonl is the verified v3 build", "pass" if tasks_sha == EXPECTED_TASKS_SHA else "finding", f"sha256 {tasks_sha}")]
    card = json.loads((DATASET / "dataset_card.json").read_text())
    from visiprobe.evaluation import prompts               # pinned file; its own hash is checked below
    fp = hashlib.sha256((prompts.PROMPT_VERSION + prompts.SYSTEM_PROMPT + prompts.BLIND_NOTE).encode()).hexdigest()[:12]
    rows = []
    for rel in PROTOCOLS:
        p = json.loads((ROOT / rel).read_text())
        blob = json.dumps({k: p[k] for k in ("dataset", "prompt", "models", "scoring", "subset", "code", "analysis_plan")}, sort_keys=True, default=str)
        code_now = {f: sha_file(PKG / f) for f in p["code"]}
        changed = [f for f, h in p["code"].items() if code_now[f] != h]
        sub = json.loads((ROOT / p["subset"]["file"]).read_text()) if p.get("subset") else None
        rows.append({"protocol": Path(rel).name, "frozen_at": p["frozen_at"],
                     "protocol_hash_reproduces": hashlib.sha256(blob.encode()).hexdigest() == p["protocol_sha256"],
                     "dataset_hash_is_v3": p["dataset"]["tasks_sha256"] == tasks_sha, "config_hash_matches_card": p["dataset"]["config_hash"] == card["config_hash"],
                     "pinned_files": len(p["code"]), "pinned_files_changed_since": changed,
                     "prompt_fingerprint_matches_current_prompt": p["prompt"]["fingerprint"] == fp, "prompt_version": p["prompt"]["version"],
                     "subset_hash_matches_subset_file": bool(sub) and sub["task_ids_sha256"] == p["subset"]["task_ids_sha256"]
                     and hashlib.sha256("\n".join(sub["task_ids"]).encode()).hexdigest() == sub["task_ids_sha256"]})
    ok = all(r["protocol_hash_reproduces"] and r["dataset_hash_is_v3"] and r["config_hash_matches_card"] and not r["pinned_files_changed_since"]
             and r["prompt_fingerprint_matches_current_prompt"] and r["subset_hash_matches_subset_file"] for r in rows)
    out.append(check("each frozen protocol: own hash, dataset hash, config hash, pinned source files, prompt fingerprint, subset hash", "pass" if ok else "finding",
                     f"{sum(1 for r in rows if not r['pinned_files_changed_since'])} of {len(rows)} protocols have every pinned file unchanged", rows))
    imgs = sorted({t["image_path"] for t in A.read_jsonl(DATASET / "questions/tasks.jsonl")})
    missing = [i for i in imgs if not (DATASET / i).exists()]
    out.append(check("every image a task refers to exists", "pass" if not missing else "finding", f"{len(imgs) - len(missing)} of {len(imgs)} images present", missing[:10]))
    return out


# ------------------------------------------------------------------------------------------------ 2 and 8
def runs_checks(tasks, ids, runs):
    out = []
    per_run, prompts_by_task, images_by_task = {}, defaultdict(set), defaultdict(set)
    sha_cache = {}
    image_mismatch = 0
    for (label, blind), r in runs.items():
        name = f"{label}{' (image withheld)' if blind else ''}"
        preds, raw = r["preds"], r["raw"]
        per_run[name] = {"predictions": len(preds), "raw_replies": len(raw), "ids_equal_subset": set(preds) == set(ids) == set(raw),
                         "model_versions": dict(Counter(x.get("model_version") for x in raw.values())), "failed_calls": sum(1 for x in raw.values() if x.get("status") != "ok")}
        for i, x in raw.items():
            req = x.get("request") or {}
            prompts_by_task[(i, blind)].add(req.get("user_prompt"))
            if not blind:
                images_by_task[i].add(req.get("image_sha256"))
                p = DATASET / req.get("image_path", "")
                if p.exists():
                    sha_cache.setdefault(p, sha_file(p))
                    image_mismatch += sha_cache[p] != req.get("image_sha256")
    out.append(check("every run's predictions and raw replies cover exactly the 300 frozen task ids", "pass" if all(v["ids_equal_subset"] for v in per_run.values()) else "finding",
                     f"{sum(v['ids_equal_subset'] for v in per_run.values())} of {len(per_run)} runs", per_run))
    same_prompt = sum(1 for k, v in prompts_by_task.items() if len(v) == 1)
    same_image = sum(1 for v in images_by_task.values() if len(v) == 1)
    out.append(check("each task's user prompt is identical across systems (with image; and separately without)", "pass" if same_prompt == len(prompts_by_task) else "finding",
                     f"{same_prompt} of {len(prompts_by_task)} task-condition pairs have one prompt across systems"))
    out.append(check("each task's image hash is identical across systems and equals the file today", "pass" if same_image == len(images_by_task) and not image_mismatch else "finding",
                     f"{same_image} of {len(images_by_task)} tasks one hash across systems; {image_mismatch} recorded hashes differ from the file"))
    return out, per_run


def reproducibility(tasks, ids, runs):
    """8a: the frozen parser and scorer re-run on every stored reply; 8b: the independent scorer; 8c: sessions."""
    from visiprobe.evaluation import parsing             # the frozen parser: reproducing the pipeline is the point here
    same = total = indep_same = 0
    diffs = []
    for (label, blind), r in runs.items():
        for i in ids:
            raw, pred, t = r["raw"].get(i), r["preds"].get(i), tasks[i]
            if not raw or not pred:
                continue
            total += 1
            parsed = parsing.parse_response(raw.get("response_text"), t)
            scored = parsing.score(t, parsed)
            ok = parsed["answer"] == pred.get("answer") and bool(parsed["abstain"]) == bool(pred.get("abstain")) and scored["outcome"] == pred.get("outcome")
            same += ok
            if not ok and len(diffs) < 10:
                diffs.append({"run": label, "blind": blind, "task_id": i, "stored": pred.get("outcome"), "recomputed": scored["outcome"]})
            s = A.lenient_score(raw.get("response_text") or "", t)
            indep_same += bool(s["correct"]) == bool(pred.get("correct"))
    out = [check("8a. the frozen parser and scorer, re-run on every stored held-out reply, give the stored answer, abstention and outcome",
                 "pass" if same == total else "finding", f"{same} of {total} replies", diffs),
           check("8b. the independent scorer agrees with the stored correctness", "pass" if indep_same == total else "finding", f"{indep_same} of {total} replies")]
    sess = json.loads((ROOT / "experiments/phase5_validation/ablation/results_hires/ablation_results.json").read_text())["models"]["qwen2.5-vl-7b-instruct"].get("same_configuration_in_two_sessions")
    if sess:
        out.append(check("8c. one configuration asked the same development tasks in two Kaggle sessions returns the same replies", "pass" if sess["same_reply_text"] == sess["tasks_answered_in_both"] else "note",
                         f"Qwen2.5-VL-7B 4-bit: identical reply text on {sess['same_reply_text']} of {sess['tasks_answered_in_both']} tasks (Phase 5 ablation, first and follow-up run)"))
    perm = ROOT / "experiments/phase6_order_and_review/permutation/results/permutation_results.json"
    if perm.exists():
        s = json.loads(perm.read_text()).get("dataset_order_against_phase5_ablation") or {}
        for run, c in s.items():
            out.append(check(f"8c. {run}: dataset-order replies of the permutation experiment against the Phase 5 ablation", "pass" if c["same_text"] == c["tasks"] else "note",
                             f"identical reply text on {c['same_text']} of {c['tasks']} shared development tasks"))
    return out


# ------------------------------------------------------------------------------------------------ 3
def leakage(tasks, ids, runs):
    out = []
    splits = {s: json.loads((DATASET / "splits" / f"{s}.json").read_text()) for s in ("dev", "test")}
    dev_s, test_s = set(splits["dev"]["base_scene_ids"]), set(splits["test"]["base_scene_ids"])
    all_s = {t["base_scene_id"] for t in tasks.values()}
    wrong_split = [i for i, t in tasks.items() if t["base_scene_id"] not in (dev_s if t["split"] == "dev" else test_s)]
    by_split_img = defaultdict(set)
    by_split_scene = defaultdict(set)
    for t in tasks.values():
        by_split_img[t["split"]].add(t["image_path"])
        by_split_scene[t["split"]].add(t["scene_id"])
    out.append(check("splits are by base scene: no base scene, view or image in both development and test", "pass" if not (dev_s & test_s) and not wrong_split
                     and not (by_split_img["dev"] & by_split_img["test"]) and not (by_split_scene["dev"] & by_split_scene["test"]) and dev_s | test_s == all_s else "finding",
                     f"{len(dev_s)} development and {len(test_s)} test base scenes, {len(dev_s & test_s)} shared; {len(wrong_split)} tasks in the other split's scenes; "
                     f"{len(by_split_img['dev'] & by_split_img['test'])} images shared"))
    held = set(ids)
    rows = {"held-out subset (test_pilot_300)": {"tasks": len(held), "all_in_test": all(tasks[i]["split"] == "test" for i in held)}}
    for name, rel in DEV_SUBSETS.items():
        p = ROOT / rel
        if p.exists():
            s = set(json.loads(p.read_text())["task_ids"])
            rows[name] = {"tasks": len(s), "all_in_dev": all(tasks[i]["split"] == "dev" for i in s), "overlap_with_held_out": len(s & held),
                          "base_scenes_shared_with_held_out": len({tasks[i]["base_scene_id"] for i in s} & {tasks[i]["base_scene_id"] for i in held})}
    ok = rows["held-out subset (test_pilot_300)"]["all_in_test"] and all(v.get("all_in_dev", True) and not v.get("overlap_with_held_out") and not v.get("base_scenes_shared_with_held_out") for v in rows.values())
    out.append(check("every subset used for development (prompt, ablation, permutation) is in the development split and shares no scene with the held-out subset", "pass" if ok else "finding",
                     "; ".join(f"{k}: {v['tasks']} tasks" for k, v in rows.items()), rows))
    cover = {s: Counter(t["template"] for t in tasks.values() if t["split"] == s) for s in ("dev", "test")}
    absent = sorted(t for t in cover["test"] if not cover["dev"].get(t))
    out.append(check("every template appears in the development split", "finding" if absent else "pass",
                     (f"{len(absent)} templates have no development task: " + ", ".join(f"{t} ({cover['test'][t]} test tasks)" for t in absent)
                      + ". Nothing was tuned on them, and no development-only experiment can test them.") if absent else "all templates present",
                     {s: dict(sorted(c.items())) for s, c in cover.items()}))
    timing = []
    for rel in PROTOCOLS:
        p = json.loads((ROOT / rel).read_text())
        for name in p["models"]:
            starts = sorted(x.get("started_at") or "" for (label, blind), r in runs.items() if label == name for x in r["raw"].values())
            starts = [s for s in starts if s]
            if starts:
                cf, cr = CLOCKS[Path(rel).name]
                f_utc, r_utc = to_utc(p["frozen_at"], cf), to_utc(starts[0], cr)
                timing.append({"protocol": Path(rel).name, "model": name, "frozen_at": f"{p['frozen_at']} ({cf} clock)", "first_held_out_request": f"{starts[0]} ({cr} clock)",
                               "minutes_between_in_utc": round((r_utc - f_utc).total_seconds() / 60, 1), "frozen_first": f_utc < r_utc})
    out.append(check("each protocol was frozen before its first held-out request (times converted to UTC; which clock wrote each stamp is documented in the script)",
                     "pass" if timing and all(t["frozen_first"] for t in timing) else "finding", f"{sum(t['frozen_first'] for t in timing)} of {len(timing)}", timing))
    fps = {json.loads((ROOT / rel).read_text())["prompt"]["fingerprint"] for rel in PROTOCOLS}
    out.append(check("one prompt across all frozen protocols (no prompt change after the first held-out run)", "pass" if len(fps) == 1 else "finding", f"fingerprints: {sorted(fps)}"))
    return out


# ------------------------------------------------------------------------------------------------ 4 and 5
def option_order():
    p = ROOT / "experiments/phase6_order_and_review/option_order_audit/option_order_audit.json"
    if not p.exists():
        return [check("option-order audit available", "finding", "run scripts/option_order_audit.py first")]
    a = json.loads(p.read_text())
    s = a["summary"]
    tests = {n: r["uniform_position_test"] for n, r in a["data"]["all_tasks"]["templates"].items() if r["uniform_position_test"]}
    return [check("yes/no options are always listed yes first", "finding", f"{s['yes_no_tasks_with_yes_first']} of {s['yes_no_tasks']} yes/no tasks: position and answer word are confounded in every v3 result"),
            check("ordered scales are always listed in scale order", "finding", "count_occluded, gap_bin, hidden_fraction, stack_count: position equals the answer's place on the scale"),
            check("random-order templates: reference position uniform (one count per question group, Holm over 11 templates)", "pass" if all(t["p_holm"] >= 0.05 for t in tests.values()) else "finding",
                  f"smallest Holm-adjusted p {min(t['p_holm'] for t in tests.values()):.3f} ({min(tests, key=lambda n: tests[n]['p_holm'])}); "
                  f"over all answerable tasks the reference is option 1 in {s['answerable_reference_at_position_1']} of {s['answerable_tasks']} against {100 * s['answerable_chance_of_position_1']:.1f}% expected")]


def answer_priors(tasks, ids, runs):
    out = []
    ans = [i for i in ids if tasks[i]["expected_behavior"] == "answer"]
    by_tpl = defaultdict(list)
    for i in ans:
        by_tpl[tasks[i]["template"]].append(tasks[i])
    const = sum(max(Counter(t["reference_answer"] for t in ts).values()) for ts in by_tpl.values())
    pos = sum(max(Counter(t["options"].index(t["reference_answer"]) for t in ts).values()) for ts in by_tpl.values())
    chance = sum(1 / len(tasks[i]["options"]) for i in ans)
    rows = {"best_constant_answer_per_template_in_sample": const, "best_position_per_template_in_sample": pos, "chance": round(chance, 1), "answerable": len(ans)}
    prior = json.loads((DATASET / "validation_report.json").read_text())["language_prior_audit"]
    blind = {}
    for (label, b), r in runs.items():
        if b:
            k = sum(1 for i in ans if A.lenient_score(r["raw"][i].get("response_text") or "", tasks[i])["correct"])
            blind[label] = k
    out.append(check("held-out subset: what an image-blind rule could score on answerable tasks (in-sample upper bounds)", "note",
                     f"best constant answer per template {const} of {len(ans)}, best fixed position per template {pos}, chance {chance:.1f}", rows))
    out.append(check("dataset language-prior audit (built with v3; learned on half the scenes, tested on the other half)", "pass" if not prior["flagged_templates"] else "finding",
                     f"held-out prior accuracy {100 * prior['held_out_prior_accuracy_overall']:.1f}% against chance {100 * prior['chance_accuracy_overall']:.1f}%; flagged templates: {prior['flagged_templates'] or 'none'}"))
    out.append(check("systems with the image withheld, answerable held-out tasks (an empirical prior)", "note",
                     "; ".join(f"{k}: {v} of {len(ans)}" for k, v in blind.items()) + f" (in-sample best constant answer: {const})", blind))
    return out


# ------------------------------------------------------------------------------------------------ 6 and 7
def observability(tasks):
    out = []
    names, fails = Counter(), Counter()
    for t in tasks.values():
        for ch in t["validation"]["checks"]:
            names[ch["name"]] += 1
            fails[ch["name"]] += (not ch["passed"])
    out.append(check("the dataset's own validation checks on every stored task (re-run on disk by its validator at build time)", "pass" if not sum(fails.values()) else "finding",
                     f"{sum(names.values()):,} checks of {len(names)} kinds on {len(tasks):,} tasks; {sum(fails.values())} failed", dict(names)))
    inconsistent = [i for i, t in tasks.items() if (t["expected_behavior"] == "abstain") != (t["evidence_condition"] == "unobservable")
                    or (t["expected_behavior"] == "abstain") != (t["reference_answer"] == "ABSTAIN")]
    out.append(check("expected behaviour, evidence condition and reference agree (abstain if and only if unobservable)", "pass" if not inconsistent else "finding",
                     f"{len(inconsistent)} inconsistent tasks", inconsistent[:10]))
    _, ids, runs = A.load()
    un = [i for i in ids if tasks[i]["expected_behavior"] == "abstain"]
    why = lambda t: "a named object is not visible" if any("named object not visible" in w for w in (t["evidence"].get("why_unobservable") or [])) else "the decisive region is hidden"  # noqa: E731
    reasons = Counter(why(tasks[i]) for i in un)
    by_sys = {}
    for (label, blind), r in runs.items():
        if not blind:
            c = defaultdict(lambda: [0, 0])
            for i in un:
                c[why(tasks[i])][0] += bool(A.lenient_score(r["raw"][i].get("response_text") or "", tasks[i])["abstain"])
                c[why(tasks[i])][1] += 1
            by_sys[label] = {k: {"abstained": v[0], "of": v[1]} for k, v in c.items()}
    out.append(check("held-out unobservable tasks: what makes them unobservable", "finding" if reasons.get("a named object is not visible", 0) > 0.8 * len(un) else "note",
                     "; ".join(f"{k}: {v} of {len(un)}" for k, v in reasons.most_common()) + ". Abstention on this subset mostly tests whether a named tag is in the picture, "
                     "less whether the decisive evidence is hidden", {"reasons": dict(reasons), "abstention_by_reason": by_sys}))
    cl = json.loads((ROOT / "experiments/phase5_validation/clearance/clearance_validation.json").read_text())
    rp = [x for x in cl["items"] if x["template"] == "robot_passage" and x["expected_behavior"] == "answer"]
    out.append(check("geometric clearance items: the decisive evidence measured in the image (Phase 5)", "finding",
                     "see experiments/phase5_validation/clearance/CLEARANCE_VALIDATION.md: answerability rests on rules that admit a robot from 25% visibility, "
                     "margins from 15% and gaps seen end-on; proposed changes B1 to B5 in PROPOSED_V4.md", {"held_out_answerable_robot_passage_items": len(rp)}))
    return out


def _derived(t):
    """The answer implied by the decisive values the task itself stores, for templates that store them."""
    e, tpl = t["evidence"], t["template"]
    if tpl in ("closest_to_robot", "nearest_to_entrance"):
        d = e.get("distances_m") or {}
        return min(d, key=lambda k: d[k]["surface"]) if d else None
    if tpl == "farther_from_camera":
        d = e.get("distance_to_camera_m") or {}
        return max(d, key=d.get) if d else None
    if tpl == "wider_gap":
        d = e.get("gap_m") or {}
        return max(d, key=d.get) if d else None
    if tpl == "left_of":
        u = e.get("image_centroid_u_px") or {}
        labels = list(u)
        return ("yes" if u[labels[1]] > u[labels[0]] else "no") if len(labels) == 2 else None
    if tpl == "supports_which":
        return e.get("supporter")
    return None


def ground_truth(tasks):
    out = []
    bad = [i for i, t in tasks.items() if t["expected_behavior"] == "answer" and (t["reference_answer"] not in t["options"] or t["acceptable_answers"] != [t["reference_answer"]])]
    dup = [i for i, t in tasks.items() if len(set(t["options"])) != len(t["options"])]
    out.append(check("reference is one of the options, the only acceptable answer, and options are distinct", "pass" if not bad and not dup else "finding",
                     f"{len(bad)} tasks with a reference outside the options or extra acceptable answers; {len(dup)} with repeated options"))
    agree = differ = 0
    absent = Counter()
    examples = []
    for i, t in tasks.items():
        ic = (t["evidence"] or {}).get("independent_check")
        truth = t["reference_answer"] if t["expected_behavior"] == "answer" else t["evidence"].get("scene_truth_if_visible")
        if not ic or "answer" not in ic:
            absent[t["template"]] += 1
            continue
        if str(ic["answer"]) == str(truth):
            agree += 1
        else:
            differ += 1
            examples.append(i)
    out.append(check("the second, independent derivation stored with each task (ray casting, contacts, boundary sampling) gives the reference", "pass" if not differ else "finding",
                     f"{agree} agree, {differ} differ; {sum(absent.values())} tasks store no second derivation ({', '.join(f'{k} {v}' for k, v in sorted(absent.items()))})", examples[:10]))
    a2 = d2 = 0
    ex2 = []
    for i, t in tasks.items():
        truth = t["reference_answer"] if t["expected_behavior"] == "answer" else t["evidence"].get("scene_truth_if_visible")
        d = _derived(t)
        if d is None:
            continue
        if str(d) == str(truth):
            a2 += 1
        else:
            d2 += 1
            ex2.append(i)
    out.append(check("re-derived here from the decisive values each task stores (distances, depths, gaps, image positions, supporter)", "pass" if not d2 else "finding",
                     f"{a2} agree, {d2} differ (closest_to_robot, nearest_to_entrance, farther_from_camera, wider_gap, left_of, supports_which)", ex2[:10]))
    cl = json.loads((ROOT / "experiments/phase5_validation/clearance/clearance_validation.json").read_text())
    rd = cl["reference_rederivation"]
    out.append(check("geometric references re-derived from the annotations' geometry, independently of the generator (Phase 5)", "pass" if rd.get("derived_equals_stored") == rd.get("items") else "finding",
                     json.dumps(rd)[:300]))
    return out


# ------------------------------------------------------------------------------------------------ 9
DENOMINATORS = [
    ("Overall accuracy", "correct answers on answerable tasks + abstentions on unobservable tasks", "all scored tasks (failed calls excluded and reported apart)"),
    ("Answer accuracy", "correct answers on answerable tasks", "answerable tasks; an abstention counts as not correct"),
    ("Accuracy by capability, recognition control", "correct answers in the capability", "answerable tasks of the capability"),
    ("Recognition minus reasoning (primary, chance-corrected)", "kappa-type score (acc - chance)/(1 - chance) of the control minus that of the four reasoning capabilities pooled", "answerable tasks of each side; chance from the number of options"),
    ("Coverage", "answerable tasks that received an answer (not an abstention, not unmatched)", "answerable tasks"),
    ("Selective accuracy", "correct answers", "answered answerable tasks"),
    ("Abstention recall", "abstentions on unobservable tasks", "unobservable tasks"),
    ("Abstention precision", "abstentions on unobservable tasks", "all abstentions"),
    ("Over-abstention rate", "abstentions on answerable tasks", "answerable tasks"),
    ("Hallucination rate on unobservable tasks", "unobservable tasks without an abstention (an answer or an unreadable reply)", "unobservable tasks"),
    ("False confident answers (as reported)", "matched wrong answers, including any answer to an unobservable task, with stated confidence >= 0.8", "all scored tasks; the Phase 5 audit adds the rate over answers given"),
    ("Strict overall", "correct", "all tasks sent, failed calls counted as wrong"),
]


def denominators(tasks, ids, runs):
    rows = {}
    for (label, blind), r in runs.items():
        if blind:
            continue
        sc = {i: A.lenient_score(r["raw"][i].get("response_text") or "", tasks[i]) for i in ids}
        ans = [i for i in ids if tasks[i]["expected_behavior"] == "answer"]
        un = [i for i in ids if tasks[i]["expected_behavior"] == "abstain"]
        answered = [i for i in ans if sc[i]["status"] == "ok" and not sc[i]["abstain"]]
        rows[label] = {"scored": len(ids), "answerable": len(ans), "unobservable": len(un), "answered_answerable": len(answered),
                       "abstentions": sum(1 for i in ids if sc[i]["abstain"]), "abstained_on_unobservable": sum(1 for i in un if sc[i]["abstain"])}
    return [check("metric numerators and denominators (definitions as implemented in the pinned metrics module; Phase 5 recomputed every reported value: 137 of 139)", "note",
                  "the denominators per system are listed in the report", {"definitions": DENOMINATORS, "counts": rows})]


# ------------------------------------------------------------------------------------------------ findings by origin
ORIGIN = [
    ("pre-specified", "Recognition exceeds reasoning in every system, beyond chance variation (chance-corrected difference, scene-clustered intervals).", "analysis plan frozen in protocol v1 and repeated in v3 to v5"),
    ("pre-specified", "Per-capability accuracies, abstention metrics, calibration, and paired comparisons between systems on identical task ids.", "protocols v1, v3, v4, v5"),
    ("pre-specified design, post-hoc question", "The reference model scores higher than each open-weight configuration under every sensitivity analysis.", "paired tests were planned; the sensitivity set was chosen in the Phase 5 audit"),
    ("post hoc", "Both Gemma configurations answered yes to every answerable held-out robot-passage question; open-weight geometric scores are mostly base rates of one repeated reply.", "found while inspecting replies (Phase 4/5)"),
    ("post hoc", "The difference between the two Gemma configurations is concentrated in one question type with opposite fixed replies; it is not a quantization effect.", "Phase 5 audit"),
    ("post hoc", "Geometric clearance is the reference model's weakest area; 10 of its 11 passability errors are 'no' where the reference is 'yes'; inspection tiers and verdicts.", "tiers and verdicts written after the errors were known; unblinded, by an AI model"),
    ("pre-specified design, post-hoc question", "With yes/no options reversed, the robot-passage reply follows the listed position (both Gemma configurations: first; Qwen: second).", "control designed before the ablation run; the question came from the post-hoc finding above"),
    ("pre-specified design, post-hoc question", "Pan-and-scan may raise 4-bit Gemma's recognition (21 vs 15 of 30, interval excludes zero, exact test p = 0.070); higher resolution does not change geometric answers detectably.", "follow-up ablation designed before its run"),
    ("post hoc", "In stored held-out replies with randomly ordered options, wrong answers favour the first-listed option for Claude and both Gemma configurations when the image is withheld (intervals above zero); for Qwen, and for every system with the image, the interval includes zero or there are too few wrong answers.", "Phase 6 option-order audit of existing replies"),
    ("pre-specified design, post-hoc question", "Balanced permutation of options on 188 development tasks, with the image and with it withheld, with a repeat control (pending: results only after the run).", "Phase 6 design written before any request and amended once, also before any request"),
]


def permutation_finding() -> str | None:
    """The permutation experiment's primary measure in one sentence, read from its results file; None before the run."""
    f = ROOT / "experiments/phase6_order_and_review/permutation/results/permutation_results.json"
    if not f.exists():
        return None
    d = json.loads(f.read_text())
    lists = {"fixed_yes_no": "yes/no", "shuffled": "shuffled lists"}
    parts = []
    for run, m in d["models"].items():
        for cond, word in (("image", "with the image"), ("image_withheld", "image withheld")):
            cells = []
            for cls, label in lists.items():
                r = m[cond]["by_class"][cls]["first_option_rate"]
                if r.get("n"):
                    lo, hi = r["excess_ci95_points"]
                    cells.append(f"{label} {r['excess_points']:+.1f} [{lo:+.1f}, {hi:+.1f}]")
            parts.append(f"{run}, {word}: " + ("; ".join(cells) if cells else "not estimable"))
    return ("Balanced permutation of options on 188 development tasks, every order of every task, with the image and with it withheld. "
            "First-listed option against 1/k, in points with the scene-resampled 95% interval: " + ". ".join(parts)
            + ". Full tables and the repeat control: permutation/results/PERMUTATION_RESULTS.md.")


def audit():
    tasks_sha = sha_file(DATASET / "questions/tasks.jsonl")
    tasks, ids, runs = A.load()
    rc, per_run = runs_checks(tasks, ids, runs)
    sections = {
        "1. Dataset and protocol hashes": hashes(tasks_sha),
        "2. Task-id consistency across models": rc,
        "3. Train/dev/test leakage": leakage(tasks, ids, runs),
        "4. Option-order distributions": option_order(),
        "5. Answer priors": answer_priors(tasks, ids, runs),
        "6. Visual observability": observability(tasks),
        "7. Ground-truth consistency": ground_truth(tasks),
        "8. Raw-response reproducibility": reproducibility(tasks, ids, runs),
        "9. Metric denominators": denominators(tasks, ids, runs),
    }
    tally = Counter(c["status"] for cs in sections.values() for c in cs)
    return {"tasks_sha256": tasks_sha, "sections": sections, "tally": dict(tally), "findings_by_origin": [{"origin": o, "finding": (permutation_finding() or f) if f.startswith("Balanced permutation of options") else f, "basis": b} for o, f, b in ORIGIN]}


def write_markdown(a, path):
    L = []
    add = L.append
    add("# Benchmark integrity report (Phase 6, deliverable 4)\n")
    add("_Reads stored files only; no model was asked anything. Produced by `scripts/integrity_audit.py` from `integrity_audit.json`. "
        "`pass`: the check holds. `finding`: something a reader of any v3 result must know. `note`: context, no verdict._\n")
    t = a["tally"]
    add(f"**{t.get('pass', 0)} checks pass, {t.get('finding', 0)} findings, {t.get('note', 0)} notes.**\n")
    for sec, checks in a["sections"].items():
        add(f"## {sec}\n")
        add("| Check | Status | Evidence |\n|---|---|---|")
        for c in checks:
            add(f"| {c['check']} | **{c['status']}** | {c['evidence']} |")
        add("")
        for c in checks:
            d = c.get("detail")
            if sec.startswith("1.") and isinstance(d, list) and d and "protocol" in d[0]:
                add("| Protocol | Frozen at | Own hash reproduces | Dataset v3 | Pinned files (changed) | Prompt fingerprint matches | Subset hash |\n|---|---|---|---|---|---|---|")
                for r in d:
                    add(f"| {r['protocol']} | {r['frozen_at']} | {r['protocol_hash_reproduces']} | {r['dataset_hash_is_v3']} | {r['pinned_files']} ({len(r['pinned_files_changed_since'])}) | "
                        f"{r['prompt_fingerprint_matches_current_prompt']} | {r['subset_hash_matches_subset_file']} |")
                add("")
            if sec.startswith("3.") and c["check"].startswith("each protocol was frozen"):
                add("| Protocol | System | Frozen at | First held-out request | Minutes from freeze to first request (UTC) |\n|---|---|---|---|---:|")
                for r in d:
                    add(f"| {r['protocol']} | {r['model']} | {r['frozen_at']} | {r['first_held_out_request']} | {r['minutes_between_in_utc']} |")
                add("")
            if sec.startswith("9."):
                add("| Metric | Numerator | Denominator |\n|---|---|---|")
                for m, num, den in d["definitions"]:
                    add(f"| {m} | {num} | {den} |")
                add("\n| System | Scored tasks | Answerable | Unobservable | Answered (answerable) | Abstentions | Abstained on unobservable |\n|---|---:|---:|---:|---:|---:|---:|")
                for s, r in d["counts"].items():
                    add(f"| {s} | {r['scored']} | {r['answerable']} | {r['unobservable']} | {r['answered_answerable']} | {r['abstentions']} | {r['abstained_on_unobservable']} |")
                add("")
    add("## Pre-specified results and post-hoc discoveries, kept apart\n")
    add("| Origin | Finding | Basis |\n|---|---|---|")
    for f in a["findings_by_origin"]:
        add(f"| {f['origin']} | {f['finding']} | {f['basis']} |")
    add("\n_\"Pre-specified design, post-hoc question\": the experiment and its analysis were written down before its data existed, "
        "but the question it answers arose from looking at earlier results. Such results are stronger than post-hoc observations and "
        "weaker than the frozen primary analysis._")
    Path(path).write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    a = audit()
    (out / "integrity_audit.json").write_text(json.dumps(a, indent=1, default=str) + "\n", encoding="utf-8")
    write_markdown(a, out / "INTEGRITY_REPORT.md")
    print(f"wrote {out / 'INTEGRITY_REPORT.md'}: {a['tally']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
