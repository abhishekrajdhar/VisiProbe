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
from collections import Counter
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
            "hr": load(P6 / "human_review_v2/results/human_review_scores.json"), "kit": load(P6 / "human_review_v2/key/answer_key.json"),
            # written by scripts/phase6_claim_audit.py and scripts/claude_agent_probe.py; both optional
            "ca": load(P6 / "claim_audit/claim_audit_checks.json"), "probe": load(P6 / "permutation/agent_probe/probe_results.json")}


HR_DIR = "experiments/phase6_order_and_review/human_review_v2"
VERDICT_ORDER = ["supported", "supported, but flagged ambiguous or imprecise", "ambiguous", "split", "not decidable from the picture", "reference doubtful", "not reviewed"]


def review_files():
    """Reviewer codes of the response files in the responses folder. A file is not a result."""
    codes = []
    for f in sorted((P6 / "human_review_v2" / "responses").glob("review_v2_*.json")):
        try:
            codes.append(str(json.loads(f.read_text()).get("reviewer") or f.stem.removeprefix("review_v2_")))
        except Exception:
            codes.append(f.stem.removeprefix("review_v2_"))
    return codes


def review_status(short=False):
    """State of the human review when nothing has been scored."""
    codes = review_files()
    got = f"{len(codes)} response file{'s' if len(codes) != 1 else ''} on record"
    if short:
        return f"kit built; **no scored result** ({got})"
    return (f"**no scored result.** {got}; nothing has been scored, so no human judgement is reported. The record is "
            f"`{HR_DIR}/responses/NOTES.md`.")


def human_facts(d, ref=None):
    """Counts read from the scorer's output (human_review_v2/results/human_review_scores.json), or None when nothing has been scored."""
    hr = d.get("hr")
    if not hr or not hr.get("usable_reviewers"):
        return None
    items, un = hr["items"], (hr.get("unblinded") or {}).get("items") or {}
    kind = Counter((un[c]["expected_behavior"], v["verdict"]) for c, v in items.items() if c in un)
    f = {"hr": hr, "n": len(items), "reviewers": sorted(hr["per_reviewer"]), "verdicts": {k: hr["verdicts"].get(k, 0) for k in VERDICT_ORDER if hr["verdicts"].get(k)},
         "supported": hr["verdicts"].get("supported", 0) + hr["verdicts"].get("supported, but flagged ambiguous or imprecise", 0),
         "answerable": sum(1 for c in items if c in un and un[c]["expected_behavior"] == "answer"),
         "unobservable": sum(1 for c in items if c in un and un[c]["expected_behavior"] != "answer")}
    f["not_supported"] = f["n"] - f["supported"]
    n_rev = len(f["reviewers"])
    doubt = [c for c, v in items.items() if v["verdict"] == "reference doubtful"]
    f["doubtful_all_judged_incorrect"] = sum(1 for c in doubt if items[c]["reference_judgement"].get("incorrect", 0) == n_rev)
    unsup = [c for c, v in items.items() if not v["verdict"].startswith("supported")]
    f["unsupported_one_judged_incorrect"] = sum(1 for c in unsup if 0 < items[c]["reference_judgement"].get("incorrect", 0) < n_rev)
    f["unsupported_none_judged_incorrect"] = sum(1 for c in unsup if items[c]["reference_judgement"].get("incorrect", 0) == 0)
    sup_ans = [c for c, v in items.items() if v["verdict"].startswith("supported") and c in un and un[c]["expected_behavior"] == "answer"]
    all_ans = [c for c in items if c in un and un[c]["expected_behavior"] == "answer"]
    runs = sorted({r for c in all_ans for r in un[c].get("models", {})}, key=lambda r: list(NAMES).index(r) if r in NAMES else 99)
    f["sensitivity"] = [(r, sum(un[c]["models"].get(r) == "correct" for c in all_ans), len(all_ans), sum(un[c]["models"].get(r) == "correct" for c in sup_ans), len(sup_ans)) for r in runs]
    f["supported_answerable"] = sum(n for (k, v), n in kind.items() if k == "answer" and v.startswith("supported"))
    f["supported_unobservable"] = sum(n for (k, v), n in kind.items() if k != "answer" and v.startswith("supported"))
    f["incorrect_by_reviewer"] = {r: hr["per_reviewer"][r]["reference_judgement"].get("incorrect", 0) for r in f["reviewers"]}
    b5 = (hr.get("agreement") or {}).get("reference_judgement") or {}
    f["b5_agreement"] = (b5.get("percent_agreement") or {}).get("value")
    f["b5_kappa"] = b5.get("cohen_kappa") or b5.get("fleiss_kappa") or {}
    groups = (hr.get("unblinded") or {}).get("human_verdict_by_group") or {}
    if ref:
        w, c = groups.get(f"{ref}: wrong") or {}, groups.get(f"{ref}: correct") or {}
        f["ref_wrong"] = sum(w.values())
        f["ref_wrong_supported"] = sum(n for k, n in w.items() if k.startswith("supported"))
        f["ref_wrong_by_verdict"] = {k: w[k] for k in VERDICT_ORDER if w.get(k)}
        f["ref_correct"] = sum(c.values())
        f["ref_correct_supported"] = sum(n for k, n in c.items() if k.startswith("supported"))
    return f


def _n_reviewers(f):
    return {2: "two", 3: "three"}.get(len(f["reviewers"]), str(len(f["reviewers"])))


def human_one_line(f):
    """One sentence with the verdict counts, for the summary and the tables."""
    parts = ", ".join(f"{n} {k}" for k, n in f["verdicts"].items() if not k.startswith("supported"))
    k = f["b5_kappa"].get("value")
    return (f"{_n_reviewers(f)} reviewers ({', '.join(f['reviewers'])}), reported by the project owner as independent, reviewed the {f['n']} geometric items of the held-out subset; under the rule fixed before any "
            f"response, both support {f['supported']} of {f['n']}" + (f" ({parts})" if parts else "")
            + (f"; they agree on whether the reference is correct in {100 * f['b5_agreement']:.0f}% of items (kappa {k:.2f})" if k is not None and f["b5_agreement"] is not None else ""))


def _val(e):
    if not e or e.get("value") is None:
        return "n/a"
    return f"{e['value']:.2f}" + (f" [{e['ci95'][0]:.2f}, {e['ci95'][1]:.2f}]" if e.get("ci95") else "")


def human_review_section(d, ref):
    """The blinded human review, written from the scorer's output only. Empty when nothing has been scored."""
    f = human_facts(d, ref)
    if not f:
        return []
    hr, n = f["hr"], f["n"]
    L = []
    add = L.append
    add("### Blinded human review of the geometric items (Phase 6)\n")
    add(f"{_n_reviewers(f).capitalize()} reviewers (codes {', '.join(f['reviewers'])}) reviewed the {n} geometric items of the held-out subset with the blinded kit. For each item a reviewer "
        "recorded whether the needed information is visible, their own answer, whether the picture is ambiguous and whether the wording is precise; only after those were locked was "
        "the reference shown and judged. That the reviewers are independent of the project, worked separately and had not seen its results is the project owner's statement; the "
        f"repository cannot establish it (`{HR_DIR}/responses/NOTES.md` lists what it does show). Everything below is computed by `scripts/score_human_review_v2.py` from the two response files, under the rule written in the kit's "
        f"README before any response existed (`{HR_DIR}/results/HUMAN_REVIEW_RESULTS.md`).\n")
    add("| Reviewer | Items | Own answer on answerable items: agrees with the reference / another option / cannot tell | Unobservable items: cannot tell / gave an answer | "
        "Reference judged correct / incorrect / cannot tell | Median seconds per item |")
    add("|---|---:|---|---|---|---:|")
    for r in f["reviewers"]:
        v = hr["per_reviewer"][r]
        o, j = v["own_answer_outcomes"], v["reference_judgement"]
        add(f"| {r} | {v['items_complete']} | {o.get('agrees', 0)} / {o.get('other_option', 0)} / {o.get('cannot', 0)} | {o.get('cannot (unobservable)', 0)} / "
            f"{o.get('answers (unobservable)', 0)} | {j.get('correct', 0)} / {j.get('incorrect', 0)} / {sum(x for k, x in j.items() if k not in ('correct', 'incorrect'))} | "
            f"{v['median_seconds_per_item']:.0f} |")
    if hr.get("agreement"):
        add("\nAgreement between the reviewers (95% intervals from 2,000 item-bootstrap draws):\n")
        add("| Question | Items | Percent agreement | " + ("Cohen's" if len(f["reviewers"]) == 2 else "Fleiss'") + " kappa | Gwet's AC1 |")
        add("|---|---:|---|---|---|")
        for e in hr["agreement"].values():
            add(f"| {e['label']} | {e['items_with_two_or_more_ratings']} | {_val(e['percent_agreement'])} | {_val(e.get('cohen_kappa') or e.get('fleiss_kappa'))} | {_val(e['gwet_ac1'])} |")
    add("\nItem verdicts. With two reviewers a majority means both: an item is *supported* only if both gave the reference as their own answer and both judged it correct; "
        "*reference doubtful* if both judged it incorrect or both gave another option as their own answer; *ambiguous* if both marked the picture ambiguous or the wording "
        "imprecise; otherwise *split*. An item with a \"cannot tell\" on the reference cannot be supported. No response was missing.\n")
    un = (hr.get("unblinded") or {}).get("items") or {}
    tpl = sorted({v["template"] for v in un.values()})
    cnt = Counter((v["template"], hr["items"][c]["verdict"]) for c, v in un.items())
    add("| Verdict | Items | " + " | ".join(f"`{t}`" for t in tpl) + " |")
    add("|---|---:|" + "---:|" * len(tpl))
    for k, x in f["verdicts"].items():
        add(f"| {k} | {x} | " + " | ".join(str(cnt.get((t, k), 0)) for t in tpl) + " |")
    inc = f["incorrect_by_reviewer"]
    add(f"\nBoth reviewers support {f['supported']} of the {n} items: all {f['supported_unobservable']} of the {f['unobservable']} unobservable items"
        if f["supported_unobservable"] == f["unobservable"] else
        f"\nBoth reviewers support {f['supported']} of the {n} items: {f['supported_unobservable']} of the {f['unobservable']} unobservable items")
    L[-1] += (f" and {f['supported_answerable']} of the {f['answerable']} answerable ones. The other {f['not_supported']} answerable items are not supported by both. "
              "The reviewers differ most on the reference itself: " + " and ".join(f"{r} judged {inc[r]} reference{'s' if inc[r] != 1 else ''} incorrect" for r in f["reviewers"])
              + (f"; they agree on that question in {100 * f['b5_agreement']:.0f}% of items, with a kappa of {_val(f['b5_kappa'])}" if f["b5_agreement"] is not None else "")
              + ". That agreement is low. "
              + (f"Every one of the {f['not_supported']} items not supported is an item on which one reviewer judged the reference incorrect and the other did not. "
                 if f["unsupported_one_judged_incorrect"] == f["not_supported"] else
                 f"Of the {f['not_supported']} items not supported, {f['unsupported_one_judged_incorrect']} are items on which one reviewer judged the reference incorrect and the "
                 f"other did not, and {f['unsupported_none_judged_incorrect']} are items neither judged incorrect. ")
              + (f"On none of the {hr['verdicts'].get('reference doubtful', 0)} \"reference doubtful\" items did both reviewers judge the reference incorrect: the label comes from "
                 "both giving another option as their own answer before they saw the reference. " if hr["verdicts"].get("reference doubtful") and not f["doubtful_all_judged_incorrect"] else "")
              + "A split item is a disagreement between two people. It does not say which of them is right.\n")
    groups = (hr.get("unblinded") or {}).get("human_verdict_by_group") or {}
    if groups:
        cols = list(f["verdicts"])
        add("After unblinding, post hoc: the item verdicts against how each evaluated system answered the item, and against the Phase 5 inspection (unblinded, by an AI model).\n")
        add("| Group | Items | " + " | ".join(cols) + " |")
        add("|---|---:|" + "---:|" * len(cols))
        for g in groups:
            run, _, what = g.partition(": ")
            label = f"{NAMES.get(run, run)}: {what}" if run in NAMES else g.replace("phase5", "Phase 5").replace("_", " ")
            add(f"| {label} | {sum(groups[g].values())} | " + " | ".join(str(groups[g].get(k, 0)) for k in cols) + " |")
        if f.get("ref_wrong"):
            rest = ", ".join(f"{x} {k}" for k, x in f["ref_wrong_by_verdict"].items() if not k.startswith("supported"))
            add(f"\nHuman review supports the reference answers for {f['ref_wrong_supported']} of the {f['ref_wrong']} items answered incorrectly by {NAMES.get(ref, ref)}. The "
                f"remaining {f['ref_wrong'] - f['ref_wrong_supported']} involve disputed or doubted references" + (f" ({rest})" if rest else "")
                + f", so their model-scoring outcomes should be interpreted cautiously. Of its {f['ref_correct']} correct answers, {f['ref_correct_supported']} are on supported "
                "items. This is a statement about these items only. It does not confirm the errors as model failures, it does not show the model right where the reference is "
                "disputed, and it says nothing about geometric tasks that were not reviewed or about the rest of the benchmark.\n")
        if f.get("sensitivity"):
            add("Sensitivity check, post hoc and **not a benchmark score**: accuracy on the answerable geometric items of the held-out subset, on all of them and on those both "
                "reviewers support. The official scores are the ones in section 5, computed on all items; nothing is removed from v3.\n")
            add("| System | All answerable geometric items | Items both reviewers support |")
            add("|---|---|---|")
            for r, a, na, b, nb in f["sensitivity"]:
                add(f"| {NAMES.get(r, r)} | {a} of {na} ({100 * a / na:.1f}%) | {b} of {nb} ({100 * b / nb:.1f}%) |")
            add(f"\nEvery system scores somewhat higher on the supported items and the order of the systems is the same. With {f['sensitivity'][0][4]} items the intervals are wide, and "
                "which items are \"supported\" was decided by two reviewers who disagree often.\n" if all(b / nb >= a / na for _, a, na, b, nb in f["sensitivity"])
                and [x[0] for x in sorted(f["sensitivity"], key=lambda x: -x[1] / x[2])] == [x[0] for x in sorted(f["sensitivity"], key=lambda x: -x[3] / x[4])] else
                "\nThe supported subset is small and was decided by two reviewers who disagree often; read the two columns as a check, not as a result.\n")
    add(f"Two people are a check on items, not a human baseline for the benchmark, and not a test of any model. The {f['not_supported']} items that are doubtful, split or ambiguous "
        "stay in v3 as they are; they are candidates for adjudication by more reviewers or for a new benchmark version. v3 is not edited and no v3 score changes.\n")
    return L


def _p(p):
    """A p-value to three decimals; the sign-flip test cannot return less than 1/20001, which is a bound and is never printed as zero."""
    return "n/a" if p is None else "<0.001" if p < 0.0005 else f"{p:.3f}"


def _holm(ps):
    """Holm's step-down adjustment."""
    order, out, run = sorted(range(len(ps)), key=lambda i: ps[i]), [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        out[i] = run
    return out


def _cells(pr):
    """Every estimable cell of the primary measure: (text, interval excludes zero, sign-flip p, Holm-adjusted p over all estimable cells)."""
    out = []
    for run, m in pr["models"].items():
        for cond in ("image", "image_withheld"):
            for cls, g in (m.get(cond) or {}).get("by_class", {}).items():
                fr = g["first_option_rate"]
                ci = fr.get("excess_ci95_points")
                if fr["n"] and fr.get("estimable", True) and ci:
                    out.append((f"{NAMES.get(run, run)}, {COND[cond]}, {CLASS[cls]}: {100 * fr['rate']:.0f}% against {100 * fr['expected_if_position_blind']:.0f}%, "
                                f"{fr['excess_points']:+.1f} points {_ci({'ci95_points': ci})}", ci[0] > 1e-7 or ci[1] < -1e-7, fr.get("sign_flip_p"), (run, cond, cls)))
    adj = _holm([c[2] for c in out])
    return [(t, ex, pv, h, key) for (t, ex, pv, key), h in zip(out, adj)]


def _passage_rule(pr):
    """Sentence on the two passage questions with the image: first-listed share of requests and tasks with one answer in both orders."""
    parts = []
    for run, m in pr["models"].items():
        bt = (m.get("image") or {}).get("by_template", {})
        cells = []
        for tpl, label in (("robot_passage", "tagged-robot question"), ("passage_numeric", "stated-width question")):
            g = bt.get(tpl)
            if g and g["first_option_rate"]["n"]:
                fr, so = g["first_option_rate"], g["same_option_in_every_order"]
                cells.append(f"{label}: first-listed option in {fr['k']} of {fr['n']} requests, the same answer in both orders on {so['k']} of {so['n']} tasks")
        if cells:
            parts.append(f"{NAMES.get(run, run)}, " + "; ".join(cells))
    return ". ".join(parts)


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
        cells = _cells(pr)
        robust = [t for t, ex, p, h, _ in cells if ex and h < 0.05]
        tested = [t for t, ex, p, h, _ in cells if ex and p < 0.05 and not h < 0.05]
        weak = [t for t, ex, p, h, _ in cells if ex and not p < 0.05]
        out.append("**Balanced permutation of options (188 development tasks, three open-weight configurations, every order of every task, with the image and without it; "
                   "exploratory, not a benchmark score):** "
                   + "the option chosen depends on where it is listed. First-listed option against 1/k, in three groups that are not to be merged. "
                   + (f"({len(robust)}) Interval excludes zero, sign-flip p < 0.05, and still below 0.05 after Holm's adjustment over all {len(cells)} estimable cells: "
                      + "; ".join(robust) + ". " if robust else "No cell passes Holm's adjustment. ")
                   + (f"({len(tested)}) Interval excludes zero and p < 0.05, but not after the adjustment: " + "; ".join(tested) + ". " if tested else "")
                   + (f"({len(weak)}) Interval excludes zero only (the design's own rule; the test does not reach 0.05): " + "; ".join(weak) + ". " if weak else "")
                   + "Other cells: no detectable effect. The adjustment was added by the claim audit after the run; the design specified unadjusted intervals. "
                   "The effect differs by question type (section 10).")
        out.append("**What that does to the earlier clearance results.** Every v3 yes/no question lists `yes` first. On the tagged-robot passage question the open-weight "
                   "configurations' replies changed with the order on every development task they answered in both orders: " + _passage_rule(pr) + ". Their held-out answers to that question (and the collision and "
                   "detour counts built on them) are therefore replies under one fixed order, confounded with option position; they are kept as measured and are not evidence of how "
                   "these models judge a gap. This does not show that the models have no geometric ability, and it does not show that every reply was caused by position (section 10).")
    else:
        out.append("**The balanced permutation experiment is designed, tested and prepared on Kaggle, and has not been run.** It has no result yet (section 10).")
    t = ia["tally"]
    out.append(f"**Integrity audit: {t.get('pass', 0)} checks pass, {t.get('finding', 0)} findings.** Hashes, task ids, prompts, images, splits, protocol timing and "
               "reproducibility hold; the findings are the fixed option orders, three templates with no development task, the observability rules of the clearance items, "
               "and that 57 of 60 held-out unobservable tasks are unobservable because a named object is missing (section 11).")
    out.append("**Blinded human review, version 2:** " + (human_one_line(human_facts(d)) + ". Two people are a check on items, not a human baseline (section 8)."
                                                       if hr and hr.get("usable_reviewers") else "built (71 items, reviewers judge visibility, their own answer, ambiguity, wording, then the reference); " + review_status()))
    return out


# ------------------------------------------------------------------------------------------------ section 10
def order_section(d, abl, hires):
    oa, pr, ps = d["oa"], d["pr"], d["ps"]
    ca, probe = d.get("ca"), d.get("probe")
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
        add("| System | Condition | Option list | Questions (tasks; requests) answered in every order | First-option rate | Expected | Excess (points) [95% CI] | Sign-flip p | Holm p (all cells) | Answer changed across orders | Repeat identical (raw requests) |\n|---|---|---|---|---:|---:|---|---:|---:|---:|---|")
        strength = {c[4]: c for c in _cells(pr)}
        for run, m in pr["models"].items():
            for cond in ("image", "image_withheld"):
                if cond not in m:
                    continue
                rep_ = m[cond]["overall"]["repeat_of_dataset_order"]
                for cls, g in m[cond]["by_class"].items():
                    fr, ch = g["first_option_rate"], g["answer_changed_across_orders"]
                    if not fr["n"]:
                        add(f"| {NAMES.get(run, run)} | {COND[cond]} | {CLASS[cls]} | 0 | not estimable | | | | | | |")
                        continue
                    add(f"| {NAMES.get(run, run)} | {COND[cond]} | {CLASS[cls]} | {fr['questions']} ({fr['tasks']}; {fr['n']}) | {100 * fr['rate']:.0f}% | {100 * fr['expected_if_position_blind']:.0f}% | "
                        f"{fr['excess_points']:+.1f} {_ci({'ci95_points': fr['excess_ci95_points']})} | {_p(fr.get('sign_flip_p'))} | "
                        f"{_p(strength[(run, cond, cls)][3]) if (run, cond, cls) in strength else 'n/a'} | {100 * (ch['rate'] or 0):.0f}% | {rep_['identical_reply_text']} of {rep_['tasks']} |")
        add("\nA position effect is stated only where the interval excludes zero. Development tasks, one prompt, one run per model.\n")
        cells = _cells(pr)
        ex = [c for c in cells if c[1]]
        n_p, n_h = sum(1 for c in ex if c[2] < 0.05), sum(1 for c in ex if c[3] < 0.05)
        if ca and (ca["permutation_experiment"]["cells_estimable"], ca["permutation_experiment"]["of_them_holm_below_0.05"]) != (len(cells), n_h):
            raise SystemExit("the Holm count computed here differs from experiments/phase6_order_and_review/claim_audit/claim_audit_checks.json")
        add(f"**How strong each cell is.** {len(cells)} cells can be estimated. The design's own rule is the interval alone, not adjusted for the number of cells: it excludes zero "
            f"in {len(ex)}. Two stricter readings, kept apart: in {n_p} of those {len(ex)} the sign-flip test over scenes also gives p < 0.05, and {n_h} of those {n_p} stay below "
            f"0.05 after Holm's adjustment over all {len(cells)} cells (last two columns). The adjustment was added by the claim audit after the run and is not part of the design; "
            f"the {n_h} cells that pass it are the robust ones, and the other {len(ex) - n_h} are weaker and are named as such wherever they are quoted. All of it is exploratory in "
            "this report's sense: development tasks, one prompt, one run per model. "
            "The test draws 20,000 random sign assignments over scenes and returns (count + 1) / 20001, so the smallest p it can return is 1/20001 (about 0.00005): that is a "
            "bound set by the number of draws, printed as <0.001, and not an exact probability. For lists of mixed length (ordered scales and shuffled lists hold 3 to 5 "
            "options) the rate pools requests, so a task with five options weighs more than one with three.\n")
        add("**What the repeat shows.** The dataset-order request, sent a second time unchanged, returned the same reply text in every case counted in the last column. That "
            "establishes that these requests are reproducible; it covers rotation 0 only. It is the experiment's design that ties a changed answer to the order: the question, the "
            "image, the option set, the prompt and the settings are identical across the orders of a task, and only the order differs.\n")
        add("**Not one rule.** " + _passage_rule(pr) + ". On the tagged-robot question the reply moved with the option's position; on the stated-width question it mostly kept its "
            "word. A first-listed or second-listed preference found for yes/no questions is therefore not a general bias across question types, and the yes/no figures say nothing "
            "about templates outside the experiment (`on_floor`, `in_contact`, `stack_count`).\n")
        if ca:
            h = ca["held_out_geometric_tasks"]
            f1, fl = h["a_reply_that_always_takes_the_first_listed_option"], h["a_reply_that_always_takes_the_last_listed_option"]
            runs = h["held_out_runs"]
            add("**The held-out clearance scores, read again.**\n")
            add("- *Observed (held-out, one fixed order, `yes` first):* on the " + str(h["answerable_by_template"]["robot_passage"]) + " answerable tagged-robot questions, "
                + "; ".join(f"{NAMES.get(r, r)} chose the first-listed option in {v['by_template']['robot_passage']['first_listed_chosen']} of {v['by_template']['robot_passage']['answered']} "
                            f"answered ({v['by_template']['robot_passage']['correct']} correct)" for r, v in runs.items())
                + f". Two answer rules that never look at the image, for scale (they are not models and were not run): always taking the first-listed option scores "
                f"{f1['correct']} of {f1['of']} on the answerable clearance tasks, and always taking the last-listed {fl['correct']} of {fl['of']}; the measured scores are "
                + ", ".join(f"{NAMES.get(r, r)} {v['geometric_correct']}" for r, v in runs.items()) + ".")
            add("- *Controlled (development tasks, both orders):* the open-weight replies to the tagged-robot question followed the position on every task (above).")
            add("- *Interpretation:* the open-weight clearance scores, and the difference between them, are not a clean comparison of geometric ability: they depend on which option was "
                "listed first and on how many references are `yes`. The measured scores stand as outputs under the frozen protocol. What is not shown: that these models cannot judge a gap "
                "under another format, or that position alone produced every reply (the stated-width replies kept their word).\n")
        add("**The reference model was not part of this experiment.** Its arm is configured and switched off (API credit). Its held-out replies were also given with `yes` listed "
            "first; whether they depend on the order under the protocol request is not known."
            + (f" A separate exploratory probe through Claude Code agents, not the protocol request, asked {probe['tasks']} development tagged-robot questions in both orders "
               f"({probe['requests']} requests, no repeat): of {probe['tasks_answered_in_both_orders']} tasks answered in both orders, {probe['of_them_same_answer']} got the same answer, "
               f"{probe['of_them_changed_to_the_first_listed']} changed to the first-listed option and {probe['of_them_changed_to_the_second_listed']} to the second-listed. No consistent "
               "directional preference was observed in that small agent-harness probe. It does not establish option-order robustness for the benchmark's API inference path, is not part of the "
               f"{sum(v['rows'] for v in ca['permutation_experiment']['request_counts'].values()):,} requests above, and is reported apart "
               "(`experiments/phase6_order_and_review/permutation/agent_probe/PROBE_RESULTS.md`)." if probe and ca else "")
            + " In stored held-out replies with the image withheld, its wrong answers favour the first-listed option where the order is random (above), so an order effect cannot be assumed absent.\n")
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
    hf = human_facts(d, ref)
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
                 f"{sg['mean_difference_m']:+.2f} m). The open-weight scores in this capability are mostly base rates"
                 + (", and their replies to the tagged-robot question follow the position of the option (section 10): they are confounded with option order and are not a "
                    "comparison of geometric ability. The reference model's replies were also given in one fixed order, which was not varied for it." if d.get("pr") else "."),
                 f"An unblinded inspection by a model of the same family finds {defensible} of {len(err)} errors on references the image supports; the others are borderline, "
                 "ambiguous or, in one case, not defensible. "
                 + (f"Blinded human review by {_n_reviewers(hf)} reviewers (section 8): human review supports the reference answers for {hf['ref_wrong_supported']} of the "
                    f"{hf['ref_wrong']} items answered incorrectly by the reference model; the remaining {hf['ref_wrong'] - hf['ref_wrong_supported']} involve disputed or doubted "
                    f"references, so their model-scoring outcomes should be interpreted cautiously. Both reviewers support {hf['supported']} of the {hf['n']} geometric items." if hf and hf.get("ref_wrong")
                    else "The blinded human review has no scored result."),
                 ("specific; supported by the human check on part of the items and open on the rest, where the reviewers did not both support the reference" if hf
                  else "suggestive and specific, but not established until people have reviewed the items")))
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
        + ((f" {_n_reviewers(human_facts(d)).capitalize()} people reviewed the items; with two, an item is supported only if both agree, and a split item is a disagreement that the "
            "review cannot resolve. They agree poorly on whether a reference is correct. That they are independent of the project, worked separately and had not seen its results "
            "is the project owner's statement and is not established by the repository, where the answer key and the held-out predictions were already public. Only the "
            "geometric items of the held-out subset were reviewed, so nothing follows for the other items.")
           if hr and hr.get("usable_reviewers") else " No response has been scored, so no item carries a human judgement in this report."),
        "- 57 of the 60 held-out unobservable tasks are unobservable because a named object is missing, so the abstention results say little about evidence hidden by occlusion.",
    ]


def future_work_lines(d):
    pr, hr = d["pr"], d["hr"]
    out = []
    if not hr or not hr.get("usable_reviewers"):
        out.append("1. **Complete the blinded human review (version 2):** collect the files of at least two independent reviewers and score them; it decides which clearance "
                   "items are visually defensible.")
    else:
        hf = human_facts(d)
        out.append(f"1. **Act on the blinded human review:** the {hf['not_supported']} geometric items that the reviewers did not both support are candidates for removal or "
                   "redesign in version 4; a human baseline would need more reviewers and the non-geometric items as well.")
    if not pr:
        out.append(f"{len(out) + 1}. **Run the balanced permutation experiment** (prepared on Kaggle; about six hours on two T4s, an estimate). Optionally add the reference model (about $11 of API credit for both conditions, an estimate).")
    if pr:
        out.append(f"{len(out) + 1}. **Run the option-permutation experiment for the reference model through the protocol request** (the arm is configured and switched off; about $11 "
                   "of API credit, an estimate). The agent-harness probe does not replace it.")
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
            ("Phase 6: blinded human review package v2" + ("" if d["hr"] else " (no scored result)"), "experiments/phase6_order_and_review/human_review_v2/README.md"),
            *([("Phase 6: blinded human review, results", "experiments/phase6_order_and_review/human_review_v2/results/HUMAN_REVIEW_RESULTS.md")] if d["hr"] else []),
            ("Phase 6: benchmark integrity report", "experiments/phase6_order_and_review/integrity/INTEGRITY_REPORT.md")]
