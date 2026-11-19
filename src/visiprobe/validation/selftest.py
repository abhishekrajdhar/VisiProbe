"""Fault injection: measure whether the validator actually catches bad data.

A validation framework that never rejects anything proves nothing, so this
module deliberately breaks scenes, annotations and reference answers and counts
how many of the injected faults are detected:

  wrong_reference     the reference answer is replaced by a different option
  floating_object     an object is lifted 8 cm off its support
  interpenetration    an object is pushed 6 cm into the thing it rests on
  tampered_mask       an evidence object's pixels are erased from the stored mask
  stale_image         an object is moved in the scene description but the image is not re-rendered
                      (counted for tasks whose correct answer changes as a result)

Untouched tasks are re-validated as a control: none of them may be rejected.
"""
from __future__ import annotations

import copy
from collections import Counter
from typing import Any, Dict, List

import numpy as np

from ..ground_truth import engine, physics
from ..pipeline import build_base_scene, write_json
from ..questions.generate import instantiate
from ..questions.templates import Candidate
from .validator import ViewContext, use_pybullet, validate_scene, validate_task


def _fresh(task: Dict[str, Any], ctx: ViewContext, cfg) -> Dict[str, Any]:
    cand = Candidate(task["template"], task["candidate"]["refs"], task["candidate"]["params"])
    return instantiate(cand, ctx.scene, ctx.ann, cfg, task["image_path"], ctx.gv)


def run_selftest(cfg: Dict[str, Any], n_scenes: int = 3, per_view: int = 40) -> Dict[str, Any]:
    stats = {k: {"injected": 0, "detected": 0, "detected_by": Counter()} for k in
             ("wrong_reference", "floating_object", "interpenetration", "tampered_mask", "stale_image")}
    control = {"revalidated": 0, "rejected": 0}
    bullet = use_pybullet(cfg)

    for index in range(n_scenes):
        man = build_base_scene(index, cfg, persist=False)
        if man["status"] != "ok":
            continue
        ctxs = {c.scene.scene_id: c for c in man["contexts"]}
        tasks = [t for t in man["tasks"] if t["validation_status"] == "passed"]

        # ---- scene-level faults on the base scene ----
        base = man["contexts"][0].scene
        rel = engine.physical_relations(base)
        movable = [o for o in base.objects if o.role == "item"]
        for obj in movable[:6]:
            for fault, dz in (("floating_object", 0.08), ("interpenetration", -0.06)):
                bad = base.clone()
                bad.get(obj.uid).center[2] += dz
                analytic = engine.physical_relations(bad)
                hit = []
                if fault == "floating_object" and obj.uid in analytic["unsupported"]:
                    hit.append("analytic:unsupported")
                if fault == "interpenetration" and analytic["penetrations"]:
                    hit.append("analytic:penetration")
                if bullet:
                    rep = physics.verify_scene(bad)
                    if not rep["stable"]:
                        hit.append("pybullet:unstable")
                    if rep["penetrations"]:
                        hit.append("pybullet:penetration")
                stats[fault]["injected"] += 1
                stats[fault]["detected"] += bool(hit)
                stats[fault]["detected_by"].update(hit)
        del rel

        for sid, ctx in ctxs.items():
            mine = [t for t in tasks if t["scene_id"] == sid][:per_view]
            if not mine:
                continue
            srep = validate_scene(ctx.scene, ctx.ann, ctx.physics)

            # ---- control: untouched tasks must still pass ----
            for t in mine:
                again = validate_task(_fresh(t, ctx, cfg), ctx, srep)
                control["revalidated"] += 1
                control["rejected"] += again["validation_status"] != "passed"

            # ---- wrong reference answer ----
            for t in mine:
                if t["expected_behavior"] != "answer":
                    continue
                bad = _fresh(t, ctx, cfg)
                wrong = next(o for o in bad["options"] if o != bad["reference_answer"])
                bad["reference_answer"], bad["acceptable_answers"] = wrong, [wrong]
                out = validate_task(bad, ctx, srep)
                stats["wrong_reference"]["injected"] += 1
                stats["wrong_reference"]["detected"] += out["validation_status"] == "rejected"
                stats["wrong_reference"]["detected_by"].update(out.get("rejection_reasons", []))

            # ---- tampered mask: erase one evidence object ----
            for t in mine[:12]:
                if t["expected_behavior"] != "answer" or not t["object_uids"]:
                    continue
                uid = t["object_uids"][0]
                mask = ctx.mask.copy()
                mask[mask == ctx.obj[uid]["instance_id"]] = 1
                bad_ctx = ViewContext(ctx.scene, ctx.ann, mask, ctx.depth, cfg, ctx.physics)
                out = validate_task(_fresh(t, bad_ctx, cfg), bad_ctx, srep)
                stats["tampered_mask"]["injected"] += 1
                stats["tampered_mask"]["detected"] += out["validation_status"] == "rejected"
                stats["tampered_mask"]["detected_by"].update(out.get("rejection_reasons", []))

            # ---- stale image: geometry edited after rendering ----
            if ctx.scene.variant != "camera":
                continue
            render = man["renders"][sid]
            for t in [x for x in mine if x["category"] in ("spatial_reasoning", "geometric_reasoning")
                      and x["expected_behavior"] == "answer"][:6]:
                uid = t["object_uids"][-1]
                moved = ctx.scene.clone()
                obj = moved.get(uid)
                shift = np.array([1.6, -1.2]) * (1 if (index + len(uid)) % 2 else -1)
                dependents = [obj.uid] + engine.physical_relations(moved)["stack_above"].get(obj.uid, [])
                for d in dependents:
                    moved.get(d).center[0] += float(shift[0]); moved.get(d).center[1] += float(shift[1])
                ann = engine.build_annotations(moved, render, cfg, ctx.physics, ctx.ann["image"])
                ann["scene"] = moved.to_dict()
                stale = ViewContext(moved, ann, ctx.mask, ctx.depth, cfg, ctx.physics)
                bad = _fresh(t, stale, cfg)
                if bad.get("validation_status") == "rejected" and bad.get("rejection_stage") == "generation":
                    continue                      # the edit made the question itself ill-posed: not a silent error
                if bad.get("reference_answer") == t["reference_answer"]:
                    continue                      # the edit did not change the answer: nothing wrong to detect
                out = validate_task(bad, stale, srep)
                stats["stale_image"]["injected"] += 1
                stats["stale_image"]["detected"] += out["validation_status"] == "rejected"
                stats["stale_image"]["detected_by"].update(out.get("rejection_reasons", []))

    summary = {}
    for name, s in stats.items():
        summary[name] = {"injected": s["injected"], "detected": s["detected"],
                         "detection_rate": round(s["detected"] / s["injected"], 4) if s["injected"] else None,
                         "detected_by": dict(s["detected_by"].most_common())}
    return {"scenes": n_scenes, "physics_backend": "pybullet" if bullet else "surface_sampling",
            "faults": summary,
            "control": {**control, "false_rejection_rate": round(control["rejected"] / control["revalidated"], 4)
                        if control["revalidated"] else None}}


def selftest_markdown(res: Dict[str, Any]) -> str:
    lines = ["# Validator self-test (fault injection)", "",
             f"Scenes: {res['scenes']} · physics backend: {res['physics_backend']}", "",
             "| Injected fault | Injected | Detected | Detection rate | Caught by |", "|---|---:|---:|---:|---|"]
    for name, f in res["faults"].items():
        rate = "n/a" if f["detection_rate"] is None else f"{f['detection_rate']:.1%}"
        lines.append(f"| {name} | {f['injected']} | {f['detected']} | {rate} | {', '.join(f'{k} ({v})' for k, v in list(f['detected_by'].items())[:4])} |")
    c = res["control"]
    lines += ["", f"Control: {c['revalidated']} untouched tasks re-validated, {c['rejected']} rejected "
                  f"(false rejection rate {c['false_rejection_rate']})."]
    return "\n".join(lines) + "\n"
