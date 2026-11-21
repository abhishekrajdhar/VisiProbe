"""Markdown report for a cross-model comparison (and for the state where the second model could not be run)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import style as S
from .clearance import FLAG_LABELS


def _pc(d: Optional[Dict[str, Any]]) -> str:
    if not d or d.get("value") is None:
        return "n/a"
    ci = d.get("ci95") or [None, None]
    return (f"{100 * d['value']:.1f}% [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}] ({d['k']}/{d['n']})" + (" *" if d.get("low_n") else ""))


def _pts(ci: Optional[List[float]]) -> str:
    return "n/a" if not ci else f"[{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}]"


def _p(v: Optional[float]) -> str:
    return "n/a" if v is None else "<0.0001" if v < 0.0001 else f"{v:.4f}" if v < 0.01 else f"{v:.3f}"


def _rel(path: str, base: Path) -> str:
    return os.path.relpath(path, base)


def _pair_row(label: str, p: Dict[str, Any], holm_p: Optional[float] = None, with_holm: bool = False) -> str:
    if not p or not p.get("n"):
        return f"| {label} | 0 | | | | | | | |" + (" |" if with_holm else "")
    t = p["table"]
    row = (f"| {label} | {p['n']} | {_pc(p['a'])} | {_pc(p['b'])} | {100 * p['difference_a_minus_b']:+.1f} | "
           f"{_pts(p['difference_ci95_cluster_bootstrap'])} | {t['only_a_correct']} / {t['only_b_correct']} | {_p(p['cluster_permutation_p'])} | "
           f"{_p(p['mcnemar_exact_p'])} |")
    return row + (f" {_p(holm_p)} |" if with_holm else "")


def _model_table(add, comp: Dict[str, Any]) -> None:
    add("| | Model A | Model B |\n|---|---|---|")
    a, b = comp["a"], comp["b"]
    rows = [("Label", "label"), ("Provider", "provider"), ("Model identifier", "model"), ("Version reported by the API", "model_versions_reported"),
            ("Request parameters", "params"), ("Results folder", "results_root"), ("Run status", "status"), ("Tasks sent", "n_tasks"),
            ("Replies scored", "n_scored"), ("Failed calls", "n_failed"), ("Failure types", "failures"), ("Replies the parser could not read", "unparsed_replies")]
    for title, key in rows:
        fmt = lambda v: "none" if v in (None, {}, []) else f"`{v}`" if key in ("model", "params", "results_root") else str(v)  # noqa: E731
        add(f"| {title} | {fmt(a.get(key))} | {fmt(b.get(key))} |")
    add("")


def _clearance_section(add, clearance: Optional[Dict[str, Any]], gallery: List[Dict[str, Any]], out_dir: Path, number: str = "10") -> None:
    add(f"## {number}. Geometric clearance\n")
    if not clearance or not clearance.get("models"):
        add("_No clearance analysis available._\n")
        return
    add(f"{clearance['n_clearance_tasks']} clearance questions were evaluated ({clearance['n_answerable']} answerable: "
        f"{clearance['n_passage_answerable']} passability, {clearance['n_gap_bin_answerable']} clearance-bin, the rest compare two gaps). "
        f"{clearance['note']}\n")
    models = clearance["models"]
    add("### Passability: false passes and false fails\n")
    add("| Model | Correct | False fail (gap wide enough, answered no) | False pass (gap too narrow, answered yes) | Abstained or unreadable |\n|---|---|---|---|---|")
    for m in models:
        ps = clearance["per_model"][m]["passability"]
        add(f"| {m} | {_pc(ps['accuracy'])} | {_pc(ps['false_fail'])} | {_pc(ps['false_pass'])} | {ps['abstained_or_unparsed']} |")
    add("")

    if any(clearance["per_model"][m].get("answers_by_template") for m in models):
        add("### Which answers each model gave, by question type (added after the results were seen)\n")
        add("A model that gives the same answer to every question of a type is not judging the gap: its score on that type is then the share of "
            "questions for which that answer happens to be right, and every breakdown of that score by gap width, angle or visibility reflects "
            "the answer key, not the model.\n")
        add("| Model | Question type | Reference: yes / no | Answered yes | Answered no | Abstained | Distinct answers given |\n|---|---|---|---:|---:|---:|---:|")
        names = {"robot_passage": "width read from the robot in the image", "passage_numeric": "width stated in the question"}
        for m in models:
            for tpl, rec in clearance["per_model"][m].get("answers_by_template", {}).items():
                g = rec["given"]
                add(f"| {m} | {names.get(tpl, tpl)} | {rec['reference']['yes']} / {rec['reference']['no']} | {g['yes']} | {g['no']} | {g['ABSTAIN']} | "
                    f"{rec['distinct_answers_given']}{' (constant)' if rec['distinct_answers_given'] <= 1 else ''} |")
        add("")

    def table(title: str, key: str, lead: str) -> None:
        cols = []
        for m in models:
            for k in clearance["per_model"][m].get(key, {}):
                if k not in cols:
                    cols.append(k)
        if not cols:
            return
        add(f"### {title}\n")
        add(lead + "\n")
        add("| Model | " + " | ".join(cols) + " |\n|---|" + "---|" * len(cols))
        for m in models:
            add(f"| {m} | " + " | ".join(_pc(clearance["per_model"][m].get(key, {}).get(c)) for c in cols) + " |")
        add("")
    table("By gap-to-requirement ratio", "by_gap_to_requirement_ratio",
          "Accuracy on passability questions. A ratio of 1 is the yes/no threshold; the generator rejects questions within 15% of it.")
    table("By actual gap width", "by_gap_width", "Accuracy on passability questions, grouped by the measured gap.")
    table("By camera view", "by_view", "v0 to v2 are cameras; a_part and a_full are view 0 with a screen added.")
    table("By alignment of the gap with the line of sight", "by_alignment_with_line_of_sight",
          "Thirds of the passability items. High alignment means the gap points away from the camera and is foreshortened.")
    table("By apparent length of the gap in the image", "by_apparent_gap_length", "Thirds of the passability items by projected length.")
    table("By camera distance", "by_camera_distance", "Thirds of the passability items by distance from the camera to the gap.")

    add("### Do errors cluster near the threshold?\n")
    add("| Model | Errors | Of them near the threshold | Error rate near the threshold | Error rate away from it | Widest passable gap answered 'no' (ratio) |\n|---|---:|---:|---|---|---:|")
    for m in models:
        th = clearance["per_model"][m]["threshold"]
        add(f"| {m} | {th['errors']} | {th['errors_near_threshold']} | {_pc(th['error_rate_near_threshold'])} | "
            f"{_pc(th['error_rate_away_from_threshold'])} | {th['largest_ratio_answered_wrong'] if th['largest_ratio_answered_wrong'] is not None else 'n/a'} |")
    add("\n\"Near\" means the gap is within 30% of the requirement.\n")

    add("### Model errors versus potentially ambiguous items\n")
    add("An item is flagged when a fixed rule says the benchmark itself may make it hard: " +
        "; ".join(f"**{k.replace('_', ' ')}** ({v})" for k, v in FLAG_LABELS.items()) + ". "
        f"{clearance['n_potentially_ambiguous']} of {clearance['n_answerable']} answerable clearance items carry at least one flag "
        f"({', '.join(f'{k.replace(chr(95), chr(32))}: {v}' for k, v in clearance['flag_counts'].items())}).\n")
    add("| Model | Error rate on unflagged items | Error rate on flagged items | " + " | ".join(f"{f.replace('_', ' ')}: flagged / not" for f in FLAG_LABELS) + " |\n|---|---|---|" + "---|" * len(FLAG_LABELS))
    for m in models:
        pm = clearance["per_model"][m]
        cv = pm["clear_versus_potentially_ambiguous"]
        add(f"| {m} | {_pc(cv['clear_items']['error_rate'])} | {_pc(cv['potentially_ambiguous_items']['error_rate'])} | "
            + " | ".join(f"{_pc(pm['by_flag'][f]['flagged'])} / {_pc(pm['by_flag'][f]['not_flagged'])}" for f in FLAG_LABELS) + " |")
    add("\nPassability items only. Errors on unflagged items cannot be put down to the flagged properties; errors on flagged items "
        "may be the model's or the item's. No human has answered these questions, so neither reading is established.\n")
    if clearance.get("paired"):
        pr = clearance["paired"]
        ea = pr["error_attribution"]
        add(f"Both models were scored on the same passability items. Missed by both: {len(ea['missed_by_both'])} "
            f"({len(ea['missed_by_both_and_flagged'])} flagged, {len(ea['missed_by_both_and_not_flagged'])} not flagged); "
            f"missed only by {pr['a']}: {len(ea['missed_only_by_a'])}; missed only by {pr['b']}: {len(ea['missed_only_by_b'])}. {ea['reading']}.\n")
        add("| Scope | Tasks | " + pr["a"] + " | " + pr["b"] + " | Difference (points) | 95% CI | Only A / only B correct | Permutation p | McNemar p |\n|---|---:|---|---|---:|---|---|---:|---:|")
        add(_pair_row("Passability", pr["passability"]))
        add(_pair_row("All clearance questions", pr["all_clearance"]))
        add("")
    add("### Clearance bins and repeated gaps\n")
    add("| Model | Clearance-bin accuracy | Placed in a narrower bin | Placed in a wider bin | Same gap asked twice: pairs | ...answered differently |\n|---|---|---:|---:|---:|---:|")
    for m in models:
        pm = clearance["per_model"][m]
        add(f"| {m} | {_pc(pm['clearance_bins']['accuracy'])} | {pm['clearance_bins']['placed_in_a_narrower_bin']} | {pm['clearance_bins']['placed_in_a_wider_bin']} | "
            f"{pm['same_gap_asked_twice']['pairs']} | {pm['same_gap_asked_twice']['different_answers']} |")
    add("")
    if gallery:
        add("### Gallery of misjudged clearances\n")
        add(f"{len(gallery)} panels in `{_rel(str(Path(gallery[0]['panel']).parent), out_dir)}/`: every clearance item at least one model got wrong. "
            "The yellow line is the measured gap; the two objects are outlined. Three examples:\n")
        picks = sorted(gallery, key=lambda g: (len(g["flags"]), -(g.get("ratio") or 0)))
        for g in picks[:2] + picks[-1:]:
            add(f"**{g['task_id']}** ({g['template']}; flags: {', '.join(g['flags']) or 'none'})\n")
            add(f"![{g['task_id']}]({_rel(g['panel'], out_dir)})\n")


def write_comparison_report(out_dir: Path, comp: Dict[str, Any], clearance: Optional[Dict[str, Any]], gallery: List[Dict[str, Any]],
                            context: Dict[str, Any]) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    L: List[str] = []
    add = L.append
    a, b = comp["a"]["label"], comp["b"]["label"]
    compared = comp.get("status") in ("ok", "compared_with_disclosed_differences")
    add("# VisiProbe: cross-model comparison\n")
    add(f"_Generated {time.strftime('%Y-%m-%d %H:%M')}. Model A: `{a}` from `{comp['a']['results_root']}`. Model B: `{b}` from "
        f"`{comp['b']['results_root']}`. Every number is read from machine-written files; model A's files are read, never written._\n")
    if compared and comp["comparability"]["simulated"]:
        add("> ## SIMULATED\n> At least one of the two runs comes from the mock provider. This is a software test, not a finding.\n")
    if not compared:
        add(f"> ## NO COMPARISON: `{b}` HAS NOT BEEN EVALUATED\n> {context.get('b_not_run_reason') or comp.get('reason')}\n>\n"
            f"> Nothing below compares two models. No other model was substituted, and no number for `{b}` exists. "
            f"Sections that need both models say so; the clearance analysis covers `{a}` alone.\n")
    elif comp["status"] != "ok":
        add("> **The two runs differ in ways that matter:** " + "; ".join(comp["comparability"]["problems"]) + "\n")

    add("## 1. What is compared\n")
    _model_table(add, comp)
    if context.get("b_check"):
        chk = context["b_check"]
        add(f"Provider check for `{b}` ({chk.get('checked_at', 'time not recorded')}): " + ("passed" if chk.get("passed") else "**not passed**; failing steps: "
            + ", ".join(s for s, d in chk.get("steps", {}).items() if not d.get("ok"))) + ".\n")
    add("## 2. Comparability\n")
    if compared:
        cp = comp["comparability"]
        add(f"- Same task ids: **{'yes' if cp['same_task_ids'] else 'NO'}** ({cp['n_common']} common; task-list hash `{cp['task_ids_sha256']}`).")
        add(f"- Same prompt: fingerprint `{cp['prompt_fingerprint']}`. Split: {cp['split_a']} / {cp['split_b']}.")
        add(f"- Frozen protocols: `{cp['protocol_a']}` and `{cp['protocol_b']}`."
            + ("" if not cp.get("shared_code") else f" Request-building, parsing, scoring and metric files pinned by both: "
               f"{len(cp['shared_code']['files_pinned_by_both'])}, of which {len(cp['shared_code']['differing'])} differ."))
        add(f"- Pairs scored by both models: {comp['n_pairs_scored_by_both']}; pairs left out because a call failed for either model: "
            f"{comp['n_pairs_excluded_for_failed_calls']}.")
        add("- Problems found: " + ("none." if not cp["problems"] else "; ".join(cp["problems"]) + ".") + "\n")
    else:
        add("Not applicable until both models have results.\n")

    add("## 3. Analysis plan (fixed before any result for model B existed)\n")
    plan = comp["plan"]
    add(f"- **Primary:** {plan['primary']}.\n- **Decision rule:** {plan['decision_rule']}.")
    for s in plan["secondary"]:
        add(f"- Secondary: {s}.")
    for s in plan["exploratory"]:
        add(f"- Exploratory: {s}.")
    add(f"- Failed calls: {plan['failures']}.\n")

    head = f"| Scope | Tasks | {a} | {b} | Difference A - B (points) | 95% CI (scenes resampled) | Only A / only B correct | Permutation p | McNemar p |"
    sep = "|---|---:|---|---|---:|---|---|---:|---:|"
    if compared:
        add("## 4. Primary comparison: overall accuracy\n")
        add(head + "\n" + sep)
        add(_pair_row("All tasks", comp["overall"]))
        add(_pair_row("All tasks, failed calls counted as wrong", comp["overall_strict_failures_as_wrong"]))
        add(_pair_row("Answerable tasks", comp["answerable"]))
        v, es = comp["verdict"], comp["overall"]["effect_sizes"]
        add(f"\n**Result: {v['statement']}.** Difference {100 * v['primary_difference_a_minus_b']:+.1f} points, 95% interval {_pts(v['ci95'])}, "
            f"permutation p = {_p(v['cluster_permutation_p'])}, exact McNemar p = {_p(v['mcnemar_exact_p'])}.")
        share = es["share_of_discordant_pairs_won_by_a"]
        add(f"Effect sizes: {comp['overall']['discordant_pairs']} discordant pairs"
            + ("" if not share else f", of which {a} won {100 * share['value']:.0f}% (exact 95% interval {100 * share['ci95_exact'][0]:.0f}% to {100 * share['ci95_exact'][1]:.0f}%)")
            + f"; matched odds ratio {es['matched_odds_ratio_a_over_b'] if es['matched_odds_ratio_a_over_b'] is not None else 'not defined (B won no pair)'}; "
            f"Cohen's g {es['cohens_g']}.\n")

        add("## 5. Per capability\n")
        add(head + " Holm-adjusted p |\n" + sep + "---:|")
        hp = comp["secondary_family_holm_adjusted_p"]
        for c in list(comp["by_capability"]):
            add(_pair_row(S.CATEGORY_LABELS.get(c, c), comp["by_capability"][c], hp.get(c), True))
        add(_pair_row("Reasoning, four capabilities pooled", comp["reasoning"], hp.get("reasoning"), True))
        add("\nAnswerable tasks only. `*` marks cells under 30 tasks. Holm adjustment covers the five capability rows, the pooled "
            "reasoning row and the abstention row of section 7. A row counts as a difference only if its interval excludes zero "
            "and its adjusted p is below 0.05.\n")

        add("## 6. Recognition versus reasoning\n")
        rv = comp["recognition_vs_reasoning"]
        add("| Model | Recognition control (chance-corrected) | Reasoning, pooled (chance-corrected) | Gap | 95% CI | Interval above zero |\n|---|---:|---:|---:|---|---|")
        for label, key in ((a, "a"), (b, "b")):
            p = rv[key]
            if p:
                add(f"| {label} | {p['recognition']['chance_corrected']:.2f} (n={p['n_recognition']}) | {p['reasoning']['chance_corrected']:.2f} (n={p['n_reasoning']}) | "
                    f"{p['difference']:+.2f} | {'n/a' if not p['difference_ci95'] else '[%+.2f, %+.2f]' % tuple(p['difference_ci95'])} | {'yes' if p['interval_above_zero'] else 'no'} |")
        gd = rv["difference_of_gaps_a_minus_b"]
        if gd.get("value") is not None:
            add(f"\nDifference between the two gaps (A minus B): {gd['value']:+.2f}, 95% interval "
                f"{'n/a' if not gd['ci95_cluster_bootstrap'] else '[%+.2f, %+.2f]' % tuple(gd['ci95_cluster_bootstrap'])}"
                f"{'' if gd.get('ci_excludes_zero') else '; the interval includes zero, so the gaps are not distinguishable at this sample size'}.\n")

        add("## 7. Abstention\n")
        add(head + " Holm-adjusted p |\n" + sep + "---:|")
        add(_pair_row("Unobservable tasks: abstained", comp["abstention_on_unobservable"], hp.get("abstention_on_unobservable"), True))
        oa = comp["over_abstention_on_answerable"]
        add(f"\nAbstained on answerable tasks: {a} {_pc(oa['a'])}; {b} {_pc(oa['b'])}. Almost all unobservable tasks name an object that is "
            "completely hidden, a case the prompt describes, so this measures instructed detection of a missing referent.\n")

        add("## 8. Image present versus image withheld\n")
        ivb = comp["image_vs_blind"]
        add("| Model | Tasks | With image | Without image | Difference (points) | 95% CI |\n|---|---:|---:|---:|---:|---|")
        for label, key in ((a, "a"), (b, "b")):
            c = ivb.get(key)
            if c and c.get("n_common"):
                add(f"| {label} | {c['n_common']} | {100 * c['accuracy_a']:.1f}% | {100 * c['accuracy_b']:.1f}% | {100 * c['difference_a_minus_b']:+.1f} | {_pts(c['difference_ci95_cluster_bootstrap'])} |")
            else:
                add(f"| {label} | | | not run | | |")
        if ivb.get("difference_of_image_benefits_a_minus_b"):
            d = ivb["difference_of_image_benefits_a_minus_b"]
            bb = ivb["blind_a_versus_blind_b"]
            add(f"\nDifference between the two image benefits (A minus B): {100 * d['value']:+.1f} points, 95% interval {_pts(d['ci95_cluster_bootstrap'])} "
                f"(n={d['n']}). Without the image, on the same tasks: {a} {_pc(bb['a'])}, {b} {_pc(bb['b'])}, difference "
                f"{100 * bb['difference_a_minus_b']:+.1f} points {_pts(bb['difference_ci95_cluster_bootstrap'])}.\n")
        add("")

        add("## 9. Task-level view\n")
        t, ag = comp["overall"]["table"], comp["agreement"]
        add(f"| | {b} correct | {b} wrong |\n|---|---:|---:|\n| **{a} correct** | {t['both_correct']} | {t['only_a_correct']} |\n| **{a} wrong** | {t['only_b_correct']} | {t['both_wrong']} |\n")
        add(f"Same correctness on {100 * ag['same_correctness']:.1f}% of tasks (Cohen's kappa {ag['cohens_kappa_of_correctness']}); same answer on "
            f"{100 * ag['same_answer']:.1f}%. Errors: {ag['errors_a']} for {a}, {ag['errors_b']} for {b}, {ag['errors_shared']} shared "
            f"(overlap {ag['error_overlap_jaccard']})."
            + ("" if not ag.get("both_wrong_with_the_same_answer") else
               f" Where both were wrong, they gave the same answer on {ag['both_wrong_with_the_same_answer']['k']} of {ag['both_wrong_with_the_same_answer']['n']} tasks.") + "\n")
        for title, key in ((f"Only {a} correct", "only_a_correct"), (f"Only {b} correct", "only_b_correct")):
            rows = comp["discordant_tasks"][key]
            add(f"**{title}: {len(rows)} tasks.**" + ("" if not rows else " " + "; ".join(
                f"{r['task_id']} ({r['template']}: reference {r['reference_answer']}, {a} {r['answer_a']}, {b} {r['answer_b']})" for r in rows[:40])
                + (" ..." if len(rows) > 40 else "")) + "\n")
        add("| Template | Tasks | " + a + " correct | " + b + " correct | Only A | Only B |\n|---|---:|---:|---:|---:|---:|")
        for tpl, r in comp["by_template"].items():
            add(f"| {tpl} | {r['n']} | {r['a_correct']} | {r['b_correct']} | {r['only_a_correct']} | {r['only_b_correct']} |")
        add("")
    else:
        for title in ("4. Primary comparison: overall accuracy", "5. Per capability", "6. Recognition versus reasoning", "7. Abstention",
                      "8. Image present versus image withheld", "9. Task-level view"):
            add(f"## {title}\n\nNot available: `{b}` has no results.\n")

    _clearance_section(add, clearance, gallery, out_dir)

    add("## 11. Failed calls and exclusions\n")
    for side in (comp["a"], comp["b"]):
        add(f"- `{side['label']}`: {side['n_tasks']} tasks sent, {side['n_scored']} scored, {side['n_failed']} failed {side['failures'] or ''}; "
            f"{side['unparsed_replies']} scored replies the parser could not read (counted as incorrect).")
    add("\nFailed calls are listed in each results folder under `logs/api_failures.jsonl` and are never scored as wrong answers "
        "in the paired analysis; the strict row in section 4 shows the result if they are.\n")

    add("## 12. Limits\n")
    add("- One response per task per model: run-to-run variance is not measured, so a small difference may be noise within a model.\n"
        "- 300 tasks: the paired interval is the honest statement of what this sample can and cannot distinguish.\n"
        "- Providers differ in reasoning controls and image preprocessing; each ran at its documented medium or default setting, "
        "recorded in section 1.\n"
        "- The recognition control is easy by construction; there is no human baseline; images are synthetic.\n"
        "- Secondary and exploratory tables are many; only the primary comparison is a pre-specified test.\n"
        "- Nothing here supports claims about cognition, general reasoning, other models or real footage.\n")

    add("## 13. Reproduction\n")
    add("```bash\n" + "\n".join(context.get("commands", [])) + "\n```\n")
    path = out_dir / "COMPARISON_REPORT.md"
    path.write_text("\n".join(L), encoding="utf-8")
    return path


# ----------------------------------------------------------------------------------------------------------------------
# several models against one reference
# ----------------------------------------------------------------------------------------------------------------------
def _provenance_lines(add, model: Dict[str, Any], why_not_run: Optional[str] = None) -> None:
    if not model.get("has_results"):
        add(f"**{model['label']}**: **not run.** {why_not_run or 'No results folder.'}\n")
        return
    det, loc = model.get("model_details") or {}, model.get("local_inference") or {}
    chk = model.get("provider_check") or {}
    add(f"**{model['label']}**: provider `{model.get('provider')}`, model identifier `{model.get('model')}`, version reported with every reply: "
        f"{', '.join('`%s`' % v for v in (model.get('model_versions_reported') or [])) or 'n/a'}. Run status: {model.get('status') or 'not run'}; "
        f"{model.get('n_scored')} of {model.get('n_tasks')} tasks scored, {model.get('n_failed')} failed {model.get('failures') or ''}. "
        f"Protocol: `{model.get('protocol_file')}`" + (f" (sha256 `{str(model.get('protocol_sha256'))[:16]}`, frozen {model.get('protocol_frozen_at')})" if model.get("protocol_sha256") else "")
        + f". Prompt `{model.get('prompt_fingerprint')}`, task-list hash `{model.get('task_ids_sha256')}`. Provider check: "
        + ("passed" if chk.get("passed") else "not passed" if chk else "no record") + (f" ({chk.get('checked_at')})" if chk.get("checked_at") else "") + ".")
    if det.get("commit_sha"):
        v = det.get("versions") or {}
        add(f"  - Checkpoint `{det.get('repo_id')}` at commit `{det.get('commit_sha')}`; licence {det.get('license') or det.get('license_name')}; gated: {det.get('gated')}.")
        add(f"  - Loaded as `{det.get('model_class')}` in {det.get('dtype_requested')}; quantization: `{json.dumps(det.get('quantization'))}`; "
            f"{det.get('quantized_linear_layers')} quantized linear layers; parameter precisions {det.get('parameter_dtypes')}; all parameters on the GPU: {det.get('all_parameters_on_gpu')}.")
        add(f"  - Hardware: {det.get('gpu_name')}; VRAM after loading {det.get('vram_after_load_mb')} MB, peak during the run {loc.get('peak_vram_mb')} MB; "
            f"load {det.get('load_seconds')} s; median {loc.get('median_seconds_per_request')} s per request (90th percentile {loc.get('p90_seconds')} s); "
            f"{loc.get('total_generation_minutes')} minutes of generation.")
        add(f"  - Libraries: transformers {v.get('transformers')}, torch {v.get('torch')}, bitsandbytes {v.get('bitsandbytes')}, accelerate {v.get('accelerate')}.")
        add(f"  - Image preprocessing (the checkpoint's own processor `{det.get('processor_class')}`): `{json.dumps(det.get('image_preprocessing'))[:600]}`"
            + (f"; call arguments `{json.dumps(det.get('processor_call_arguments'))}`" if det.get("processor_call_arguments") else "") + ".")
        add(f"  - Generation: `{json.dumps(det.get('generation'))}`; chat template hash `{det.get('chat_template_sha256')}`.")
    elif model.get("params"):
        add(f"  - Request parameters: `{json.dumps(model.get('params'))}`.")
    add("")


def write_cross_model_report(out_dir: Path, cm: Dict[str, Any], clearance: Optional[Dict[str, Any]], gallery: List[Dict[str, Any]],
                             context: Dict[str, Any]) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    L: List[str] = []
    add = L.append
    ref = cm["reference"]
    rows = cm["summary"]
    add("# VisiProbe: cross-model report\n")
    add(f"_Generated {time.strftime('%Y-%m-%d %H:%M')}. Reference model: `{ref}`. Every number is read from machine-written files; "
        f"the reference model's files are read, never written. Brackets are Wilson 95% intervals unless a column says otherwise._\n")
    incomplete = [r for r in rows if r["n_tasks"] and not r["complete"]]
    missing = [r["label"] for r in rows if not r["n_tasks"]]
    if missing:
        add("> ## NOT EVALUATED: " + ", ".join(f"`{m}`" for m in missing) + "\n> " + "; ".join(f"{k}: {str(v).rstrip('.')}" for k, v in (context.get("not_run") or {}).items())
            + ".\n>\n> No number is shown for a model that was not evaluated. Nothing was substituted.\n")
    if incomplete:
        add("> ## INCOMPLETE RUNS\n> " + "; ".join(f"`{r['label']}`: {r['n_scored']} of {r['n_tasks']} tasks scored" for r in incomplete)
            + ". Rates below are over the scored tasks of each model; paired comparisons use only tasks both models were scored on.\n")
    add(f"> **What this report does not claim.** {cm['no_causal_claim']}\n")

    add("## 1. Models and how each was run\n")
    for m in cm["models"]:
        _provenance_lines(add, m, (context.get("not_run") or {}).get(m["label"]))
    add("Times recorded by a hosted notebook (provider check, run start and end of locally run models) are UTC; the others are local time.\n")

    add("## 2. Results per model\n")
    cols = [("Overall", "overall"), ("Recognition control", "recognition"), ("Spatial", "spatial_reasoning"), ("Physical", "physical_reasoning"),
            ("Occlusion", "occlusion_reasoning"), ("Geometric", "geometric_reasoning"), ("Correct abstention", "correct_abstention"),
            ("False confident answers", "false_confident"), ("Image withheld (answerable)", "image_withheld_answerable")]
    add("| Model | Tasks scored | " + " | ".join(c for c, _ in cols) + " |\n|---|---|" + "---|" * len(cols))
    for r in rows:
        if not r["n_tasks"]:
            add(f"| {r['label']} | not run | " + " | ".join("" for _ in cols) + " |")
            continue
        add(f"| {r['label']} | {r['n_scored']} / {r['n_tasks']} | " + " | ".join(_pc(r.get(k)) for _, k in cols) + " |")
    add("\nOverall: correct answer, or abstention when the evidence is not in the image. Capability columns: answerable tasks. Correct abstention: "
        "unobservable tasks on which the model abstained. False confident answers: wrong answers given with stated confidence of at least "
        f"{cm['threshold']}, over all scored tasks (lower is better). `*` marks cells under 30 tasks.\n")
    add("| Model | Abstained on answerable tasks | Replies with a stated confidence | Replies the parser could not read | Replies cut off by the token limit | Failed calls |\n|---|---|---|---:|---:|---:|")
    for r in rows:
        if r["n_tasks"]:
            add(f"| {r['label']} | {_pc(r['abstained_on_answerable'])} | {_pc(r['confidence_reported'])} | {r['unreadable_replies']} | {r['truncated_replies']} | {r['n_failed']} |")
    add("")
    if any(r.get("image_withheld_answerable") for r in rows):
        add("Image withheld (the same tasks, no image sent; the prompt then says: \"the image is withheld on purpose. Give your single best "
            "guess from the question text alone and do not abstain\"):\n")
        add("| Model | Answerable tasks correct | Abstained on answerable tasks | Correct when it did answer | Abstained on unobservable tasks |\n|---|---|---|---|---|")
        for r in rows:
            if r.get("image_withheld_answerable"):
                add(f"| {r['label']} | {_pc(r['image_withheld_answerable'])} | {_pc(r.get('image_withheld_abstained_on_answerable'))} | "
                    f"{_pc(r.get('image_withheld_accuracy_when_answering'))} | {_pc(r.get('image_withheld_abstained_on_unobservable'))} |")
        add("\nA model that abstains without the image scores zero on those tasks in the first column; the second and third columns separate "
            "declining to guess from guessing wrongly. Abstaining in this condition goes against the instruction quoted above.\n")

    add(f"## 3. Paired comparisons with {ref}\n")
    add("Same task ids for both models in every row. The interval resamples whole base scenes; the permutation test flips, scene by scene, "
        "which model the net wins belong to; McNemar's exact test is shown for reference and treats tasks as independent. "
        "A model is called better only if the interval excludes zero.\n")
    for label, comp in cm["pairs"].items():
        add(f"### {ref} versus {label}\n")
        cp = comp.get("comparability") or {}
        add(f"Tasks scored by both: {comp.get('n_pairs_scored_by_both')} (excluded because a call failed for either model: {comp.get('n_pairs_excluded_for_failed_calls')}). "
            f"Same task ids: {'yes' if cp.get('same_task_ids') else 'NO'}; same prompt: `{cp.get('prompt_fingerprint')}`."
            + ("" if not cp.get("problems") else " **Differences that matter: " + "; ".join(cp["problems"]) + ".**") + "\n")
        head = f"| Scope | Tasks | {ref} | {label} | Difference (points) | 95% CI (scenes resampled) | Only {ref} / only {label} correct | Permutation p | McNemar p | Holm-adjusted p |"
        add(head + "\n|---|---:|---|---|---:|---|---|---:|---:|---:|")
        hp = comp.get("secondary_family_holm_adjusted_p") or {}
        add(_pair_row("**All tasks (primary)**", comp["overall"], None, True))
        add(_pair_row("Recognition control", comp["by_capability"].get("recognition_control"), hp.get("recognition_control"), True))
        for c in ("spatial_reasoning", "physical_reasoning", "occlusion_reasoning", "geometric_reasoning"):
            add(_pair_row(S.CATEGORY_LABELS.get(c, c), comp["by_capability"].get(c), hp.get(c), True))
        add(_pair_row("Reasoning, pooled", comp["reasoning"], hp.get("reasoning"), True))
        add(_pair_row("Correct abstention (unobservable tasks)", comp["abstention_on_unobservable"], hp.get("abstention_on_unobservable"), True))
        add(_pair_row("All tasks, failed calls counted as wrong", comp["overall_strict_failures_as_wrong"], None, True))
        fc = comp.get("false_confident") or {}
        if fc.get("n"):
            add(f"\nFalse confident answers (lower is better): {ref} {_pc(fc['a'])}, {label} {_pc(fc['b'])}; difference {100 * fc['difference_a_minus_b']:+.1f} points, "
                f"95% interval {_pts(fc['difference_ci95_cluster_bootstrap'])}, permutation p {_p(fc['cluster_permutation_p'])}.")
        v, es = comp["verdict"], comp["overall"]["effect_sizes"]
        share = es.get("share_of_discordant_pairs_won_by_a")
        add(f"\n**Primary result: {v['statement']}** ({100 * v['primary_difference_a_minus_b']:+.1f} points, {_pts(v['ci95'])}, permutation p {_p(v['cluster_permutation_p'])}). "
            f"Effect sizes: {comp['overall']['discordant_pairs']} discordant tasks"
            + ("" if not share else f", {100 * share['value']:.0f}% of them won by {ref} (exact 95% interval {100 * share['ci95_exact'][0]:.0f}% to {100 * share['ci95_exact'][1]:.0f}%)")
            + f"; matched odds ratio {es['matched_odds_ratio_a_over_b'] if es['matched_odds_ratio_a_over_b'] is not None else 'not defined'}; Cohen's g {es['cohens_g']}.")
        rv = comp["recognition_vs_reasoning"]
        gd = rv["difference_of_gaps_a_minus_b"]
        if rv.get("a") and rv.get("b"):
            add(f"Recognition-versus-reasoning gap, chance-corrected: {ref} {rv['a']['difference']:+.2f}, {label} {rv['b']['difference']:+.2f}; difference between the gaps "
                f"{gd.get('value')}, 95% interval {gd.get('ci95_cluster_bootstrap')}.")
        ivb = comp["image_vs_blind"]
        parts = []
        for who, key in ((ref, "a"), (label, "b")):
            c = ivb.get(key)
            if c and c.get("n_common"):
                parts.append(f"{who} {100 * c['accuracy_a']:.1f}% with the image and {100 * c['accuracy_b']:.1f}% without ({100 * c['difference_a_minus_b']:+.1f} points, {_pts(c['difference_ci95_cluster_bootstrap'])}, n={c['n_common']})")
        if parts:
            add("Image present versus withheld, answerable tasks: " + "; ".join(parts) + "."
                + ("" if not ivb.get("difference_of_image_benefits_a_minus_b") else
                   f" Difference between the two image benefits: {100 * ivb['difference_of_image_benefits_a_minus_b']['value']:+.1f} points, "
                   f"{_pts(ivb['difference_of_image_benefits_a_minus_b']['ci95_cluster_bootstrap'])}."))
        ag, t = comp["agreement"], comp["overall"]["table"]
        add(f"Task level: both correct {t['both_correct']}, only {ref} {t['only_a_correct']}, only {label} {t['only_b_correct']}, both wrong {t['both_wrong']}; "
            f"same answer on {100 * ag['same_answer']:.1f}% of tasks; {ag['errors_shared']} errors shared.\n")
    for label, why in (cm.get("not_compared") or {}).items():
        add(f"### {ref} versus {label}\n\nNot available: {why}.\n")

    _clearance_section(add, clearance, gallery, out_dir, "4")
    if clearance and clearance.get("versus_reference"):
        vr = clearance["versus_reference"]
        add("### Clearance: each model against the reference, and items every model missed\n")
        add(f"| Model | Scope | Tasks | {vr['reference']} | Model | Difference (points) | 95% CI | Only reference / only model correct | Permutation p | McNemar p |\n|---|---|---:|---|---|---:|---|---|---:|---:|")
        for m, rec in vr["models"].items():
            for scope, key in (("Passability", "passability"), ("All clearance questions", "all_clearance")):
                add(f"| {m} " + _pair_row(scope, rec[key]))
        add(f"\nPassability items scored by every model: {vr['n_items_scored_by_all']}. Missed by every model: {len(vr['missed_by_every_model'])} "
            f"({len(vr['missed_by_every_model_and_flagged'])} of them flagged as potentially ambiguous): {', '.join(vr['missed_by_every_model']) or 'none'}. {vr['reading']}.\n")
        table_models = clearance["models"]
        labels = []
        for m in table_models:
            labels += [x for x in clearance["per_model"][m].get("by_pair_visibility", {}) if x not in labels]
        if labels:
            add("### By visibility of the two objects\n")
            add("Passability accuracy by the visibility of the less visible of the two objects that bound the gap.\n")
            add("| Model | " + " | ".join(labels) + " |\n|---|" + "---|" * len(labels))
            for m in table_models:
                add(f"| {m} | " + " | ".join(_pc(clearance["per_model"][m].get("by_pair_visibility", {}).get(x)) for x in labels) + " |")
            add("")

    add("## 5. Limits\n")
    add(f"- {cm['no_causal_claim']}\n"
        "- One response per task per model. Local models decode greedily and are reproducible on the same hardware and library versions; "
        "the hosted model is not, and its run-to-run variance is unmeasured.\n"
        "- The open-weight models were given the same system prompt, question, options and image file as the hosted model, and their replies "
        "went through the same parser. The prompt was written before any model was run and was not adapted to any of them.\n"
        "- 300 tasks: intervals are wide. Secondary rows are many; only the 'All tasks' row is a pre-specified test for each pair.\n"
        "- The recognition control is easy by construction; there is no human baseline; images are synthetic.\n"
        "- Nothing here supports claims about cognition, general reasoning, other checkpoints of these model families, or real footage.\n")
    add("## 6. Reproduction\n")
    add("```bash\n" + "\n".join(context.get("commands", [])) + "\n```\n")
    path = out_dir / "CROSS_MODEL_REPORT.md"
    path.write_text("\n".join(L), encoding="utf-8")
    return path
