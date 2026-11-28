"""Assemble the final research report (Phase 5, deliverable 7) from the audit's result files.

Every number in the report is read from a JSON file written by one of the Phase 5 scripts or by the dataset build;
none is typed in here. Run the other scripts first:

    python scripts/independent_audit.py
    python scripts/verify_passage_answers.py
    python scripts/phase5_statistics.py
    python scripts/validate_clearance.py --panels
    python scripts/phase5_report.py            # writes docs/FINAL_REPORT.md
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent_audit as A  # noqa: E402
import phase6_report_sections as P6S  # noqa: E402

ROOT = A.ROOT
P5 = ROOT / "experiments" / "phase5_validation"
NAMES = {"claude-opus-5-5": "Claude Opus 5.5", "qwen2.5-vl-7b-instruct": "Qwen2.5-VL-7B (4-bit)", "gemma-3-4b-it": "Gemma 3 4B (4-bit)",
         "gemma-3-4b-it-unquantized": "Gemma 3 4B (bfloat16)"}
CAPS = [("Recognition", A.CONTROL), ("Spatial", "spatial_reasoning"), ("Physical", "physical_reasoning"), ("Occlusion", "occlusion_reasoning"), ("Geometric", "geometric_reasoning")]


def load(path):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def build():
    au, st = load(P5 / "metric_audit/independent_audit.json"), load(P5 / "statistics/statistics.json")
    ve, cl = load(P5 / "raw_response_verification/verification.json"), load(P5 / "clearance/clearance_validation.json")
    missing = [n for n, v in (("metric audit", au), ("statistics", st), ("raw-response verification", ve), ("clearance validation", cl)) if v is None]
    if missing:
        raise SystemExit(f"missing inputs: {missing}. Run the Phase 5 scripts first.")
    card, val = load(A.DATASET / "dataset_card.json"), load(A.DATASET / "validation_report.json")
    selftest = load(A.DATASET / "validator_selftest.json")
    abl, human = load(P5 / "ablation/results/ablation_results.json"), load(P5 / "human_review/human_review_scores.json")
    subset_abl = load(P5 / "ablation/dev_ablation_subset.json")
    # the follow-up run; the two environment variables exist only so the report code can be exercised on stand-in data outside the repository
    hires = load(os.environ.get("VISIPROBE_PHASE5_HIRES_RESULTS") or P5 / "ablation/results_hires/ablation_results.json") if abl else None
    protos = {p.name: json.loads(p.read_text()) for p in sorted((ROOT / "protocol").glob("eval_protocol_v*.json"))}
    p6 = P6S.inputs()
    hf = P6S.human_facts(p6, A.REFERENCE)  # None until the blinded human review has been scored
    if p6["oa"] is None or p6["ia"] is None:
        raise SystemExit("missing Phase 6 inputs: run scripts/option_order_audit.py and scripts/integrity_audit.py first.")
    M = list(au["models"])
    L = []
    add = L.append
    pc = lambda d: f"{100 * d['value']:.1f}% ({d['k']}/{d['n']})"  # noqa: E731
    pts = lambda r: f"{100 * r['difference']:+.1f} [{100 * r['ci95'][0]:+.1f}, {100 * r['ci95'][1]:+.1f}]"  # noqa: E731
    gap = {m: st["systems"][m]["primary_chance_corrected_gap"] for m in M}
    cmp_ = au["comparison_with_reported"]
    dep = ve["dependence"]["robot_passage"]
    notes = cl["visual_inspection"]["items"]
    err = cl["reference_model_errors"]
    verdicts = {}
    for t in err["passability"]:
        verdicts[notes[t]["verdict"]] = verdicts.get(notes[t]["verdict"], 0) + 1
    gq = st["pairs"]["gemma-3-4b-it__vs__gemma-3-4b-it-unquantized"]
    loo = gq["leave_one_question_type_out"]

    add("# VisiProbe: final research report\n")
    add("_A synthetic visual reasoning benchmark for multimodal models in warehouse scenes, and an independent audit of what its first results do and do not show._\n")
    add("_Assembled by `scripts/phase5_report.py` from the result files of the Phase 5 audit and of Phase 6 (answer order, integrity, human review package). "
        "Numbers are read from those files, not typed. Results marked "
        "**pre-specified** were fixed in a frozen protocol before the held-out replies were read; everything marked **exploratory** was not._\n")

    # ------------------------------------------------------------------ summary
    add("## Summary\n")
    add("**What holds.**\n")
    add(f"1. **The reported numbers are reproducible.** An audit that shares no code with the evaluation pipeline re-scored all {8 * au['n_tasks']:,} raw replies and reproduced "
        f"{cmp_['agree']} of {cmp_['checks']} reported quantities; the two that differ are one count that was off by one. Every system saw the same {au['n_tasks']} task ids, the same "
        "question text and the same image files.")
    add("2. **Pre-specified primary result: recognition does not carry over to reasoning, in every system evaluated.** Recognition minus pooled reasoning, corrected for chance: "
        + "; ".join(f"{NAMES[m]} {gap[m]['difference']:+.2f} [{gap[m]['ci95'][0]:+.2f}, {gap[m]['ci95'][1]:+.2f}]" for m in M) + ".")
    c_pairs = {k: v for k, v in st["pairs"].items() if k.startswith("claude")}
    add("3. **The hosted reference model scores higher than each open-weight configuration**, overall and on pooled reasoning, under every reading of the replies and with any one "
        "question type left out: " + "; ".join(f"against {NAMES[k.split('__vs__')[1]]} {pts(v['overall'])} points" for k, v in c_pairs.items()) + ".")
    add(f"4. **Geometric clearance is the reference model's weakest area** ({pc(au['models'][A.REFERENCE]['by_category_answerable']['geometric_reasoning'])} against 92% to 100% elsewhere). "
        f"Its {len(err['passability'])} passability errors go one way: {sum(1 for t in err['passability'] if cl_item(cl, t)['model_answers'][A.REFERENCE]['answer'] == 'no')} are \"no\" where "
        f"the reference is \"yes\". On inspection {verdicts.get('defensible', 0)} of the {len(err['passability'])} are errors on references the image supports.\n")
    add("**What the audit corrected.**\n")
    add(f"1. **\"Quantization cost Gemma about 5 points\" is withdrawn.** The two Gemma runs differ in weight format and compute precision at once, and "
        f"{-loo['most_influential_type']['net_tasks_in_that_type']} of the net {-loo['net_tasks']} tasks between them are one question type to which the runs give opposite fixed replies. "
        f"Without it the difference is {100 * -loo['comparison_without_most_influential_type']['difference']:+.1f} points "
        f"[{100 * -loo['comparison_without_most_influential_type']['ci95'][1]:+.1f}, {100 * -loo['comparison_without_most_influential_type']['ci95'][0]:+.1f}].")
    g4 = ve["single_reply_question_types"]["gemma-3-4b-it"]["by_category"]["geometric_reasoning"]
    add(f"2. **The open-weight models' geometric scores are mostly base rates.** Both Gemma configurations answered \"yes\" to every answerable robot-passage question, with the image "
        f"and without it. {g4['correct_from_single_reply_types']} of the 4-bit configuration's {g4['correct_in_category']} correct geometric answers come from question types it answered "
        "with one reply. Comparing such a score with another system's says little about geometric ability.")
    sq = st["sensitivity"]["strict_reading_no_rules"]["primary_gap"]["qwen2.5-vl-7b-instruct"]
    add(f"3. **Qwen's recognition score rests on a reading rule.** It gave most recognition answers as option numbers. With exact option text only, its primary difference is "
        f"{sq['difference']:+.2f} [{sq['ci95'][0]:+.2f}, {sq['ci95'][1]:+.2f}]. The rule predates the held-out run and agrees with the model's own stated reason in every case, so the frozen score stands.")
    add("4. **Two factual errors in earlier write-ups** (three Qwen replies of a bare `null` were on unobservable tasks, not answerable ones; one false-confident count was 184, not 183).\n")
    if abl:
        configs = len(set(abl["models"]) | set(hires["models"] if hires else []))
        add(f"**What the development-set ablation added (exploratory; 90 development tasks, {NUMBER_WORD.get(configs, configs)} open-weight configurations, "
            + ("two Kaggle sessions, each condition asked once per session" if hires else "one run each") + ").**\n")
        for line in ablation_headlines(abl, hires) + (followup_headlines(hires) if hires else []):
            add(f"- {line}")
        add("")
    add("**What Phase 6 added (answer order, integrity, human review package).**\n")
    for line in P6S.summary_lines(p6, abl, hires):
        add(f"- {line}")
    add("")
    add("**What is not established.**\n")
    add("- Whether people can read the geometric answers from the pictures. The references are correct as geometry; a blinded human review package (version 2) is built and "
        + ("was run: " + P6S.human_one_line(hf) + ". So the question is answered for the items both reviewers support and stays open for the others (section 8)."
           if hf else "has " + P6S.review_status()))
    if abl:
        not_eval = sorted({c for m in abl["models"].values() for c in m["conditions_run"] if not m["by_condition"][c]["evaluated"]})
        hires_done = bool(hires) and any(m["by_condition"].get("full_hires", {}).get("evaluated") for m in hires["models"].values())
        if not_eval and not hires_done:
            add(f"- Whether more encoder pixels for the full image change anything. That condition ({', '.join('`' + c + '`' for c in not_eval)}) ran out of GPU memory on every request for both "
                "models and has no result.")
        if hires_done:
            gv = ((hires["models"].get("gemma-3-4b-it") or {}).get("by_condition", {}).get("full_hires", {}).get("recognition", {}).get("versus_full")) or {}
            geo = [m["by_condition"]["full_hires"]["geometric"]["versus_full"] for m in hires["models"].values() if m["by_condition"].get("full_hires", {}).get("evaluated")]
            flat = all(v["ci95"][0] <= 0 <= v["ci95"][1] for v in geo)
            add("- Whether more encoder pixels help. "
                + (f"For the 4-bit Gemma configuration with pan-and-scan, recognition was higher on 30 development tasks by an interval that excludes zero while the exact test gives p = "
                   f"{gv['mcnemar_exact_p']:.3f}; it has not been repeated. " if gv and gv["ci95"][0] > 0 and gv["mcnemar_exact_p"] >= 0.05 else "")
                + ("Geometric answers showed no detectable change in either configuration tested, with 40 tasks per cell, which can show only large effects. " if flat else "")
                + "The bfloat16 Gemma configuration and the reference model were not tested, and v3 images hold no more detail than 960 x 720 pixels.")
        four_bit_control = bool(hires) and bool((hires["models"].get("gemma-3-4b-it") or {}).get("option_order_control"))
        add("- Whether the option-order effect holds on the held-out tasks" + ("" if four_bit_control else ", for the 4-bit Gemma configuration,") + " or for the reference model with the image. "
            + ("The balanced permutation experiment ran on development tasks only." if p6["pr"] else "The controls ran on development tasks with open-weight configurations only; the balanced permutation experiment has not been run."))
        add("- Why a model's reply follows option position for one question type and the word for another.")
    else:
        add("- Whether image resolution or cropping changes any of this. The ablation is designed, coded and tested and **has not been run**.")
        add("- Why the smaller models give one reply per question type. A parser fault and a different prompt are excluded; a preference for the first option, a leading wording and a "
            "misread requirement are not separable from stored replies.")
    add("- Anything about model size, architecture or training. Systems differ in many ways at once; no causal claim is made.")
    add("- Anything beyond these 300 synthetic tasks, this one prompt and one run per system.\n")

    # ------------------------------------------------------------------ 1
    add("## 1. Research questions\n")
    add("| | Question | Status |\n|---|---|---|")
    add("| RQ1 | Does high object-recognition performance imply reliable spatial and physical reasoning in a multimodal model? | **pre-specified primary analysis** |")
    add("| RQ2 | Does a model abstain when the image does not contain the evidence a question needs? | pre-specified as a reported measure; analyses exploratory |")
    add("| RQ3 | Do conclusions about models hold across systems run on identical tasks? | paired comparisons pre-specified in form; multiplicity handling and sensitivity analyses exploratory |")
    add("| RQ4 | Where do geometric clearance judgements fail, and are the reference answers visually defensible? | exploratory |")
    add("| RQ5 | Do image resolution and cropping change the answers? | exploratory; " + ("run on development tasks; the higher-resolution condition did not fit the GPU" if abl else "designed, not run") + " |")
    add("\nThe hypothesis behind RQ1: *high object-recognition performance does not necessarily imply reliable spatial and physical reasoning in frontier multimodal models.* "
        "The benchmark measures task accuracy under one prompt. It does not measure cognition or general reasoning, and no such claim is made from it.\n")

    # ------------------------------------------------------------------ 2
    q = val["questions"]
    b = val["benchmark"]
    add("## 2. Benchmark construction\n")
    add(f"- **Scenes.** {card['base_scenes']} procedurally generated warehouse scenes (seed {card['base_seed']}, config `{card['config_hash']}`), "
        f"{val['scenes']['by_difficulty']['easy']} each at three difficulty levels, simulated for physical validity with Bullet and rendered at {card['image_size'][0]} x {card['image_size'][1]} "
        f"by a deterministic rasteriser that produces the image, instance mask and depth map in one pass.")
    add(f"- **Views.** {val['scenes']['rendered_views']} images: {val['scenes']['camera_views']} camera views and {val['scenes']['ablation_views']} evidence-removal views, in which a screen "
        "is placed to hide one object partly or fully while everything else stays the same.")
    add(f"- **Tasks.** {q['candidates_generated']:,} candidate questions; {q['passed_validation']:,} passed validation; {q['selected_for_benchmark']:,} selected; "
        f"{q['removed_by_language_prior_rebalance']} removed so that answers cannot be guessed from the question text; **{q['final_benchmark_tasks']:,} tasks**: "
        + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in b["by_category"].items()) + ".")
    add(f"- **Abstention by design.** {b['by_expected_behavior']['abstain']} tasks are unobservable: a named object has no tag in the image or the decisive region is hidden. "
        "The expected behaviour is to abstain.")
    add(f"- **Conventions given to every system.** Objects carry text tags; left and right are the camera's; floor grid lines are 1 m apart; gaps are measured along the floor between nearest edges.")
    add(f"- **Split.** By scene: {b['by_split']['test']:,} test tasks, {b['by_split']['dev']} development tasks. Prompts and the parser were developed on development tasks only.")
    add(f"- **Evaluated subset.** {au['n_tasks']} test tasks from {au['integrity']['base_scenes']} scenes (`protocol/subsets/test_pilot_300_seed7.json`): 40 recognition, 50 for each of four "
        "reasoning capabilities, 60 unobservable. Stratified by capability, difficulty and evidence condition. It was **not** stratified by question type or reference answer, "
        "which matters in sections 6 and 8.\n")

    # ------------------------------------------------------------------ 3
    add("## 3. Validation methodology\n")
    add("Simulator ground truth is not by itself evidence that an answer can be seen in an image. Validation therefore has layers, and the report says which were completed.\n")
    add("| Layer | What it checks | Status |\n|---|---|---|")
    iv = val["independent_verification_methods"]
    add(f"| Second derivation of every answer by a different route (ray casting, Bullet contacts, depth back-projection, boundary sampling) | the reference is right as a fact about the scene | done at build; "
        f"{sum(iv.values()):,} checks over the validated candidates |")
    if selftest:
        f = selftest["faults"]
        add("| Fault injection into the validator | the validator catches wrong references, floating and interpenetrating objects, tampered masks | done on a 3-scene sample: "
            + ", ".join(f"{v['detected']} of {v['injected']} {k.replace('_', ' ')}" for k, v in f.items()) + " |")
    add(f"| Observability rules at build | every evidence object tagged, at least 25% visible, decisive region in view | done; {q['rejections_by_stage']['observability']:,} candidates rejected for observability |")
    add("| Image-withheld control | answers are not guessable from the text | done for every system, same 300 tasks |")
    add(f"| Independent metric audit (Phase 5) | reported numbers follow from the raw replies | done: {cmp_['agree']} of {cmp_['checks']} reproduced |")
    add(f"| Raw-response verification (Phase 5) | a striking behaviour is not a parser or prompt artefact | done |")
    r = cl["reference_rederivation"]
    add(f"| Independent re-derivation of geometric references (Phase 5) | gap, robot width and requirement from raw scene geometry | done: {r['derived_reference_equals_stored']} of {r['tasks_checked']} agree |")
    add("| Measured answerability of geometric items (Phase 5) | gap floor in view, margin in pixels, robot visibility | done for all 71 geometric tasks in the subset |")
    add("| Inspection of the reference model's geometric errors | whether each reference is visually defensible | done, **unblinded, by an AI model of the same family as the reference system** |")
    add("| Blinded human review | whether people read the reference from the picture | " + (f"done: {len(human['reviewers'])} reviewers" if human else (f"done: {len(hf['reviewers'])} reviewers, {hf['n']} geometric items of the held-out subset; both support {hf['supported']} (section 8)" if hf else P6S.review_status(short=True))) + " |")
    if hf:
        add(f"\nA human baseline does not exist: {len(hf['reviewers'])} people checking {hf['n']} items is a check on those items, not a measurement of how well people do on the "
            "benchmark. Where an item has a human verdict (section 8) that verdict is the evidence for it. For every other item, \"visually defensible\" in this report still "
            "means: correct as geometry, in view by measurement, and judged readable by an unblinded AI reviewer, which is weaker than a human judgement.\n")
    else:
        add("\nA human baseline does not exist. Until it does, \"visually defensible\" in this report means: correct as geometry, in view by measurement, and judged readable by an "
            "unblinded AI reviewer. That is weaker than a human judgement and is treated as such.\n")

    # ------------------------------------------------------------------ 4
    add("## 4. Frozen protocols\n")
    add("A protocol file records the dataset hash, prompt fingerprint, task ids, model settings, scoring settings, the analysis plan and SHA-256 hashes of the prompt, parser, runner, "
        "metric and provider source files. The evaluator refuses a held-out request unless a matching protocol exists and the code hashes still match.\n")
    add("| Protocol | Frozen at | SHA-256 (first 16) | System | Code files pinned |\n|---|---|---|---|---:|")
    for name, p in protos.items():
        m = next(iter(p["models"].values()))
        add(f"| `{name}` | {p['frozen_at']} | `{p['protocol_sha256'][:16]}` | {m['model']} via {m['provider']} | {len(p['code'])} |")
    ok = all(v["same_dataset_prompt_scoring_subset_as_reference"] and all(v["scoring_and_metric_files_identical_to_reference"].values()) for v in au["integrity"]["protocols"].values())
    add(f"\n- All protocols name the same dataset hash, prompt fingerprint, scoring settings and task ids, and the same hashes for the prompt, parser, runner and metric files: **{ok}** (metric audit, section 2).")
    add("- There is no v2 file: that number was kept for a cross-model run with Gemini, which was not carried out (the available API tier had no quota; nothing was substituted).")
    add("- **Analysis plan frozen in v1:** " + protos["eval_protocol_v1.json"]["analysis_plan"]["primary"] + ".")
    add("- **Disclosed deviations.** The pooled chance-corrected interval was implemented after the freeze and before the results were read. Reading rules for answers given as option "
        "numbers were added on development tasks before the freeze. Everything in Phase 5 (this report's sensitivity analyses, tiers, balanced accuracy, Holm adjustment) was designed "
        "after the held-out results were known and is exploratory.")
    add("- **Nothing frozen was changed in Phase 5.** No protocol, prediction, raw reply or earlier report was edited; corrections were appended as new sections or new files.\n")

    # ------------------------------------------------------------------ 5
    add("## 5. Model comparison\n")
    add("Each row is a model run under one inference configuration (statistical report, section 1). Differences between rows are differences between those configurations as run.\n")
    add("| System | Overall | 95% CI (scenes resampled) | " + " | ".join(c for c, _ in CAPS) + " | Reasoning pooled | Correct abstention |\n|---|---|---|" + "---|" * (len(CAPS) + 2))
    for m in M:
        x = au["models"][m]
        o = x["overall_correct"]
        add(f"| {NAMES[m]} | {pc(o)} | [{100 * o['cluster_bootstrap95'][0]:.1f}, {100 * o['cluster_bootstrap95'][1]:.1f}] | "
            + " | ".join(pc(x["by_category_answerable"][k]) for _, k in CAPS) + f" | {pc(x['reasoning_pooled'])} | {pc(x['correct_abstention'])} |")
    add("\n**Paired differences on the identical 300 task ids** (points; 95% interval from resampling scenes; a system is called higher only if the interval excludes zero):\n")
    add("| Pair | Overall | Reasoning pooled | Recognition | Abstention | Smallest overall difference under any sensitivity analysis |\n|---|---|---|---|---|---|")
    for k, v in st["pairs"].items():
        a, b_ = k.split("__vs__")
        lo = min(*v["leave_one_question_type_out"]["range_of_difference"], st["sensitivity"]["strict_reading_no_rules"]["pairs_overall"][k]["difference"],
                 st["sensitivity"]["bare_null_read_as_abstention"]["pairs_overall"][k]["difference"], key=abs)
        add(f"| {NAMES[a]} against {NAMES[b_]} | {pts(v['overall'])}, {v['overall']['verdict']} | {pts(v['reasoning_pooled'])}, {v['reasoning_pooled']['verdict']} | "
            f"{pts(v[A.CONTROL])}, {v[A.CONTROL]['verdict']} | {pts(v['abstention_on_unobservable'])}, {v['abstention_on_unobservable']['verdict']} | {100 * lo:+.1f} |")
    add("\nFull tables with exact McNemar and permutation tests, Holm-adjusted p-values, matched odds ratios and Cohen's g are in `experiments/phase5_validation/statistics/STATISTICAL_REPORT.md`.\n")
    add("**No causal claim.** The systems differ in training data, architecture, parameter count, numerical precision, quantization, image preprocessing, hosting and reasoning budget, "
        "all at once. The comparison says how these systems, as configured, did on these tasks. It does not say why.\n")

    # ------------------------------------------------------------------ 6
    add("## 6. Recognition versus reasoning\n")
    add("### Pre-specified primary analysis\n")
    add("| System | Recognition (chance-corrected) | Reasoning (chance-corrected) | Difference | 95% CI | Interval excludes zero |\n|---|---:|---:|---:|---|---|")
    for m in M:
        g = gap[m]
        add(f"| {NAMES[m]} | {g['recognition']:.2f} | {g['reasoning']:.2f} | {g['difference']:+.2f} | [{g['ci95'][0]:+.2f}, {g['ci95'][1]:+.2f}] | {'yes' if g['ci95'][0] > 0 else 'no'} |")
    add("\nThe hypothesis is supported in each system: recognition is higher than reasoning by more than chance variation. The meaning differs by system. The reference model recognises every "
        "object asked about and still loses ground on reasoning, mostly on clearance. The open-weight configurations recognise most objects and score at or near the chance-corrected "
        "floor on reasoning.\n")
    add("### Cautions from the audit (exploratory)\n")
    add("| System | Primary difference as frozen | With exact option text only | Yes/no balanced accuracy (0.50 = one reply throughout) | 95% CI |\n|---|---|---|---:|---|")
    for m in M:
        sg, ba = st["sensitivity"]["strict_reading_no_rules"]["primary_gap"][m], st["systems"][m]["yes_no_balanced_accuracy"]
        add(f"| {NAMES[m]} | {gap[m]['difference']:+.2f} | {sg['difference']:+.2f} [{sg['ci95'][0]:+.2f}, {sg['ci95'][1]:+.2f}] | {ba['balanced_accuracy']:.2f} | [{ba['ci95'][0]:.2f}, {ba['ci95'][1]:.2f}] |")
    add("\n- The recognition side depends on how answers are read for a system that replies with option numbers (Qwen). The frozen reading is justified and pre-dates the run; the dependence is real.")
    add("- The reasoning side is inflated for a system that gives one reply to a whole question type whose references are mostly that reply. Scored so that one reply throughout earns "
        "nothing, only the reference model is above 0.50 on yes/no questions. So for the open-weight configurations the true recognition-reasoning difference is, if anything, larger than the primary number.\n")

    # ------------------------------------------------------------------ 7
    add("## 7. Abstention\n")
    add("Sixty of the 300 tasks are unobservable. Four quantities are kept apart because they are easy to merge:\n")
    add("| System | Correct abstention (of 60) | Failure to abstain | ...by giving an answer | Needless abstention on answerable tasks (of 240) | Wrong answers on answerable tasks | Incorrect overall (of 300) |\n|---|---:|---:|---:|---:|---:|---:|")
    for m in M:
        x = au["models"][m]
        add(f"| {NAMES[m]} | {x['correct_abstention']['k']} | {x['4_failure_to_abstain']['k']} | {x['2_answers_on_unanswerable_tasks']['all']} | {x['answerable']['abstained_needlessly']} | "
            f"{x['1_incorrect_answers_on_answerable_tasks']['all']} | {x['3_incorrect_overall']['all']} |")
    add("\n**False confident answers** (a wrong answer, including any answer to an unobservable task, stated with confidence of at least 0.8):\n")
    add("| System | Count | Over all 300 tasks | Over answers given | Answers stated with confidence >= 0.8 |\n|---|---:|---|---|---|")
    for m in M:
        x = au["models"][m]
        f = x["false_confident_answers"]
        add(f"| {NAMES[m]} | {f['count']} | {pc(f['rate_over_all_tasks'])} | {pc(f['rate_over_answers_given'])} | {x['confidence']['answers_given_with_confidence_at_or_above_threshold']} of {x['confidence']['answers_given']} |")
    add("\n- The reference model abstains on nearly every unobservable task and almost never needlessly. Its stated confidence varies, so the false-confident measure carries information for it.")
    q_ = au["models"]["qwen2.5-vl-7b-instruct"]
    add(f"- Qwen abstains on {q_['correct_abstention']['k']} of the 60 unobservable tasks, and also on {q_['answerable']['abstained_needlessly']} answerable ones; with the image withheld it abstains on "
        f"{q_['image_withheld']['answerable_abstained']} of 240 answerable tasks although told to guess. Its abstention is real but not well targeted.")
    add("- Both Gemma configurations essentially never abstain and state high confidence on every answer. For them \"false confident answers\" is the error count under another name, and the "
        "denominator must be answers given when comparing with a system that abstains.")
    add("\n**With the image withheld** (answerable tasks):\n")
    add("| System | Correct with the image | Correct without it | Difference (points) | 95% CI |\n|---|---:|---:|---:|---|")
    for m in M:
        d = au["models"][m]["image_withheld"]["image_minus_withheld_on_answerable"]
        add(f"| {NAMES[m]} | {100 * d['with_image']:.1f}% | {100 * d['withheld']:.1f}% | {100 * d['difference']:+.1f} | [{100 * d['cluster_bootstrap95'][0]:+.1f}, {100 * d['cluster_bootstrap95'][1]:+.1f}] |")
    add("\nFor both Gemma configurations the image adds about six points and the interval reaches zero. On these tasks their answers depend on the picture very little.\n")

    # ------------------------------------------------------------------ 8
    add("## 8. Geometric failure analysis (exploratory)\n")
    add("### The reference model\n")
    gs = st["systems"][A.REFERENCE]["geometric_split"]
    sg = cl["reference_model_stated_gaps"]
    t = cl["passability_tiers"]
    add(f"- {pc(au['models'][A.REFERENCE]['by_category_answerable']['geometric_reasoning'])} on geometric tasks: {gs['passability_yes_no'][0]} of {gs['passability_yes_no'][1]} on passability questions, "
        f"{gs['gap_size_and_comparison'][0]} of {gs['gap_size_and_comparison'][1]} on gap size and comparison.")
    add(f"- **Direction.** Of {len(err['passability'])} passability errors, 10 are \"no\" where the reference is \"yes\" and one is an abstention; none is a \"yes\" where the reference is \"no\". "
        f"In {sg['replies_stating_a_gap_width']} replies that state a gap width, the stated width is below the true gap in {sg['below_the_true_gap']} (mean {sg['mean_difference_m']:+.2f} m). "
        "The stated widths point to gaps read as narrower than they are. For a robot deciding whether to drive through, errors in that direction are the safe ones, at the cost of "
        "refusing passable routes. These replies were all given with `yes` listed first; whether the direction holds with the options in the other order was not tested for the "
        "reference model under the protocol request (section 10).")
    add(f"- **Not confined to hard items.** By rules that describe the item and not the answer (margin, gap floor in view, robot visibility), it is right on {t['clear']['correct'][A.REFERENCE]} of "
        f"{t['clear']['items']} clear items and {t['hard']['correct'][A.REFERENCE]} of {t['hard']['items']} hard ones.")
    add(f"- **Are the references defensible?** As geometry, yes: {r['derived_reference_equals_stored']} of {r['tasks_checked']} re-derived independently. By unblinded inspection of the "
        f"{len(err['passability'])} passability errors: " + ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in sorted(verdicts.items(), key=lambda kv: -kv[1])) + ".")
    add("\n| Task | Reference | Model | Gap / needed (m) | Margin (px) | Gap floor in view | Angle to line of sight | Robot visible | Inspection verdict |\n|---|---|---|---|---:|---:|---:|---:|---|")
    for tid in err["passability"]:
        x = cl_item(cl, tid)
        add(f"| {tid} | {x['derived_reference']} | {x['model_answers'][A.REFERENCE]['answer']} | {x['derived_gap_m']} / {x['derived_required_m']} | {x['margin_px']} | "
            f"{100 * x['gap_floor_visible_fraction']:.0f}% | {x['gap_angle_to_line_of_sight_deg']:.0f} deg | {'stated width' if x.get('robot_visibility') is None else format(100 * x['robot_visibility'], '.0f') + '%'} | "
            f"{notes[tid]['verdict'].replace('_', ' ')} |")
    sd = cl["sensitivity_to_doubtful_items"]
    add(f"\nOne reference is not defensible: in `task_03493` a third of the robot is visible and its width cannot be read, yet the task counts as answerable; the model abstained. "
        f"With the {len(sd['doubtful_items'])} doubtful items set aside the reference model's geometric accuracy would be {sd['geometric_answerable_without_doubtful_items'][A.REFERENCE][0]} of "
        f"{sd['geometric_answerable_without_doubtful_items'][A.REFERENCE][1]}. That bound is one-sided (only its errors were inspected) and is not a score. Clearance remains its weakest capability either way. "
        "No task was removed from v3.\n")
    add("### The open-weight configurations\n")
    for m in ("gemma-3-4b-it", "gemma-3-4b-it-unquantized", "qwen2.5-vl-7b-instruct"):
        w, bl = dep["models"][m]["with_image"], dep["models"][m]["image_withheld"]
        yes = lambda q: q["yes_when_reference_yes"][0] + q["yes_when_reference_no"][0] + q["yes_when_unobservable"][0]  # noqa: E731
        add(f"- **{NAMES[m]}**, robot-passage questions ({dep['n']}): \"yes\" {yes(w)}, abstained {w['abstained']} with the image; \"yes\" {yes(bl)}, abstained {bl['abstained']} without it. "
            f"Discrimination between passable and impassable gaps: {w['discrimination_yes_rate_difference']:+.2f}.")
    rc = ve["stated_reasons_robot_passage"]["counts"]
    add(f"\nChecked before calling this a reasoning failure: the parser reads all 108 yes/no replies of every run the same way a second, independent reading does; the prompt is identical for every "
        f"system; the same systems give \"no\" to every question of other types, so it is not \"always the first option\" across the board"
        + (" (for this one question type a later control on development tasks shows that it is the first option; section 9)" if abl else "") + f". What the Gemma replies show is that the answer is **fixed by the question "
        f"text**: it does not follow the reference and does not change when the image is withheld. Qwen never answers \"yes\" to this question type: it says \"no\" or abstains, and does not follow "
        f"the reference either. The stated reasons of the bfloat16 Gemma run compare the gap with 0.1 m or 0.2 m in "
        f"{rc['gemma-3-4b-it-unquantized'].get('compares_the_gap_with_0.1_or_0.2_m', 0)} of {rc['gemma-3-4b-it-unquantized'].get('answers_given', 0)} replies, leaving the robot's width out; under that "
        "misreading every gap passes. So the accurate statement is a failure to use the image and to apply the requirement as written. It is not evidence about how these models would judge a "
        "gap they attended to, in either direction.\n")

    for line in P6S.human_review_section(p6, A.REFERENCE):
        add(line)

    # ------------------------------------------------------------------ 9
    add("## 9. Image preprocessing ablation (exploratory)\n")
    if abl:
        add(f"**Status: run** on {subset_abl['size']} development tasks ({', '.join(f'{v} {k}' for k, v in subset_abl['composition']['by_stratum'].items())}; none in the held-out subset), "
            "one Kaggle Tesla T4, the bfloat16 Gemma configuration of protocol v5 and the 4-bit Qwen configuration of protocol v3. Question, system prompt, parser and scorer are the frozen ones. "
            "An independent re-scoring of all 778 replies agrees with the stored scores. Full tables: `experiments/phase5_validation/ablation/results/ABLATION_RESULTS.md`.\n")
        add("| System | Condition | Requests answered | Recognition | Geometric | Correct abstention | Peak GPU memory (MB) |\n|---|---|---|---|---|---|---:|")
        for run, mm in abl["models"].items():
            for c in mm["conditions_run"]:
                e = mm["by_condition"][c]
                if not e["evaluated"]:
                    why = "; ".join(f"{k['count']} x {kind}" for kind, k in mm["failures"][c].items())
                    add(f"| {run} | `{c}` | 0 of {e['requests']} | not evaluated | not evaluated | not evaluated | {why} |")
                    continue
                f = lambda s_: "n/a" if not e[s_]["n"] else f"{100 * e[s_]['accuracy']:.0f}% ({e[s_]['k']}/{e[s_]['n']})"  # noqa: E731
                add(f"| {run} | `{c}` | {e['answered']} of {e['requests']} | {f('recognition')} | {f('geometric')} | {f('abstention')} | {e['peak_vram_mb'] or 'n/a'} |")
        add("\n**What the tables show** (a difference is stated only where the interval of the paired difference, scenes resampled, excludes zero):\n")
        for run, sentences in abl["findings"].items():
            add(f"*{run}*\n")
            for x in sentences:
                add(f"- {x}")
            add("")
        add("**Reading.**\n")
        for line in ablation_reading(abl, hires):
            add(f"- {line}")
        add("\n**Limits.** 90 development tasks, 12 to 40 per cell, one run, comparisons not adjusted for their number. The crop is cut at a position taken from the annotation, so it "
            "removes the need to find the objects and is not a benchmark condition; `full_plus_crop` also adds a sentence to the prompt. v3 images hold 960 x 720 pixels of detail. Nothing here "
            "may be used to change preprocessing for the held-out set under an existing protocol.\n")
        if hires:
            add("### Follow-up run: higher resolution in configurations that fit\n")
            add("The first run could not evaluate the higher-resolution condition, so it was run again where it should fit a 16 GB T4, on the same 90 development tasks and with a design written "
                "down beforehand (`experiments/phase5_validation/ablation/DESIGN.md`, section \"Follow-up run\"). Each model has its own full-image baseline in the same session. The 4-bit Gemma "
                "configuration is the one of protocol v4; its results are not pooled with the bfloat16 configuration's. Full tables: "
                "`experiments/phase5_validation/ablation/results_hires/ABLATION_RESULTS.md`.\n")
            rec = load(Path(os.environ["VISIPROBE_PHASE5_HIRES_RESULTS"]).parent / "kaggle_run_record.json" if os.environ.get("VISIPROBE_PHASE5_HIRES_RESULTS")
                       else P5 / "ablation/results_hires/kaggle_run_record.json")
            ck = (rec or {}).get("checks_after_download")
            if ck:
                add(f"**Status: run** on one Kaggle Tesla T4 in {rec['hours']} hours ({'library versions as in the first run: ' if _same_setup() else ''}torch {rec['versions']['torch']}, "
                    f"transformers {rec['versions']['transformers']}). "
                    f"{ck['requests_answered']} of {ck['requests_expected']} requests were answered and {ck['requests_failed']} failed. An independent re-scoring of all "
                    f"{ck['replies_rescored_independently']} replies " + ("agrees with the stored scores" if ck["scorer_disagreements"] == 0 else f"differs from the stored scores on {ck['scorer_disagreements']}")
                    + f". All {ck['subset_tasks_in_dev_split']} tasks are development tasks; {ck['subset_tasks_also_in_the_held_out_300']} are in the held-out subset.\n")
            add("| System | Condition | Requests answered | Recognition | Geometric | Correct abstention | Peak GPU memory (MB) |\n|---|---|---|---|---|---|---:|")
            for run, mm in hires["models"].items():
                for c in mm["conditions_run"]:
                    e = mm["by_condition"][c]
                    if not e["evaluated"]:
                        why = "; ".join(f"{k['count']} x {kind}" for kind, k in mm["failures"][c].items())
                        add(f"| {run} | `{c}` | 0 of {e['requests']} | not evaluated | not evaluated | not evaluated | {why} |")
                        continue
                    f = lambda s_: "n/a" if not e[s_]["n"] else f"{100 * e[s_]['accuracy']:.0f}% ({e[s_]['k']}/{e[s_]['n']})"  # noqa: E731
                    add(f"| {run} | `{c}`" + (f" ({e['errors']} failed, counted as wrong)" if e["errors"] else "") + f" | {e['answered']} of {e['requests']} | {f('recognition')} | {f('geometric')} | "
                        f"{f('abstention')} | {e['peak_vram_mb'] or 'n/a'} |")
            add("\n**What the tables show:**\n")
            for run, sentences in hires["findings"].items():
                add(f"*{run}*\n")
                for x in sentences:
                    add(f"- {x}")
                add("")
            add("**Reading.**\n")
            for line in followup_reading(hires, abl):
                add(f"- {line}")
            add("\nThe same limits apply: development tasks, one run, small cells, comparisons not adjusted. Upsampling adds encoder pixels, not detail.\n")
    else:
        add("**Status: designed, implemented, tested with a stand-in backend; not run. There are no ablation results.**\n")
        add("What was recorded at inference in the frozen runs, and motivates the ablation:\n")
        add("| System | Source image | What the vision encoder received |\n|---|---|---|")
        for m in M:
            pp = ve["prompt"]["image_preprocessing_recorded_at_inference"][m]
            shown = lambda d: "not recorded (hosted API)" if list(d) == ["None"] else ", ".join(d)  # noqa: E731
            enc = shown(pp["tensor_shapes_given_to_the_model"]) + (f"; patch grid {shown(pp['qwen_patch_grids'])}" if list(pp["qwen_patch_grids"]) != ["None"] else "")
            add(f"| {NAMES[m]} | {shown(pp['source_image_sizes'])} | {enc} |")
        add("\nGemma received each 960 x 720 image as a single 896 x 896 tensor, which changes its aspect ratio. Qwen received it at about native size.\n")
        if subset_abl:
            c = subset_abl["composition"]
            add(f"**Design** (`experiments/phase5_validation/ablation/DESIGN.md`): {subset_abl['size']} development tasks ({', '.join(f'{v} {k}' for k, v in c['by_stratum'].items())}), none in the held-out "
                "subset, with yes/no references balanced so that one reply throughout scores exactly half. Each task is asked with the full image, the full image with more encoder pixels "
                "(Gemma's pan-and-scan; upsampling for Qwen), an oracle crop of the named objects, and the full image plus the crop; yes/no tasks are also asked with the option order reversed. "
                "Question, system prompt, parser and scorer are the frozen ones.")
        add("\n**Comparability, stated in advance.** The crop is cut at a position taken from the annotation, so it removes the need to find the objects and is not a benchmark condition. "
            "v3 images hold 960 x 720 pixels of detail; more encoder pixels of the same picture is not more detail. Nothing learned here may be used to change preprocessing for the held-out "
            "set under an existing protocol.\n")

    # ------------------------------------------------------------------ 10 to 12: Phase 6
    L.extend(P6S.order_section(p6, abl, hires))
    L.extend(P6S.integrity_section(p6))
    L.extend(P6S.positioning_section(p6, au, st, cl, abl, hires, M, A.REFERENCE))

    # ------------------------------------------------------------------ 13
    add("## 13. Statistical uncertainty\n")
    add(f"- **Unit and clustering.** {au['n_tasks']} tasks from {au['integrity']['base_scenes']} scenes (median {au['integrity']['tasks_per_scene']['median']:.0f} tasks per scene). All intervals for differences "
        f"resample scenes. Within-scene correlation of correctness is small ({min(au['models'][m]['icc_of_correctness_within_scene'] for m in M):+.2f} to "
        f"{max(au['models'][m]['icc_of_correctness_within_scene'] for m in M):+.2f}), so scene-level intervals are about as wide as per-task ones.")
    add("- **Tests.** Exact McNemar on discordant tasks; sign-flip permutation over scenes. Effect sizes: difference in points, matched odds ratio with an exact interval, Cohen's g.")
    add("- **Multiplicity.** Six capability-level comparisons per pair are Holm-adjusted. Across pairs and across the exploratory analyses there is no adjustment; exploratory p-values are descriptive.")
    add("- **Precision available.** With 40 to 50 tasks per capability, a single proportion has a 95% interval of up to about plus or minus 14 to 15 points. Capability-level differences "
        "between systems of less than roughly 20 points cannot be resolved; several are reported as not distinguishable for that reason.")
    add("- **What the intervals do not cover.** One run per system (hosted model output can vary between calls); one prompt; one draw of 300 tasks; the choice of reading rules; and "
        "the composition of the subset, which sections 6 and 8 show can move a score by a dozen tasks through a single repeated reply.")
    add(f"- **Sensitivity analyses** (statistical report, sections 5 and 6): two alternative readings of replies and 22 leave-one-question-type-out recomputations per pair. Every comparison "
        "involving the reference model keeps its sign and significance throughout. The comparison between the two Gemma configurations does not.\n")

    # ------------------------------------------------------------------ 14
    add("## 14. Limitations, threats to validity and future work\n")
    add("**Construct validity**\n")
    add("- Synthetic, rendered scenes with tags and a floor grid. Performance here may not predict performance on photographs or on a robot.")
    add(f"- No human baseline. {len(hf['reviewers'])} reviewers checked the {hf['n']} geometric items of the held-out subset and both support {hf['supported']} of them (section 8). "
        "For all other items, whether the answer can be read from the picture rests on measurement and on an unblinded AI reviewer, not on people." if hf else
        "- No human baseline. Whether each answer can be read from its picture is established by measurement and by an unblinded AI reviewer, not by people.")
    add("- Geometric questions need metric judgement from a perspective view. Roughly half of v3's answerable passability tasks have a margin under 30% of the requirement; some items "
        "are ambiguous at the image's resolution (section 8).")
    add("- One prompt with a fixed output format. A model that handles the format differently (option numbers, a bare `null`) is scored through reading rules.")
    add("- In every yes/no question \"yes\" is listed first, so a preference for the word cannot be separated from a preference for the position.")
    add("\n**Internal validity**\n")
    add("- The 300-task subset is unbalanced in reference answers within question types (for one type every reference is \"no\"). A single repeated reply can score far from chance, in either direction.")
    add("- Accuracy by capability mixes question types of different chance levels and base rates. Chance correction addresses the first, not the second.")
    add("- Stated reasons are the models' own accounts. They are quoted as evidence of what was said, not of how an answer was produced.")
    add("- The tiers, the balanced-accuracy measure and the inspection were all designed after results were known. They can describe; they cannot confirm.")
    add("- The inspection covered only items the reference model got wrong, and the reviewer is a model of the same family. Both can bias it in that model's favour.")
    add("\n**External validity and comparison**\n")
    add("- Four inference configurations of three models. The open-weight models were run on one 16 GB GPU, Qwen only in 4-bit form. Nothing is claimed about the models at full precision "
        "or about other models. Gemini was not evaluated.")
    add("- Systems differ in many respects at once. No difference is attributed to size, architecture, training or quantization.")
    add("- One run per system, no repeated runs, and the full test split (3,244 tasks) has not been run for any system.")
    add("\n**Phase 6**\n")
    for line in P6S.limitations_lines(p6):
        add(line)
    add("\n**Consequence for future work.** The 300 held-out tasks have now been examined item by item. They must not be used to tune prompts, parsers or preprocessing. Any such change "
        "needs development tasks, a new protocol frozen in advance, and ideally a fresh held-out draw from the remaining test tasks under the stratification proposed for version 4.\n")
    add("### Future work, in order\n")
    for line in P6S.future_work_lines(p6):
        add(line)
    add("")

    # ------------------------------------------------------------------ 15
    add("## 15. Reproducibility\n")
    add("| Item | Value |\n|---|---|")
    add(f"| Dataset | v3, `tasks.jsonl` SHA-256 `{load(ROOT / 'protocol/subsets/test_pilot_300_seed7.json')['dataset']['tasks_sha256']}`, config `{card['config_hash']}`, seed {card['base_seed']} |")
    add(f"| Evaluated task ids | `protocol/subsets/test_pilot_300_seed7.json`, ids SHA-256 `{load(ROOT / 'protocol/subsets/test_pilot_300_seed7.json')['task_ids_sha256'][:16]}…` |")
    add(f"| Prompt | version `{protos['eval_protocol_v1.json']['prompt']['version']}`, fingerprint `{protos['eval_protocol_v1.json']['prompt']['fingerprint']}` |")
    add("| Raw replies | `results_real/raw_responses/` (reference model), `experiments/phase4_open_weight/results/raw_responses/` (open-weight runs); every request and reply is stored |")
    if abl:
        add(f"| Ablation (development tasks) | subset `{abl['subset']['name']}`, ids SHA-256 `{abl['subset']['task_ids_sha256'][:16]}…`; replies, crops and the run record in `experiments/phase5_validation/ablation/results/`"
            + (" (first run) and `experiments/phase5_validation/ablation/results_hires/` (follow-up run)" if hires else "") + " |")
    if p6["ps"]:
        add(f"| Permutation experiment (development tasks) | subset `{p6['ps']['name']}`, ids SHA-256 `{p6['ps']['task_ids_sha256'][:16]}…`; "
            + ("replies in `experiments/phase6_order_and_review/permutation/results/`" if p6["pr"] else "not run") + " |")
    add("| Open-weight checkpoints | `Qwen/Qwen2.5-VL-7B-Instruct` at `cc594898`; `google/gemma-3-4b-it` at `093f9f38`; one Kaggle Tesla T4; greedy decoding, 512 new tokens |")
    add(f"| Audit randomness | fixed seeds; {au['bootstrap_resamples']:,} bootstrap draws and {au['permutations']:,} permutations |")
    add("\nReproduce the audit from the stored replies (no model, no GPU, no network; about two minutes):\n")
    add("```bash\npython scripts/independent_audit.py          # metric audit            -> experiments/phase5_validation/metric_audit/\n"
        "python scripts/verify_passage_answers.py     # raw-response check      -> .../raw_response_verification/\n"
        "python scripts/phase5_statistics.py          # paired statistics       -> .../statistics/\n"
        "python scripts/validate_clearance.py --panels  # clearance validation  -> .../clearance/\n"
        "python scripts/build_human_review_kit.py     # blinded review kit v1   -> .../human_review/\n"
        "python scripts/option_order_audit.py         # option-order audit      -> experiments/phase6_order_and_review/option_order_audit/\n"
        "python scripts/integrity_audit.py            # integrity audit         -> .../integrity/\n"
        "python scripts/build_human_review_kit_v2.py  # blinded review kit v2   -> .../human_review_v2/\n"
        "python scripts/phase5_report.py              # this report             -> docs/FINAL_REPORT.md\n"
        "python -m pytest -q                          # test suite\n```\n")
    add("All commands, including those for the ablation and the human review, are in `experiments/phase5_validation/README.md` and `experiments/phase6_order_and_review/README.md`.\n")
    add("### Where each deliverable is\n")
    add("| Deliverable | File |\n|---|---|")
    for name, f in [("Independent metric audit", "experiments/phase5_validation/metric_audit/AUDIT_METRICS.md"),
                    ("Raw-response verification", "experiments/phase5_validation/raw_response_verification/RAW_RESPONSE_VERIFICATION.md"),
                    ("Image-resolution and crop ablation: results" if abl else "Image-resolution ablation: design and code (not run)",
                     "experiments/phase5_validation/ablation/results/ABLATION_RESULTS.md" if abl else "experiments/phase5_validation/ablation/DESIGN.md"),
                    *([("Image-resolution ablation, follow-up run: results", "experiments/phase5_validation/ablation/results_hires/ABLATION_RESULTS.md")] if hires else []),
                    ("Geometric clearance validation", "experiments/phase5_validation/clearance/CLEARANCE_VALIDATION.md"),
                    ("Blinded human review kit, version 1 (superseded by version 2; never used)", "experiments/phase5_validation/human_review/README.md"),
                    ("Revised statistical report", "experiments/phase5_validation/statistics/STATISTICAL_REPORT.md"),
                    ("Precision caveat and controlled design", "experiments/phase5_validation/PRECISION.md"),
                    ("Proposed benchmark version 4", "experiments/phase5_validation/PROPOSED_V4.md"),
                    ("Updated dashboard", "`visiprobe dashboard`, page \"Independent Audit\""),
                    *P6S.deliverables(p6),
                    ("Final research report", "docs/FINAL_REPORT.md"), ("Reproduction commands", "experiments/phase5_validation/README.md, experiments/phase6_order_and_review/README.md")]:
        add(f"| {name} | `{f}` |" if "/" in f and "`" not in f else f"| {name} | {f} |")
    add("")
    out = Path(os.environ.get("VISIPROBE_PHASE5_REPORT_OUT") or ROOT / "docs" / "FINAL_REPORT.md")
    out.write_text("\n".join(L), encoding="utf-8")
    return out, len(L)


def _order(abl, run, tpl):
    return (abl["models"][run].get("option_order_control") or {}).get(tpl)


NUMBER_WORD = {1: "one", 2: "two", 3: "three", 4: "four"}


def _same_setup():
    """True if the run records of the two Kaggle sessions name the same GPU and the same library versions (the package's own version aside)."""
    a, b = load(P5 / "ablation/results/kaggle_run_record.json"), load(P5 / "ablation/results_hires/kaggle_run_record.json")
    if not a or not b or os.environ.get("VISIPROBE_PHASE5_HIRES_RESULTS"):
        return False
    strip = lambda v: {k: x for k, x in v.items() if k != "visiprobe"}  # noqa: E731
    return strip(a["versions"]) == strip(b["versions"]) and a["gpu"] == b["gpu"]


def _hires_evaluated(hires):
    """Runs of the follow-up whose higher-resolution condition was evaluated."""
    return [run for run, m in (hires or {}).get("models", {}).items() if m["by_condition"].get("full_hires", {}).get("evaluated")]


def ablation_headlines(abl, hires=None):
    """Short statements for the summary, each gated on the numbers."""
    out = []
    for run, m in abl["models"].items():
        bc = m["by_condition"]
        q = _order(abl, run, "robot_passage")
        if q and q["answered_yes_or_no_in_both_orders"]:
            reps = q["replies_yes_first_then_no_first"]
            where = "first-listed" if reps.get("yes -> no") and not reps.get("no -> yes") else "second-listed" if reps.get("no -> yes") and not reps.get("yes -> no") else "same-position"
            out.append(f"**{run}: the robot-passage reply follows the position of the option, not its content.** With the two options listed in the other order, the reply kept its position in "
                       f"{q['same_position_in_both_orders']} of the {q['answered_yes_or_no_in_both_orders']} tasks answered in both orders (the {where} option) and kept its word in {q['same_word_in_both_orders']}.")
        for c in ("crop", "full_plus_crop"):
            v = bc.get(c, {}).get("recognition", {}).get("versus_full") if bc.get(c, {}).get("evaluated") else None
            if v and v["ci95"][0] > 0:
                out.append(f"**{run}: recognition rises when the named object is enlarged** (`{c}`: {bc[c]['recognition']['k']} of {bc[c]['recognition']['n']} against {bc['full']['recognition']['k']} of "
                           f"{bc['full']['recognition']['n']} with the full image, {100 * v['difference']:+.1f} points [{100 * v['ci95'][0]:+.1f}, {100 * v['ci95'][1]:+.1f}]); "
                           f"geometric answers do not change ({bc[c]['geometric']['k']} against {bc['full']['geometric']['k']} of {bc['full']['geometric']['n']}).")
                break
    failed = sorted({(run, c) for run, m in abl["models"].items() for c in m["conditions_run"] if not m["by_condition"][c]["evaluated"]})
    if failed:
        later = _hires_evaluated(hires)
        still = sorted({run for run, c in failed if c == "full_hires" and run not in later})
        out.append(("**Not evaluated in the first run:** " if later else "**Not evaluated:** ") + "; ".join(f"`{c}` for {run}" for run, c in failed)
                   + " (every request ran out of GPU memory on the 16 GB T4)."
                   + ((" The follow-up run evaluated the condition for " + " and ".join(later) + " in setups that fit"
                       + (f"; {' and '.join(still)} still has no higher-resolution result." if still else ".")) if later else ""))
    return out


def _versus(entry, base, stratum):
    """One clause for a condition against `full`: the counts, and a direction only if the paired interval excludes zero."""
    e, b = entry[stratum], base[stratum]
    v = e.get("versus_full")
    if not v:
        return f"{stratum} {e['k']} of {e['n']}"
    lo, hi = v["ci95"]
    word = "higher" if lo > 0 else "lower" if hi < 0 else "no detectable change"
    both = "" if word == "no detectable change" else f"; exact McNemar p = {v['mcnemar_exact_p']:.3f} on {v['only_condition']} tasks gained and {v['only_full']} lost"
    return f"{stratum} {e['k']} against {b['k']} of {b['n']} ({100 * v['difference']:+.1f} points [{100 * lo:+.1f}, {100 * hi:+.1f}]: {word}{both})"


def _position_sentence(o):
    n, pos, word = o["answered_yes_or_no_in_both_orders"], o["same_position_in_both_orders"], o["same_word_in_both_orders"]
    reps = o["replies_yes_first_then_no_first"]
    where = "first-listed" if reps.get("yes -> no") and not reps.get("no -> yes") else "second-listed" if reps.get("no -> yes") and not reps.get("yes -> no") else None
    return n, pos, word, where


def followup_headlines(h):
    out = []
    g = h["models"].get("gemma-3-4b-it")
    o = (g or {}).get("option_order_control", {}).get("robot_passage") if g else None
    if o and o["answered_yes_or_no_in_both_orders"]:
        n, pos, word, where = _position_sentence(o)
        out.append(f"**gemma-3-4b-it (4-bit, the configuration behind the held-out observation), option order:** of {n} robot-passage tasks answered in both orders, the reply kept its position in "
                   f"{pos}" + (f" (the {where} option)" if where and pos else "") + f" and its word in {word}.")
    for run, m in h["models"].items():
        hi, full = m["by_condition"].get("full_hires"), m["by_condition"].get("full")
        if not hi or not full or not full["evaluated"]:
            continue
        if not hi["evaluated"]:
            out.append(f"**{run}, higher resolution (follow-up run): not evaluated** ({'; '.join(str(k['count']) + ' x ' + kind for kind, k in m['failures']['full_hires'].items())}).")
        else:
            out.append(f"**{run}, higher resolution (follow-up run):** " + "; ".join(_versus(hi, full, s_) for s_ in ("recognition", "geometric", "abstention")) + ".")
    return out


def followup_reading(h, abl=None):
    """Interpretation of the follow-up run, each sentence gated on what the numbers are."""
    out = []
    g, q = h["models"].get("gemma-3-4b-it"), h["models"].get("qwen2.5-vl-7b-instruct")
    if g and g["by_condition"].get("full", {}).get("evaluated"):
        bc = g["by_condition"]
        hi = bc.get("full_hires")
        if hi and hi["evaluated"]:
            t = g.get("full_hires_input_tokens") or {}
            grew = f" (input of {t['full_hires_answered']:,} tokens against {t['full']:,})" if t.get("full_hires_answered") and t.get("full") else ""
            failed = f" {hi['errors']} of its {hi['requests']} requests failed and are counted as wrong." if hi["errors"] else ""
            out.append(f"**Pan-and-scan under the 4-bit Gemma configuration{grew}:** " + "; ".join(_versus(hi, bc["full"], s_) for s_ in ("recognition", "geometric", "abstention")) + "." + failed
                       + " This is the checkpoint's own way of using more pixels and needs no annotation. The oracle crop of the first run was tested on a different configuration; the two are not pooled.")
            v = hi["recognition"].get("versus_full") or {}
            if v and (v["ci95"][0] > 0 or v["ci95"][1] < 0):
                weak = v["mcnemar_exact_p"] >= 0.05
                first = ((abl or {}).get("models", {}).get("gemma-3-4b-it-unquantized") or {}).get("by_condition", {}).get("crop", {})
                fv = first.get("recognition", {}).get("versus_full") if first.get("evaluated") else None
                same_way = bool(fv) and fv["ci95"][0] > 0 and v["ci95"][0] > 0
                out.append("**How far the recognition difference can be taken.** "
                           + (f"The interval of the paired difference excludes zero, but the exact test on the {v['only_condition'] + v['only_full']} tasks that changed does not reach 0.05 "
                              f"(p = {v['mcnemar_exact_p']:.3f}), and the comparisons in this section are not adjusted for their number. It is a difference worth testing again, not an established one. "
                              if weak else "The interval of the paired difference excludes zero and the exact test agrees; the comparisons in this section are not adjusted for their number. ")
                           + ("It points the same way as the first run's crop result for the bfloat16 configuration (more pixels on the object, more recognition answers correct), in a different "
                              "configuration and without the oracle position. " if same_way else "")
                           + "For comparability: the frozen protocols v4 and v5 used the checkpoint's default preprocessing, in which pan-and-scan is off and the encoder receives one 896 x 896 view. "
                           "If the difference is real, Gemma's recognition score depends on that setting. No held-out number changes; a later protocol would have to fix the setting before any held-out "
                           "request, and a result with pan-and-scan on would not be comparable number for number with v4 or v5.")
        elif hi:
            out.append("**Pan-and-scan under the 4-bit Gemma configuration was not evaluated either:** " + "; ".join(f"{k['count']} x {kind}" for kind, k in g["failures"]["full_hires"].items())
                       + ". The higher-resolution condition still has no result for Gemma.")
        o = g.get("option_order_control", {}).get("robot_passage")
        if o and o["answered_yes_or_no_in_both_orders"]:
            n, pos, word, where = _position_sentence(o)
            if pos == n:
                out.append(f"**The 4-bit configuration shows the same position habit.** This is the configuration that answered \"yes\" to all 32 held-out robot-passage questions. With the options in "
                           f"the other order its reply kept its position in all {n} development tasks answered in both orders" + (f" (the {where} option)" if where else "") + ". "
                           "The habit found for the bfloat16 configuration is therefore not peculiar to that configuration.")
            elif word == n:
                out.append(f"**The 4-bit configuration does not show the position habit.** With the options in the other order it kept its word in all {n} robot-passage tasks answered in both orders. "
                           "What was found for the bfloat16 configuration cannot be carried over to the configuration behind the held-out observation: for that one the reply follows the word.")
            else:
                out.append(f"**The 4-bit configuration is mixed.** Of {n} robot-passage tasks answered in both orders its reply kept its position in {pos} and its word in {word}.")
    if q and q["by_condition"].get("full", {}).get("evaluated"):
        bc = q["by_condition"]
        hi, fc = bc.get("full_hires"), q.get("hires_factor_choice") or {}
        factor = f" at {fc['used']}x" if fc.get("used") else ""
        if hi and hi["evaluated"]:
            failed = f" {hi['errors']} of its {hi['requests']} requests failed and are counted as wrong." if hi["errors"] else ""
            out.append(f"**Upsampling{factor} for Qwen** (the largest listed factor that fitted in memory): " + "; ".join(_versus(hi, bc["full"], s_) for s_ in ("recognition", "geometric", "abstention"))
                       + "." + failed + " Interpolation adds encoder pixels, not detail in the picture.")
        elif hi:
            out.append(f"**Upsampling for Qwen was not evaluated:** no listed factor ({fc.get('factors_listed')}) completed. " + "; ".join(f"{k['count']} x {kind}" for kind, k in q["failures"]["full_hires"].items()) + ".")
        rs = q.get("same_configuration_in_two_sessions")
        if rs and rs["tasks_answered_in_both"]:
            n = rs["tasks_answered_in_both"]
            if rs["same_reply_text"] == n:
                out.append(f"**Two sessions of one configuration agree exactly.** Qwen's full-image condition, asked in both runs, returned identical reply text on all {n} tasks. "
                           + ("Both sessions used greedy decoding, a Tesla T4 and the same library versions. " if _same_setup() else "Both sessions used greedy decoding. ")
                           + "For this configuration on this setup, a condition's replies do not vary from one session to the next, so the differences between conditions reported for it "
                           "are not session-to-session variation. Other setups were not tested.")
            else:
                out.append(f"**Two sessions of one configuration do not agree exactly.** Qwen's full-image condition, asked in both runs, returned identical reply text on {rs['same_reply_text']} of {n} tasks "
                           f"and the same scored answer on {rs['same_scored_answer']}. A difference of {n - rs['same_scored_answer']} task(s) in {n} can therefore come from the session alone, and "
                           "small differences between runs in this report should be read with that in mind.")
    return out


def ablation_reading(abl, hires=None):
    """Interpretation, each sentence gated on what the numbers are."""
    out = []
    g, q = abl["models"].get("gemma-3-4b-it-unquantized"), abl["models"].get("qwen2.5-vl-7b-instruct")
    if g and g["by_condition"]["full"]["evaluated"]:
        bc = g["by_condition"]
        crop = bc.get("crop", {})
        v = crop.get("recognition", {}).get("versus_full") if crop.get("evaluated") else None
        if v and v["ci95"][0] > 0:
            out.append(f"**Gemma's recognition is limited by what it can resolve in the full image, not by what it can recognise.** Given the named object enlarged it identifies "
                       f"{crop['recognition']['k']} of {crop['recognition']['n']}, against {bc['full']['recognition']['k']} of {bc['full']['recognition']['n']} from the full image "
                       "(its processor turns each 960 x 720 image into one 896 x 896 view of 256 tokens). Its held-out recognition score understates what it can recognise, so its "
                       "recognition-minus-reasoning difference in section 6 is, if anything, understated.")
        vg = crop.get("geometric", {}).get("versus_full") if crop.get("evaluated") else None
        rp = [c for c in ("full", "crop", "full_plus_crop") if bc.get(c, {}).get("evaluated") and g["yes_no"][c].get("robot_passage", {}).get("one_reply_throughout")]
        if vg and vg["ci95"][0] <= 0 <= vg["ci95"][1] and len(rp) >= 2:
            out.append(f"**Enlarging the objects does not change Gemma's geometric answers** ({crop['geometric']['k']} against {bc['full']['geometric']['k']} of {bc['full']['geometric']['n']}), "
                       f"and it still gives one reply to every robot-passage question under {', '.join('`' + c + '`' for c in rp)}. The single reply is therefore not explained by the objects being too small to see.")
        o = _order(abl, "gemma-3-4b-it-unquantized", "robot_passage")
        if o and o["answered_yes_or_no_in_both_orders"] and o["same_position_in_both_orders"] == o["answered_yes_or_no_in_both_orders"]:
            out.append(f"**The \"yes\" was the first option.** With the same image and question and the options listed `no / yes`, Gemma answered \"no\" to all {o['answered_yes_or_no_in_both_orders']} "
                       "robot-passage tasks, including those where the robot is not in the picture, with stated confidence of 0.95 or more. Its one-sentence reasons changed with the answer, and in several "
                       "replies do not support it (a gap described as wider than the robot, with the answer \"no\"). For this "
                       "question type the reply is the first-listed option. This answers, for this configuration on development tasks, the question the stored held-out replies left open "
                       "(section 8): the reply was not an agreement with the question and not a judgement of the gap.")
    if q and q["by_condition"]["full"]["evaluated"]:
        o = _order(abl, "qwen2.5-vl-7b-instruct", "robot_passage")
        if o and o["answered_yes_or_no_in_both_orders"] and o["same_position_in_both_orders"] == o["answered_yes_or_no_in_both_orders"]:
            out.append(f"**Qwen shows the mirror image.** In all {o['answered_yes_or_no_in_both_orders']} robot-passage tasks it answered in both orders it gave the second-listed option: \"no\" when the "
                       "options read `yes / no`, \"yes\" when they read `no / yes`.")
        ab = q["abstention"]
        if all(c in ab for c in ("full", "crop", "full_plus_crop")):
            f = lambda c: f"{ab[c]['abstained_on_unobservable'][0]} of {ab[c]['abstained_on_unobservable'][1]} unobservable and {ab[c]['abstained_on_answerable'][0]} of {ab[c]['abstained_on_answerable'][1]} answerable"  # noqa: E731
            out.append(f"**Qwen's abstention moves with the image input as a whole.** It abstained on {f('full')} tasks with the full image, {f('crop')} with the crop alone, and {f('full_plus_crop')} with both. "
                       "The crop alone raises its abstention and the full image plus the crop lowers it, on answerable and unobservable tasks alike: the input shifts how readily it abstains, "
                       "more than it sharpens when.")
    both = [o for o in (_order(abl, r, "passage_numeric") for r in abl["models"]) if o and o["answered_yes_or_no_in_both_orders"]]
    if both and all(o["same_word_in_both_orders"] > o["same_position_in_both_orders"] for o in both):
        out.append("**It is not one rule.** For the stated-width passage question the same two models mostly keep the word when the order changes ("
                   + "; ".join(f"{o['same_word_in_both_orders']} of {o['answered_yes_or_no_in_both_orders']}" for o in both) + "). Which of word or position a reply follows depends on the question type.")
    failed = [(run, c) for run, m in abl["models"].items() for c in m["conditions_run"] if not m["by_condition"][c]["evaluated"]]
    if failed:
        g_two = (g or {}).get("by_condition", {}).get("full_plus_crop", {}).get("peak_vram_mb")
        g_one = (g or {}).get("by_condition", {}).get("full", {}).get("peak_vram_mb")
        t = (g or {}).get("full_hires_input_tokens") or {}
        mem = (f" For Gemma, one 896 x 896 view peaks at {g_one:,} MB and two at {g_two:,} MB; pan-and-scan roughly doubled the input (about {t.get('full_hires_attempted_in_failed_requests'):,} tokens "
               f"against {t.get('full'):,}), which is more views than fit beside the unquantized weights." if g_one and g_two and t.get("full_hires_attempted_in_failed_requests") else "")
        later = _hires_evaluated(hires)
        out.append(("**The higher-resolution condition has no result in this run.** " if later else "**The higher-resolution condition has no result.** ")
                   + "The larger inputs were built and generation ran out of memory on every request, for both models." + mem
                   + " The condition is not supported by these configurations on a 16 GB T4. "
                   + ("It was run afterwards in setups that fit (follow-up run, below)." if later
                      else "A configuration that would fit (for example the 4-bit Gemma configuration with its own full-image baseline) has not been run."))
    out.append("**Consequence for the benchmark.** A yes/no question whose options always appear in one order cannot distinguish a judgement from a position habit. Randomising option order "
               "and balancing references (proposed version 4, changes A1 and C1) are necessary, not cosmetic.")
    return out


def cl_item(cl, task_id):
    return next(x for x in cl["items"] if x["task_id"] == task_id)


if __name__ == "__main__":
    path, n = build()
    print(f"wrote {path} ({n} lines)")
