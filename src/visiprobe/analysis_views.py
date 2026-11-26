"""Computations behind the reliability views, shared by the Streamlit dashboard and the JSON API.

Pure functions over stored predictions and tasks: no metric is defined here that the dashboards do not already show,
and nothing is estimated or filled in.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional

REASONS = {
    "ambiguous_partial_visibility": "An object the answer depends on is partly hidden: neither clearly visible nor clearly absent. Whether the evidence can be seen is itself unclear, so the question is dropped.",
    "gap_floor_not_visible": "Too little of the floor between the two objects is in view to judge the gap from the picture, even though the simulator knows its width.",
    "too_few_visible_pixels": "A named object covers too few pixels to be recognised reliably.",
    "contact_region_partly_hidden": "The place where two objects touch, or one rests on another, is hidden from this camera.",
    "corridor_blocked": "Something stands in the corridor between the two objects, so the passage question would not be about the gap alone.",
    "language_prior_rebalance": "Removed to keep the answer distribution balanced, so that a model guessing the most common answer cannot score well.",
    "unnamed_evidence_hidden": "An object that decides the answer but is not named in the question is hidden.",
    "label_not_placed": "No tag could be drawn for a named object without overlapping others.",
    "visibility_not_reproducible": "Ray casting did not reproduce the visibility measured from the mask: the evidence measure is not trustworthy for this view.",
    "tag_covers_object": "The tag covers too much of its object.",
    "contact_interface_not_visible": "The contact surface is not visible.",
    "independent_answer_disagrees": "A second, independent derivation of the answer disagreed with the first.",
    "hidden_object_has_tag": "An object meant to be hidden still has a visible tag.",
    "ambiguous_margin": "The simulator's answer wins by too small a margin to be seen in the image (for example two distances within 25% of each other, or a gap too close to the requirement).",
    "referent_not_visible": "A named object is not visible in this view.",
    "non_unique_support": "More than one object supports the target, so 'what is underneath' has no single answer.",
    "non_unique_answer": "More than one option satisfies the question.",
    "support_changed": "The support relation changed when the scene was checked, so the answer is not stable.",
}


def unobservable_behaviour(preds: Dict[str, List[Dict[str, Any]]], task_by_id: Dict[str, Dict[str, Any]],
                           simulated: Dict[str, bool]) -> List[Dict[str, Any]]:
    """Per run: on tasks whose deciding evidence is not in the image, how often the model abstained."""
    rows = []
    for run, rs in preds.items():
        un = [x for x in rs if task_by_id[x["task_id"]]["expected_behavior"] == "abstain"]
        if not un:
            continue
        ab = sum(1 for x in un if x.get("abstain"))
        conf = sum(1 for x in un if not x.get("abstain") and x.get("answer") is not None and (x.get("confidence") or 0) >= 0.8)
        rows.append({"run": run, "simulated": bool(simulated.get(run)), "unobservable_tasks": len(un), "abstained": ab,
                     "answered_anyway": len(un) - ab, "answered_with_confidence_ge_0_8": conf, "abstention_recall": ab / len(un)})
    return rows


def view_consistency(preds: Dict[str, List[Dict[str, Any]]], task_by_id: Dict[str, Dict[str, Any]],
                     simulated: Dict[str, bool]) -> List[Dict[str, Any]]:
    """Per run: questions asked from two or more camera views, counted once per question."""
    rows = []
    for run, rs in preds.items():
        groups = defaultdict(list)
        for x in rs:
            t = task_by_id[x["task_id"]]
            if t["expected_behavior"] == "answer" and t.get("variant", "camera") == "camera":
                groups[t["qgroup_id"]].append(x)
        multi = {g: v for g, v in groups.items() if len(v) > 1}
        if not multi:
            continue
        same_correct = sum(1 for v in multi.values() if len({bool(x.get("correct")) for x in v}) == 1)
        same_answer = sum(1 for v in multi.values() if len({x.get("answer") for x in v}) == 1)
        rows.append({"run": run, "simulated": bool(simulated.get(run)), "questions_from_2plus_views": len(multi),
                     "tasks_in_them": sum(len(v) for v in multi.values()), "same_answer_every_view": same_answer,
                     "same_correctness_every_view": same_correct})
    return rows


def option_order_observational(audit: Optional[Dict[str, Any]], min_n: int = 5) -> List[Dict[str, Any]]:
    """Wrong answers on option 1 where options were shuffled, from the stored option-order audit (observational)."""
    rows = []
    for run, beh in ((audit or {}).get("held_out_replies") or {}).items():
        e = (beh["by_class"].get("shuffled") or {}).get("wrong_answers_option_1")
        if e and e["n"] >= min_n:
            rows.append({"run": run, "k": e["k"], "n": e["n"], "expected_if_position_blind": e["expected_if_position_blind"],
                         "excess_points": e["excess_points"], "ci95_points": e["ci95_points"]})
    return rows
