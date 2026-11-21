"""Auto-generated research report (Markdown).

Numbers are read from the validation report and the metric files; nothing is typed
by hand. When only the simulated provider has been run, the report says so in a
banner and its findings section states that there are no findings yet.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..config import dataset_root
from . import style as S
from .metrics import MIN_N
from .prompts import PROMPT_VERSION, SYSTEM_PROMPT


def _pct(v: Optional[float]) -> str:
    return "n/a" if v is None else f"{100 * v:.1f}%"


def _cell(d: Optional[Dict[str, Any]], ci: bool = True) -> str:
    if not d or d.get("value") is None:
        return "n/a"
    s = _pct(d["value"])
    if ci and d.get("ci95"):
        s += f" [{100 * d['ci95'][0]:.0f}, {100 * d['ci95'][1]:.0f}]"
    s += f" (n={d['n']})"
    return s + (" *" if d.get("low_n") else "")


def _ci_pts(ci) -> str:
    """A [low, high] interval of proportions as percentage points."""
    return "n/a" if not ci else f"[{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}]"


def _img(path: Optional[str], report_dir: Path, alt: str) -> str:
    if not path or not Path(path).exists():
        return ""
    return f"![{alt}]({os.path.relpath(path, report_dir)})\n"


def _extended(L: List[str], cfg, eval_cfg, summary, metrics, board, results: Path, out_dir: Path) -> None:
    """Sections added for real-model evaluation: chance-corrected results, failures, uncertainty, validity, reproducibility."""
    add = L.append
    if board:
        add("## 13. Recognition versus reasoning, corrected for chance\n")
        add("Capabilities differ in how many options their questions offer (2 to 5), so raw accuracies are not on one "
            "scale. Chance-corrected accuracy is (accuracy - chance) / (1 - chance); 0 is guessing, 1 is perfect.\n")
        from .primary import primary_analysis
        from .runner import load_predictions
        preds_all = load_predictions(results)
        primary = {r["run_id"]: primary_analysis(preds_all.get(r["run_id"], []), int(eval_cfg.get("bootstrap_samples", 1000))) for r in board}
        (results / "metrics").mkdir(parents=True, exist_ok=True)
        (results / "metrics" / "primary_analysis.json").write_text(json.dumps(primary, indent=1), encoding="utf-8")
        if any(primary.values()):
            add("### Primary analysis (pre-specified)\n")
            add("Chance-corrected accuracy on the recognition control minus chance-corrected accuracy on the four reasoning "
                "capabilities pooled, answerable and scored tasks only. H1 is directional, so it is supported for a run only "
                "if the whole 95% interval lies above zero. The design-weighted column re-weights the frozen subset to the "
                "proportions of the full test split and is a sensitivity check, not a second test.\n")
            add("| Run | Recognition control | Reasoning, pooled | Difference | 95% CI | Interval above zero | Design-weighted difference | 95% CI |\n|---|---|---|---:|---|---|---:|---|")
            f2 = lambda ci: "n/a" if not ci else f"[{ci[0]:+.2f}, {ci[1]:+.2f}]"  # noqa: E731
            for r in board:
                p = primary.get(r["run_id"])
                if not p:
                    continue
                side = lambda d, n: f"{d['chance_corrected']:.2f} (acc {100 * d['accuracy']:.0f}%, chance {100 * d['chance']:.0f}%, n={n})"  # noqa: E731
                sw = p["design_weighted_sensitivity"]
                add(f"| {r['run_id']} | {side(p['recognition'], p['n_recognition'])}{' *' if p['low_n'] else ''} | {side(p['reasoning'], p['n_reasoning'])} | "
                    f"{p['difference']:+.2f} | {f2(p['difference_ci95'])} | {'yes' if p['interval_above_zero'] else 'no'} | "
                    f"{sw['difference']:+.2f} | {f2(sw['difference_ci95'])} |")
            add("\nA difference above zero says that these recognition questions were answered more reliably than these "
                "reasoning questions once guessing is removed. The recognition control is easy by construction (type or colour "
                "of a tagged object), so the difference does not by itself locate a deficit in a model, and it says nothing "
                "about tasks outside this benchmark.\n")
            add("### By capability (exploratory)\n")
        add("| Run | Recognition control | Reasoning | " + " | ".join(S.CATEGORY_LABELS[c] for c in S.CATEGORY_ORDER[:4]) + " |\n|---|---|---|" + "---|" * 4)
        for r in board:
            cc = metrics[r["run_id"]]["chance_corrected"]
            cell = lambda d: "n/a" if not d or d.get("chance_corrected") is None else f"{d['chance_corrected']:.2f} (acc {100 * d['accuracy']:.0f}%, chance {100 * d['chance']:.0f}%, n={d['n']})" + (" *" if d.get("low_n") else "")  # noqa: E731
            add(f"| {r['run_id']} | {cell(cc['recognition_control'])} | {cell(cc['reasoning'])} | "
                + " | ".join(cell(cc["by_category"].get(c)) for c in S.CATEGORY_ORDER[:4]) + " |")
        add("\n| Run | Capability | Recognition minus capability (raw points) | 95% CI | Chance-corrected difference | 95% CI |\n|---|---|---:|---|---:|---|")
        for r in board:
            for cat, v in metrics[r["run_id"]]["recognition_vs_capability"].items():
                cc_ci = v["chance_corrected_difference_ci95"]
                add(f"| {r['run_id']} | {S.CATEGORY_LABELS[cat]} | {100 * v['difference']:+.1f} | {_ci_pts(v['difference_ci95'])} | "
                    f"{v['chance_corrected_difference']:+.2f} | {'n/a' if not cc_ci else f'[{cc_ci[0]:+.2f}, {cc_ci[1]:+.2f}]'}{' *' if v['low_n'] else ''} |")
        add("\nIntervals resample whole base scenes. `*` marks comparisons with fewer than 30 tasks on one side.\n")

        add("## 14. Answerability, coverage and observability\n")
        add("| Run | Fully observable | Partially observable | Difference 95% CI | Unobservable: abstained | Coverage on answerable | Accuracy when answering | Overall, failures as wrong | Overall, benchmark-weighted |\n|---|---|---|---|---|---|---|---|---|")
        for r in board:
            m = metrics[r["run_id"]]
            ob = m["by_observability"]
            add(f"| {r['run_id']} | {_cell(ob['fully_observable'])} | {_cell(ob['partially_observable'])} | {_ci_pts(ob['full_minus_partial_ci95'])} | "
                f"{_cell(ob['unobservable_abstained'])} | {_cell(m['coverage']['on_answerable'])} | {_cell(m['coverage']['selective_accuracy'])} | "
                f"{_cell(m['strict_overall'], ci=False)} | {_pct(m['overall_weighted']['value'])} |")
        add("\n| Run | " + " | ".join(f"view {v}" for v in ("v0", "v1", "v2", "a_part", "a_full")) + " |\n|---|" + "---|" * 5)
        for r in board:
            bv = metrics[r["run_id"]]["by_view"]
            add(f"| {r['run_id']} | " + " | ".join(_cell(bv.get(v)) for v in ("v0", "v1", "v2", "a_part", "a_full")) + " |")
        add("\nViews v0 to v2 are cameras; a_part and a_full are view 0 with a screen partly or fully hiding one object "
            "(answerable tasks only in this table).\n")
        if summary.get("image_vs_blind"):
            add("### Image versus image withheld\n")
            add("| Run | Scope | Tasks | With image | Without image | Difference | 95% CI |\n|---|---|---:|---:|---:|---:|---|")
            for run, entry in summary["image_vs_blind"].items():
                for scope, c in entry.items():
                    if c.get("n_common"):
                        add(f"| {run} | {S.CATEGORY_LABELS.get(scope, 'all answerable')} | {c['n_common']} | {_pct(c['accuracy_a'])} | "
                            f"{_pct(c['accuracy_b'])} | {100 * c['difference_a_minus_b']:+.1f} | {_ci_pts(c['difference_ci95_cluster_bootstrap'])} |")
            add("")

        add("## 15. Failure taxonomy\n")
        add("Each incorrect prediction is assigned to one class by fixed rules (see `evaluation/failures.py`). The classes "
            "say which kind of question was missed or what the model did; they do not establish why.\n")
        from .failures import CLASSES, EXTRA_CLASSES, LABELS
        rows, galleries = [], {}
        for r in board:
            f = results / "failures" / r["run_id"] / "index.json"
            if f.exists():
                data = json.loads(f.read_text())
                rows.append((r["run_id"], data))
                galleries[r["run_id"]] = data["gallery"]
        if rows:
            add("| Class | " + " | ".join(run for run, _ in rows) + " |\n|---|" + "---:|" * len(rows))
            for cls in CLASSES + EXTRA_CLASSES:
                add(f"| {LABELS[cls]} | " + " | ".join(str(d["counts"][cls]) for _, d in rows) + " |")
            add("| *Incorrect / scored* | " + " | ".join(f"{d['incorrect']} / {d['scored']}" for _, d in rows) + " |\n")
            shown_runs = [run for run, d in rows if not d["simulated"]] or [run for run, _ in rows][-1:]
            for run in shown_runs[:3]:
                add(f"### Examples: {run}\n")
                seen = set()
                for g in galleries[run]:
                    if g["class"] in seen or not g.get("panel"):
                        continue
                    seen.add(g["class"])
                    add(f"**{LABELS[g['class']]}** ({g['template']}, {g['difficulty']}). Question: {g['question']} "
                        f"Reference: {g['reference_answer']}. Model: {g['model_answer']} (stated confidence {g['confidence']}). "
                        f"Ground truth: {g['ground_truth_explanation']}\n")
                    add(_img(g["panel"], out_dir, f"{g['class']} example"))
                    if len(seen) >= 6:
                        break
        else:
            add("_Run `visiprobe failures` to build the taxonomy and gallery._\n")

        # ---- post hoc: which way do the geometric errors point?
        bins = ["less than 0.5 m", "between 0.5 m and 1 m", "between 1 m and 2 m", "more than 2 m"]
        rows_out = []
        for r in board:
            ps = [x for x in preds_all.get(r["run_id"], []) if x["outcome"] != "no_response" and x["expected_behavior"] == "answer" and not x["abstain"]]
            passage = [x for x in ps if x["template"] in ("robot_passage", "passage_numeric") and x["answer"] in ("yes", "no")]
            gap = [x for x in ps if x["template"] == "gap_bin" and x["answer"] in bins and x["reference_answer"] in bins]
            if not passage and not gap:
                continue
            yes_ref, no_ref = [x for x in passage if x["reference_answer"] == "yes"], [x for x in passage if x["reference_answer"] == "no"]
            lower = sum(1 for x in gap if bins.index(x["answer"]) < bins.index(x["reference_answer"]))
            higher = sum(1 for x in gap if bins.index(x["answer"]) > bins.index(x["reference_answer"]))
            rows_out.append(f"| {r['run_id']} | {sum(1 for x in yes_ref if x['answer'] == 'no')} of {len(yes_ref)} | "
                            f"{sum(1 for x in no_ref if x['answer'] == 'yes')} of {len(no_ref)} | {lower} of {len(gap)} | {higher} of {len(gap)} |")
        if rows_out:
            add("### Direction of geometric errors (post hoc)\n")
            add("Not pre-specified. This table was added after reading the errors of the first real run, so it describes "
                "those runs and tests nothing.\n")
            add("| Run | Gap is wide enough, model said it is not | Gap is too narrow, model said it is wide enough | Clearance placed in a narrower bin | Clearance placed in a wider bin |\n|---|---|---|---|---|")
            for line in rows_out:
                add(line)
            add("\nAnswered, answerable passage and clearance questions only. No human baseline exists for these questions, so "
                "this benchmark cannot say how often a person would judge the same gaps correctly from one image.\n")

    add("## 16. Statistical uncertainty\n")
    n_boot = eval_cfg.get("bootstrap_samples")
    add(f"- Proportions carry Wilson 95% intervals. Headline numbers and all differences carry percentile intervals from a "
        f"cluster bootstrap that resamples whole base scenes ({n_boot} resamples), because tasks from one scene share "
        f"objects, lighting and often the question itself.\n"
        f"- Models are compared on identical task ids; the comparison table states when they are not. Paired differences "
        f"use the same cluster bootstrap; the exact McNemar p-value treats tasks as independent and is shown only as a "
        f"reference.\n"
        f"- One analysis is pre-specified as primary: the chance-corrected recognition-minus-reasoning difference per "
        f"model. Everything else is exploratory and uncorrected for multiple comparisons; cells with fewer than {MIN_N} "
        f"tasks are flagged and should not be interpreted.\n"
        f"- Failed API calls, refusals and truncated replies are excluded from scored accuracy and reported per run; the "
        f"strict score counts them as wrong and bounds the effect of excluding them.\n"
        f"- Each task is asked once. Run-to-run variation of a model is not measured.\n")
    if board:
        ns = [(r["run_id"], metrics[r["run_id"]]["recognition_minus_reasoning_gap"]) for r in board]
        add("Sample sizes behind the primary analysis: " + "; ".join(f"{run}: {g['n_control']} control, {g['n_reasoning']} reasoning" for run, g in ns) + ".\n")

    add("## 17. Threats to validity\n")
    add("**Construct validity.**\n"
        "- *Abstention.* Nearly all unobservable tasks are unobservable because a named object has no tag in the image, "
        "and the prompt gives exactly that as its example of when to abstain. Abstention rates therefore measure whether a "
        "model follows that instruction, not whether it has a general sense of what it cannot see.\n"
        "- *Recognition control.* It asks for the class or colour of a tagged object from four options. It is easier than "
        "real-world recognition and may sit at ceiling, which inflates any gap to reasoning.\n"
        "- *Tags.* Every question depends on reading small tags. A provider whose image preprocessing blurs them would "
        "score low on everything for a reason unrelated to reasoning.\n"
        "- *Failure classes* name the question type that was missed, not a diagnosed cause.\n\n"
        "**Internal validity.**\n"
        "- Providers cannot be run with identical decoding settings; each runs at its own default or medium reasoning "
        "setting, recorded per run.\n"
        "- Residual answer priors: an image-blind guesser is a few points above chance. The image-withheld run is the "
        "relevant baseline, not uniform chance.\n"
        "- Differences across difficulty, occlusion and viewpoint are observational within the benchmark: harder scenes "
        "also have more objects, more look-alikes and different cameras.\n\n"
        "**External validity.**\n"
        "- Synthetic images of simple solids under simple lighting. Nothing here predicts performance on real warehouse "
        "footage, and benchmark accuracy is not evidence of general reasoning ability or of cognition.\n"
        "- Closed answer sets, one still image, one prompt wording.\n\n"
        "**Statistical conclusion validity.**\n"
        "- A few hundred tasks support only large effects; see the interval widths. Many cells, no multiplicity correction.\n"
        "- Model versions behind an identifier can change; the version string each API reported is stored with every response.\n")

    add("## 18. Evaluation reproducibility\n")
    runs = summary.get("runs", {})
    if runs:
        add("| Run | Kind | Status | Model id | Version reported by API | Tasks | Scored | Failed | Subset | Task-list hash | Prompt | Finished |\n|---|---|---|---|---|---:|---:|---:|---|---|---|---|")
        for name, r in runs.items():
            if r.get("status") == "skipped":
                add(f"| {name} | {'simulated' if r.get('simulated') else 'real'} | NOT RUN: {r.get('reason')} | `{r.get('model')}` | | {r.get('n_tasks')} | 0 | | | | | |")
                continue
            add(f"| {name} | {'simulated' if r.get('simulated') else 'real'}{' (image withheld)' if r.get('blind') else ''} | {r.get('status')} | "
                f"`{r.get('model')}` | {', '.join(r.get('model_versions_reported', [])) or 'n/a'} | {r.get('n_tasks')} | {r.get('n_scored', '')} | "
                f"{r.get('n_failed', '')} {r.get('failures') or ''} | {(r.get('subset') or {}).get('name')} | `{r.get('task_ids_sha256')}` | "
                f"{r.get('prompt_version')} `{r.get('prompt_fingerprint')}` | {r.get('finished')} |")
        add("")
    from . import protocol as _proto
    for path in sorted({(r.get("dataset") or {}).get("protocol") for r in runs.values() if (r.get("dataset") or {}).get("protocol")}):
        if not Path(path).exists():
            add(f"Frozen protocol `{path}`: **file not found**.\n")
            continue
        p = json.loads(Path(path).read_text())
        drift = _proto.code_drift(Path(path))
        add(f"Frozen protocol `{path}` (sha256 `{p['protocol_sha256'][:16]}`, frozen {p['frozen_at']}, VisiProbe {p['visiprobe_version']}): "
            f"models {', '.join(p['models'])}; prompt {p['prompt']['version']} `{p['prompt']['fingerprint']}`; "
            f"subset {(p.get('subset') or {}).get('name')}. Request, parsing, scoring and metric code at report time: "
            + ("**identical to the frozen hashes**." if not drift else "**CHANGED since freezing: " + ", ".join(drift) + "**.") + "\n")
        if p.get("analysis_plan"):
            add(f"Pre-specified primary analysis: {p['analysis_plan']['primary']}. Everything else is exploratory.\n")
    checks = results / "provider_checks.json"
    if checks.exists():
        data = json.loads(checks.read_text()).get("checks", {})
        add("Provider smoke checks: " + "; ".join(f"{k}: {'passed' if v.get('passed') else 'NOT passed (' + ', '.join(s for s, d in v.get('steps', {}).items() if not d.get('ok')) + ')'}" for k, v in data.items()) + ".\n")
    card_path = dataset_root(cfg) / "dataset_card.json"
    if card_path.exists():
        card = json.loads(card_path.read_text())
        add(f"Dataset: version {card.get('dataset_version')}, config hash `{card.get('config_hash')}`, {card.get('tasks')} tasks. "
            f"Raw responses: `{results}/raw_responses/<run>/<task_id>.json`; parsed predictions: `{results}/predictions/<run>.jsonl`; "
            f"failed calls: `{results}/logs/api_failures.jsonl`.\n")
    (out_dir / "REPRODUCIBILITY.md").write_text("# Evaluation reproducibility report\n\n" + "\n".join(L[L.index("## 18. Evaluation reproducibility\n") + 1:]), encoding="utf-8")


def write_report(cfg: Dict[str, Any], eval_cfg: Dict[str, Any], figs: Dict[str, Any]) -> str:
    root = dataset_root(cfg)
    results = Path(eval_cfg["results_root"])
    out_dir = results / "report"
    out_dir.mkdir(parents=True, exist_ok=True)
    vr = json.loads((root / "validation_report.json").read_text()) if (root / "validation_report.json").exists() else None
    sp = results / "metrics" / "summary.json"
    summary = json.loads(sp.read_text()) if sp.exists() else {"leaderboard": [], "comparisons": {}, "runs": {}, "all_simulated": False}
    board = [r for r in summary["leaderboard"] if not r["blind"]]
    blind = [r for r in summary["leaderboard"] if r["blind"]]
    metrics = {r["run_id"]: json.loads((results / "metrics" / f"{r['run_id']}.json").read_text()) for r in summary["leaderboard"]}
    real = [r for r in board if not r["simulated"]]
    L: List[str] = []
    add = L.append

    add("# VisiProbe: a synthetic visual reasoning benchmark for warehouse robotics\n")
    add(f"_Generated {time.strftime('%Y-%m-%d %H:%M')} from dataset `{root}` and results `{results}`. "
        f"Every number below is read from machine-written files._\n")
    if not board:
        add("> **No model has been evaluated yet.** Sections 7-10 are empty until `visiprobe evaluate` is run.\n")
    elif real:
        incomplete = [r for r in real if r.get("status") != "completed" or r.get("n_no_response")]
        def _where(r):
            return f"{r['run_id']} ({r['n_tasks']} tasks, {r.get('task_split', '?')} split" + (f", subset `{r['subset']}`" if r.get("subset") else "") + ")"
        add(f"> **Real model results (hosted API or local inference; not simulated):** {', '.join(_where(r) for r in real)}. "
            + (f"**Incomplete or with failed calls:** {', '.join(r['run_id'] + ' (' + str(r['n_no_response']) + ' unscored)' for r in incomplete)}. " if incomplete else "")
            + ("Runs named SIMULATED are software tests and are not results. " if any(r["simulated"] for r in board) else "")
            + "\n")
        dev_only = [r for r in real if not r.get("held_out")]
        if dev_only:
            add("> ## DEVELOPMENT-SPLIT RESULTS, NOT HELD-OUT\n> " + ", ".join(r["run_id"] for r in dev_only)
                + " " + ("was" if len(dev_only) == 1 else "were") + " scored on development tasks. That split exists to debug "
                "requests, parsing and settings before the protocol is frozen. These numbers show that the pipeline works "
                "with a real model. **They are not benchmark findings**, the sample is small, and they must not be quoted "
                "as model performance.\n")
    else:
        add("> ## SIMULATED OUTPUTS ONLY\n> No real multimodal model has been evaluated in this results directory. Every "
            "run below comes from the built-in **mock provider**, which never looks at an image and whose behaviour is "
            "scripted. The tables and figures prove that the evaluation software works end to end. **They are not "
            "experimental findings and say nothing about any real model.**\n")

    if summary.get("not_run"):
        add("> **Configured but not run:** " + "; ".join(f"{r['run_id']} ({r['reason']})" for r in summary["not_run"]) + "\n")

    add("## Research questions and hypotheses\n")
    add("- **RQ1.** Do models that recognise objects reliably also reason reliably about space, occlusion, physical "
        "support and clearance in the same images? *H1 (primary, pre-specified):* accuracy on the recognition control "
        "exceeds accuracy on the four reasoning capabilities, after correcting both for chance.\n"
        "- **RQ2.** When the image does not contain the evidence a question needs, do models say so? *H2:* models answer "
        "a substantial share of unobservable tasks instead of abstaining. In this benchmark almost all unobservable "
        "tasks are ones where a named object has no tag in the image, and the prompt names that case, so H2 concerns "
        "*instructed detection of a missing referent*, not uncertainty awareness in general.\n"
        "- **RQ3.** How does accuracy change with occlusion, scene size, viewpoint and difficulty level? Exploratory; "
        "differences are associations inside a synthetic benchmark, not causal effects.\n")

    add("## 1. Problem motivation\n")
    add("Frontier multimodal models are routinely described as able to \"see\". Most public evidence for that is object "
        "recognition and captioning. A robot that acts in the physical world needs something different: it must know which "
        "object is nearer, what is hidden behind what, which box carries the weight of another, and whether a gap is wide "
        "enough to drive through. VisiProbe tests the hypothesis that **high object-recognition performance does not imply "
        "reliable spatial and physical reasoning**, and it measures a second property that matters as much in practice: "
        "whether a model notices when the image does not contain the evidence a question needs.\n")

    add("## 2. Application and practical impact\n")
    add("The application is warehouse robotics. Each capability maps to a concrete failure:\n")
    add("| Capability | Example question | What goes wrong if the model is unreliable |\n|---|---|---|\n"
        "| Spatial | Which object is closest to the robot? | wrong pick target, collision with the nearer obstacle |\n"
        "| Occlusion | Which object is partly hidden behind the rack? | hidden inventory is ignored or double counted |\n"
        "| Physical | What is underneath box K52, bearing its weight? | pulling a supporting box collapses the stack |\n"
        "| Geometric | Is the gap wide enough for the robot plus clearance? | the robot wedges itself or damages goods |\n"
        "| Metacognitive | (decisive object hidden) | a confident guess instead of \"I cannot see that\" |\n")

    add("## 3. Dataset construction\n")
    if vr:
        s, q, b = vr["scenes"], vr["questions"], vr["benchmark"]
        add(f"- {s['base_scenes_generated']} base scenes (difficulty mix {s['by_difficulty']}), rendered as "
            f"{s['rendered_views']} images: {s['camera_views']} camera views and {s['ablation_views']} evidence-ablation variants.\n"
            f"- {q['candidates_generated']} candidate questions were generated; {q['passed_validation']} passed every validation "
            f"check ({_pct(q['validation_success_rate'])}); {q['final_benchmark_tasks']} were selected for the benchmark after "
            f"de-duplication and balancing.\n"
            f"- Tasks per capability: {b['by_category']}.\n- Evidence conditions: {b['by_evidence_condition']}; "
            f"expected behaviour: {b['by_expected_behavior']}.\n"
            f"- Scene-level split: {b['by_split']} (all views and variants of a base scene stay together).\n"
            f"- {b['cross_view_question_groups']} question groups are asked from two or more viewpoints.\n"
            f"- Dataset version {vr['dataset_version']}, config hash `{vr['config_hash']}`, base seed {vr['base_seed']}.\n")
    else:
        add("_No dataset found; run `visiprobe generate`._\n")
    add("Object identifiers are random tags (for example `K52`) drawn independently of class, colour and position, so a tag "
        "carries no semantic hint. Option order is shuffled deterministically.\n")

    add("## 4. Synthetic image generation\n")
    add(f"Scenes are assembled procedurally from motifs (single items, stacks, loaded pallets, flush pairs, near-miss pairs, "
        f"passages with a controlled gap, shelf racks) inside a walled room with a 1 m floor grid, a mobile robot and an "
        f"entrance door. Object count, sizes, orientation, colours, lighting, floor tone and camera pose are randomized from "
        f"one seeded generator. Images are {cfg['render']['width']}x{cfg['render']['height']} px. The reference renderer is a "
        f"deterministic CPU z-buffer rasteriser that produces the RGB image, instance mask, depth map and per-object amodal "
        f"masks in one pass, so pixel evidence and image cannot disagree. Blender (Eevee, with a Cycles fallback) is "
        f"supported as an optional beauty renderer and is cross-checked against the reference masks. "
        f"Renderer used for this dataset: **{(vr or {}).get('scenes', {}).get('render_backends', cfg['render']['backend'])}**.\n")

    add("## 5. Ground-truth establishment\n")
    add("No language model takes part in producing or checking an answer.\n\n"
        "| Capability | Reference answer computed from |\n|---|---|\n"
        "| Spatial | camera transform of object centres; Euclidean centre and surface distances on the floor plane |\n"
        "| Occlusion | per-pixel comparison of each object's amodal silhouette with the composite instance mask and depth |\n"
        "| Physical | contact analysis of the 3D solids: face heights within 4 mm and footprint overlap (support), prism distance (contact) |\n"
        "| Geometric | exact convex-polygon distance between obstacle footprints, compared with robot width plus clearance |\n\n"
        "Camera-depth order is kept separate from occlusion: an object counts as occluding another only where its surface is "
        "nearer *at pixels of the other object's silhouette*. Physical contact is never inferred from 2D box overlap. "
        "Geometric questions state that they concern static passage feasibility, not dynamic navigability.\n")

    add("## 6. Independent validation\n")
    add("A task enters the benchmark only if four groups of checks pass: **scene** (consistent geometry, physically stable), "
        "**evidence** (what the answer depends on is visible in the rendered image), **ground truth** (the answer is derived a "
        "second time by a different method and must agree) and **question** (well-formed, single answer, no leak).\n")
    if vr:
        add("| Independent method | Tasks verified |\n|---|---:|")
        for k, v in vr["independent_verification_methods"].items():
            add(f"| {k} | {v} |")
        add("\n| Rejection reason | Tasks |\n|---|---:|")
        for k, v in list(vr["questions"]["rejection_reasons"].items())[:12]:
            add(f"| {k} | {v} |")
        lp = vr["language_prior_audit"]
        add(f"\nPhysics backend: {vr['scenes']['physics_backends']}. Scene attempts rejected and regenerated: "
            f"{vr['scenes']['scene_attempts_rejected']}.\n")
        add(f"**Language-prior audit.** An image-blind guesser that learns each template's most frequent answer on other "
            f"scenes scores {_pct(lp['held_out_prior_accuracy_overall'])} (uniform chance "
            f"{_pct(lp['chance_accuracy_overall'])}; in-sample oracle upper bound {_pct(lp['best_blind_accuracy_overall'])}). "
            f"Flagged templates: {lp['flagged_templates'] or 'none'}.\n")
        add("A 3D fact is not automatically visible in a 2D image, so observability is validated explicitly: a task is "
            "\"answerable\" only if every evidence object is at least 25% visible, tagged, and its decisive region (contact "
            "interface, gap floor) is in view; it is \"unobservable\" only if the decisive object is hidden *and that absence "
            "is detectable* (no tag in the image, or the contact region is visibly blocked). Everything in between is rejected.\n")
    add(f"Full report: `{root}/VALIDATION_REPORT.md`.\n")

    add("## 7. Experimental setup\n")
    if board:
        add("| Run | Provider | Model identifier | Reported version(s) | Frozen parameters | Tasks | Simulated |\n|---|---|---|---|---|---:|---|")
        for r in summary["leaderboard"]:
            run = summary["runs"].get(r["run_id"], {})
            add(f"| {r['run_id']} | {run.get('provider')} | `{run.get('model')}` | {', '.join(run.get('model_versions_reported', [])) or 'n/a'} | "
                f"`{json.dumps(run.get('params', {}))}` | {run.get('n_tasks')} | {'YES' if r['simulated'] else 'no'} |")
        add("")
    add(f"All models receive the same PNG files, unmodified, and the same prompt (version `{PROMPT_VERSION}`). Scoring is "
        f"deterministic exact match after normalisation; no model is used as a judge. Reasoning summaries are stored but not "
        f"scored. The system prompt is:\n\n```text\n{SYSTEM_PROMPT}\n```\n")

    add("## 8. Model comparison\n")
    if board:
        add("| Run | Overall | Answer accuracy | Reasoning (4 capabilities) | Recognition control | Abstention recall | Answers when it should abstain | ECE |\n|---|---|---|---|---|---|---|---|")
        for r in board:
            m = metrics[r["run_id"]]
            add(f"| {r['run_id']} | {_cell(m['overall'])} | {_cell(m['answer_accuracy'])} | {_cell(m['reasoning_accuracy'])} | "
                f"{_cell(m['recognition_control_accuracy'])} | {_cell(m['abstention']['recall'])} | "
                f"{_cell(m['abstention']['hallucination_rate_on_unobservable'])} | {m['calibration']['ece']} |")
        add(f"\nBrackets are Wilson 95% intervals; `*` marks cells with fewer than {MIN_N} samples, which should not be interpreted.\n")
        add("| Run | " + " | ".join(S.CATEGORY_LABELS[c] for c in S.CATEGORY_ORDER) + " |\n|---|" + "---|" * len(S.CATEGORY_ORDER))
        for r in board:
            m = metrics[r["run_id"]]
            add(f"| {r['run_id']} | " + " | ".join(_cell(m["by_category"].get(c)) for c in S.CATEGORY_ORDER) + " |")
        add("")
        add(_img(figs.get("capability"), out_dir, "accuracy by capability"))
        add(_img(figs.get("difficulty"), out_dir, "accuracy by difficulty"))
        if summary["comparisons"]:
            add("| Paired comparison | Common tasks | Difference (A - B) | 95% CI (scene bootstrap) | McNemar p |\n|---|---:|---:|---|---:|")
            for k, c in summary["comparisons"].items():
                if c.get("n_common"):
                    add(f"| {k.replace('__vs__', ' vs ')}{'' if c.get('same_task_set', True) else ' (DIFFERENT TASK SETS)'} | {c['n_common']} | "
                        f"{100 * c['difference_a_minus_b']:+.1f} pts | {_ci_pts(c['difference_ci95_cluster_bootstrap'])} | {c['mcnemar_exact_p']} |")
            add("")
        if blind:
            add("**Blind control (image withheld):**\n\n| Run | Answer accuracy without the image |\n|---|---|")
            for r in blind:
                add(f"| {r['run_id']} | {_cell(metrics[r['run_id']]['answer_accuracy'])} |")
            add("")
    else:
        add("_No runs yet._\n")

    add("## 9. Main findings\n")
    if not board:
        add("_No evaluation has been run._\n")
    elif not real:
        add("**There are no findings to report.** Only simulated runs exist. The simulated \"models\" follow scripted accuracy "
            "profiles, so any pattern in the figures was put there on purpose to test that the analysis recovers it. To obtain "
            "findings, set an API key and run `visiprobe evaluate --eval-config configs/eval.yaml`.\n")
    else:
        for r in real:
            m = metrics[r["run_id"]]
            g = m["recognition_minus_reasoning_gap"]
            add(f"### {r['run_id']}\n")
            if g["value"] is None:
                add("- Recognition/reasoning gap: not computable (a category is missing).")
            else:
                ci = g["ci95_cluster_bootstrap"]
                add(f"- Recognition control {_cell(m['recognition_control_accuracy'])} vs. reasoning {_cell(m['reasoning_accuracy'])}: "
                    f"raw gap {100 * g['value']:+.1f} points, scene-bootstrap 95% CI {_ci_pts(ci)}. Raw accuracies are not on one "
                    f"scale; the pre-specified test of H1 is the chance-corrected difference in section 13.")
            cats = {c: m["by_category"][c] for c in S.CATEGORY_ORDER[:4] if c in m["by_category"] and not m["by_category"][c]["low_n"]}
            if cats:
                lo = min(cats, key=lambda c: cats[c]["value"]); hi = max(cats, key=lambda c: cats[c]["value"])
                add(f"- Weakest capability: {S.CATEGORY_LABELS[lo]} {_cell(cats[lo])}; strongest: {S.CATEGORY_LABELS[hi]} {_cell(cats[hi])}.")
            occ = m["occlusion_sensitivity"]
            sl = occ["slope_ci95_cluster_bootstrap"]
            add(f"- Occlusion sensitivity: accuracy changes by {occ['accuracy_slope_per_unit_visibility']} per unit of evidence "
                f"visibility (95% CI {sl})"
                + ("; the interval includes zero, so no dependence on visibility is detectable at this sample size." if sl and sl[0] <= 0 <= sl[1] else "."))
            ab = m["abstention"]
            add(f"- When the decisive evidence is hidden it abstains in {_cell(ab['recall'])} of cases and answers anyway in "
                f"{_cell(ab['hallucination_rate_on_unobservable'])}; it abstains needlessly on {_cell(ab['over_abstention_rate'])} of answerable tasks. "
                f"Almost all unobservable tasks name an object that has no tag in the image, a case the prompt describes, so this "
                f"measures instructed detection of a missing referent (section 14).")
            cal = m["calibration"]
            add(f"- Stated confidence: ECE {cal['ece']}, mean confidence {cal.get('mean_confidence')} vs. accuracy when answering "
                f"{cal.get('accuracy_when_answering')} (n={cal['n']}).")
            cv = m["camera_variation"]
            if cv["question_groups_with_2plus_views"]:
                add(f"- Camera variation: of {cv['question_groups_with_2plus_views']} question groups asked from several viewpoints, "
                    f"{_cell(cv['viewpoint_dependent'], ci=False)} were answered correctly from one camera and wrongly from another.\n")
            else:
                add("- Camera variation: the evaluated subset contains no question asked from more than one camera, so viewpoint "
                    "consistency was not measured. Accuracy by view (section 14) compares different questions.\n")
    if board:
        add(_img(figs.get("occlusion"), out_dir, "occlusion sensitivity"))
        add(_img(figs.get("complexity"), out_dir, "scene complexity"))
        add(_img(figs.get("abstention"), out_dir, "abstention behaviour"))
        add(_img(figs.get("calibration"), out_dir, "calibration"))
        add(_img(figs.get("risk_coverage"), out_dir, "risk coverage"))
        add(_img(figs.get("confusion"), out_dir, "confusion matrices"))
        add("### Controlled experiments\n")
        add("| Run | Evidence fully visible (view 0) | Partly hidden by a screen | Fully hidden: abstained | Fully hidden: repeated its earlier answer |\n|---|---|---|---|---|")
        for r in board:
            oc = metrics[r["run_id"]]["occlusion_sensitivity"]
            ca, pr = oc["controlled_ablation"], oc["paired_evidence_removal"]
            add(f"| {r['run_id']} | {_cell((ca.get('baseline_view') or {}).get('correct'))} | "
                f"{_cell((ca.get('ablation_partial') or {}).get('correct'))} | {_cell(pr['abstained_after_removal'])} | "
                f"{_cell(pr['repeated_same_answer_after_removal'])} |")
        add("")

    add("## 10. Failure analysis\n")
    shown = False
    for rid, paths in (figs.get("failures") or {}).items():
        for p in paths[:3]:
            add(_img(p, out_dir, f"failure case for {rid}"))
            shown = True
    if board:
        add("| Run | Outcome counts |\n|---|---|")
        for r in board:
            add(f"| {r['run_id']} | {metrics[r['run_id']]['outcomes']} |")
        add("")
    if not shown:
        add("_No failure panels available._\n")
    add("Because every task carries its evidence (distances, visibility ratios, the supporting object, the gap in metres), a "
        "failure can be attributed to a known cause rather than guessed at; the dashboard's Failure Analysis page shows the "
        "relevant objects outlined together with that evidence.\n")

    add("## 11. Limitations\n")
    add("- **Synthetic-to-real gap.** Scenes are built from boxes, cylinders and procedural textures with simple lighting. Real "
        "warehouses contain shrink wrap, labels, reflective floors, clutter, people, motion blur and lens distortion. A model's "
        "score here is evidence about its geometric and physical reasoning under clean rendering; it is not a prediction of "
        "performance on real camera footage. Results should be confirmed on real images before any deployment decision.\n"
        "- **Set-of-marks tags.** Objects are named by tags drawn on the image. This removes referring-expression ambiguity but "
        "adds a tag-reading step, and tags cover part of small objects.\n"
        "- **Single still image.** No video, stereo or depth sensor; a real robot has more cues.\n"
        "- **Closed answer sets.** Multiple-choice answers allow deterministic scoring but permit guessing; chance and blind "
        "baselines are reported for that reason.\n"
        "- **Geometry, not navigation.** Passage questions test static clearance only: no kinematics, turning radius or dynamics.\n"
        "- **Stated confidence.** Calibration is measured on the confidence a model writes down, which need not reflect any "
        "internal probability.\n"
        "- **Sample sizes.** Cells marked `*` have too few tasks to interpret; intervals resample whole scenes because tasks "
        "from one scene are correlated.\n"
        "- **Model nondeterminism.** Some providers do not allow fixed sampling parameters; raw responses are cached so the "
        "reported numbers stay reproducible from the stored outputs.\n")

    add("## 12. Future research directions\n")
    add("- Photorealistic rendering and a small real-image validation set with measured ground truth, to quantify the transfer gap.\n"
        "- Video and multi-view tasks, where occlusion can be resolved by moving the camera.\n"
        "- Free-form numeric answers (metres, percent) scored with tolerance bands.\n"
        "- Dynamic questions: stability after removing an object, reachability, turning clearance.\n"
        "- Open-weight vision-language models served locally through the OpenAI-compatible provider.\n"
        "- Human baseline on the same tasks to anchor the scale.\n")

    _extended(L, cfg, eval_cfg, summary, metrics, board, results, out_dir)

    add("## Reproduction\n")
    add("```bash\n# benchmark (already built: v3)\nvisiprobe generate --config configs/kaggle_full.yaml --workers 4\n"
        "visiprobe validate --config configs/kaggle_full.yaml\n"
        "# evaluation\nvisiprobe check-providers --eval-config configs/eval.yaml\n"
        "visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --subset protocol/subsets/dev_debug_60_seed7.json\n"
        "visiprobe freeze-protocol --config configs/v3.yaml --eval-config configs/eval.yaml --subset protocol/subsets/test_pilot_300_seed7.json --out protocol/eval_protocol_v1.json\n"
        "visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v1.json\n"
        "visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v1.json --blind\n"
        "visiprobe report   --config configs/v3.yaml --eval-config configs/eval.yaml\n```\n")
    path = out_dir / "VISIPROBE_REPORT.md"
    path.write_text("\n".join(L), encoding="utf-8")
    return str(path)
