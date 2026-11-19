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


def _img(path: Optional[str], report_dir: Path, alt: str) -> str:
    if not path or not Path(path).exists():
        return ""
    return f"![{alt}]({os.path.relpath(path, report_dir)})\n"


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
    elif not real:
        add("> ## SIMULATED OUTPUTS ONLY\n> No real multimodal model has been evaluated in this results directory. Every "
            "run below comes from the built-in **mock provider**, which never looks at an image and whose behaviour is "
            "scripted. The tables and figures prove that the evaluation software works end to end. **They are not "
            "experimental findings and say nothing about any real model.**\n")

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
                    add(f"| {k.replace('__vs__', ' vs ')} | {c['n_common']} | {100 * c['difference_a_minus_b']:+.1f} pts | "
                        f"{c['difference_ci95_cluster_bootstrap']} | {c['mcnemar_exact_p']} |")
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
                verdict = ("supports the hypothesis" if ci and ci[0] > 0 and not g["low_n"] else
                           "is inconclusive at this sample size" if not ci or (ci[0] <= 0 <= ci[1]) or g["low_n"] else
                           "contradicts the hypothesis")
                add(f"- Recognition control {_cell(m['recognition_control_accuracy'])} vs. reasoning {_cell(m['reasoning_accuracy'])}: "
                    f"gap {100 * g['value']:+.1f} points, scene-bootstrap 95% CI {ci}. This {verdict}.")
            cats = {c: m["by_category"][c] for c in S.CATEGORY_ORDER[:4] if c in m["by_category"] and not m["by_category"][c]["low_n"]}
            if cats:
                lo = min(cats, key=lambda c: cats[c]["value"]); hi = max(cats, key=lambda c: cats[c]["value"])
                add(f"- Weakest capability: {S.CATEGORY_LABELS[lo]} {_cell(cats[lo])}; strongest: {S.CATEGORY_LABELS[hi]} {_cell(cats[hi])}.")
            occ = m["occlusion_sensitivity"]
            add(f"- Occlusion sensitivity: accuracy changes by {occ['accuracy_slope_per_unit_visibility']} per unit of evidence "
                f"visibility (95% CI {occ['slope_ci95_cluster_bootstrap']}).")
            ab = m["abstention"]
            add(f"- When the decisive evidence is hidden it abstains in {_cell(ab['recall'])} of cases and answers anyway in "
                f"{_cell(ab['hallucination_rate_on_unobservable'])}; it abstains needlessly on {_cell(ab['over_abstention_rate'])} of answerable tasks.")
            cal = m["calibration"]
            add(f"- Stated confidence: ECE {cal['ece']}, mean confidence {cal.get('mean_confidence')} vs. accuracy when answering "
                f"{cal.get('accuracy_when_answering')} (n={cal['n']}).")
            cv = m["camera_variation"]
            add(f"- Camera variation: of {cv['question_groups_with_2plus_views']} question groups asked from several viewpoints, "
                f"{_cell(cv['viewpoint_dependent'], ci=False)} were answered correctly from one camera and wrongly from another.\n")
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

    add("## Reproduction\n")
    add("```bash\nvisiprobe generate --config configs/kaggle_full.yaml --workers 4\nvisiprobe validate --config configs/kaggle_full.yaml\n"
        "visiprobe evaluate --config configs/kaggle_full.yaml --eval-config configs/eval.yaml\n"
        "visiprobe report   --config configs/kaggle_full.yaml --eval-config configs/eval.yaml\n```\n")
    path = out_dir / "VISIPROBE_REPORT.md"
    path.write_text("\n".join(L), encoding="utf-8")
    return str(path)
