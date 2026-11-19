"""The central end-to-end demonstration, one scene at a time:

generate a scene -> render it -> compute ground truth -> generate questions ->
independently validate them -> ask a model -> score the response -> show the result.
"""
from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image, ImageDraw

from .config import load_config
from .evaluation.parsing import parse_response, score
from .evaluation.prompts import build_user_prompt, system_prompt
from .evaluation.providers import ModelSpec, ProviderError, get_provider
from .pipeline import build_base_scene, write_json
from .questions.templates import CATEGORIES
from .render import overlay
from .render.overlay import get_font


def pick_demo_tasks(tasks: List[Dict[str, Any]], scene_id: str) -> List[Dict[str, Any]]:
    """One validated task per capability for the given view."""
    out = []
    for cat in CATEGORIES:
        mine = [t for t in tasks if t["scene_id"] == scene_id and t["category"] == cat and t["validation_status"] == "passed"]
        mine.sort(key=lambda t: (not t.get("selected"), t["task_id"]))
        if mine:
            out.append(mine[0])
    return out


def result_panel(image: np.ndarray, mask: np.ndarray, iids: List[int], lines: List[str], ok: Optional[bool]) -> np.ndarray:
    """Image with the evidence objects outlined and a caption strip underneath."""
    hl = overlay.highlight_objects(image, mask, iids)
    font = get_font(16)
    wrapped: List[str] = []
    for line in lines:
        wrapped += textwrap.wrap(line, width=112) or [""]
    strip_h = 14 + 22 * len(wrapped)
    canvas = Image.new("RGB", (hl.shape[1], hl.shape[0] + strip_h), (18, 20, 24))
    canvas.paste(Image.fromarray(hl), (0, 0))
    draw = ImageDraw.Draw(canvas)
    colour = (235, 235, 235) if ok is None else (120, 230, 140) if ok else (255, 120, 110)
    for i, line in enumerate(wrapped):
        draw.text((12, hl.shape[0] + 8 + 22 * i), line, fill=colour if i == len(wrapped) - 1 else (235, 235, 235), font=font)
    return np.asarray(canvas)


def run_demo(index: int = 0, cfg: Optional[Dict[str, Any]] = None, model: Optional[ModelSpec] = None,
             out_dir: str = "results/demo", view: str = "v0", echo=print) -> Dict[str, Any]:
    cfg = cfg or load_config()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    echo("\n[1/7] Generating a new warehouse scene")
    man = build_base_scene(index, cfg, persist=False)
    if man["status"] != "ok":
        raise RuntimeError(f"scene generation failed: {man}")
    ctx = next(c for c in man["contexts"] if c.scene.view == view)
    scene, ann = ctx.scene, ctx.ann
    echo(f"      scene {scene.scene_id}  seed {scene.seed}  difficulty {scene.difficulty}  objects {len(scene.objects)}"
         f"  (attempt {scene.meta['attempt']}, {len(man['rejected_attempts'])} rejected attempts)")
    echo(f"      physics backend: {man['physics_backend']}  scene validation: "
         f"{'PASSED' if man['scene_reports'][scene.scene_id]['passed'] else 'FAILED'}")

    echo("[2/7] Rendering image, instance mask, depth map and amodal masks")
    rend = man["renders"][scene.scene_id]
    img_path = out / f"{scene.scene_id}.png"
    Image.fromarray(rend.labelled).save(img_path)
    Image.fromarray(overlay.colorize_mask(rend.mask)).save(out / f"{scene.scene_id}_mask.png")
    Image.fromarray(overlay.colorize_depth(rend.depth)).save(out / f"{scene.scene_id}_depth.png")
    echo(f"      {rend.labelled.shape[1]}x{rend.labelled.shape[0]} px, {len(rend.labels)} tagged objects -> {img_path}")

    echo("[3/7] Ground truth from scene geometry")
    rel = ann["relations"]
    echo(f"      support edges {len(rel['support'])}, contact pairs {len(rel['contacts'])}, "
         f"clearance pairs {len(rel['gaps'])}, occlusion pairs {len(rel['occlusion'])}")

    tasks = man["tasks"]
    mine = [t for t in tasks if t["scene_id"] == scene.scene_id]
    echo("[4/7] Rule-based question generation")
    echo(f"      {len(mine)} candidate questions for this view, "
         f"{sum(t['validation_status'] == 'passed' for t in mine)} passed validation, "
         f"{sum(t['validation_status'] == 'rejected' for t in mine)} rejected")
    demo_tasks = pick_demo_tasks(tasks, scene.scene_id)

    if model is None:
        model = ModelSpec(name="SIMULATED-oracle", provider="mock", model="simulated/oracle", params={"profile": "oracle"})
    provider = get_provider(model)
    reason = provider.available()
    if reason:
        echo(f"      model '{model.name}' unavailable ({reason}); using the SIMULATED oracle so the pipeline can run")
        model = ModelSpec(name="SIMULATED-oracle", provider="mock", model="simulated/oracle", params={"profile": "oracle"})
        provider = get_provider(model)
    tag = " [SIMULATED - not a real model]" if provider.simulated else ""

    transcript = []
    for t in demo_tasks:
        echo(f"\n  --- {t['category']} / {t['template']} ---")
        echo(f"  Q: {t['question']}")
        echo(f"     options: {t['options']}")
        echo(f"[5/7] Reference answer: {t['reference_answer']}   (method: {t['verification_method']}; "
             f"evidence: {t['evidence_condition']}, expected behaviour: {t['expected_behavior']})")
        checks = t["validation"]["checks"]
        echo(f"[6/7] Independent validation: {sum(c['passed'] for c in checks)}/{len(checks)} checks passed")
        ic = t["evidence"].get("independent_check")
        if ic:
            echo(f"      re-derived by {ic['method']}: {ic['answer']}")
        try:
            resp = provider.generate(system_prompt(), build_user_prompt(t), img_path, t)
            text = resp.text
        except ProviderError as exc:
            text = ""
            echo(f"      model call failed: {exc}")
        parsed = parse_response(text, t)
        sc = score(t, parsed)
        said = "ABSTAINED" if parsed["abstain"] else parsed["answer"]
        echo(f"[7/7] {model.name}{tag} answered: {said}  (confidence {parsed['confidence']})  ->  "
             f"{'CORRECT' if sc['correct'] else 'INCORRECT'} [{sc['outcome']}]")
        iids = [ann["instance_ids"][u] for u in t["object_uids"] if u in ann["instance_ids"]]
        panel = result_panel(rend.labelled, rend.mask, iids, [
            f"Q: {t['question']}", f"Reference: {t['reference_answer']}  |  method: {t['verification_method']}",
            f"{model.name}{tag}: {said}  ->  {'CORRECT' if sc['correct'] else 'INCORRECT'}"], sc["correct"])
        ppath = out / f"{scene.scene_id}_{t['template']}.png"
        Image.fromarray(panel).save(ppath)
        transcript.append({"task": {k: t[k] for k in ("task_id", "category", "template", "question", "options",
                                                      "reference_answer", "verification_method", "evidence_condition",
                                                      "expected_behavior")},
                           "validation_checks": [{"name": c["name"], "passed": c["passed"]} for c in checks],
                           "independent_check": ic, "model": model.name, "simulated": provider.simulated,
                           "raw_response": text, "parsed": parsed, "score": sc, "panel": str(ppath)})
    record = {"scene_id": scene.scene_id, "seed": scene.seed, "difficulty": scene.difficulty, "image": str(img_path),
              "model": model.name, "simulated": provider.simulated, "tasks": transcript}
    write_json(out / f"{scene.scene_id}_demo.json", record)
    echo(f"\nDemo artefacts written to {out}/")
    return record
