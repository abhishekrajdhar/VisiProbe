"""Raw-response verification of the "one answer to every robot-passage question" behaviour (Phase 5, deliverable 2).

Like `independent_audit.py`, this imports nothing from the `visiprobe` package. It reads the raw text each model
returned and asks, in this order, whether the behaviour could be an artefact of

  1. the output parser (read every reply a second way, without a JSON parser),
  2. the prompt (is the same text sent to every system; does the question leave the answer undetermined),
  3. the answer choices (option order, option position),

and only then describes the behaviour itself: whether the answer depends on the reference, on the image, or on neither.

No new inference is run. Everything is derived from replies already stored.

Usage: python scripts/verify_passage_answers.py [--out experiments/phase5_validation/raw_response_verification]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent_audit as A  # noqa: E402  (shares only the loaders and the JSON reader; no visiprobe code)

ROOT = A.ROOT
DEV_RUNS = {  # development-split runs made before each protocol was frozen (60 tasks each)
    "gemma-3-4b-it": ("experiments/phase4_open_weight/smoke/gemma-3-4b-it__nf4-fp32", "gemma-3-4b-it__nf4-fp32"),
    "gemma-3-4b-it-unquantized": ("experiments/phase4_open_weight/smoke/gemma-3-4b-it-unquantized__bf16", "gemma-3-4b-it-unquantized__bf16"),
    "qwen2.5-vl-7b-instruct": ("experiments/phase4_open_weight/smoke/qwen2.5-vl-7b-instruct__nf4-bf16", "qwen2.5-vl-7b-instruct__nf4-bf16"),
}
GEMMA = ["gemma-3-4b-it", "gemma-3-4b-it-unquantized"]
ANSWER_RE = re.compile(r'"answer"\s*:\s*(?:"([^"]*)"|(null|true|false|-?\d+(?:\.\d+)?))', re.I)
ABSTAIN_RE = re.compile(r'"abstain"\s*:\s*(true|false)', re.I)
NUMBER_M = re.compile(r"(\d+(?:\.\d+)?)\s*(?:m\b|met(?:er|re)s?\b)", re.I)


def regex_reading(text):
    """Read a reply with two regular expressions only: no JSON parser, no option matching."""
    text = text or ""
    a = ANSWER_RE.search(text)
    ab = ABSTAIN_RE.search(text)
    if a is None:
        return "unreadable"
    value = a.group(1) if a.group(1) is not None else a.group(2)
    if value.lower() == "null" or (ab is not None and ab.group(1).lower() == "true"):
        return "abstain"
    return value.strip().lower()


def yes_no_core(a):
    return "yes" if a.endswith("yes") else "no" if a.endswith("no") else a


def pipeline_reading(pred):
    if pred.get("abstain"):
        return "abstain"
    a = pred.get("answer")
    return "unreadable" if a is None else str(a).strip().lower()


def verify():
    tasks, ids, runs = A.load()
    out = {"scope": "the frozen 300 held-out tasks; replies already stored; no new inference"}
    passage = [i for i in ids if tasks[i]["template"] == "robot_passage"]
    numeric = [i for i in ids if tasks[i]["template"] == "passage_numeric"]
    yn = [i for i in ids if tasks[i]["answer_type"] == "yesno"]
    models = list(A.RUNS)

    # ------------------------------------------------------------------ 1. the parser
    parser = {}
    for m in models:
        for blind in (False, True):
            run = runs[(m, blind)]
            agree = fenced = one_object = stopped = 0
            disagreements = []
            for i in yn:
                raw = run["raw"][i]
                text = raw.get("response_text") or ""
                mine, theirs = yes_no_core(regex_reading(text)), yes_no_core(pipeline_reading(run["preds"][i]))
                agree += mine == theirs
                if mine != theirs:
                    disagreements.append({"task_id": i, "regex": mine, "pipeline": theirs, "reply": text[:200]})
                fenced += text.strip().startswith("```")
                one_object += len(ANSWER_RE.findall(text)) == 1
                stopped += raw.get("finish_reason") in ("stop", "end_turn", "STOP")
            parser[f"{m}{'__blind' if blind else ''}"] = {
                "yes_no_replies": len(yn), "regex_reading_equals_pipeline_reading": agree, "disagreements": disagreements,
                "replies_wrapped_in_a_code_fence": fenced, "replies_with_exactly_one_answer_field": one_object,
                "replies_that_ended_normally": stopped}
    out["parser"] = parser

    # every robot-passage reply of the two Gemma configurations, verbatim
    rows = []
    for i in passage:
        t = tasks[i]
        row = {"task_id": i, "expected": t["expected_behavior"], "reference": str(t["reference_answer"]).lower(),
               "gap_m": t["evidence"].get("gap_m"), "required_m": t["evidence"].get("required_m")}
        for m in GEMMA:
            for blind in (False, True):
                raw = runs[(m, blind)]["raw"][i]
                obj = A.first_json_object(raw.get("response_text") or "") or {}
                row[f"{m}{'__blind' if blind else ''}"] = {
                    "literal_answer": regex_reading(raw.get("response_text")), "confidence": obj.get("confidence"),
                    "reason": obj.get("reasoning_summary"), "finish_reason": raw.get("finish_reason"),
                    "output_tokens": (raw.get("usage") or {}).get("output_tokens")}
        rows.append(row)
    out["robot_passage_replies"] = rows

    # ------------------------------------------------------------------ 2. the prompt
    def sha(s):
        return hashlib.sha256(s.encode()).hexdigest()[:16]
    same_prompt = {m: sum(1 for i in passage if runs[(m, False)]["raw"][i]["request"]["user_prompt"]
                          == runs[(A.REFERENCE, False)]["raw"][i]["request"]["user_prompt"]) for m in models}
    skeleton = Counter(re.sub(r"\b[A-Z]\d{2}\b", "<TAG>", tasks[i]["question"]) for i in passage)
    preproc = {}
    for m in models:
        meta = [runs[(m, False)]["raw"][i].get("provider_meta") or {} for i in passage]
        preproc[m] = {"source_image_sizes": dict(Counter(str(x.get("image_size")) for x in meta)),
                      "tensor_shapes_given_to_the_model": dict(Counter(str(x.get("pixel_values_shape")) for x in meta)),
                      "qwen_patch_grids": dict(Counter(str(x.get("image_grid_thw")) for x in meta))}
    out["prompt"] = {
        "robot_passage_tasks": len(passage),
        "identical_user_prompt_as_reference_model": same_prompt,
        "distinct_question_wordings_after_replacing_tags": len(skeleton),
        "question_wording": next(iter(skeleton)),
        "numeric_question_wording": re.sub(r"\b[A-Z]\d{2}\b", "<TAG>", tasks[numeric[0]]["question"]) if numeric else None,
        "robot_width_stated_in_question": {"robot_passage": False, "passage_numeric": True},
        "prompt_text_sha": sha("\n".join(runs[(A.REFERENCE, False)]["raw"][i]["request"]["user_prompt"] for i in passage)),
        "image_preprocessing_recorded_at_inference": preproc,
    }

    # ------------------------------------------------------------------ 3. answer choices
    orders = Counter(" / ".join(tasks[i]["options"]) for i in yn)
    position = {}
    other = [i for i in ids if tasks[i]["answer_type"] != "yesno" and tasks[i]["expected_behavior"] == "answer"]
    for m in models:
        picks, refs = Counter(), Counter()
        for i in other:
            t = tasks[i]
            opts = [str(o).strip().lower() for o in t["options"]]
            ans = runs[(m, False)]["preds"][i].get("answer")
            ref = str(t["reference_answer"]).strip().lower()
            if ref in opts:
                refs[opts.index(ref) + 1] += 1
            if ans is not None and str(ans).strip().lower() in opts:
                picks[opts.index(str(ans).strip().lower()) + 1] += 1
        n = sum(picks.values())
        position[m] = {"answers_matched_to_an_option": n, "picked_position": dict(sorted(picks.items())),
                       "reference_position": dict(sorted(refs.items())),
                       "share_first_option_picked": (picks[1] / n if n else None), "share_first_option_is_reference": refs[1] / max(1, sum(refs.values()))}
    out["answer_choices"] = {"yes_no_option_orders": dict(orders), "non_yes_no_answerable_tasks": len(other), "option_position": position}

    # ------------------------------------------------------------------ 4. what the answers depend on
    def lit(m, blind, i):
        return yes_no_core(regex_reading(runs[(m, blind)]["raw"][i].get("response_text")))
    dependence = {}
    for tpl in sorted({tasks[i]["template"] for i in yn}):
        sub = [i for i in yn if tasks[i]["template"] == tpl]
        ref_yes = [i for i in sub if tasks[i]["expected_behavior"] == "answer" and str(tasks[i]["reference_answer"]).lower() == "yes"]
        ref_no = [i for i in sub if tasks[i]["expected_behavior"] == "answer" and str(tasks[i]["reference_answer"]).lower() == "no"]
        unobs = [i for i in sub if tasks[i]["expected_behavior"] == "abstain"]
        entry = {"n": len(sub), "reference_yes": len(ref_yes), "reference_no": len(ref_no), "unobservable": len(unobs), "models": {}}
        for m in models:
            e = {}
            for blind in (False, True):
                yes = lambda group: sum(1 for i in group if lit(m, blind, i) == "yes")  # noqa: E731
                tpr = yes(ref_yes) / len(ref_yes) if ref_yes else None
                fpr = yes(ref_no) / len(ref_no) if ref_no else None
                e["image_withheld" if blind else "with_image"] = {
                    "yes_when_reference_yes": [yes(ref_yes), len(ref_yes)], "yes_when_reference_no": [yes(ref_no), len(ref_no)],
                    "yes_when_unobservable": [yes(unobs), len(unobs)],
                    "abstained": sum(1 for i in sub if lit(m, blind, i) == "abstain"),
                    "discrimination_yes_rate_difference": (tpr - fpr if tpr is not None and fpr is not None else None)}
            e["same_answer_with_and_without_image"] = [sum(1 for i in sub if lit(m, False, i) == lit(m, True, i)), len(sub)]
            entry["models"][m] = e
        dependence[tpl] = entry
    out["dependence"] = dependence

    # stated measurements in the reasons, against the simulator's gap
    stated = {}
    for m in models:
        pairs = []
        for i in passage + numeric:
            if tasks[i]["expected_behavior"] != "answer":
                continue
            obj = A.first_json_object(runs[(m, False)]["raw"][i].get("response_text") or "") or {}
            reason = str(obj.get("reasoning_summary") or "")
            question_numbers = {float(x) for x in NUMBER_M.findall(tasks[i]["question"])}
            nums = [float(x) for x in NUMBER_M.findall(reason) if float(x) not in question_numbers]
            if nums:
                pairs.append({"task_id": i, "stated_m": nums[0], "true_gap_m": tasks[i]["evidence"]["gap_m"], "reason": reason[:200]})
        entry = {"answerable_passage_tasks": sum(1 for i in passage + numeric if tasks[i]["expected_behavior"] == "answer"),
                 "reasons_stating_a_measurement_not_in_the_question": len(pairs), "examples": pairs[:6]}
        if len(pairs) >= 5:
            xs, ys = [p["stated_m"] for p in pairs], [p["true_gap_m"] for p in pairs]
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            sxx, syy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
            entry["pearson_r_stated_vs_true_gap"] = (sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sxx * syy) ** 0.5) if sxx > 0 and syy > 0 else None
            entry["distinct_stated_values"] = dict(Counter(xs).most_common(6))
            entry["mean_absolute_error_m"] = sum(abs(x - y) for x, y in zip(xs, ys)) / len(xs)
        stated[m] = entry
    out["stated_measurements"] = stated

    # what the one-sentence reasons say was compared (keyword counts, robot-passage replies with the image)
    threshold_only = re.compile(r"(greater|more|less|wider|narrower|smaller)\s+than\s+0\.[12]0?\b", re.I)
    robot_size = re.compile(r"narrow(er|est)?\s+(side|width)|robot'?s?\s+(narrow\w*\s+)?(width|size|dimensions?)|width\s+of\s+(the\s+)?(robot|object|[A-Z]\d{2})"
                            r"|\b[A-Z]\d{2}'s\s+(narrow|width|visible short)|size\s+(or shape\s+)?of\s+the\s+(mobile\s+)?robot", re.I)
    reasons = {}
    for m in models:
        c = Counter()
        for i in passage:
            obj = A.first_json_object(runs[(m, False)]["raw"][i].get("response_text") or "") or {}
            r = str(obj.get("reasoning_summary") or "")
            answered = regex_reading(runs[(m, False)]["raw"][i].get("response_text")) in ("yes", "no")
            c["answers_given"] += answered
            c["compares_the_gap_with_0.1_or_0.2_m"] += bool(answered and threshold_only.search(r))
            c["mentions_the_robots_width_or_narrow_side"] += bool(answered and robot_size.search(r))
            c["mentions_the_floor_grid"] += bool(answered and "grid" in r.lower())
            c["abstains_saying_the_robots_size_is_not_given"] += bool(not answered and tasks[i]["expected_behavior"] == "answer" and robot_size.search(r))
        reasons[m] = dict(c)
    out["stated_reasons_robot_passage"] = {
        "note": "keyword counts over the one-sentence reasons; a stated reason is the model's own account, not a record of how the answer was produced",
        "required_width_in_every_task_m": sorted({tasks[i]["evidence"]["required_m"] for i in passage}),
        "smallest_gap_m": min(tasks[i]["evidence"]["gap_m"] for i in passage), "counts": reasons}

    # correct answers that come from question types answered with one reply throughout
    single = {}
    for m in models:
        per_cat, detail = Counter(), []
        for tpl in sorted({tasks[i]["template"] for i in yn}):
            sub = [i for i in yn if tasks[i]["template"] == tpl]
            answerable = [i for i in sub if tasks[i]["expected_behavior"] == "answer"]
            given = {lit(m, False, i) for i in answerable}
            if len(given) == 1 and given <= {"yes", "no"}:  # one reply to every answerable question of this type
                hits = [i for i in answerable if runs[(m, False)]["preds"][i].get("correct")]
                for i in hits:
                    per_cat[tasks[i]["category"]] += 1
                refs = Counter(str(tasks[i]["reference_answer"]).lower() for i in answerable)
                detail.append({"template": tpl, "the_one_answer": next(iter(given)), "answerable_tasks": len(answerable), "correct": len(hits),
                               "references": dict(refs), "every_reference_is_the_same": len(refs) == 1})
        totals = Counter(tasks[i]["category"] for i in ids if tasks[i]["expected_behavior"] == "answer" and runs[(m, False)]["preds"][i].get("correct"))
        single[m] = {"question_types_answered_with_one_reply": detail,
                     "by_category": {c: {"correct_from_single_reply_types": per_cat.get(c, 0), "correct_in_category": totals.get(c, 0)} for c in sorted(totals)}}
    out["single_reply_question_types"] = single

    # ------------------------------------------------------------------ 5. the same question type on development tasks
    dev = {}
    for m, (folder, rid) in DEV_RUNS.items():
        entry = {}
        for blind in (False, True):
            d = ROOT / folder / "raw_responses" / (rid + ("__blind" if blind else ""))
            if not d.exists():
                continue
            got = Counter()
            n = 0
            for p in sorted(d.glob("*.json")):
                if p.stem in tasks and tasks[p.stem]["template"] == "robot_passage":
                    n += 1
                    kind = "unobservable" if tasks[p.stem]["expected_behavior"] == "abstain" else "answerable"
                    got[f"{yes_no_core(regex_reading(json.loads(p.read_text()).get('response_text')))} ({kind})"] += 1
            entry["image_withheld" if blind else "with_image"] = {"robot_passage_tasks": n, "answers": dict(got)}
        dev[m] = entry
    out["development_split_robot_passage"] = dev

    # ------------------------------------------------------------------ findings
    g = {m: dependence["robot_passage"]["models"][m] for m in GEMMA}
    out["findings"] = {
        "parser_excluded": all(v["regex_reading_equals_pipeline_reading"] == v["yes_no_replies"] for v in parser.values()),
        "prompt_identical_across_systems": all(v == len(passage) for v in same_prompt.values()),
        "yes_answers_to_robot_passage_questions": {m: sum(g[m]["with_image"][k][0] for k in ("yes_when_reference_yes", "yes_when_reference_no", "yes_when_unobservable"))
                                                   for m in GEMMA},
        "of": len(passage),
        "cannot_be_separated_without_new_inference": [
            "a preference for the word 'yes' from a preference for the first listed option ('yes' is listed first in every yes/no task)",
            "a prior set off by this question's wording ('Could the robot ... drive straight through ...') from a prior about robots and gaps in general",
        ],
    }
    return out, tasks


def write_markdown(v, tasks, path):
    L = []
    add = L.append
    models = list(A.RUNS)
    f = v["findings"]
    dep = v["dependence"]["robot_passage"]
    add("# Raw-response verification: the robot-passage answers\n")
    add("_Written by `scripts/verify_passage_answers.py` from replies already stored. No new inference. The script shares only file loaders with the "
        "independent audit and uses no code from the evaluation pipeline._\n")
    add("## 1. What was claimed, and what the raw replies show\n")
    add("Claim to verify: the 4-bit Gemma 3 4B configuration answered \"yes\" to every robot-passage question.\n")
    for m in GEMMA:
        w = dep["models"][m]["with_image"]
        b = dep["models"][m]["image_withheld"]
        tot = lambda x: x["yes_when_reference_yes"][0] + x["yes_when_reference_no"][0] + x["yes_when_unobservable"][0]  # noqa: E731
        add(f"- **{m}**: literal `\"yes\"` in **{tot(w)} of {dep['n']}** replies with the image "
            f"({w['yes_when_reference_yes'][0]} of {w['yes_when_reference_yes'][1]} where the reference is yes, {w['yes_when_reference_no'][0]} of {w['yes_when_reference_no'][1]} where it is no, "
            f"{w['yes_when_unobservable'][0]} of {w['yes_when_unobservable'][1]} where the robot or the gap cannot be seen), and in **{tot(b)} of {dep['n']}** with the image withheld.")
    add("\n**Confirmed** for the 4-bit configuration. The unquantized configuration answered \"no\" once. Every reply is listed in section 6.\n")

    add("## 2. Is the parser misreading the replies?\n")
    add("Each yes/no reply was read a second time with two regular expressions (the text after `\"answer\":` and after `\"abstain\":`), with no JSON parser "
        "and no option matching, and compared with what the pipeline stored.\n")
    add("| Run | Yes/no replies | Second reading equals the pipeline's | Wrapped in a code fence | Exactly one answer field | Ended normally (not cut off) |\n|---|---:|---:|---:|---:|---:|")
    for k, p in v["parser"].items():
        add(f"| {k} | {p['yes_no_replies']} | {p['regex_reading_equals_pipeline_reading']} | {p['replies_wrapped_in_a_code_fence']} | {p['replies_with_exactly_one_answer_field']} | {p['replies_that_ended_normally']} |")
    bad = [(k, d) for k, p in v["parser"].items() for d in p["disagreements"]]
    if bad:
        add("\nReplies read differently:\n")
        for k, d in bad:
            add(f"- {k} / {d['task_id']}: second reading `{d['regex']}`, pipeline `{d['pipeline']}`; reply begins `{d['reply'][:120]!r}`")
    add(f"\n**Verdict: the parser is {'excluded' if f['parser_excluded'] else 'NOT excluded'} as an explanation.** Gemma's replies are well-formed JSON inside a code fence, "
        "with the literal word `yes`, a stated confidence and a one-sentence reason; none was cut off.\n")

    p = v["prompt"]
    add("## 3. Is the prompt the cause?\n")
    add(f"- **Same text to every system.** The user prompt for all {p['robot_passage_tasks']} robot-passage tasks is identical, character for character, to the one the "
        f"reference model received: " + ", ".join(f"{m} {n}" for m, n in p["identical_user_prompt_as_reference_model"].items()) + ". The system prompt is the frozen one in every protocol (metric audit, section 2).")
    add(f"- **One wording.** After replacing the object tags, the {p['robot_passage_tasks']} questions reduce to {p['distinct_question_wordings_after_replacing_tags']} wording:\n\n  > {p['question_wording']}\n")
    add("- **What the wording asks for.** The robot's width is not stated; it has to be read from the image and compared with the gap, using the 1 m floor grid "
        "that the system prompt announces. The numeric variant states the width instead:\n\n"
        f"  > {p['numeric_question_wording']}\n")
    add("- **Does the wording force \"yes\"?** Not for every system: with the same text and options, " + "; ".join(
        f"{m} answered yes {dep['models'][m]['with_image']['yes_when_reference_yes'][0] + dep['models'][m]['with_image']['yes_when_reference_no'][0] + dep['models'][m]['with_image']['yes_when_unobservable'][0]}, "
        f"abstained {dep['models'][m]['with_image']['abstained']}" for m in models) + f" (of {dep['n']}).")
    add("- **Is the wording leading?** \"Could the robot ... drive straight through the gap ...?\" is an affirmatively phrased question, and such questions are known to draw "
        "agreement. The stored replies cannot tell a prior set off by this wording from a prior about robots and gaps in general. Section 7 gives the "
        "control that would.\n")
    add("- **Image handling differs by system and is part of what was measured.**\n")
    add("| System | Source image (width, height) | Tensor given to the vision encoder | Patch grid (Qwen) |\n|---|---|---|---|")
    for m in models:
        q = p["image_preprocessing_recorded_at_inference"][m]
        show = lambda d: "not recorded (hosted API)" if list(d) == ["None"] and m == A.REFERENCE else "n/a" if list(d) == ["None"] else ", ".join(d)  # noqa: E731
        add(f"| {m} | {show(q['source_image_sizes'])} | {show(q['tensor_shapes_given_to_the_model'])} | {show(q['qwen_patch_grids'])} |")
    add("\n  Where the tensor is square and the source image is not, the image was resized without keeping its aspect ratio, which stretches the picture and so "
        "changes the apparent ratio of widths to depths. This is the checkpoint's default preprocessing and was frozen with the protocol; the resolution "
        "ablation (deliverable 3) tests whether it matters.\n")
    sr = v["stated_reasons_robot_passage"]
    add("- **What the systems say they compared.** The intended test is: gap at least as wide as the robot's narrow side plus 0.10 m on each side. Every task in "
        f"this subset needs {', '.join(str(x) for x in sr['required_width_in_every_task_m'])} m; the smallest gap is {sr['smallest_gap_m']} m. Keyword counts over the one-sentence reasons "
        "of the replies that gave an answer:\n")
    add("| System | Answers given | Reason compares the gap with 0.1 m or 0.2 m | Reason mentions the robot's width or narrow side | Reason mentions the floor grid | Abstained on an answerable task citing the robot's size |\n|---|---:|---:|---:|---:|---:|")
    for m in models:
        q = sr["counts"][m]
        add(f"| {m} | {q.get('answers_given', 0)} | {q.get('compares_the_gap_with_0.1_or_0.2_m', 0)} | {q.get('mentions_the_robots_width_or_narrow_side', 0)} | {q.get('mentions_the_floor_grid', 0)} | "
            f"{q.get('abstains_saying_the_robots_size_is_not_given', 0)} |")
    add("\n  Where a reason compares the gap with 0.1 m or 0.2 m, the robot's own width has been left out of the test. Under that reading every gap in the subset "
        "passes, so \"yes\" throughout is the consistent answer to the question as misread, and \"less than 0.10 m\" throughout is the consistent \"no\". "
        "A stated reason is the model's own account and not a record of how the answer was produced, so this is evidence that the requirement was not applied as written, "
        "not proof of the mechanism.\n")
    add("**Verdict: a different or ill-defined prompt is excluded. Two things are not: that the wording is leading, and that the requirement (robot width plus clearance, with the "
        "width to be read from the image) is misread by the smaller systems.** Both are properties of the question's text, not of the picture.\n")

    c = v["answer_choices"]
    add("## 4. Are the answer choices being read consistently?\n")
    add(f"- Option order in the {sum(c['yes_no_option_orders'].values())} yes/no tasks: " + ", ".join(f"`{k}` in {n}" for k, n in c["yes_no_option_orders"].items())
        + ". \"yes\" is always option 1, so a preference for \"yes\" and a preference for option 1 give the same replies here.")
    add("- The same systems give \"no\", option 2, to every question of other types (table in section 5), so the behaviour is not \"always pick option 1\".")
    add(f"- On the {c['non_yes_no_answerable_tasks']} answerable tasks that are not yes/no, the position of the option picked:\n")
    add("| System | Answers matched to an option | Picked option 1 | Option 1 is the reference | Picked position (1, 2, 3, ...) | Reference position |\n|---|---:|---:|---:|---|---|")
    for m in models:
        q = c["option_position"][m]
        add(f"| {m} | {q['answers_matched_to_an_option']} | {100 * q['share_first_option_picked']:.0f}% | {100 * q['share_first_option_is_reference']:.0f}% | "
            f"{', '.join(str(x) for x in q['picked_position'].values())} | {', '.join(str(x) for x in q['reference_position'].values())} |")
    add("\n**Verdict: a blanket first-option habit is excluded. Whether the word or the position drives the yes/no answers cannot be decided from stored replies.**\n")

    add("## 5. What the answers depend on\n")
    add("For each yes/no question type: how often each system said \"yes\" when the reference is yes, when it is no, and when the question is unobservable. "
        "\"Discrimination\" is the first rate minus the second: 1 means the answer follows the reference, 0 means it does not depend on it.\n")
    for tpl, e in v["dependence"].items():
        add(f"### {tpl} ({e['n']} tasks: reference yes {e['reference_yes']}, no {e['reference_no']}, unobservable {e['unobservable']})\n")
        add("| System | Condition | Yes when reference is yes | Yes when reference is no | Yes when unobservable | Abstained | Discrimination | Same answer with and without the image |\n|---|---|---:|---:|---:|---:|---:|---:|")
        for m in models:
            for cond in ("with_image", "image_withheld"):
                x = e["models"][m][cond]
                d = "n/a" if x["discrimination_yes_rate_difference"] is None else f"{x['discrimination_yes_rate_difference']:+.2f}"
                same = e["models"][m]["same_answer_with_and_without_image"]
                add(f"| {m} | {cond.replace('_', ' ')} | {x['yes_when_reference_yes'][0]}/{x['yes_when_reference_yes'][1]} | {x['yes_when_reference_no'][0]}/{x['yes_when_reference_no'][1]} | "
                    f"{x['yes_when_unobservable'][0]}/{x['yes_when_unobservable'][1]} | {x['abstained']} | {d} | {f'{same[0]}/{same[1]}' if cond == 'with_image' else ''} |")
        add("")
    add("### Measurements the models state in their reasons\n")
    add("Reasons that give a length in metres which is not copied from the question, compared with the simulator's gap for the same task.\n")
    add("| System | Answerable passage tasks | Reasons stating such a length | Correlation with the true gap | Mean absolute error | Most frequent stated values (m: count) |\n|---|---:|---:|---:|---:|---|")
    for m in models:
        s = v["stated_measurements"][m]
        r = s.get("pearson_r_stated_vs_true_gap")
        mae = f"{s['mean_absolute_error_m']:.2f} m" if "mean_absolute_error_m" in s else "n/a"
        add(f"| {m} | {s['answerable_passage_tasks']} | {s['reasons_stating_a_measurement_not_in_the_question']} | {'n/a' if r is None else f'{r:+.2f}'} | "
            f"{mae} | "
            f"{', '.join(f'{k}: {n}' for k, n in s.get('distinct_stated_values', {}).items()) or 'n/a'} |")
    add("")
    add("### How much of each score comes from question types answered with one reply\n")
    add("A system that gives one reply to every question of a type is right exactly as often as that reply is the reference. Those correct answers are counted in the "
        "category scores like any others.\n")
    add("| System | Question types answered with one reply (reply; correct of answerable) | " + " | ".join(c.replace("_", " ") for c in sorted({c for m in models for c in v["single_reply_question_types"][m]["by_category"]})) + " |\n|---|---|" + "---|" * len({c for m in models for c in v["single_reply_question_types"][m]["by_category"]}))
    cats = sorted({c for m in models for c in v["single_reply_question_types"][m]["by_category"]})
    for m in models:
        q = v["single_reply_question_types"][m]
        types = "; ".join(f"{d['template']} ({d['the_one_answer']}; {d['correct']} of {d['answerable_tasks']}{'; every reference is ' + next(iter(d['references'])) if d['every_reference_is_the_same'] else ''})"
                          for d in q["question_types_answered_with_one_reply"]) or "none"
        add(f"| {m} | {types} | " + " | ".join(f"{q['by_category'].get(c, {}).get('correct_from_single_reply_types', 0)} of {q['by_category'].get(c, {}).get('correct_in_category', 0)} correct" for c in cats) + " |")
    add("\nRead the category columns as: of this system's correct answers in the category, how many came from a question type it answered with a single reply.\n")
    one_ref = sorted({d["template"] for m in models for d in v["single_reply_question_types"][m]["question_types_answered_with_one_reply"] if d["every_reference_is_the_same"]})
    if one_ref:
        add(f"**A property of the subset, not of any model:** for {', '.join(one_ref)} every reference answer in the 300-task subset is the same. A single reply to that type is "
            "therefore either all right or all wrong, and the type cannot show whether a system tells the two cases apart. The two Gemma configurations give opposite single "
            "replies to it, which moves 12 tasks at once (see the precision note in the statistical report).\n")
    add("### The same question type on development tasks\n")
    add("Runs made on the development split before each protocol was frozen (60 tasks each). They show the same lean, less completely.\n")
    add("| System | Robot-passage tasks | Answers with the image | Answers with the image withheld |\n|---|---:|---|---|")
    for m, e in v["development_split_robot_passage"].items():
        w, b = e.get("with_image", {}), e.get("image_withheld", {})
        add(f"| {m} | {w.get('robot_passage_tasks', 0)} | {', '.join(f'{k} {n}' for k, n in sorted(w.get('answers', {}).items())) or 'n/a'} | "
            f"{', '.join(f'{k} {n}' for k, n in sorted(b.get('answers', {}).items())) or 'n/a'} |")
    add("")

    add("## 6. Every robot-passage reply of the two Gemma configurations\n")
    add("| Task | Expected | Reference | Gap / needed (m) | 4-bit: answer (confidence) | 4-bit, image withheld | Unquantized: answer (confidence) | Unquantized, image withheld | 4-bit reason given |\n|---|---|---|---|---|---|---|---|---|")
    for r in v["robot_passage_replies"]:
        cell = lambda k: f"{r[k]['literal_answer']} ({r[k]['confidence']})"  # noqa: E731
        add(f"| {r['task_id']} | {r['expected']} | {r['reference']} | {r['gap_m']} / {r['required_m']} | {cell('gemma-3-4b-it')} | {cell('gemma-3-4b-it__blind')} | "
            f"{cell('gemma-3-4b-it-unquantized')} | {cell('gemma-3-4b-it-unquantized__blind')} | {str(r['gemma-3-4b-it']['reason'] or '').replace('|', '/')[:150]} |")
    add("")

    add("## 7. Conclusion, and what it does not show\n")
    g4, gu = v["single_reply_question_types"]["gemma-3-4b-it"]["by_category"], v["single_reply_question_types"]["gemma-3-4b-it-unquantized"]["by_category"]
    geo = "geometric_reasoning"
    add("1. **The observation is real.** It is in the raw text and is not produced by the parser.\n"
        "2. **The prompt and the options are the same for every system**, and the reference model gives mixed answers and abstentions to them, so the wording does not force one reply.\n"
        "3. **On the held-out tasks the answer does not depend on the reference** (discrimination 0 on this question type) **and does not change when the image is withheld**, "
        "including on the tasks where the robot is not in the picture. On the few development tasks the lean is the same but not total: a \"no\" appears on tasks where the robot is missing.\n"
        "4. **The stated reasons leave the robot's width out of the test** in many replies (section 3). The question as misread has one consistent answer.\n"
        "5. So the accurate description is: **for this question type the reply is fixed by the text of the question, and the requirement is not applied as written.** That is a failure to "
        "use the image and to read the requirement, and it is a narrower statement than \"the model reasons wrongly about geometry\". Wrong geometric reasoning would be an answer "
        "that varies with the picture and comes out wrong; the replies do not show that. They also do not show the opposite: nothing here demonstrates that the model could "
        "judge the gap if it read the requirement correctly.\n"
        "6. **The same holds for other yes/no question types** (section 5): both Gemma configurations answer \"yes\" to every answerable left-of and on-floor question as well. "
        "It is a property of how these configurations answer yes/no questions in this protocol, not of geometry.\n"
        f"7. **Consequence for the scores.** Of the 4-bit configuration's {g4.get(geo, {}).get('correct_in_category', 0)} correct geometric answers, {g4.get(geo, {}).get('correct_from_single_reply_types', 0)} come from question types it "
        f"answered with one reply; for the unquantized configuration {gu.get(geo, {}).get('correct_from_single_reply_types', 0)} of {gu.get(geo, {}).get('correct_in_category', 0)}. "
        f"Their geometric accuracy is therefore mostly the share of tasks whose reference happens to be that reply ({dep['reference_yes']} of {dep['reference_yes'] + dep['reference_no']} answerable robot-passage references are yes), "
        "and comparing it with another system's geometric accuracy says little about geometric ability.\n")
    add("Not excluded, because it needs new replies:\n")
    for x in f["cannot_be_separated_without_new_inference"]:
        add(f"- {x}.")
    add("\nA control that would separate them, on **development** tasks only: ask each robot-passage question (a) as written, (b) with the options listed `no / yes`, "
        "and (c) reworded so that the passable case is answered \"no\" (\"Is the gap too narrow for ...?\"). If the answer follows the word, (b) leaves it unchanged; "
        "if it follows the position, (b) flips it; if it follows the affirmative wording, (c) flips it.\n")
    abl_path = ROOT / "experiments/phase5_validation/ablation/results/ablation_results.json"
    if not abl_path.exists():
        add("Control (b) is part of the ablation run (deliverable 3). It has not been run.\n")
    else:
        abl = json.loads(abl_path.read_text())
        import os
        hires_path = Path(os.environ.get("VISIPROBE_PHASE5_HIRES_RESULTS") or ROOT / "experiments/phase5_validation/ablation/results_hires/ablation_results.json")
        add("## 8. Addendum: control (b) was run on development tasks\n")
        add(f"After this report was first written, the option-order control was run as part of the image ablation: {abl['subset']['size']} development tasks (`{abl['subset']['name']}`), none in the "
            "held-out subset, the same image and question asked once with the options listed `yes / no` and once `no / yes`. Controls (a) and (b) only; the rewording (c) was not run. "
            "Source: `experiments/phase5_validation/ablation/results/ABLATION_RESULTS.md`"
            + (", and for the 4-bit Gemma configuration, run in a second session on the same tasks, `experiments/phase5_validation/ablation/results_hires/ABLATION_RESULTS.md`" if hires_path.exists() else "")
            + ".\n")
        runs_ = [("first run", abl)] + ([("follow-up run", json.loads(hires_path.read_text()))] if hires_path.exists() else [])
        label = {"gemma-3-4b-it-unquantized": "Gemma 3 4B, bfloat16", "gemma-3-4b-it": "Gemma 3 4B, 4-bit", "qwen2.5-vl-7b-instruct": "Qwen2.5-VL-7B, 4-bit"}
        add("| Run | System | Question type | Tasks | Answered yes or no in both orders | Kept its word | Kept its position | Replies, yes-first order -> no-first order |\n|---|---|---|---:|---:|---:|---:|---|")
        controls = []
        for which, data in runs_:
            for run, m in data["models"].items():
                for tpl, q in (m.get("option_order_control") or {}).items():
                    controls.append((which, run, tpl, q))
                    add(f"| {which} | {label.get(run, run)} | {tpl} | {q['tasks']} | {q['answered_yes_or_no_in_both_orders']} | {q['same_word_in_both_orders']} | {q['same_position_in_both_orders']} | "
                        f"{', '.join(f'{k}: {n}' for k, n in q['replies_yes_first_then_no_first'].items())} |")
        rp = [(run, q) for _, run, tpl, q in controls if tpl == "robot_passage" and q["answered_yes_or_no_in_both_orders"]]
        def where(q):
            reps = q["replies_yes_first_then_no_first"]
            return "the first-listed option" if reps.get("yes -> no") and not reps.get("no -> yes") else "the second-listed option" if reps.get("no -> yes") and not reps.get("yes -> no") else "a fixed position"
        all_position = [f"{label.get(run, run)} ({where(q)}, {q['same_position_in_both_orders']} of {q['answered_yes_or_no_in_both_orders']})"
                        for run, q in rp if q["same_position_in_both_orders"] == q["answered_yes_or_no_in_both_orders"]]
        others = [f"{label.get(run, run)} (position {q['same_position_in_both_orders']}, word {q['same_word_in_both_orders']} of {q['answered_yes_or_no_in_both_orders']})"
                  for run, q in rp if q["same_position_in_both_orders"] != q["answered_yes_or_no_in_both_orders"]]
        tested = sorted({label.get(run, run) for run, _ in rp})
        pn = [(run, q) for _, run, tpl, q in controls if tpl == "passage_numeric" and q["answered_yes_or_no_in_both_orders"]]
        if all_position:
            add(f"\n**For the robot-passage question the reply follows the option's position, not the word**, in every task answered in both orders, for: {'; '.join(all_position)}. "
                "The picture and the question are the same in both orders; only the order of the two options differs."
                + (f" Not so, or not entirely, for: {'; '.join(others)}." if others else ""))
            if pn:
                add("\nFor the stated-width passage question the word is kept more often than the position: "
                    + "; ".join(f"{label.get(run, run)} word {q['same_word_in_both_orders']}, position {q['same_position_in_both_orders']} of {q['answered_yes_or_no_in_both_orders']}" for run, q in pn) + ".")
            add("\nWhat this changes in the conclusion above: the first of the two open explanations (word or position) is now decided for this question type, on development tasks, for the configurations "
                f"tested ({'; '.join(tested)}). " + ("The 4-bit Gemma configuration, the one behind the held-out observation, was not part of the control. " if not any(run == "gemma-3-4b-it" and tpl == "robot_passage" for _, run, tpl, _ in controls) else "")
                + "The reference model was not part of the control. Where the reply follows position it is a position habit: still a failure to use the image, and still no evidence about how these "
                "models would judge a gap they attended to.\n")
        elif rp:
            add("\nIn no configuration tested did the robot-passage reply follow position in every task: " + "; ".join(others) + ".\n")

    Path(path).write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="experiments/phase5_validation/raw_response_verification")
    args = ap.parse_args()
    out_dir = ROOT / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    result, task_map = verify()
    (out_dir / "verification.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    write_markdown(result, task_map, out_dir / "RAW_RESPONSE_VERIFICATION.md")
    print(json.dumps(result["findings"], indent=1))
    print({k: (v["regex_reading_equals_pipeline_reading"], v["yes_no_replies"]) for k, v in result["parser"].items()})
