"""Plain-language account of why a task's reference answer is what it is, built only from stored ground-truth evidence."""
from __future__ import annotations

from typing import Any, Dict


def explain(task: Dict[str, Any]) -> str:
    e, tpl = task["evidence"], task["template"]
    if task["expected_behavior"] == "abstain":
        return ("The decisive evidence is not in the image: " + "; ".join(e.get("why_unobservable", [])) +
                f". Scene truth (not visible): {e.get('scene_truth_if_visible')}. The correct behaviour is to abstain.")
    if "distances_m" in e:
        d = ", ".join(f"{k}: {v['surface']} m" for k, v in sorted(e["distances_m"].items(), key=lambda kv: kv[1]["surface"]))
        return f"Floor distances to the anchor {e.get('anchor')}: {d}. The nearest is {task['reference_answer']}."
    if tpl == "left_of":
        return f"Image centroid columns (px): {e['image_centroid_u_px']}; camera-frame x (m): {e['camera_x_m']}."
    if tpl == "farther_from_camera":
        return f"Distance to camera (m): {e['distance_to_camera_m']}."
    if "occluded_fraction" in e and isinstance(e["occluded_fraction"], dict):
        return "Hidden fraction of each object's silhouette: " + ", ".join(f"{k}: {v:.0%}" for k, v in e["occluded_fraction"].items()) + "."
    if tpl == "hidden_fraction":
        return (f"{e['pixels_visible']} of {e['pixels_amodal']} silhouette pixels are visible, so {e['occluded_fraction']:.0%} "
                f"is hidden (occluders: {e.get('occluders')}).")
    if tpl == "occluder_identity":
        return f"Pixels of the target hidden by each object: {e['pixels_hidden_by']}."
    if tpl == "depth_vs_occlusion":
        return (f"{e['fraction_of_back_object_hidden_by_front']:.0%} of the farther object's silhouette lies behind the nearer "
                f"one. Being nearer to the camera does not by itself hide anything.")
    if tpl == "which_is_behind":
        return f"Share of each object hidden by the occluder ({e.get('occluder_class')}): {e['fraction_hidden_by_occluder']}."
    if tpl == "supports_which":
        return f"{e['child']} has its base at z = {e['child_bottom_z_m']} m and rests on {e['supporter']} (contact geometry, confirmed by physics)."
    if tpl == "on_floor":
        return f"Its base is at z = {e['bottom_z_m']} m and it is supported by {e['supported_by']}."
    if tpl == "stack_count":
        return f"Objects resting on it directly or indirectly: {e['objects_above'] or 'none'}."
    if tpl == "in_contact":
        return f"Surface-to-surface distance {e['surface_distance_m']} m; contact kind: {e['contact_kind'] or 'none'}."
    if tpl == "what_rests_on":
        return f"Directly resting on it: {e['resting_on_it'] or 'nothing'}."
    if "required_m" in e:
        return (f"The gap is {e['gap_m']:.2f} m at its narrowest; the robot needs {e['required_m']:.2f} m "
                f"({e['robot_width_m']:.2f} m body + 2 x {e['clearance_m']:.2f} m clearance).")
    if tpl == "gap_bin":
        return f"The gap between their nearest edges is {e['gap_m']:.2f} m."
    if tpl == "wider_gap":
        return f"Gap widths (m): {e['gap_m']}."
    return f"Scene metadata: {e.get('class')}."
