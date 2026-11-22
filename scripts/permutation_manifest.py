"""Request-accounting audit of the Phase 6 permutation experiment. Sends nothing to any model.

Three views of the request set are built and compared:

  A. derived here, independently of the experiment code: the subset, the task file, and cyclic rotations computed by
     this script (`rotate` below);
  B. the experiment code's own plan (`permutation.plan_requests`);
  C. what the runner actually builds: `permutation.run_permutation` is executed with a recording stand-in backend that
     answers instantly and stores every call it receives (system prompt, user prompt, image files, processor
     arguments). Its replies are written to a temporary folder outside the repository and deleted.

For every model and condition a manifest is written (one CSV each): request id, task, option permutation, condition,
original or repeat, the original's id for each repeat, and SHA-256 hashes of the system prompt, user prompt, image file
and of the whole payload (model, settings, system prompt, user prompt, image bytes, processor arguments). Then:

  1. every intended rotation is present;              5. both arms hold the same task/permutation combinations;
  2. every repeat is byte-identical to its original;  6. the totals agree with the manifest, the plan and the runner;
  3. no unintended duplicates;                        7. an interrupted run resumes without re-sending a completed
  4. every task has its expected number of requests;     request (simulated with stand-ins).

Usage: python scripts/permutation_manifest.py [--out experiments/phase6_order_and_review/permutation/manifest]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import yaml  # noqa: E402

from visiprobe.evaluation import permutation as pm, prompts  # noqa: E402
from visiprobe.evaluation.providers.base import ProviderError  # noqa: E402

EXP = ROOT / "experiments/phase6_order_and_review/permutation"
DATA = ROOT / "dataset_v3"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def rotate(options, s):
    """Rotation s of a list: the option at dataset position s comes first. Written here, not imported."""
    return list(options[s:]) + list(options[:s])


def request_id(model, cond, task_id, shift, repeat):
    return f"{model}/{cond}/{task_id}/s{shift}" + (f"/r{repeat}" if repeat else "")


class Recorder:
    """Stand-in backend: records each call and answers at once. Not a model."""
    def __init__(self, spec):
        self.spec, self.calls = spec, []

    def generate_images(self, system, prompt, image_paths, processor_call=None):
        self.calls.append({"system": system, "prompt": prompt, "images": [str(p) for p in image_paths], "processor_call": processor_call})
        return {"text": '{"answer": null, "confidence": 0.0, "abstain": true, "reasoning_summary": "recorder: no model"}', "finish_reason": "stop",
                "input_tokens": 0, "output_tokens": 0, "model_version": "RECORDER (no model)", "meta": {"simulated": True}}


def payload_sha(spec, call, img_cache):
    imgs = [img_cache.setdefault(p, sha(Path(p).read_bytes())) for p in call["images"]]
    blob = json.dumps({"model": spec.model, "params": spec.params, "system": call["system"], "user": call["prompt"], "image_sha256": imgs,
                       "processor_call": call["processor_call"]}, sort_keys=True, default=str)
    return sha(blob.encode()), imgs


def build(out: Path):
    cfg = yaml.safe_load((EXP / "permutation.yaml").read_text())
    conditions, repeat = list(cfg["conditions"]), bool(cfg["repeat_dataset_order"])
    sub = json.loads((EXP / "dev_permutation_subset.json").read_text())
    tasks = {t["task_id"]: t for t in pm._load_tasks(DATA)}
    chosen = [tasks[i] for i in sub["task_ids"]]
    specs = pm.model_specs({**cfg, "models": [m for m in cfg["models"] if m.get("enabled", True)]})
    ks = Counter(len(t["options"]) for t in chosen)
    derivation = {
        "tasks": len(chosen), "tasks_by_number_of_options": {str(k): n for k, n in sorted(ks.items())},
        "tasks_by_design_cell": sub["composition"]["by_order_class"], "tasks_by_role": sub["composition"]["by_role"],
        "originals_per_condition": sum(k * n for k, n in ks.items()),
        "originals_formula": " + ".join(f"{n} x {k}" for k, n in sorted(ks.items())),
        "repeats_per_condition": len(chosen) if repeat else 0, "conditions": conditions, "models": [s.name for s in specs]}
    derivation["requests_per_condition"] = derivation["originals_per_condition"] + derivation["repeats_per_condition"]
    derivation["requests_per_model"] = derivation["requests_per_condition"] * len(conditions)
    derivation["repeats_per_model"] = derivation["repeats_per_condition"] * len(conditions)
    derivation["requests_all_models"] = derivation["requests_per_model"] * len(specs)

    # A: independent expectation
    expected = []
    for cond in conditions:
        for t in chosen:
            for s in range(len(t["options"])):
                expected.append((cond, t["task_id"], s, tuple(rotate(t["options"], s)), 0))
    if repeat:
        for cond in conditions:
            for t in chosen:
                expected.append((cond, t["task_id"], 0, tuple(t["options"]), 1))
    # B: the experiment's plan
    plan = [(p["condition"], p["task"]["task_id"], p["shift"], tuple(p["options"]), p["repeat"]) for p in pm.plan_requests(chosen, conditions, repeat)]

    # C: what the runner builds, per model, recorded offline
    tmp = Path(tempfile.mkdtemp(prefix="visiprobe_manifest_"))
    img_cache, rows_by_model, checks = {}, {}, {}
    try:
        for spec in specs:
            rec = Recorder(spec)
            pm.run_permutation(spec, rec, chosen, DATA, tmp / "run", conditions, repeat, log=lambda *a: None)
            assert len(rec.calls) == len(plan), (spec.name, len(rec.calls), len(plan))
            rows = []
            for p, call in zip(plan, rec.calls):
                cond, tid, s, opts, r = p
                t = tasks[tid]
                psha, imgs = payload_sha(spec, call, img_cache)
                raw = json.loads(pm._raw_path(tmp / "run" / "raw_responses" / spec.name, cond, tid, s, r).read_text())
                rows.append({"request_id": request_id(spec.name, cond, tid, s, r), "model": spec.name, "condition": cond, "task_id": tid,
                             "template": t["template"], "order_class": pm.ORDER_CLASS[t["template"]], "expected_behavior": t["expected_behavior"],
                             "k": len(opts), "expected_requests_for_task_in_condition": len(opts) + (1 if repeat else 0),
                             "shift": s, "options_as_listed": json.dumps(list(opts)), "kind": "repeat" if r else "original",
                             "original_request_id": request_id(spec.name, cond, tid, 0, 0) if r else "",
                             "image": "" if not call["images"] else t["image_path"], "image_sha256": imgs[0] if imgs else "",
                             "system_prompt_sha256": sha(call["system"].encode()), "user_prompt_sha256": sha(call["prompt"].encode()),
                             "payload_sha256": psha, "raw_reply_file": str(pm._raw_path(Path("raw_responses") / spec.name, cond, tid, s, r)),
                             "_prompt": call["prompt"], "_system": call["system"], "_images": call["images"], "_raw_request": raw["request"],
                             "_dataset_options": list(t["options"])})
            rows_by_model[spec.name] = rows
        checks["7_resume"] = resume_check(specs[0], chosen, conditions, repeat, tmp / "resume")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    checks.update(run_checks(derivation, expected, plan, rows_by_model, conditions, chosen))
    out.mkdir(parents=True, exist_ok=True)
    cols = [c for c in next(iter(rows_by_model.values()))[0] if not c.startswith("_")]
    files = {}
    for model, rows in rows_by_model.items():
        for cond in conditions:
            f = out / f"{model}__{cond}.csv"
            with f.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=cols)
                w.writeheader()
                for r in rows:
                    if r["condition"] == cond:
                        w.writerow({c: r[c] for c in cols})
            files[f.name] = {"rows": sum(1 for r in rows if r["condition"] == cond), "expected": derivation["requests_per_condition"],
                             "originals": sum(1 for r in rows if r["condition"] == cond and r["kind"] == "original"),
                             "repeats": sum(1 for r in rows if r["condition"] == cond and r["kind"] == "repeat")}
    return {"derivation": derivation, "checks": checks, "manifest_files": files, "columns": cols}


def run_checks(d, expected, plan, rows_by_model, conditions, chosen):
    c = {}
    c["0_plan_equals_independent_expectation"] = {"pass": plan == expected, "plan": len(plan), "independent": len(expected),
                                                  "note": "same requests in the same order"}
    rot_ok, pos_ok, s0_ok, missing = True, True, True, []
    per_task = defaultdict(Counter)
    for model, rows in rows_by_model.items():
        by = defaultdict(dict)
        for r in rows:
            per_task[(model, r["condition"], r["task_id"])][r["kind"]] += 1
            if r["kind"] == "original":
                by[(r["condition"], r["task_id"])][r["shift"]] = json.loads(r["options_as_listed"])
                if r["_raw_request"]["options_as_listed"] != json.loads(r["options_as_listed"]):
                    rot_ok = False
        for (cond, tid), shifts in by.items():
            opts = next(x for x in rows if x["task_id"] == tid)["_dataset_options"]
            k = len(opts)
            if set(shifts) != set(range(k)):
                missing.append((model, cond, tid))
            if any(shifts[s] != rotate(opts, s) for s in shifts):
                rot_ok = False
            if any(sorted(shifts[s][p] for s in shifts) != sorted(opts) for p in range(k)):
                pos_ok = False
            if shifts.get(0) != opts:
                s0_ok = False
    c["1_every_rotation_present"] = {"pass": not missing and rot_ok and pos_ok and s0_ok, "tasks_missing_a_rotation": missing[:10],
                                     "every_listed_order_is_the_intended_rotation": rot_ok, "every_option_at_every_position_exactly_once": pos_ok,
                                     "rotation_0_is_the_dataset_order": s0_ok}
    rep_total = rep_same = 0
    rep_fields_same = 0
    bad = []
    for model, rows in rows_by_model.items():
        idx = {r["request_id"]: r for r in rows}
        for r in rows:
            if r["kind"] != "repeat":
                continue
            o = idx[r["original_request_id"]]
            rep_total += 1
            same = (r["payload_sha256"] == o["payload_sha256"] and r["_prompt"] == o["_prompt"] and r["_system"] == o["_system"]
                    and r["_images"] == o["_images"] and r["image_sha256"] == o["image_sha256"])
            rep_same += same
            rep_fields_same += r["_raw_request"] == o["_raw_request"]
            if not same:
                bad.append(r["request_id"])
    c["2_repeats_byte_identical"] = {"pass": rep_same == rep_total and rep_fields_same == rep_total, "repeats": rep_total, "identical_payload": rep_same,
                                     "identical_stored_request_record": rep_fields_same, "not_identical": bad[:10]}
    dup = {}
    for model, rows in rows_by_model.items():
        for cond in conditions:
            orig = [r for r in rows if r["condition"] == cond and r["kind"] == "original"]
            combos = Counter((r["task_id"], r["options_as_listed"]) for r in orig)
            payloads = defaultdict(list)
            for r in orig:
                payloads[r["payload_sha256"]].append(r["request_id"])
            groups = [v for v in payloads.values() if len(v) > 1]
            dup[f"{model}/{cond}"] = {"originals": len(orig), "repeated_task_permutation_pairs": sum(1 for v in combos.values() if v > 1),
                                      "distinct_payloads": len(payloads), "requests_in_identical_groups": sum(len(v) for v in groups),
                                      "redundant_requests": sum(len(v) - 1 for v in groups), "groups": groups}
    tasks_by_id = {t["task_id"]: t for t in chosen}
    first = next(iter(rows_by_model))
    task_groups = sorted({tuple(sorted({g.split("/")[2] for g in grp})) for grp in dup[f"{first}/image_withheld"]["groups"]}) if "image_withheld" in conditions else []
    c["3_no_unintended_duplicates"] = {
        "pass": all(v["repeated_task_permutation_pairs"] == 0 for v in dup.values()) and all(v["redundant_requests"] == 0 for v in dup.values()),
        "by_model_and_condition": {k: {kk: vv for kk, vv in v.items() if kk != "groups"} for k, v in dup.items()},
        "identical_tasks_without_the_image": [{"tasks": list(g), "views": [tasks_by_id[i]["view"] for i in g], "template": tasks_by_id[g[0]]["template"],
                                               "question_group": tasks_by_id[g[0]]["qgroup_id"], "same_question_and_options":
                                               len({(tasks_by_id[i]["question"], tuple(tasks_by_id[i]["options"])) for i in g}) == 1} for g in task_groups]}
    want = {tid: len(t["options"]) for tid, t in tasks_by_id.items()}
    wrong = [(m, cnd, tid, dict(v)) for (m, cnd, tid), v in per_task.items() if v["original"] != want[tid] or v["repeat"] != 1]
    c["4_requests_per_task"] = {"pass": not wrong and len(per_task) == len(rows_by_model) * len(conditions) * len(chosen),
                                "rule": "k originals and 1 repeat per task, per condition, per model", "tasks_with_a_different_count": wrong[:10]}
    arms = {}
    for model, rows in rows_by_model.items():
        sets = {cond: {(r["task_id"], r["shift"], r["options_as_listed"], r["kind"]) for r in rows if r["condition"] == cond} for cond in conditions}
        arms[model] = len(sets["image"] ^ sets["image_withheld"]) if len(conditions) == 2 else None
        img = [r for r in rows if r["condition"] == "image"]
        blind = [r for r in rows if r["condition"] == "image_withheld"]
        arms[model + " (image files)"] = {"image_arm_requests_with_one_image": sum(1 for r in img if len(r["_images"]) == 1),
                                          "withheld_arm_requests_with_no_image": sum(1 for r in blind if not r["_images"]),
                                          "image_arm_system_prompt_is_frozen": all(r["_system"] == prompts.system_prompt(False) for r in img),
                                          "withheld_arm_system_prompt_is_frozen_blind": all(r["_system"] == prompts.system_prompt(True) for r in blind),
                                          "user_prompts_identical_across_arms": all(a["_prompt"] == b["_prompt"] for a, b in zip(img, blind))}
    c["5_arms_match"] = {"pass": all(v == 0 for k, v in arms.items() if not k.endswith("(image files)"))
                         and all(v["image_arm_requests_with_one_image"] == d["requests_per_condition"] and v["withheld_arm_requests_with_no_image"] == d["requests_per_condition"]
                                 and v["image_arm_system_prompt_is_frozen"] and v["withheld_arm_system_prompt_is_frozen_blind"] and v["user_prompts_identical_across_arms"]
                                 for k, v in arms.items() if k.endswith("(image files)")),
                         "task_permutation_combinations_in_one_arm_only": {k: v for k, v in arms.items() if not k.endswith("(image files)")},
                         "detail": {k: v for k, v in arms.items() if k.endswith("(image files)")}}
    n_manifest = sum(len(r) for r in rows_by_model.values())
    c["6_totals"] = {"pass": n_manifest == d["requests_all_models"] and all(len(r) == d["requests_per_model"] for r in rows_by_model.values())
                     and len(plan) == d["requests_per_model"],
                     "manifest_rows": n_manifest, "expected": d["requests_all_models"], "per_model": {m: len(r) for m, r in rows_by_model.items()},
                     "per_model_and_condition": {f"{m}/{cnd}": sum(1 for x in r if x["condition"] == cnd) for m, r in rows_by_model.items() for cnd in conditions},
                     "runner_calls_recorded": n_manifest}
    return c


class Crash(BaseException):
    """Ends the process as a kill or a lost session would: not an Exception, so the runner cannot catch it."""


def resume_check(spec, chosen, conditions, repeat, folder):
    """Session 1: replies, then 20 failures, then a crash. Session 2: resume to the end. Session 3: resume again."""
    plan_n = len(pm.plan_requests(chosen, conditions, repeat))

    class Session1:
        def __init__(self, s):
            self.n = 0

        def generate_images(self, system, prompt, image_paths, processor_call=None):
            self.n += 1
            if self.n > 500:
                raise Crash()
            if 400 < self.n <= 420:
                raise ProviderError("CUDA out of memory during generation (simulated)", retryable=False)
            return Recorder(spec).generate_images(system, prompt, image_paths, processor_call)

    s1 = Session1(spec)
    try:
        pm.run_permutation(spec, s1, chosen, DATA, folder, conditions, repeat, log=lambda *a: None)
        crashed = False
    except Crash:
        crashed = True
    raw_dir = folder / "raw_responses" / spec.name
    files1 = {p: p.read_bytes() for p in raw_dir.rglob("*.json")}
    ok1 = {p for p, b in files1.items() if json.loads(b)["status"] == "ok"}
    err1 = {p for p, b in files1.items() if json.loads(b)["status"] == "error"}
    r2 = Recorder(spec)
    pm.run_permutation(spec, r2, chosen, DATA, folder, conditions, repeat, log=lambda *a: None)
    files2 = {p: p.read_bytes() for p in raw_dir.rglob("*.json")}
    r3 = Recorder(spec)
    pm.run_permutation(spec, r3, chosen, DATA, folder, conditions, repeat, log=lambda *a: None)
    rows = [json.loads(line) for line in (folder / "predictions" / f"{spec.name}.jsonl").read_text().splitlines() if line.strip()]
    ids = Counter((r["condition"], r["task_id"], r["shift"], r["repeat"]) for r in rows)
    retried = [p for p in err1 if json.loads(files2[p])["status"] == "ok"]
    kept_history = sum(1 for p in retried if json.loads(files2[p]).get("previous_attempts"))
    return {"pass": crashed and len(r2.calls) == plan_n - len(ok1) and len(r3.calls) == 0 and all(files2[p] == files1[p] for p in ok1)
                    and len(files2) == plan_n and max(ids.values()) == 1 and len(rows) == plan_n and kept_history == len(retried),
            "plan": plan_n, "session_1": {"calls": s1.n, "stored_replies": len(ok1), "stored_failures": len(err1), "ended_by": "crash" if crashed else "completion"},
            "session_2_calls": len(r2.calls), "expected_session_2_calls": plan_n - len(ok1),
            "completed_replies_left_byte_identical": all(files2[p] == files1[p] for p in ok1),
            "failures_retried_in_session_2": len(retried), "retried_failures_whose_earlier_attempt_is_kept_in_the_record": kept_history,
            "session_3_calls": len(r3.calls), "reply_files_after_resume": len(files2), "prediction_rows": len(rows), "max_rows_per_request": max(ids.values())}


def write_markdown(a, path):
    d, c = a["derivation"], a["checks"]
    L = []
    add = L.append
    add("# Request-accounting audit of the permutation experiment\n")
    add("_No model was asked anything. The manifest is built three ways and compared: derived independently from the subset and the task file, "
        "taken from the experiment's own plan, and recorded from the runner itself with a stand-in backend that answers instantly (its replies were "
        "written to a temporary folder and deleted). Produced by `scripts/permutation_manifest.py`._\n")
    add("## How the numbers are derived\n")
    add("| Quantity | Value | Derivation |\n|---|---:|---|")
    add(f"| Tasks | {d['tasks']} | design quotas: " + ", ".join(f"{k} {v}" for k, v in d["tasks_by_design_cell"].items()) + f"; of which unobservable {d['tasks_by_role'].get('unobservable', 0)} |")
    add(f"| Tasks by number of options k | " + ", ".join(f"k={k}: {n}" for k, n in d["tasks_by_number_of_options"].items()) + " | | ")
    add(f"| Original requests per condition | {d['originals_per_condition']} | one per cyclic rotation, so k per task: {d['originals_formula']} |")
    add(f"| Repeats per condition | {d['repeats_per_condition']} | one per task: the dataset-order request again |")
    add(f"| Requests per condition | {d['requests_per_condition']} | {d['originals_per_condition']} + {d['repeats_per_condition']} |")
    add(f"| Conditions | {len(d['conditions'])} | {', '.join(d['conditions'])} |")
    add(f"| Requests per model | {d['requests_per_model']} | {len(d['conditions'])} x {d['requests_per_condition']}; of which repeats {d['repeats_per_model']} |")
    add(f"| Requests, all models | {d['requests_all_models']} | {len(d['models'])} x {d['requests_per_model']} ({', '.join(d['models'])}) |")
    add("\nSo the repeats are 188 per condition and 376 per model, not 376 per condition.\n")
    add("## Checks\n")
    add("| # | Check | Result | Evidence |\n|---|---|---|---|")
    ev = {
        "0_plan_equals_independent_expectation": lambda x: f"{x['plan']} planned requests equal the {x['independent']} derived independently, in the same order",
        "1_every_rotation_present": lambda x: f"rotations missing: {len(x['tasks_missing_a_rotation'])}; listed order = intended rotation: {x['every_listed_order_is_the_intended_rotation']}; "
                                              f"each option at each position once: {x['every_option_at_every_position_exactly_once']}; rotation 0 = dataset order: {x['rotation_0_is_the_dataset_order']}",
        "2_repeats_byte_identical": lambda x: f"{x['identical_payload']} of {x['repeats']} repeats have the same payload hash, prompt strings and image bytes as their original; "
                                              f"{x['identical_stored_request_record']} have an identical stored request record",
        "3_no_unintended_duplicates": lambda x: "; ".join(f"{k}: {v['distinct_payloads']} distinct of {v['originals']}" for k, v in x["by_model_and_condition"].items()),
        "4_requests_per_task": lambda x: f"{x['rule']}; tasks with another count: {len(x['tasks_with_a_different_count'])}",
        "5_arms_match": lambda x: "combinations in one arm only: " + ", ".join(f"{k} {v}" for k, v in x["task_permutation_combinations_in_one_arm_only"].items())
                                  + "; image arm one image per request, withheld arm none, frozen system prompts, same user prompts in both arms",
        "6_totals": lambda x: f"{x['manifest_rows']} manifest rows = {x['expected']} expected = runner calls recorded; per model " + ", ".join(f"{k} {v}" for k, v in x["per_model"].items()),
        "7_resume": lambda x: f"session 1: {x['session_1']['stored_replies']} replies, {x['session_1']['stored_failures']} failures, then a crash; session 2 sent {x['session_2_calls']} "
                              f"(expected {x['expected_session_2_calls']}); completed replies unchanged: {x['completed_replies_left_byte_identical']}; failures retried "
                              f"{x['failures_retried_in_session_2']}, earlier attempt kept in {x['retried_failures_whose_earlier_attempt_is_kept_in_the_record']}; "
                              f"session 3 sent {x['session_3_calls']}; {x['prediction_rows']} prediction rows, at most {x['max_rows_per_request']} per request",
    }
    for key in sorted(c):
        add(f"| {key.split('_')[0]} | {key.split('_', 1)[1].replace('_', ' ')} | **{'pass' if c[key]['pass'] else 'FINDING'}** | {ev[key](c[key])} |")
    g = c["3_no_unintended_duplicates"]["identical_tasks_without_the_image"]
    if g:
        add("\n## Finding: identical requests in the image-withheld arm\n")
        n_red = next(v for k, v in c["3_no_unintended_duplicates"]["by_model_and_condition"].items() if k.endswith("image_withheld"))
        add(f"{len(g)} groups of tasks are different views of one question (same question group, same question text, same options). With the image their "
            f"requests differ (different pictures); with the image withheld they are byte-identical. In each model's withheld arm {n_red['requests_in_identical_groups']} "
            f"of {n_red['originals']} original requests fall in such groups, {n_red['redundant_requests']} of them redundant.\n")
        add("| Tasks | Views | Template | Question group |\n|---|---|---|---|")
        for x in g:
            add(f"| {', '.join(x['tasks'])} | {', '.join(x['views'])} | {x['template']} | `{x['question_group']}` |")
        add("\nThey are not a mistake in the accounting, but they are not independent observations either: greedy decoding should return the same reply to each "
            "copy. All copies come from one base scene, and every interval resamples base scenes, so the intervals already treat them as one cluster; "
            "point estimates count those questions more than once. See the report for how this is handled.\n")
    add("## What the repeat can and cannot show\n")
    add("- One repeat per task, of the dataset-order request only (rotation 0), in each condition: 188 requests per condition.")
    add("- It measures whether that exact request returns the same reply a second time. It says nothing directly about the other rotations: a reply that "
        "would change on re-asking, but only for some orders, is not detected. Using it as an estimate for all requests assumes that repeatability does "
        "not depend on the order in which the options are listed.")
    add("- With greedy decoding a difference can come only from non-deterministic computation (for example GPU kernels), not from sampling. The repeat estimates "
        "how often that happens for these prompts; it is not a measure of sampling stochasticity, of which there is none by design.")
    add("- The repeats are sent after all originals of the model. If a run is interrupted and resumed, an original and its repeat can come from different "
        "sessions; each stored record carries a session id, so the report can say which repeats were within one session.")
    add("- On Kaggle a new session starts with an empty output folder, so resuming works within one session (for example after a "
        "model process fails) or where the earlier outputs are attached; it never re-sends a request whose reply is stored.")
    add("- Differences between rotations are a separate quantity (instability across orders), measured on every task; the repeat only sets the floor below "
        "which a change across orders cannot be told from re-asking noise.")
    add("\n## Manifest files\n")
    add("| File | Rows | Expected | Originals | Repeats |\n|---|---:|---:|---:|---:|")
    for f, n in a["manifest_files"].items():
        add(f"| `{f}` | {n['rows']} | {n['expected']} | {n['originals']} | {n['repeats']} |")
    add("\nColumns: " + ", ".join(f"`{c_}`" for c_ in a["columns"]) + ". `payload_sha256` hashes the model id, the model settings, the system prompt, the user "
        "prompt, the SHA-256 of every image file and the processor arguments: everything the backend turns into the model's input.\n")
    Path(path).write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(EXP / "manifest"))
    args = ap.parse_args(argv)
    out = Path(args.out)
    a = build(out)
    (out / "manifest_audit.json").write_text(json.dumps(a, indent=1, default=str) + "\n", encoding="utf-8")
    write_markdown(a, out / "MANIFEST_AUDIT.md")
    print(json.dumps({k: v["pass"] for k, v in a["checks"].items()}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
