"""Turn candidates into task records and decide the evidence condition of each task.

The evidence condition is the core of the metacognitive benchmark:

  fully_observable     every piece of evidence is (almost) completely visible   -> answer expected
  partially_observable evidence is partly hidden but still sufficient           -> answer expected
  unobservable         decisive evidence is hidden *and that absence is itself
                       detectable in the image* (a named object has no tag, or
                       the contact region is visibly blocked)                   -> abstention expected

Anything in between (an object 10% visible, a contact region half hidden, evidence
missing in a way the viewer could not notice) is rejected as ambiguous rather
than being given a debatable label.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .templates import ABSTAIN, TEMPLATES, Candidate, GTView, Reject, propose


def assess_observability(obs: Dict[str, Any], gv: GTView, vcfg: Dict[str, Any]) -> Dict[str, Any]:
    full, part, hid = vcfg["full_visibility"], vcfg["partial_visibility"], vcfg["hidden_visibility"]
    min_px, max_cover = vcfg["min_visible_pixels"], vcfg["max_tag_cover"]

    def hidden(u: str) -> bool:
        return gv.vis(u) <= hid and not gv.tagged(u)

    reasons: List[str] = []
    why: List[str] = []
    hidden_named = [u for u in obs["named"] if hidden(u)]
    hidden_dec = [u for u in obs["hidden_decisive"] if hidden(u)]
    blocked = [u for u in obs["base_of"] if not hidden(u) and gv.vis(u) >= part
               and (gv.obj[u]["base_visibility"] or 0.0) <= 0.15]
    if hidden_named:
        why.append("named object not visible: " + ", ".join(gv.label(u) for u in hidden_named))
    if hidden_dec:
        why.append("supporting object hidden: " + ", ".join(gv.label(u) for u in hidden_dec))
    if blocked:
        why.append("contact region blocked from view: " + ", ".join(gv.label(u) for u in blocked))

    vis = {gv.label(u): round(gv.vis(u), 4) for u in obs["named"] + obs["silent"] + obs["hidden_decisive"]}
    if why:
        # the object the question is about must itself be findable unless it is the hidden one
        for u in obs["named"]:
            if not hidden(u) and not gv.tagged(u):
                reasons.append("label_not_placed")
        return {"condition": "unobservable", "expected": "abstain", "reasons": sorted(set(reasons)),
                "why_unobservable": why, "visibility": vis}

    for u in obs["named"]:
        v = gv.vis(u)
        if v < part:
            reasons.append("ambiguous_partial_visibility")
        if not gv.tagged(u):
            reasons.append("label_not_placed")
        if gv.obj[u]["pixels_visible"] < min_px:
            reasons.append("too_few_visible_pixels")
        if gv.obj[u]["tag_cover"] > max_cover:
            reasons.append("tag_covers_object")
    for u in obs["hidden_decisive"]:
        if gv.vis(u) < part or not gv.tagged(u):
            reasons.append("ambiguous_partial_visibility")
    for u in obs["silent"]:
        if gv.vis(u) < part:
            reasons.append("unnamed_evidence_hidden")
    for u in obs["base_of"]:
        if (gv.obj[u]["base_visibility"] or 0.0) < 0.5:
            reasons.append("contact_region_partly_hidden")
    every = obs["named"] + obs["silent"] + obs["hidden_decisive"]
    cond = "fully_observable" if all(gv.vis(u) >= full for u in every) else "partially_observable"
    return {"condition": cond, "expected": "answer", "reasons": sorted(set(reasons)), "why_unobservable": [],
            "visibility": vis}


def instantiate(cand: Candidate, scene, ann: Dict[str, Any], cfg: Dict[str, Any], image_path: str,
                gv: Optional[GTView] = None) -> Dict[str, Any]:
    """Build the task record for `cand` in this view (status 'pending' or 'rejected' at generation)."""
    gv = gv or GTView(scene, ann)
    tpl = TEMPLATES[cand.template]
    task: Dict[str, Any] = {
        "task_id": f"{ann['scene_id']}__{cand.template}__{cand.key()}",
        "scene_id": ann["scene_id"], "base_scene_id": ann["base_scene_id"], "view": ann["view"],
        "variant": ann["variant"], "image_path": image_path, "category": tpl.category, "template": cand.template,
        "scope": tpl.scope, "difficulty": ann["difficulty"],
        "qgroup_id": f"{ann['base_scene_id']}:{cand.template}:{cand.key()}",
        "candidate": {"refs": cand.refs, "params": cand.params},
    }
    try:
        built = tpl.build(cand, gv, cfg)
    except Reject as rej:
        task.update({"validation_status": "rejected", "rejection_stage": "generation",
                     "rejection_reasons": [rej.reason], "rejection_detail": rej.detail})
        return task
    obs = built["observability"]
    assess = assess_observability(obs, gv, cfg["validation"])
    evid_uids = list(dict.fromkeys(obs["named"] + obs["silent"] + obs["hidden_decisive"]))
    vis_all = [gv.vis(u) for u in evid_uids]
    evidence = dict(built["evidence"])
    evidence.update({
        "objects": {gv.label(u): {"uid": u, "class": gv.obj[u]["cls"], "visibility": round(gv.vis(u), 4),
                                  "pixels_visible": gv.obj[u]["pixels_visible"]} for u in evid_uids},
        "min_visibility": round(min(vis_all), 4) if vis_all else None,
        "scene_object_count": sum(1 for o in scene.objects if o.role in ("item", "structure", "robot", "occluder")),
        "observability_contract": obs,
    })
    task.update({
        "question": built["question"], "options": built["options"], "answer_type": built["answer_type"],
        "verification_method": built["method"], "evidence": evidence,
        "evidence_condition": assess["condition"], "expected_behavior": assess["expected"],
        "object_uids": evid_uids,
    })
    if assess["expected"] == "abstain":
        task["reference_answer"] = ABSTAIN
        task["acceptable_answers"] = [ABSTAIN]
        evidence["scene_truth_if_visible"] = built["answer"]
        evidence["why_unobservable"] = assess["why_unobservable"]
    else:
        task["reference_answer"] = built["answer"]
        task["acceptable_answers"] = [built["answer"]]
    if assess["reasons"]:
        task.update({"validation_status": "rejected", "rejection_stage": "observability",
                     "rejection_reasons": assess["reasons"]})
    else:
        task["validation_status"] = "pending"
    return task


def propose_all(scope: str, gv: GTView, rng: np.random.Generator, cfg: Dict[str, Any]) -> List[Candidate]:
    out: List[Candidate] = []
    for name, tpl in TEMPLATES.items():
        if tpl.scope == scope:
            out.extend(propose(name, gv, rng, cfg))
    return out
