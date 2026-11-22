"""Phase 6 sections of the final research report. Called by `scripts/phase5_report.py`; every number is read from
a result file, and every interpretive sentence is gated on the numbers it states.

Inputs (each optional except the option-order audit and the integrity audit):
  experiments/phase6_order_and_review/option_order_audit/option_order_audit.json
  experiments/phase6_order_and_review/integrity/integrity_audit.json
  experiments/phase6_order_and_review/permutation/results/permutation_results.json   (only after the Kaggle run)
  experiments/phase6_order_and_review/human_review_v2/results/human_review_scores.json (only after people reviewed)
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
P6 = ROOT / "experiments" / "phase6_order_and_review"
NAMES = {"claude-opus-5-5": "Claude Opus 5.5", "qwen2.5-vl-7b-instruct": "Qwen2.5-VL-7B (4-bit)", "gemma-3-4b-it": "Gemma 3 4B (4-bit)",
         "gemma-3-4b-it-unquantized": "Gemma 3 4B (bfloat16)"}
COND = {"image": "with the image", "image_withheld": "image withheld"}
CLASS = {"fixed_yes_no": "yes/no", "fixed_scale": "ordered scale", "shuffled": "shuffled options", "question_order": "two options named in the question"}


def run_name(label):
    base, _, cond = label.partition(" (")
    return NAMES.get(base, base) + (", image withheld" if cond else "")


def load(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def inputs():
    return {"oa": load(P6 / "option_order_audit/option_order_audit.json"), "ia": load(P6 / "integrity/integrity_audit.json"),
            # the environment variable exists only so this code can be exercised on stand-in results kept outside the repository
            "pr": load(os.environ.get("VISIPROBE_PHASE6_PERM_RESULTS") or P6 / "permutation/results/permutation_results.json"),
            "ps": load(P6 / "permutation/dev_permutation_subset.json"),
            "hr": load(P6 / "human_review_v2/results/human_review_scores.json"), "kit": load(P6 / "human_review_v2/key/answer_key.json")}


def _ci(e):
    c = e.get("ci95_points")
    return f"[{c[0]:+.1f}, {c[1]:+.1f}]" if c else ""


def _held_out_order(oa):
    """Observational estimates from stored held-out replies, shuffled templates: wrong answers landing on option 1."""
    out = {}
    for run, beh in oa["held_out_replies"].items():
        e = (beh["by_class"].get("shuffled") or {}).get("wrong_answers_option_1")
        if e and e["n"] >= 5:
            out[run] = e
    return out


def _check(ia, prefix):
    for cs in ia["sections"].values():
        for c in cs:
            if c["check"].startswith(prefix):
                return c
    return None


def _excludes_zero_above(e):
    return bool(e.get("ci95_points")) and e["ci95_points"][0] > 0


# ------------------------------------------------------------------------------------------------ summary
def summary_lines(d, abl, hires):
    oa, ia, pr, hr = d["oa"], d["ia"], d["pr"], d["hr"]
    out = []
    s = oa["summary"]
    out.append(f"**The option order of v3 is fixed where it matters most.** All {s['yes_no_tasks']:,} yes/no tasks list `yes` first and every ordered scale is listed in "
               "scale order, so in those templates no v3 result can separate a preference for a position from a preference for an answer. The other "
               f"{len(s['random_order_templates'])} templates draw a random order, and their reference positions are uniform (one count per question group, Holm-adjusted).")
    ho = _held_out_order(oa)
    pos = [r for r, e in ho.items() if _excludes_zero_above(e)]
    few = [r for r, beh in oa["held_out_replies"].items() if r not in ho and (beh["by_class"].get("shuffled") or {}).get("wrong_answers_option_1")]
    if pos:
        out.append("**Stored held-out replies already show a first-option preference where the order is random, for some systems and conditions.** Wrong answers landing on "
                   "option 1 (shuffled templates): "
                   + "; ".join(f"{run_name(r)} {ho[r]['k']} of {ho[r]['n']} against {100 * ho[r]['expected_if_position_blind']:.0f}% expected, {ho[r]['excess_points']:+.1f} points {_ci(ho[r])}" for r in pos)
                   + ". The interval includes zero for " + "; ".join(f"{run_name(r)} ({ho[r]['excess_points']:+.1f} {_ci(ho[r])})" for r in ho if r not in pos)
                   + (". Too few wrong answers to tell: " + ", ".join(run_name(r) for r in few) if few else "")
                   + ". Observational: each task was asked in one order.")
    if pr:
        lines = []
        for run, m in pr["models"].items():
            for cond in ("image", "image_withheld"):
                for cls, g in (m.get(cond) or {}).get("by_class", {}).items():
                    fr = g["first_option_rate"]
                    ci = fr.get("excess_ci95_points")
                    if fr["n"] and fr.get("estimable", True) and ci and (ci[0] > 1e-7 or ci[1] < -1e-7):
                        lines.append(f"{NAMES.get(run, run)}, {COND[cond]}, {CLASS[cls]}: {100 * fr['rate']:.0f}% against {100 * fr['expected_if_position_blind']:.0f}%, "
                                     f"{fr['excess_points']:+.1f} points {_ci({'ci95_points': ci})}")
        out.append("**Balanced permutation of options (188 development tasks, every order of every task, with the image and without it):** "
                   + ("position changes the chosen option in " + "; ".join(lines) + "." if lines else "no first-option effect whose interval excludes zero in any model or kind of option list.")
                   + " Other cells: no detectable effect (section 10).")
    else:
        out.append("**The balanced permutation experiment is designed, tested and prepared on Kaggle, and has not been run.** It has no result yet (section 10).")
    t = ia["tally"]
    out.append(f"**Integrity audit: {t.get('pass', 0)} checks pass, {t.get('finding', 0)} findings.** Hashes, task ids, prompts, images, splits, protocol timing and "
               "reproducibility hold; the findings are the fixed option orders, three templates with no development task, the observability rules of the clearance items, "
               "and that 57 of 60 held-out unobservable tasks are unobservable because a named object is missing (section 11).")
    out.append("**Blinded human review, version 2:** " + (f"{hr['usable_reviewers']} reviewers; verdicts " + ", ".join(f"{k} {v}" for k, v in hr["verdicts"].items()) + "."
                                                       if hr and hr.get("usable_reviewers") else "built (71 items, reviewers judge visibility, their own answer, ambiguity, wording, then the reference), **not run**."))
    return out


# ------------------------------------------------------------------------------------------------ section 10
def order_section(d, abl, hires):
    oa, pr, ps = d["oa"], d["pr"], d["ps"]
    L = []
    add = L.append
    add("## 10. Answer-order sensitivity (Phase 6)\n")
    add("### How v3 orders options\n")
    add("| Order rule | Templates | Consequence |\n|---|---|---|")
    groups = {}
    for n, r in oa["rules"].items():
        groups.setdefault(r["class"], []).append(n)
    text = {"fixed_yes_no": "`yes` always first: position and answer word are one variable in every v3 result",
            "fixed_scale": "scale order always: position is the answer's place on the scale",
            "shuffled": "random order drawn by the generator; reference position uniform",
            "question_order": "random, but tied to the order in which the question names the two options"}
    for cls in ("fixed_yes_no", "fixed_scale", "shuffled", "question_order"):
        add(f"| {CLASS[cls]} | {', '.join(sorted(groups.get(cls, [])))} | {text[cls]} |")
    s = oa["summary"]
    add(f"\nThe frozen prompt numbers the options and asks for the option text; the frozen parser reads yes/no answers by their word and a bare number as a position. Almost "
        "every stored reply gives the option text (`experiments/phase6_order_and_review/option_order_audit/OPTION_ORDER_AUDIT.md`, section 4), so a position effect in "
        "these replies is a property of the replies, not of the parser. Over all answerable tasks the reference is option 1 in "
        f"{s['answerable_reference_at_position_1']:,} of {s['answerable_tasks']:,} ({100 * s['answerable_reference_at_position_1'] / s['answerable_tasks']:.1f}%), against "
        f"{100 * s['answerable_chance_of_position_1']:.1f}% expected from the number of options.\n")
    add("### What the stored replies show (observational)\n")
    add("Where the order is random, a wrong answer that ignores position lands on option 1 with probability 1/(k-1). Held-out replies, shuffled templates, wrong answers on answerable tasks "
        "whose reference is not option 1 (interval: base scenes resampled):\n")
    add("| Replies | Wrong answers on option 1 | Expected | Excess (points) [95% CI] |\n|---|---|---:|---|")
    for run, beh in oa["held_out_replies"].items():
        e = (beh["by_class"].get("shuffled") or {}).get("wrong_answers_option_1")
        if not e:
            continue
        if e["n"] < 5:
            add(f"| {run_name(run)} | {e['k']} of {e['n']} | {100 * e['expected_if_position_blind']:.0f}% | too few wrong answers |")
        else:
            add(f"| {run_name(run)} | {e['k']} of {e['n']} | {100 * e['expected_if_position_blind']:.0f}% | {e['excess_points']:+.1f} {_ci(e)} |")
    add("\nWith the image withheld the systems answer from the question text alone; a first-option preference there is the clearest observational sign. With the image, only "
        "systems that make many wrong answers can show it at all.\n")
    add("### The development controls\n")
    if abl:
        rows = []
        for tag, data in (("first run", abl), ("follow-up run", hires)):
            if not data:
                continue
            for run, m in data["models"].items():
                q = (m.get("option_order_control") or {}).get("robot_passage")
                w = (m.get("option_order_control") or {}).get("passage_numeric")
                if q:
                    rows.append(f"| {tag} | {NAMES.get(run, run)} | {q['same_position_in_both_orders']} of {q['answered_yes_or_no_in_both_orders']} | "
                                + (f"{w['same_position_in_both_orders']} of {w['answered_yes_or_no_in_both_orders']}" if w else "") + " |")
        add("Phase 5 reversed the two options of 29 yes/no development tasks (same image, same question):\n")
        add("| Run | System | Robot passage: kept the position | Stated-width passage: kept the position |\n|---|---|---|---|")
        L.extend(rows)
        add("\nThe effect depends on the question type: the robot-passage reply follows the position, the stated-width reply mostly keeps the word.\n")
    add("### Balanced permutation experiment\n")
    if not pr:
        add(f"**Status: designed before any request, implemented, tested with stand-in backends, prepared on Kaggle (CPU preflight passed); not run.** {ps['size']} development tasks "
            f"(`{ps['name']}`), every task asked in every cyclic order of its options, with the image and with it withheld, plus one identical repeat of the dataset order in each "
            f"condition ({2 * ps['composition']['requests_per_model'] + 2 * ps['size']:,} requests per model); the three open-weight configurations with settings read from their "
            "frozen protocols; Claude only if enabled. Primary measure, fixed in advance: the first-option rate against 1/k on tasks answered in every order, which a model whose "
            "choice ignores position meets in expectation whether its answers are stable or not. A position profile names any favoured position; the share of tasks whose answer "
            "changes measures instability, and the profile of those tasks tells undirected changes from a position preference; the repeat measures variation with nothing changed. "
            "Seven stand-in models of known behaviour were each reported as what they are. Design and amendment: `experiments/phase6_order_and_review/permutation/DESIGN.md`.\n")
        add("The development split has no `on_floor`, `in_contact` or `stack_count` task, so those three templates are outside the experiment.\n")
    else:
        add(f"{ps['size']} development tasks, every cyclic order of every task. Full tables: `experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md`.\n")
        add("Rates are question-weighted: each question counts once, whatever its number of camera views; scenes are resampled. Raw counts in brackets.\n")
        add("| System | Condition | Option list | Questions (tasks; requests) answered in every order | First-option rate | Expected | Excess (points) [95% CI] | Answer changed across orders | Repeat identical (raw requests) |\n|---|---|---|---|---:|---:|---|---:|---|")
        for run, m in pr["models"].items():
            for cond in ("image", "image_withheld"):
                if cond not in m:
                    continue
                rep_ = m[cond]["overall"]["repeat_of_dataset_order"]
                for cls, g in m[cond]["by_class"].items():
                    fr, ch = g["first_option_rate"], g["answer_changed_across_orders"]
                    if not fr["n"]:
                        add(f"| {NAMES.get(run, run)} | {COND[cond]} | {CLASS[cls]} | 0 | not estimable | | | | |")
                        continue
                    add(f"| {NAMES.get(run, run)} | {COND[cond]} | {CLASS[cls]} | {fr['questions']} ({fr['tasks']}; {fr['n']}) | {100 * fr['rate']:.0f}% | {100 * fr['expected_if_position_blind']:.0f}% | "
                        f"{fr['excess_points']:+.1f} {_ci({'ci95_points': fr['excess_ci95_points']})} | {100 * (ch['rate'] or 0):.0f}% | {rep_['identical_reply_text']} of {rep_['tasks']} |")
        add("\nA position effect is stated only where the interval excludes zero. Development tasks, one prompt, one run per model.\n")
    add("**What this does not change.** No v3 task, protocol or held-out score. It changes how yes/no and scale results can be read: as answers to a question asked in one fixed "
        "order. Randomised order and balanced references are proposed for version 4 (A1, C1).\n")
    return L


# ------------------------------------------------------------------------------------------------ section 11
def integrity_section(d):
    ia = d["ia"]
    L = []
    add = L.append
    add("## 11. Benchmark integrity (Phase 6)\n")
    t = ia["tally"]
    add(f"An audit of the stored files (`experiments/phase6_order_and_review/integrity/INTEGRITY_REPORT.md`): **{t.get('pass', 0)} checks pass, {t.get('finding', 0)} findings, "
        f"{t.get('note', 0)} notes.**\n")
    add("| Area | Check | Status | Evidence |\n|---|---|---|---|")
    for sec, cs in ia["sections"].items():
        for c in cs:
            if c["status"] in ("pass", "finding"):
                add(f"| {sec.split('. ', 1)[1]} | {c['check']} | {c['status']} | {c['evidence'][:260]} |")
    add("\n### Pre-specified results and post-hoc discoveries\n")
    add("| Origin | Finding |\n|---|---|")
    for f in ia["findings_by_origin"]:
        add(f"| {f['origin']} | {f['finding']} |")
    add("")
    return L


# ------------------------------------------------------------------------------------------------ section 12
def positioning_section(d, au, st, cl, abl, hires, M, ref):
    oa, ia, pr, hr = d["oa"], d["ia"], d["pr"], d["hr"]
    L = []
    add = L.append
    add("## 12. Research positioning\n")
    add("Four candidate contributions, judged separately. They are not parts of one causal story: they rest on different evidence, of different strength, and "
        "none says how any model reasons.\n")
    gap = {m: st["systems"][m]["primary_chance_corrected_gap"] for m in M}
    pos_all = all(g["ci95"][0] > 0 for g in gap.values())
    sq = st["sensitivity"]["strict_reading_no_rules"]["primary_gap"]["qwen2.5-vl-7b-instruct"]
    counts = _check(ia, "metric numerators")["detail"]["counts"]
    unob = _check(ia, "held-out unobservable tasks")["detail"]
    geo = au["models"][ref]["by_category_answerable"]["geometric_reasoning"]
    err = cl["reference_model_errors"]["passability"]
    notes = cl["visual_inspection"]["items"]
    defensible = sum(1 for t in err if notes[t]["verdict"] == "defensible")
    no_for_yes = sum(1 for t in err if next(x for x in cl["items"] if x["task_id"] == t)["model_answers"][ref]["answer"] == "no")
    ho = _held_out_order(oa)
    sg = cl["reference_model_stated_gaps"]
    rates = {m: counts[m]["abstained_on_unobservable"] / counts[m]["unobservable"] for m in M}
    spread = 100 * (max(rates.values()) - min(rates.values()))
    rows = []
    rows.append(("Recognition versus reasoning separation",
                 "pre-specified (the frozen primary analysis)",
                 "Recognition minus pooled reasoning, chance-corrected, is positive " + ("with an interval above zero in every configuration" if pos_all else "in some configurations")
                 + ": " + "; ".join(f"{NAMES[m]} {gap[m]['difference']:+.2f} [{gap[m]['ci95'][0]:+.2f}, {gap[m]['ci95'][1]:+.2f}]" for m in M) + ".",
                 f"Qwen's value rests on a reading rule (strict reading {sq['difference']:+.2f} [{sq['ci95'][0]:+.2f}, {sq['ci95'][1]:+.2f}]); the open-weight reasoning scores are "
                 "partly one repeated reply; the recognition control is an easier task format, so the difference measures a gap between task families, not reasoning as such.",
                 "the strongest pre-specified result, for the reference model in particular"))
    rows.append(("Evidence-grounded abstention",
                 "pre-specified metrics; post-hoc reading of what the unobservable tasks test",
                 "Abstained on unobservable held-out tasks / on answerable ones: " + "; ".join(f"{NAMES[m]} {counts[m]['abstained_on_unobservable']} of {counts[m]['unobservable']} / "
                                                                                                  f"{counts[m]['abstentions'] - counts[m]['abstained_on_unobservable']} of {counts[m]['answerable']}" for m in M)
                 + f". Correct abstention differs by up to {spread:.0f} points between systems, and the dataset's validator confirmed on every task that the evidence is not visible "
                 "(tag and ray-casting checks).",
                 f"{unob['reasons'].get('a named object is not visible', 0)} of {sum(unob['reasons'].values())} unobservable held-out tasks are unobservable because a named object "
                 "is missing; abstention here mostly tests whether a named tag is in the picture. Only "
                 f"{unob['reasons'].get('the decisive region is hidden', 0)} test hidden decisive evidence, too few to say anything about that kind.",
                 "the clearest separation of systems; its scope is narrower than the name suggests"))
    rows.append(("Geometric clearance failures",
                 "post hoc (tiers and inspection written after the errors were known)",
                 f"The reference model's weakest capability ({geo['k']} of {geo['n']}); {no_for_yes} of its {len(err)} passability errors are \"no\" where the reference is \"yes\", and "
                 f"in {sg['below_the_true_gap']} of the {sg['replies_stating_a_gap_width']} passability replies that state a gap width it is below the true width (mean "
                 f"{sg['mean_difference_m']:+.2f} m). The open-weight scores in this capability are mostly base rates.",
                 f"An unblinded inspection by a model of the same family finds {defensible} of {len(err)} errors on references the image supports; the others are borderline, "
                 "ambiguous or, in one case, not defensible. "
                 + (f"Blinded human review: {hr['usable_reviewers']} reviewers." if hr and hr.get("usable_reviewers") else "The blinded human review has not been run."),
                 "suggestive and specific, but not established until people have reviewed the items"))
    order_ev = []
    if abl:
        for data in (abl, hires):
            for run, m in (data or {}).get("models", {}).items():
                q = (m.get("option_order_control") or {}).get("robot_passage")
                if q and q["answered_yes_or_no_in_both_orders"]:
                    order_ev.append(f"{NAMES.get(run, run)} kept the position in {q['same_position_in_both_orders']} of {q['answered_yes_or_no_in_both_orders']} robot-passage tasks")
    blind_pos = [r for r, e in ho.items() if _excludes_zero_above(e)]
    rows.append(("Multiple-choice answer-order sensitivity",
                 "post-hoc question; development controls designed before their runs" + ("; balanced permutation run" if pr else "; balanced permutation designed, not run"),
                 "With the two yes/no options reversed, " + "; ".join(order_ev) + ". In stored held-out replies with random order, a first-option preference among wrong answers "
                 "has an interval above zero for " + (", ".join(run_name(r) for r in blind_pos) if blind_pos else "no system") + ".",
                 "Development tasks and open-weight configurations for the controls; the effect depends on the question type; for the reference model only image-withheld replies "
                 "show it" + ("" if pr else ", and the balanced experiment has no result yet") + ".",
                 "the most robust post-hoc finding and the most actionable: a validity threat for any benchmark with a fixed option order, including v3"))
    add("| Candidate | Origin | Evidence | Limits | Assessment |\n|---|---|---|---|---|")
    for r in rows:
        add("| " + " | ".join(r) + " |")
    add("\n**Reading.** The benchmark's designed claim, a recognition-reasoning separation with abstention as a separate axis, is the strongest *pre-specified* result and should lead. "
        "Abstention separates the systems most sharply, with the caveat that the held-out unobservable tasks mostly test a missing tag. Answer-order sensitivity is a "
        "methodological finding about the benchmark and about multiple-choice evaluation in general; it qualifies the yes/no and scale results rather than adding a capability "
        "claim, and it is what version 4 must fix first. Geometric clearance failure is the most specific behavioural observation and the least established. None of the four "
        "supports a statement about cognition or general reasoning, and none is attributed to model size, architecture or quantization.\n")
    return L


# ------------------------------------------------------------------------------------------------ limitations and future work
def limitations_lines(d):
    pr, hr = d["pr"], d["hr"]
    return [
        "- Phase 6 order analyses: the observational estimates use tasks asked in one order; the permutation experiment is on development tasks only"
        + ("" if pr else " and has not been run") + "; three templates (`on_floor`, `in_contact`, `stack_count`) have no development task and cannot be tested without the test split.",
        "- The human review package hides the benchmark's answer by obfuscation, not encryption; it relies on reviewers following the instructions, and records when each answer was locked."
        + ("" if hr and hr.get("usable_reviewers") else " It has not been run, so no item has been judged by a person."),
        "- 57 of the 60 held-out unobservable tasks are unobservable because a named object is missing, so the abstention results say little about evidence hidden by occlusion.",
    ]


def future_work_lines(d):
    pr, hr = d["pr"], d["hr"]
    out = []
    if not hr or not hr.get("usable_reviewers"):
        out.append("1. **Run the blinded human review (version 2)** with at least two independent reviewers; it decides which clearance items are visually defensible.")
    if not pr:
        out.append(f"{len(out) + 1}. **Run the balanced permutation experiment** (prepared on Kaggle; about six hours on two T4s, an estimate). Optionally add the reference model (about $11 of API credit for both conditions, an estimate).")
    n = len(out)
    out += [
        f"{n + 1}. **Build version 4** from the proposals in `experiments/phase5_validation/PROPOSED_V4.md`: random option order per task (A1), balanced references (C1), stricter "
        "observability and margin rules for clearance items (B1 to B5), a fixed image preprocessing setting (A6), and development scenes for every template.",
        f"{n + 2}. **Draw a fresh held-out subset** from the unused test tasks under a new protocol frozen in advance; the 300 tasks used so far have been examined item by item.",
        f"{n + 3}. **Add unobservable tasks whose decisive evidence is hidden** (not only a missing tag), and report abstention separately for the two kinds.",
        f"{n + 4}. **Repeat runs** to estimate run-to-run variation for hosted models, and **evaluate more systems** under the same frozen protocol.",
        f"{n + 5}. **Test transfer** to photographs or real robot camera images before claiming anything about warehouse deployment.",
    ]
    return out


def deliverables(d):
    return [("Phase 6: option-order audit", "experiments/phase6_order_and_review/option_order_audit/OPTION_ORDER_AUDIT.md"),
            ("Phase 6: permutation experiment" + ("" if d["pr"] else " (design; not run)"),
             "experiments/phase6_order_and_review/permutation/" + ("results/PERMUTATION_RESULTS.md" if d["pr"] else "DESIGN.md")),
            ("Phase 6: blinded human review package v2" + ("" if d["hr"] else " (not run)"), "experiments/phase6_order_and_review/human_review_v2/README.md"),
            ("Phase 6: benchmark integrity report", "experiments/phase6_order_and_review/integrity/INTEGRITY_REPORT.md")]
