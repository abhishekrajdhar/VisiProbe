"""Independent validation of the geometric clearance references (Phase 5, deliverable 4).

Imports nothing from the `visiprobe` package. For every geometric task in the frozen 300-task subset it

  1. re-derives the reference from the scene annotation with its own geometry (footprint polygons, robot size), and
     compares it with the reference stored in the task;
  2. measures what the image shows, from the stored camera and the instance mask: whether the floor between the two
     objects is in view, how many pixels the decisive margin spans, how visible and how far away the robot is;
  3. applies fixed rules that sort each answerable passability item into a tier of visual decidability;
  4. lists the reference model's errors with those measurements, and writes one annotated panel per error.

The tier rules below were written in Phase 5, after the reference model's errors were known. With respect to that model
they are post hoc. They describe the item, never a model's answer, and no task is removed or relabelled by this script.

Usage: python scripts/validate_clearance.py [--out experiments/phase5_validation/clearance] [--panels]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent_audit as A  # noqa: E402

ROOT, DATASET = A.ROOT, A.DATASET
TAG = re.compile(r"\b[A-Z]\d{2}\b")
WIDTH = re.compile(r"(\d+(?:\.\d+)?)\s*m wide")
CLEARANCE = re.compile(r"at least (\d+(?:\.\d+)?)\s*m free on each side")
BINS = [("less than 0.5 m", 0.0, 0.5), ("between 0.5 m and 1 m", 0.5, 1.0), ("between 1 m and 2 m", 1.0, 2.0), ("more than 2 m", 2.0, 1e9)]
OPEN_FRAME = {"shelf", "pallet"}
# (whether these classes are drawn as open frames is checked by eye in the write-up, not assumed)  # classes whose visible structure at floor level is posts or slats, not a solid block

# Tier rules for an answerable passability item (fixed here, post hoc with respect to the reference model).
RULES = {
    "not_decidable": "the floor between the two objects is less than 20% in view, or the robot whose width must be read is less than 25% visible, "
                     "or the decisive margin spans fewer than 3 pixels",
    "hard": "not in the tier above, and: the margin is under 30% of the requirement, or spans fewer than 10 pixels, or less than 80% of the gap floor is in view, "
            "or the robot is less than half visible, or one of the two objects is an open frame (shelf rack or pallet), or the robot stands more than "
            "1.5 times as far from the camera as the gap or less than two thirds as far",
    "clear": "none of the above",
}


# ------------------------------------------------------------------------------------------------ own geometry
def seg_point(p, a, b):
    ab, ap = b - a, p - a
    t = 0.0 if float(ab @ ab) == 0 else float(np.clip((ap @ ab) / (ab @ ab), 0, 1))
    q = a + t * ab
    return float(np.linalg.norm(p - q)), q


def footprint(obj):
    """Floor outline from centre, size and yaw alone (the stored `footprint` field is not used): a rectangle, or a circle for cylinders."""
    cx, cy = float(obj["center"][0]), float(obj["center"][1])
    if obj.get("shape") == "cyl":
        return ("circle", np.array([cx, cy]), float(obj["size"][0]) / 2)
    hx, hy, yaw = float(obj["size"][0]) / 2, float(obj["size"][1]) / 2, float(obj["yaw"])
    c, s_ = math.cos(yaw), math.sin(yaw)
    return ("poly", np.array([[cx + c * dx - s_ * dy, cy + s_ * dx + c * dy] for dx, dy in ((hx, hy), (-hx, hy), (-hx, -hy), (hx, -hy))]))


def _poly_poly(pa, pb):
    best = (1e18, None, None)
    for P, Q, swap in ((pa, pb, False), (pb, pa, True)):
        for p in P:
            for j in range(len(Q)):
                d, q = seg_point(p, Q[j], Q[(j + 1) % len(Q)])
                if d < best[0]:
                    best = (d, q, p) if swap else (d, p, q)

    def inside(p, poly):
        s = [float((poly[(j + 1) % len(poly)] - poly[j])[0] * (p - poly[j])[1] - (poly[(j + 1) % len(poly)] - poly[j])[1] * (p - poly[j])[0]) for j in range(len(poly))]
        return all(x >= 0 for x in s) or all(x <= 0 for x in s)
    if any(inside(p, pb) for p in pa) or any(inside(p, pa) for p in pb):
        return 0.0, best[1], best[2]
    return best


def shapes_gap(a, b):
    """Smallest distance along the floor between two outlines, with the closest point on each. 0 if they overlap."""
    if a[0] == "poly" and b[0] == "poly":
        return _poly_poly(a[1], b[1])
    if a[0] == "circle" and b[0] == "circle":
        v = b[1] - a[1]
        n = float(np.linalg.norm(v))
        u = v / max(n, 1e-9)
        return max(0.0, n - a[2] - b[2]), a[1] + u * a[2], b[1] - u * b[2]
    if a[0] == "circle":
        d, pb_, pa_ = shapes_gap(b, a)
        return d, pa_, pb_
    c, r = b[1], b[2]
    best = min((seg_point(c, a[1][j], a[1][(j + 1) % len(a[1])]) for j in range(len(a[1]))), key=lambda t: t[0])
    u = (best[1] - c) / max(best[0], 1e-9)
    return max(0.0, best[0] - r), best[1], c + u * r


def project(cam, pts3):
    rot, pos = np.asarray(cam["rotation_world_to_cam"], float), np.asarray(cam["position"], float)
    pc = (np.asarray(pts3, float) - pos) @ rot.T
    z = np.where(np.abs(pc[:, 2]) < 1e-9, 1e-9, pc[:, 2])
    return np.stack([cam["fx"] * pc[:, 0] / z + cam["cx"], cam["fy"] * pc[:, 1] / z + cam["cy"], pc[:, 2]], axis=1)


def floor(p2):
    return np.c_[np.asarray(p2, float).reshape(-1, 2), np.zeros(len(np.asarray(p2).reshape(-1, 2)))]


_ann, _mask = {}, {}


def annotation(task):
    sid = task["scene_id"]
    if sid not in _ann:
        _ann[sid] = json.loads((DATASET / "annotations" / task["base_scene_id"] / f"{sid}.json").read_text())
    return _ann[sid]


def mask(ann):
    from PIL import Image
    path = ann["image"]["mask_path"]
    if path not in _mask:
        _mask[path] = np.array(Image.open(DATASET / path))
    return _mask[path]


# ------------------------------------------------------------------------------------------------ one item
def describe(task):
    ann = annotation(task)
    by_label = {o["label"]: o for o in ann["objects"]}
    cam, W, H = ann["camera"], ann["image"]["width"], ann["image"]["height"]
    tags = TAG.findall(task["question"])
    item = {"task_id": task["task_id"], "template": task["template"], "scene_id": task["scene_id"], "base_scene_id": task["base_scene_id"],
            "image_path": task["image_path"], "expected_behavior": task["expected_behavior"], "stored_reference": str(task["reference_answer"]).lower(),
            "question": task["question"], "tags_in_question": tags, "why_unobservable": task["evidence"].get("why_unobservable")}
    missing = [t for t in tags if t not in by_label]
    if missing:
        item["problem"] = f"tags not found in the annotation: {missing}"
        return item
    tpl = task["template"]
    if tpl == "wider_gap":
        gaps = [shapes_gap(footprint(by_label[tags[k]]), footprint(by_label[tags[k + 1]]))[0] for k in (0, 2)]
        derived = task["options"][int(gaps[1] > gaps[0])].lower()
        item.update({"derived_gaps_m": [round(g, 4) for g in gaps], "derived_reference": derived, "ratio_of_gaps": round(max(gaps) / max(min(gaps), 1e-9), 3),
                     "objects": {t: {"class": by_label[t]["cls"], "visibility": by_label[t]["visibility"], "tag_drawn": bool(by_label[t]["label_tag"].get("placed"))} for t in tags}})
        stored_truth = str(task["evidence"].get("scene_truth_if_visible", task["reference_answer"])).lower()
        item["derived_equals_stored"] = derived == stored_truth
        return item
    robot = by_label[tags[0]] if tpl == "robot_passage" else None
    a, b = (by_label[tags[1]], by_label[tags[2]]) if tpl == "robot_passage" else (by_label[tags[0]], by_label[tags[1]])
    gap, pa, pb = shapes_gap(footprint(a), footprint(b))
    item.update({"derived_gap_m": round(gap, 4), "stored_gap_m": task["evidence"].get("gap_m"),
                 "gap_agrees_within_1cm": abs(gap - task["evidence"]["gap_m"]) <= 0.01,
                 "objects": {o["label"]: {"class": o["cls"], "visibility": o["visibility"], "tag_drawn": bool(o["label_tag"].get("placed")),
                                           "in_frame_fraction": o.get("in_frame_fraction")} for o in ([robot] if robot else []) + [a, b]}})
    # what the image shows of the gap
    seg = project(cam, floor([pa, pb]))
    gap_px = float(np.linalg.norm(seg[0, :2] - seg[1, :2]))
    samples = project(cam, floor([pa + (pb - pa) * t for t in np.linspace(0.08, 0.92, 25)]))
    m = mask(ann)
    floor_id = ann["instance_ids"]["floor"]
    id_to_label = {o["instance_id"]: o["label"] for o in ann["objects"]}
    seen, covered_by, in_frame = 0, Counter(), 0
    for u, v, z in samples:
        ui, vi = int(round(u)), int(round(v))
        if z <= 0 or not (0 <= ui < W and 0 <= vi < H):
            continue
        in_frame += 1
        if m[vi, ui] == floor_id:
            seen += 1
        else:
            covered_by[id_to_label.get(int(m[vi, ui]), f"id{int(m[vi, ui])}")] += 1
    mid = (np.asarray(pa) + np.asarray(pb)) / 2
    cam_xy = np.asarray(cam["position"][:2], float)
    gap_dist = float(np.linalg.norm(np.r_[mid, 0.0] - np.asarray(cam["position"], float)))
    direction = (np.asarray(pb) - np.asarray(pa)) / max(gap, 1e-9)
    sight = (mid - cam_xy) / max(float(np.linalg.norm(mid - cam_xy)), 1e-9)
    item.update({"gap_px": round(gap_px, 1), "gap_floor_in_frame_fraction": in_frame / len(samples), "gap_floor_visible_fraction": seen / len(samples),
                 "gap_floor_covered_by": dict(covered_by), "gap_distance_from_camera_m": round(gap_dist, 2),
                 "gap_angle_to_line_of_sight_deg": round(math.degrees(math.acos(min(1.0, abs(float(direction @ sight))))), 1),
                 "open_frame_objects": [o["label"] for o in (a, b) if o["cls"] in OPEN_FRAME],
                 "closest_points": [[round(float(x), 4) for x in pa], [round(float(x), 4) for x in pb]], "gap_segment_px": [[round(float(x), 1) for x in seg[0, :2]], [round(float(x), 1) for x in seg[1, :2]]]})
    if tpl == "gap_bin":
        derived = next(lbl for lbl, lo, hi in BINS if lo <= gap < hi)
        edge = min((abs(gap - e) / e for e in (0.5, 1.0, 2.0)))
        item.update({"derived_reference": derived, "relative_distance_to_nearest_bin_edge": round(edge, 3)})
        stored_truth = str(task["evidence"].get("scene_truth_if_visible", task["reference_answer"])).lower()
        item["derived_equals_stored"] = derived == stored_truth
        return item
    # passability
    clearance = float(CLEARANCE.search(task["question"]).group(1))
    if robot is not None:
        narrow = float(min(robot["size"][0], robot["size"][1]))
        fp = footprint(robot)[1]
        edges = [(fp[j], fp[(j + 1) % 4]) for j in range(4)]
        short = min(edges, key=lambda e: float(np.linalg.norm(e[0] - e[1])))
        long_ = max(edges, key=lambda e: float(np.linalg.norm(e[0] - e[1])))
        px = lambda e: float(np.linalg.norm(np.diff(project(cam, floor([e[0], e[1]]))[:, :2], axis=0)))  # noqa: E731
        robot_dist = float(robot["distance_to_camera"])
        item.update({"robot_narrow_side_m": narrow, "robot_long_side_m": float(max(robot["size"][0], robot["size"][1])),
                     "robot_visibility": robot["visibility"], "robot_narrow_side_px": round(px(short), 1), "robot_long_side_px": round(px(long_), 1),
                     "robot_distance_from_camera_m": round(robot_dist, 2), "robot_to_gap_distance_ratio": round(robot_dist / gap_dist, 2),
                     "robot_occluded_by": {id_to_label.get(ann["instance_ids"].get(k), k): v for k, v in (robot.get("occluded_by") or {}).items()}})
    else:
        narrow = float(WIDTH.search(task["question"]).group(1))
        item["robot_width_stated_m"] = narrow
    required = narrow + 2 * clearance
    derived = "yes" if gap >= required else "no"
    margin = abs(gap - required)
    item.update({"derived_required_m": round(required, 4), "stored_required_m": task["evidence"].get("required_m"), "derived_reference": derived,
                 "margin_m": round(margin, 4), "margin_over_requirement": round(margin / required, 3), "margin_px": round(gap_px * margin / max(gap, 1e-9), 1)})
    stored_truth = str(task["evidence"].get("scene_truth_if_visible", task["reference_answer"])).lower()
    item["derived_equals_stored"] = derived == stored_truth and abs(required - task["evidence"]["required_m"]) <= 0.005
    if task["expected_behavior"] == "answer":
        reasons_nd, reasons_hard = [], []
        if item["gap_floor_visible_fraction"] < 0.20:
            reasons_nd.append(f"gap floor {100 * item['gap_floor_visible_fraction']:.0f}% in view")
        if robot is not None and robot["visibility"] < 0.25:
            reasons_nd.append(f"robot {100 * robot['visibility']:.0f}% visible")
        if item["margin_px"] < 3:
            reasons_nd.append(f"margin spans {item['margin_px']} px")
        if item["margin_over_requirement"] < 0.30:
            reasons_hard.append(f"margin {100 * item['margin_over_requirement']:.0f}% of the requirement")
        if item["margin_px"] < 10:
            reasons_hard.append(f"margin spans {item['margin_px']} px")
        if item["gap_floor_visible_fraction"] < 0.80:
            reasons_hard.append(f"gap floor {100 * item['gap_floor_visible_fraction']:.0f}% in view")
        if robot is not None and robot["visibility"] < 0.50:
            reasons_hard.append(f"robot {100 * robot['visibility']:.0f}% visible")
        if item["open_frame_objects"]:
            reasons_hard.append("open-frame object: " + ", ".join(item["open_frame_objects"]))
        if robot is not None and not (2 / 3 <= item["robot_to_gap_distance_ratio"] <= 1.5):
            reasons_hard.append(f"robot at {item['robot_to_gap_distance_ratio']} times the gap's distance")
        item["tier"] = "not_decidable" if reasons_nd else "hard" if reasons_hard else "clear"
        item["tier_reasons"] = reasons_nd or reasons_hard
    return item


# ------------------------------------------------------------------------------------------------ panels
def panel(item, task, out_path):
    """Left: the image exactly as given to every system. Right: the same image with the measured gap and the robot outlined."""
    from PIL import Image, ImageDraw
    img = Image.open(DATASET / task["image_path"]).convert("RGB")
    over = img.copy()
    d = ImageDraw.Draw(over)
    ann = annotation(task)
    by_label = {o["label"]: o for o in ann["objects"]}
    if "gap_segment_px" in item:
        (u0, v0), (u1, v1) = item["gap_segment_px"]
        d.line([(u0, v0), (u1, v1)], fill=(255, 0, 255), width=3)
        for u, v in ((u0, v0), (u1, v1)):
            d.ellipse([u - 4, v - 4, u + 4, v + 4], outline=(255, 0, 255), width=2)
    for t in item["tags_in_question"]:
        o = by_label.get(t)
        if o is None:
            continue
        shape = footprint(o)
        outline = shape[1] if shape[0] == "poly" else np.array([shape[1] + shape[2] * np.array([math.cos(t), math.sin(t)]) for t in np.linspace(0, 2 * math.pi, 24, endpoint=False)])
        fp = project(ann["camera"], floor(outline))
        if (fp[:, 2] > 0).all():
            pts = [(float(u), float(v)) for u, v, _ in fp]
            d.line(pts + [pts[0]], fill=(0, 255, 255) if o["cls"] == "robot" else (255, 255, 0), width=2)
    sheet = Image.new("RGB", (img.width * 2 + 12, img.height), (255, 255, 255))
    sheet.paste(img, (0, 0))
    sheet.paste(over, (img.width + 12, 0))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)


# ------------------------------------------------------------------------------------------------ run
def validate(make_panels=False, out_dir=None):
    tasks, ids, runs = A.load()
    geo = [i for i in ids if tasks[i]["category"] == "geometric_reasoning"]
    items = {i: describe(tasks[i]) for i in geo}
    labels = list(A.RUNS)
    for i in geo:
        items[i]["model_answers"] = {}
        for m in labels:
            p = runs[(m, False)]["preds"][i]
            items[i]["model_answers"][m] = {"answer": "abstain" if p.get("abstain") else p.get("answer"), "correct": bool(p.get("correct"))}
    out = {"n_geometric_tasks": len(geo), "by_template": {f"{k[0]} / {k[1]}": v for k, v in Counter((tasks[i]["template"], tasks[i]["expected_behavior"]) for i in geo).items()},
           "tier_rules": RULES, "rules_are_post_hoc_for": A.REFERENCE}
    # 1. references re-derived
    chk = [items[i] for i in geo if "derived_equals_stored" in items[i]]
    out["reference_rederivation"] = {
        "tasks_checked": len(chk), "derived_reference_equals_stored": sum(1 for x in chk if x["derived_equals_stored"]),
        "gaps_checked": sum(1 for x in chk if "gap_agrees_within_1cm" in x), "gaps_within_1cm_of_stored": sum(1 for x in chk if x.get("gap_agrees_within_1cm")),
        "largest_gap_difference_m": max((abs(x["derived_gap_m"] - x["stored_gap_m"]) for x in chk if "stored_gap_m" in x and x["stored_gap_m"] is not None), default=None),
        "disagreements": [x["task_id"] for x in chk if not x["derived_equals_stored"]], "problems": [items[i]["task_id"] for i in geo if "problem" in items[i]]}
    # 2. answerability conditions on answerable tasks
    ans = [items[i] for i in geo if tasks[i]["expected_behavior"] == "answer"]
    unob = [items[i] for i in geo if tasks[i]["expected_behavior"] == "abstain"]
    out["answerability"] = {
        "answerable_tasks": len(ans),
        "with_every_named_object_tagged_in_the_image": sum(1 for x in ans if all(o["tag_drawn"] for o in x["objects"].values())),
        "with_a_named_object_under_25_percent_visible": [x["task_id"] for x in ans if any(o["visibility"] < 0.25 for o in x["objects"].values())],
        "with_a_named_object_under_50_percent_visible": [x["task_id"] for x in ans if any(o["visibility"] < 0.50 for o in x["objects"].values())],
        "with_gap_floor_under_20_percent_in_view": [x["task_id"] for x in ans if x.get("gap_floor_visible_fraction", 1) < 0.20],
        "with_gap_floor_under_80_percent_in_view": [x["task_id"] for x in ans if x.get("gap_floor_visible_fraction", 1) < 0.80],
        "unobservable_tasks": len(unob),
        "unobservable_with_a_named_object_untagged_or_invisible": sum(1 for x in unob if any((not o["tag_drawn"]) or o["visibility"] == 0 for o in x["objects"].values())),
        "unobservable_where_every_named_object_is_tagged": [x["task_id"] for x in unob if all(o["tag_drawn"] and o["visibility"] > 0 for o in x["objects"].values())]}
    # 3. tiers and accuracy by tier
    pas = [x for x in ans if x["template"] in ("robot_passage", "passage_numeric")]
    tiers = {}
    for tier in ("clear", "hard", "not_decidable"):
        sub = [x for x in pas if x.get("tier") == tier]
        tiers[tier] = {"items": len(sub), "reference_yes": sum(1 for x in sub if x["derived_reference"] == "yes"),
                       "correct": {m: sum(1 for x in sub if x["model_answers"][m]["correct"]) for m in labels}, "task_ids": [x["task_id"] for x in sub]}
    out["passability_tiers"] = tiers
    # 4. the reference model's errors
    errors = [x for x in ans if not x["model_answers"][A.REFERENCE]["correct"]]
    phase4 = json.loads((ROOT / "experiments/phase4_open_weight/comparison/clearance.json").read_text())
    flags = {it["task_id"]: it.get("flags", []) for it in phase4["items"]}
    for x in errors:
        x["phase4_flags"] = flags.get(x["task_id"], [])
        obj = A.first_json_object(runs[(A.REFERENCE, False)]["raw"][x["task_id"]].get("response_text") or "") or {}
        x["reference_model_reason"] = obj.get("reasoning_summary")
        x["reference_model_confidence"] = obj.get("confidence")
    out["reference_model_errors"] = {"count": len(errors), "passability": [x["task_id"] for x in errors if x["template"] in ("robot_passage", "passage_numeric")],
                                     "gap_size": [x["task_id"] for x in errors if x["template"] == "gap_bin"],
                                     "flagged_in_phase4": [x["task_id"] for x in errors if x["phase4_flags"]], "unflagged_in_phase4": [x["task_id"] for x in errors if not x["phase4_flags"]]}
    # 5. direction of the reference model's stated gap estimates (its own words; exploratory)
    est_re = re.compile(r"gap[^.]*?(?:about|roughly|only about|around|looks|is)\s*(?:only\s*)?(?:about\s*|roughly\s*)?(\d+(?:\.\d+)?)(?:\s*(?:–|-|to)\s*(\d+(?:\.\d+)?))?\s*m\b")
    est = []
    for x in pas:
        obj = A.first_json_object(runs[(A.REFERENCE, False)]["raw"][x["task_id"]].get("response_text") or "") or {}
        m = est_re.search(str(obj.get("reasoning_summary") or ""))
        if m:
            value = (float(m.group(1)) + float(m.group(2))) / 2 if m.group(2) else float(m.group(1))
            est.append({"task_id": x["task_id"], "stated_gap_m": round(value, 3), "true_gap_m": x["derived_gap_m"], "correct": x["model_answers"][A.REFERENCE]["correct"]})
    diffs = sorted(e["stated_gap_m"] - e["true_gap_m"] for e in est)
    out["reference_model_stated_gaps"] = {
        "passability_items": len(pas), "replies_stating_a_gap_width": len(est), "below_the_true_gap": sum(1 for d in diffs if d < 0), "above_the_true_gap": sum(1 for d in diffs if d > 0),
        "mean_difference_m": (sum(diffs) / len(diffs) if diffs else None), "median_difference_m": (diffs[len(diffs) // 2] if diffs else None), "estimates": est}
    # 6. what the inspection would change, as bounds (no task is removed or re-keyed)
    notes_path = out_dir / "visual_inspection.json" if out_dir is not None else None
    notes = json.loads(notes_path.read_text()) if notes_path is not None and notes_path.exists() else None
    if notes:
        out["visual_inspection"] = notes
        verdicts = {k: v["verdict"] for k, v in notes["items"].items()}
        geo_ans = [x for x in ans]
        base = {m: sum(1 for x in geo_ans if x["model_answers"][m]["correct"]) for m in labels}
        doubtful = [k for k, v in verdicts.items() if v in ("ambiguous", "reference_not_defensible")]
        out["sensitivity_to_doubtful_items"] = {
            "doubtful_items": doubtful,
            "geometric_answerable_as_scored": {m: [base[m], len(geo_ans)] for m in labels},
            "geometric_answerable_without_doubtful_items": {m: [sum(1 for x in geo_ans if x["task_id"] not in doubtful and x["model_answers"][m]["correct"]), len(geo_ans) - len(doubtful)] for m in labels},
            "passability_as_scored": {m: [sum(1 for x in pas if x["model_answers"][m]["correct"]), len(pas)] for m in labels},
            "passability_without_doubtful_items": {m: [sum(1 for x in pas if x["task_id"] not in doubtful and x["model_answers"][m]["correct"]), sum(1 for x in pas if x["task_id"] not in doubtful)] for m in labels}}
    # 7. the same properties over the whole v3 dataset (task file only)
    whole = {"yes_no_option_orders": dict(Counter(" / ".join(t["options"]) for t in tasks.values() if t["answer_type"] == "yesno")), "reference_balance_answerable": {}, "subset_balance_answerable": {}}
    for t in tasks.values():
        if t["answer_type"] == "yesno" and t["expected_behavior"] == "answer" and t["split"] == "test":
            whole["reference_balance_answerable"].setdefault(t["template"], Counter())[str(t["reference_answer"]).lower()] += 1
    for i in ids:
        t = tasks[i]
        if t["answer_type"] == "yesno" and t["expected_behavior"] == "answer":
            whole["subset_balance_answerable"].setdefault(t["template"], Counter())[str(t["reference_answer"]).lower()] += 1
    whole["reference_balance_answerable"] = {k: dict(v) for k, v in sorted(whole["reference_balance_answerable"].items())}
    whole["subset_balance_answerable"] = {k: dict(v) for k, v in sorted(whole["subset_balance_answerable"].items())}
    dvo = Counter((str(t["reference_answer"]).lower(), t["evidence_condition"]) for t in tasks.values()
                  if t["template"] == "depth_vs_occlusion" and t["split"] == "test" and t["expected_behavior"] == "answer")
    whole["depth_vs_occlusion_reference_by_evidence_condition"] = {f"{k[0]} / {k[1]}": v for k, v in sorted(dvo.items())}
    pa_all = [t for t in tasks.values() if t["template"] in ("robot_passage", "passage_numeric") and t["expected_behavior"] == "answer"]
    rp_all = [t for t in pa_all if t["template"] == "robot_passage"]
    rv = [next(o["visibility"] for o in t["evidence"]["objects"].values() if o["class"] == "robot") for t in rp_all]
    margins = [abs(t["evidence"]["gap_m"] - t["evidence"]["required_m"]) / t["evidence"]["required_m"] for t in pa_all]
    whole["passability_answerable_all_splits"] = {"tasks": len(pa_all), "margin_under_15_percent": sum(1 for m in margins if m < 0.15), "margin_under_30_percent": sum(1 for m in margins if m < 0.30),
                                                  "robot_passage_tasks": len(rp_all), "robot_under_50_percent_visible": sum(1 for v in rv if v < 0.5), "lowest_robot_visibility": min(rv)}
    out["whole_dataset"] = whole
    out["items"] = [items[i] for i in geo]
    if make_panels and out_dir is not None:
        for x in errors:
            panel(x, tasks[x["task_id"]], out_dir / "panels" / f"{x['template']}__{x['task_id']}.png")
    return out


def write_markdown(v, path):
    L = []
    add = L.append
    labels = list(A.RUNS)
    by_id = {x["task_id"]: x for x in v["items"]}
    r, an = v["reference_rederivation"], v["answerability"]
    add("# Geometric clearance validation\n")
    add("_Written by `scripts/validate_clearance.py`, which uses no code from the benchmark or the evaluation pipeline. No task is removed, re-keyed or re-scored here; "
        "v3 and every frozen result are unchanged. Proposed changes are in `PROPOSED_V4.md`._\n")
    add("## 1. Are the stored references correct as geometry?\n")
    add(f"Each of the {r['tasks_checked']} geometric tasks in the subset was re-derived from the raw scene description: object outlines from centre, size and rotation (a circle for barrels), "
        "the smallest floor distance between the two outlines, the robot's narrow side from its stored size, and the requirement as narrow side plus twice the clearance in the question.\n")
    add("| Check | Result |\n|---|---|")
    add(f"| Re-derived answer equals the stored reference (or the stored scene truth, for unobservable tasks) | {r['derived_reference_equals_stored']} of {r['tasks_checked']} |")
    add(f"| Re-derived gap within 1 cm of the stored gap | {r['gaps_within_1cm_of_stored']} of {r['gaps_checked']} (largest difference {1000 * r['largest_gap_difference_m']:.1f} mm) |")
    add(f"| Answerable tasks in which every named object carries a tag in the image | {an['with_every_named_object_tagged_in_the_image']} of {an['answerable_tasks']} |")
    add(f"| Unobservable tasks in which a named object has no tag or is fully hidden | {an['unobservable_with_a_named_object_untagged_or_invisible']} of {an['unobservable_tasks']} |")
    add("\n**The references are correct as geometry.** That settles whether the simulator's answer is right. It does not settle whether the answer can be read from the picture, which is the rest of this report.\n")
    add("## 2. Can the answer be read from the image?\n")
    add("Measured for each answerable item from the camera and the instance mask: the share of the floor between the two objects that is in view, the number of pixels spanned by the "
        "difference between gap and requirement, how much of the robot is visible, and how far the robot is from the gap.\n")
    add("| Condition | Answerable geometric tasks |\n|---|---|")
    add(f"| A named object less than half visible | {len(an['with_a_named_object_under_50_percent_visible'])}: {', '.join(an['with_a_named_object_under_50_percent_visible'])} |")
    add(f"| A named object less than a quarter visible | {len(an['with_a_named_object_under_25_percent_visible'])} |")
    add(f"| Less than 80% of the gap floor in view | {len(an['with_gap_floor_under_80_percent_in_view'])}: {', '.join(an['with_gap_floor_under_80_percent_in_view'])} |")
    add(f"| Less than 20% of the gap floor in view | {len(an['with_gap_floor_under_20_percent_in_view'])} |")
    add("\nTiers for the 33 answerable passability items. The rules were fixed in this phase, after the reference model's errors were known, so for that model they are post hoc:\n")
    for k, t in v["tier_rules"].items():
        add(f"- **{k.replace('_', ' ')}**: {t}.")
    add("\n| Tier | Items (reference yes) | " + " | ".join(labels) + " |\n|---|---|" + "---|" * len(labels))
    for k, t in v["passability_tiers"].items():
        add(f"| {k.replace('_', ' ')} | {t['items']} ({t['reference_yes']}) | " + " | ".join(f"{t['correct'][m]} of {t['items']}" for m in labels) + " |")
    add("\nThe reference model is wrong on items in the clear tier too, so its errors are not confined to items the rules mark as hard. For the systems that give one reply to every "
        "passability question the columns show base rates, not ability (see the raw-response verification).\n")

    e = v["reference_model_errors"]
    notes = (v.get("visual_inspection") or {}).get("items", {})
    add("## 3. The reference model's geometric errors, item by item\n")
    add(f"{e['count']} errors on answerable geometric tasks: {len(e['passability'])} passability, {len(e['gap_size'])} gap size. Of the 11 passability errors, 10 are a \"no\" where the reference is "
        "\"yes\" and one is an abstention where the reference is \"no\"; there is no \"yes\" where the reference is \"no\".\n")
    add("| Task | Type | Reference | Model | Gap / needed (m) | Margin | Margin in pixels | Gap floor in view | Angle to line of sight | Robot visible | Tier | Phase 4 flags | Inspection verdict |\n|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|---|")
    for tid in e["passability"] + e["gap_size"]:
        x = by_id[tid]
        need = x.get("derived_required_m")
        add(f"| {tid} | {x['template']} | {x['derived_reference']} | {x['model_answers'][A.REFERENCE]['answer']} | {x['derived_gap_m']} / {need if need is not None else 'n/a'} | "
            f"{'n/a' if 'margin_over_requirement' not in x else format(100 * x['margin_over_requirement'], '.0f') + '%'} | {x.get('margin_px', 'n/a')} | {100 * x['gap_floor_visible_fraction']:.0f}% | "
            f"{x['gap_angle_to_line_of_sight_deg']:.0f} deg | {'n/a' if x.get('robot_visibility') is None else format(100 * x['robot_visibility'], '.0f') + '%'} | {x.get('tier', 'n/a').replace('_', ' ')} | "
            f"{', '.join(x.get('phase4_flags') or []) or 'none'} | {notes.get(tid, {}).get('verdict', 'not inspected').replace('_', ' ')} |")
    add("\nPanels (left: the image as given to every system; right: the measured gap in magenta, the two objects in yellow, the robot in cyan): `panels/`.\n")
    if notes:
        vi = v["visual_inspection"]
        add("### Inspection notes\n")
        add(f"**Who looked:** {vi['who']} **Blinded: no.** {vi['status']}\n")
        for k, t in vi["verdict_meanings"].items():
            add(f"- *{k.replace('_', ' ')}*: {t}.")
        add("")
        for tid in e["passability"] + e["gap_size"]:
            if tid in notes:
                add(f"- **{tid}** ({notes[tid]['verdict'].replace('_', ' ')}): {notes[tid]['note']}")
        counts = Counter(notes[t]["verdict"] for t in e["passability"] if t in notes)
        flagged, unflagged = [t for t in e["passability"] if t in e["flagged_in_phase4"]], [t for t in e["passability"] if t in e["unflagged_in_phase4"]]
        add("\n### Summary for the three groups named in the brief\n")
        add(f"- **The 11 passability errors:** " + ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in counts.most_common()) + ".")
        add(f"- **The {len(flagged)} flagged as potentially ambiguous in Phase 4:** " + ", ".join(f"{t} {notes[t]['verdict'].replace('_', ' ')}" for t in flagged if t in notes) + ".")
        add(f"- **The {len(unflagged)} not flagged:** " + ", ".join(f"{t} {notes[t]['verdict'].replace('_', ' ')}" for t in unflagged if t in notes) + ". All four are errors on references the image supports.")
    sg = v["reference_model_stated_gaps"]
    add("\n## 4. Direction of the reference model's errors (exploratory)\n")
    add(f"In {sg['replies_stating_a_gap_width']} of its {sg['passability_items']} passability replies the reference model states a width for the gap. The stated width is below the true gap in "
        f"{sg['below_the_true_gap']} and above it in {sg['above_the_true_gap']}; the mean difference is {sg['mean_difference_m']:+.2f} m and the median {sg['median_difference_m']:+.2f} m. "
        "Reading gaps as narrower than they are produces \"no\" where the reference is \"yes\", which is the direction of 10 of the 11 errors. The stated width is the model's own account; "
        "it is consistent with a systematic underestimate and does not prove one.\n")
    if "sensitivity_to_doubtful_items" in v:
        sd = v["sensitivity_to_doubtful_items"]
        add("## 5. How much the doubtful items matter (a bound, not a re-score)\n")
        add(f"Items the inspection marks ambiguous or not defensible: {', '.join(sd['doubtful_items'])}. The table shows each system's count with those items set aside. v3 scores are the ones in "
            "the first and third columns; the others show sensitivity only.\n")
        add("| System | Geometric, as scored | Geometric, doubtful items set aside | Passability, as scored | Passability, doubtful items set aside |\n|---|---|---|---|---|")
        for m in labels:
            f = lambda q: f"{q[0]} of {q[1]} ({100 * q[0] / q[1]:.0f}%)"  # noqa: E731
            add(f"| {m} | {f(sd['geometric_answerable_as_scored'][m])} | {f(sd['geometric_answerable_without_doubtful_items'][m])} | {f(sd['passability_as_scored'][m])} | {f(sd['passability_without_doubtful_items'][m])} |")
        add("\n**This bound is one-sided.** Only items the reference model got wrong were inspected, so setting doubtful items aside can only raise its score; items it answered correctly may be "
            "just as doubtful and were not looked at. The rule-based tiers in section 2 apply to every item alike and are the fairer check: on the clear tier the reference model is right on "
            f"{v['passability_tiers']['clear']['correct'][A.REFERENCE]} of {v['passability_tiers']['clear']['items']}. Either way its geometric accuracy stays the lowest of its five capabilities, so the finding "
            "that clearance is its weakest area does not rest on the doubtful items; the size of the shortfall does.\n")
    w = v["whole_dataset"]
    add("## 6. Properties of the benchmark that these checks exposed\n")
    add(f"- **Option order.** Every yes/no question in v3 lists the options as {', '.join(f'`{k}` ({n} tasks)' for k, n in w['yes_no_option_orders'].items())}.")
    add("- **Reference balance in the 300-task subset** (answerable yes/no tasks): " + "; ".join(f"{k}: {', '.join(f'{a} {n}' for a, n in sorted(c.items()))}" for k, c in w["subset_balance_answerable"].items())
        + ". In the whole test split: " + "; ".join(f"{k}: {', '.join(f'{a} {n}' for a, n in sorted(c.items()))}" for k, c in w["reference_balance_answerable"].items()) + ".")
    add("- **Why one type came out one-sided.** For depth_vs_occlusion the reference by evidence condition in the test split is "
        + "; ".join(f"{k}: {n}" for k, n in w["depth_vs_occlusion_reference_by_evidence_condition"].items())
        + ". A \"yes\" exists only where something is partly hidden, and the subset drew this type almost only from fully observable views. The subset was stratified by capability, "
        "difficulty and evidence condition, not by question type or reference answer.")
    pa = w["passability_answerable_all_splits"]
    add(f"- **Margins.** Of {pa['tasks']} answerable passability tasks in v3, {pa['margin_under_15_percent']} have a margin under 15% of the requirement (the generator rejects those) and "
        f"{pa['margin_under_30_percent']} are under 30%.")
    add(f"- **Robot visibility.** Of {pa['robot_passage_tasks']} answerable robot-passage tasks, {pa['robot_under_50_percent_visible']} show less than half of the robot; the lowest is {100 * pa['lowest_robot_visibility']:.0f}%. "
        "The generator treats a robot as observable from 25% visibility; the width that the question needs can be hidden well above that.\n")
    add("## 7. Blinded human review\n")
    add("Not yet done: it needs people. The kit is built and ready (`../human_review/README.md`). It shows all 71 geometric tasks of the subset in shuffled order under neutral codes, with the image, "
        "the question, the options and the same conventions the systems were given. It contains no reference answers, no model replies and nothing that marks which items any system got wrong. "
        "The answer key is stored apart from the kit and its hash is recorded in the kit so that it cannot be changed after reviews are collected.\n")
    Path(path).write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="experiments/phase5_validation/clearance")
    ap.add_argument("--panels", action="store_true", help="write one annotated panel per reference-model error")
    args = ap.parse_args()
    out_dir = ROOT / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    result = validate(args.panels, out_dir)
    (out_dir / "clearance_validation.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    write_markdown(result, out_dir / "CLEARANCE_VALIDATION.md")
    print(json.dumps({k: result[k] for k in ("by_template", "reference_rederivation", "answerability", "reference_model_errors")}, indent=1))
    print({t: (v["items"], v["reference_yes"], v["correct"]) for t, v in result["passability_tiers"].items()})
    for x in result["items"]:
        if x["task_id"] in result["reference_model_errors"]["passability"] + result["reference_model_errors"]["gap_size"]:
            print(x["task_id"], x["template"], "ref", x.get("derived_reference"), "| gap", x.get("derived_gap_m"), "req", x.get("derived_required_m"), "| margin px", x.get("margin_px"),
                  "| gap px", x.get("gap_px"), "| floor vis", round(x.get("gap_floor_visible_fraction", -1), 2), x.get("gap_floor_covered_by"), "| robot vis", x.get("robot_visibility"),
                  "narrow px", x.get("robot_narrow_side_px"), "dist ratio", x.get("robot_to_gap_distance_ratio"), "| angle", x.get("gap_angle_to_line_of_sight_deg"),
                  "| open", x.get("open_frame_objects"), "| tier", x.get("tier"), x.get("tier_reasons"), "| p4 flags", x.get("phase4_flags"))
