"""Geometric clearance investigation: where do passability and clearance judgements go wrong?

For every clearance question in an evaluated task set this module derives, from the stored scene annotation alone:

* the true gap, the requirement, and their ratio (how far the item is from the yes/no threshold);
* the gap as the camera sees it: its length in pixels, the camera's distance to it, and how closely it runs along
  the line of sight (a gap that points away from the camera is foreshortened);
* flags for items that may be hard or ambiguous for reasons that lie in the benchmark and not in a model.

It then tabulates each model's answers against those descriptors. With two models it also separates errors both
models make on the same item (a hint that the item is hard or ambiguous) from errors only one makes.

The flags are fixed rules, written down before any second-model result existed. They were chosen after the first
model's errors had been read, so with respect to that model they are post hoc; that is stated wherever they are used.
They mark items as *potentially* ambiguous. Whether a person could answer them from the image is not known: there is
no human baseline.

Everything here is exploratory.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from ..geometry import segment_hits_polygon
from .compare import paired
from .metrics import prop

PASSAGE_TEMPLATES = ("robot_passage", "passage_numeric")
CLEARANCE_TEMPLATES = PASSAGE_TEMPLATES + ("gap_bin", "wider_gap")
BIN_LABELS = ["less than 0.5 m", "between 0.5 m and 1 m", "between 1 m and 2 m", "more than 2 m"]
BIN_EDGES = [0.5, 1.0, 2.0]

# Fixed rules for "potentially ambiguous" items.
NEAR_THRESHOLD_RATIO = 1.30        # passage: gap within 30% of the requirement (the generator already rejects 15%)
NEAR_BIN_EDGE = 0.25               # clearance bins: gap within 25% of a bin edge (the generator rejects 12%)
DEPTH_ALIGNED = math.cos(math.radians(30))     # gap runs within 30 degrees of the line of sight
LOW_VISIBILITY = 0.50              # one of the two objects is less than half visible
GAP_PAD_M = 0.05                   # another floor object within 5 cm of the measured gap segment
FLAG_LABELS = {
    "near_threshold": "gap within 30% of the requirement, or within 25% of a clearance-bin edge",
    "third_object_in_gap": "another object on the floor stands in the measured gap",
    "depth_aligned": "gap runs within 30 degrees of the line of sight (foreshortened)",
    "low_visibility": "one of the two objects is less than half visible",
}
GAP_WIDTH_BINS = [(0.0, 0.5), (0.5, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 99.0)]
VISIBILITY_BINS = [("less than half visible", 0.0, 0.5), ("half to 90% visible", 0.5, 0.9), ("90% or more visible", 0.9, 1.01)]
RATIO_BINS = [(0.0, 0.8), (0.8, 1.0), (1.0, 1.2), (1.2, 1.5), (1.5, 2.0), (2.0, 99.0)]


def _bin_label(lo: float, hi: float, unit: str) -> str:
    return f"{lo:g}-{hi:g}{unit}" if hi < 90 else f"over {lo:g}{unit}"


def _project(ann: Dict[str, Any], pts2d: np.ndarray) -> np.ndarray:
    """Floor points (N,2) -> (N,3) pixel u, pixel v, camera depth, with the stored camera."""
    cam = ann["camera"]
    rot, pos = np.asarray(cam["rotation_world_to_cam"], float), np.asarray(cam["position"], float)
    pts = np.c_[np.asarray(pts2d, float), np.zeros(len(pts2d))]
    pc = (pts - pos) @ rot.T
    z = np.where(np.abs(pc[:, 2]) < 1e-9, 1e-9, pc[:, 2])
    return np.stack([cam["fx"] * pc[:, 0] / z + cam["cx"], cam["fy"] * pc[:, 1] / z + cam["cy"], pc[:, 2]], axis=1)


def describe_item(task: Dict[str, Any], ann: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Model-independent description of one clearance question."""
    ev = task.get("evidence", {})
    item: Dict[str, Any] = {
        "task_id": task["task_id"], "scene_id": task["scene_id"], "base_scene_id": task.get("base_scene_id") or task["scene_id"].split("_")[0],
        "template": task["template"], "difficulty": task.get("difficulty"), "view": task.get("view") or task["scene_id"].split("_", 1)[-1],
        "expected_behavior": task["expected_behavior"], "reference_answer": task["reference_answer"],
        "image_path": task["image_path"], "question": task["question"], "flags": [],
    }
    gap = ev.get("gap_m")
    if not isinstance(gap, (int, float)):
        return item                                     # wider_gap compares two gaps and has no single width
    item["gap_m"] = round(float(gap), 4)
    if task["template"] in PASSAGE_TEMPLATES:
        req = float(ev["required_m"])
        item.update({"required_m": req, "robot_width_m": ev.get("robot_width_m"), "ratio": round(gap / req, 4),
                     "margin_m": round(gap - req, 4), "truth_passable": gap >= req})
        if 1.0 / NEAR_THRESHOLD_RATIO <= gap / req <= NEAR_THRESHOLD_RATIO:
            item["flags"].append("near_threshold")
    elif task["template"] == "gap_bin":
        edge = min(BIN_EDGES, key=lambda e: abs(math.log(gap / e)))
        item.update({"nearest_bin_edge_m": edge, "edge_ratio": round(gap / edge, 4)})
        if abs(gap / edge - 1.0) < NEAR_BIN_EDGE:
            item["flags"].append("near_threshold")
    pair_uids = [u for pair in (ev.get("observability_contract") or {}).get("floor_gap", []) for u in pair]
    objs = ev.get("objects") or {}
    if not pair_uids:
        pair_uids = [v["uid"] for v in objs.values() if v.get("class") != "robot"][:2]
    vis = [v.get("visibility") for v in objs.values() if v.get("uid") in pair_uids and v.get("visibility") is not None]
    if vis:
        item["min_pair_visibility"] = round(min(vis), 4)
        if min(vis) < LOW_VISIBILITY:
            item["flags"].append("low_visibility")
    cp = ev.get("closest_points")
    if ann is not None and cp:
        p, q = np.asarray(cp[0], float), np.asarray(cp[1], float)
        mid = (p + q) / 2
        cam_pos = np.asarray(ann["camera"]["position"], float)
        px = _project(ann, np.stack([p, q]))
        sight = mid - cam_pos[:2]
        direction = q - p
        alignment = abs(float(np.dot(direction, sight))) / (np.linalg.norm(direction) * np.linalg.norm(sight) + 1e-12)
        item.update({
            "closest_points": [[round(float(v), 4) for v in p], [round(float(v), 4) for v in q]],
            "gap_segment_px": [[round(float(px[0, 0]), 1), round(float(px[0, 1]), 1)], [round(float(px[1, 0]), 1), round(float(px[1, 1]), 1)]],
            "gap_px": round(float(np.linalg.norm(px[0, :2] - px[1, :2])), 1),
            "camera_distance_m": round(float(np.linalg.norm(np.r_[mid, 0.0] - cam_pos)), 3),
            "camera_height_m": round(float(cam_pos[2]), 3),
            "depth_alignment": round(alignment, 4),
            "gap_angle_to_line_of_sight_deg": round(math.degrees(math.acos(min(1.0, alignment))), 1),
        })
        item["px_per_m"] = round(item["gap_px"] / max(item["gap_m"], 1e-6), 1)
        if alignment >= DEPTH_ALIGNED:
            item["flags"].append("depth_aligned")
        blockers = []
        for o in ann.get("objects", []):
            if o["uid"] in pair_uids or o.get("bottom_z", 0.0) > 0.30 or not o.get("footprint"):
                continue
            poly = np.asarray(o["footprint"], float)
            if len(poly) >= 3 and segment_hits_polygon(p, q, poly, pad=GAP_PAD_M):
                blockers.append(o.get("label") or o["uid"])
        if blockers:
            item["third_objects_in_gap"] = blockers
            item["flags"].append("third_object_in_gap")
        item["pair_instance_ids"] = [ann["instance_ids"][u] for u in pair_uids if u in ann.get("instance_ids", {})]
    item["potentially_ambiguous"] = bool(item["flags"])
    return item


def _answer(pred: Optional[Dict[str, Any]]) -> Optional[str]:
    if pred is None or pred["outcome"] == "no_response":
        return None
    return "ABSTAIN" if pred.get("abstain") else (pred.get("answer") if pred.get("answer") is not None else "UNPARSED")


def _terciles(values: List[float]) -> List[float]:
    return [float(np.quantile(values, 1 / 3)), float(np.quantile(values, 2 / 3))] if len(values) >= 6 else []


def _tercile_label(v: float, edges: List[float], unit: str) -> str:
    return (f"low (up to {edges[0]:.2f}{unit})" if v <= edges[0] else
            f"middle ({edges[0]:.2f}-{edges[1]:.2f}{unit})" if v <= edges[1] else f"high (over {edges[1]:.2f}{unit})")


def analyse_clearance(dataset_root: Path, tasks: List[Dict[str, Any]], runs: Dict[str, List[Dict[str, Any]]],
                      n_boot: int = 2000, reference: Optional[str] = None) -> Dict[str, Any]:
    """`runs` maps a model label to its predictions (same task ids). Returns descriptors, tables and item records.

    With `reference` set, every other model is also compared with it pairwise on the items both were scored on.
    """
    dataset_root = Path(dataset_root)
    by_model = {m: {r["task_id"]: r for r in preds} for m, preds in runs.items()}
    evaluated = set.intersection(*[set(v) for v in by_model.values()]) if by_model else set()
    anns: Dict[str, Optional[Dict[str, Any]]] = {}

    def ann_of(task):
        sid = task["scene_id"]
        if sid not in anns:
            path = dataset_root / "annotations" / sid.split("_")[0] / f"{sid}.json"
            anns[sid] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        return anns[sid]

    items = []
    for t in sorted(tasks, key=lambda t: t["task_id"]):
        if t["template"] not in CLEARANCE_TEMPLATES or t["task_id"] not in evaluated:
            continue
        item = describe_item(t, ann_of(t))
        item["models"] = {}
        for m, preds in by_model.items():
            p = preds[t["task_id"]]
            item["models"][m] = {"answer": _answer(p), "correct": bool(p["correct"]) and p["outcome"] != "no_response",
                                 "outcome": p["outcome"], "confidence": p.get("confidence"),
                                 "reasoning_summary": p.get("reasoning_summary")}
        items.append(item)

    models = list(runs)
    answerable = [i for i in items if i["expected_behavior"] == "answer"]
    passage = [i for i in answerable if i["template"] in PASSAGE_TEMPLATES]
    gap_bin = [i for i in answerable if i["template"] == "gap_bin"]
    out: Dict[str, Any] = {
        "models": models, "n_clearance_tasks": len(items), "n_answerable": len(answerable),
        "n_by_template": {t: sum(1 for i in items if i["template"] == t) for t in CLEARANCE_TEMPLATES},
        "n_passage_answerable": len(passage), "n_gap_bin_answerable": len(gap_bin),
        "flag_definitions": FLAG_LABELS,
        "flag_counts": {f: sum(1 for i in answerable if f in i["flags"]) for f in FLAG_LABELS},
        "n_potentially_ambiguous": sum(1 for i in answerable if i.get("potentially_ambiguous")),
        "note": "Exploratory. Flags are fixed rules chosen after the first model's errors were read and before any "
                "second-model result existed. There is no human baseline for these questions.",
        "per_model": {},
    }
    edges = {k: _terciles([i[k] for i in passage if k in i]) for k in ("gap_px", "camera_distance_m", "depth_alignment")}
    out["tercile_edges_passage_items"] = edges

    for m in models:
        ans = lambda i: i["models"][m]["answer"]  # noqa: E731
        ok = lambda i: i["models"][m]["correct"]  # noqa: E731
        scored = [i for i in passage if ans(i) is not None]
        wide = [i for i in scored if i["truth_passable"]]
        narrow = [i for i in scored if not i["truth_passable"]]
        res: Dict[str, Any] = {
            "all_clearance_answerable": prop(sum(1 for i in answerable if ok(i)), sum(1 for i in answerable if ans(i) is not None)),
            "passability": {
                "accuracy": prop(sum(1 for i in scored if ok(i)), len(scored)),
                "false_fail": {**prop(sum(1 for i in wide if ans(i) == "no"), len(wide)),
                               "definition": "the gap is wide enough and the model said it is not"},
                "false_pass": {**prop(sum(1 for i in narrow if ans(i) == "yes"), len(narrow)),
                               "definition": "the gap is too narrow and the model said it is wide enough"},
                "abstained_or_unparsed": sum(1 for i in scored if ans(i) in ("ABSTAIN", "UNPARSED")),
                "confusion": {f"truth_{'yes' if truth else 'no'}": {a: sum(1 for i in scored if i["truth_passable"] == truth and ans(i) == a)
                                                                 for a in ("yes", "no", "ABSTAIN", "UNPARSED")} for truth in (True, False)},
            },
            "by_gap_width": {_bin_label(lo, hi, " m"): prop(sum(1 for i in sub if ok(i)), len(sub))
                             for lo, hi in GAP_WIDTH_BINS for sub in [[i for i in scored if lo <= i["gap_m"] < hi]] if sub},
            "by_gap_to_requirement_ratio": {_bin_label(lo, hi, "x"): prop(sum(1 for i in sub if ok(i)), len(sub))
                                            for lo, hi in RATIO_BINS for sub in [[i for i in scored if lo <= i["ratio"] < hi]] if sub},
            "by_view": {v: prop(sum(1 for i in sub if ok(i)), len(sub)) for v in sorted({str(i["view"]) for i in scored})
                        for sub in [[i for i in scored if str(i["view"]) == v]]},
            "by_template": {t: prop(sum(1 for i in sub if ok(i)), len(sub)) for t in PASSAGE_TEMPLATES
                            for sub in [[i for i in scored if i["template"] == t]] if sub},
            # which answers were given at all, per question type: a model that gives one answer whatever the gap is not judging the gap
            "answers_by_template": {t: {"reference": {a: sum(1 for i in sub if i["reference_answer"] == a) for a in ("yes", "no")},
                                        "given": {a: sum(1 for i in sub if ans(i) == a) for a in ("yes", "no", "ABSTAIN", "UNPARSED")},
                                        "distinct_answers_given": len({ans(i) for i in sub if ans(i) in ("yes", "no")})}
                                    for t in PASSAGE_TEMPLATES for sub in [[i for i in scored if i["template"] == t]] if sub},
            "by_pair_visibility": {name: prop(sum(1 for i in sub if ok(i)), len(sub)) for name, lo, hi in VISIBILITY_BINS
                                   for sub in [[i for i in scored if i.get("min_pair_visibility") is not None and lo <= i["min_pair_visibility"] < hi]] if sub},
        }
        for key, unit, name in (("gap_px", " px", "by_apparent_gap_length"), ("camera_distance_m", " m", "by_camera_distance"),
                                ("depth_alignment", "", "by_alignment_with_line_of_sight")):
            if edges[key]:
                labels: Dict[str, List[Dict[str, Any]]] = {}
                for i in scored:
                    if key in i:
                        labels.setdefault(_tercile_label(i[key], edges[key], unit), []).append(i)
                order = sorted(labels.items(), key=lambda kv: ("low", "middle", "high").index(kv[0].split(" ")[0]))
                res[name] = {lab: prop(sum(1 for i in sub if ok(i)), len(sub)) for lab, sub in order}
        # ---- do errors cluster near the threshold?
        errs = [i for i in scored if not ok(i)]
        near = [i for i in scored if "near_threshold" in i["flags"]]
        far = [i for i in scored if "near_threshold" not in i["flags"]]
        res["threshold"] = {
            "errors": len(errs), "errors_near_threshold": sum(1 for i in errs if "near_threshold" in i["flags"]),
            "error_rate_near_threshold": prop(sum(1 for i in near if not ok(i)), len(near)),
            "error_rate_away_from_threshold": prop(sum(1 for i in far if not ok(i)), len(far)),
            "ratios_of_wrong_answers": sorted(i["ratio"] for i in errs),
            "largest_ratio_answered_wrong": max((i["ratio"] for i in errs if i["truth_passable"]), default=None),
            "smallest_ratio_answered_wrong": min((i["ratio"] for i in errs if not i["truth_passable"]), default=None),
        }
        # ---- flagged versus clear items
        res["by_flag"] = {f: {"flagged": prop(sum(1 for i in a if not ok(i)), len(a)), "not_flagged": prop(sum(1 for i in b if not ok(i)), len(b)),
                              "measure": "error rate"}
                          for f in FLAG_LABELS for a, b in [([i for i in scored if f in i["flags"]], [i for i in scored if f not in i["flags"]])]}
        clear = [i for i in scored if not i["potentially_ambiguous"]]
        amb = [i for i in scored if i["potentially_ambiguous"]]
        res["clear_versus_potentially_ambiguous"] = {
            "clear_items": {"error_rate": prop(sum(1 for i in clear if not ok(i)), len(clear))},
            "potentially_ambiguous_items": {"error_rate": prop(sum(1 for i in amb if not ok(i)), len(amb))},
            "errors_on_clear_items": [i["task_id"] for i in clear if not ok(i)],
            "errors_on_potentially_ambiguous_items": [i["task_id"] for i in amb if not ok(i)],
        }
        # ---- clearance bins
        gb = [i for i in gap_bin if ans(i) in BIN_LABELS and i["reference_answer"] in BIN_LABELS]
        res["clearance_bins"] = {
            "accuracy": prop(sum(1 for i in gb if ok(i)), len(gb)),
            "placed_in_a_narrower_bin": sum(1 for i in gb if BIN_LABELS.index(ans(i)) < BIN_LABELS.index(i["reference_answer"])),
            "placed_in_a_wider_bin": sum(1 for i in gb if BIN_LABELS.index(ans(i)) > BIN_LABELS.index(i["reference_answer"])),
            "errors_near_a_bin_edge": sum(1 for i in gb if not ok(i) and "near_threshold" in i["flags"]),
            "errors": sum(1 for i in gb if not ok(i)),
        }
        # ---- the same gap asked twice (plain view and the view with a screen partly hiding one object)
        groups: Dict[Any, Dict[str, Dict[str, Any]]] = {}
        for i in scored:
            key = (i["base_scene_id"], i["template"], round(i["gap_m"], 3), i.get("required_m"))
            groups.setdefault(key, {})[str(i["view"])] = i
        twice = [g for g in groups.values() if "v0" in g and any(v.startswith("a_p") for v in g)]
        res["same_gap_asked_twice"] = {
            "pairs": len(twice),
            "different_answers": sum(1 for g in twice if ans(g["v0"]) != ans(next(v for k, v in g.items() if k.startswith("a_p")))),
            "definition": "the plain view and the same view with a screen partly hiding one of the objects"}
        out["per_model"][m] = res

    if len(models) == 2:
        a, b = models
        both_scored = [i for i in passage if i["models"][a]["answer"] is not None and i["models"][b]["answer"] is not None]
        rows = [{"base_scene_id": i["base_scene_id"], "a": float(i["models"][a]["correct"]), "b": float(i["models"][b]["correct"])} for i in both_scored]
        wrong_a = {i["task_id"] for i in both_scored if not i["models"][a]["correct"]}
        wrong_b = {i["task_id"] for i in both_scored if not i["models"][b]["correct"]}
        flagged = {i["task_id"] for i in both_scored if i["potentially_ambiguous"]}
        out["paired"] = {
            "a": a, "b": b, "passability": paired(rows, n_boot),
            "all_clearance": paired([{"base_scene_id": i["base_scene_id"], "a": float(i["models"][a]["correct"]), "b": float(i["models"][b]["correct"])}
                                     for i in answerable if i["models"][a]["answer"] is not None and i["models"][b]["answer"] is not None], n_boot),
            "error_attribution": {
                "missed_by_both": sorted(wrong_a & wrong_b), "missed_only_by_a": sorted(wrong_a - wrong_b), "missed_only_by_b": sorted(wrong_b - wrong_a),
                "missed_by_both_and_flagged": sorted(wrong_a & wrong_b & flagged),
                "missed_by_both_and_not_flagged": sorted((wrong_a & wrong_b) - flagged),
                "reading": "an item both models miss and that carries a flag is a candidate ambiguous benchmark item; an item only "
                           "one model misses is more likely a model error; neither label is established without human answers",
            },
        }
    if reference and reference in models and len(models) >= 2:
        def scored_by(i, m):
            return i["models"][m]["answer"] is not None
        flagged_all = {i["task_id"] for i in passage if i["potentially_ambiguous"]}
        versus = {}
        for m in models:
            if m == reference:
                continue
            both = [i for i in passage if scored_by(i, reference) and scored_by(i, m)]
            every = [i for i in answerable if scored_by(i, reference) and scored_by(i, m)]
            mk = lambda sub: [{"base_scene_id": i["base_scene_id"], "a": float(i["models"][reference]["correct"]), "b": float(i["models"][m]["correct"])} for i in sub]  # noqa: E731
            wr, wm = {i["task_id"] for i in both if not i["models"][reference]["correct"]}, {i["task_id"] for i in both if not i["models"][m]["correct"]}
            versus[m] = {"a": reference, "b": m, "passability": paired(mk(both), n_boot), "all_clearance": paired(mk(every), n_boot),
                         "missed_by_both": sorted(wr & wm), "missed_only_by_reference": sorted(wr - wm), "missed_only_by_model": sorted(wm - wr),
                         "missed_by_both_and_flagged": sorted(wr & wm & flagged_all)}
        everyone = [i for i in passage if all(scored_by(i, m) for m in models)]
        missed_by_all = sorted(i["task_id"] for i in everyone if not any(i["models"][m]["correct"] for m in models))
        out["versus_reference"] = {"reference": reference, "models": versus, "n_items_scored_by_all": len(everyone),
                                   "missed_by_every_model": missed_by_all,
                                   "missed_by_every_model_and_flagged": sorted(set(missed_by_all) & flagged_all),
                                   "reading": "an item every model misses, especially a flagged one, is a candidate ambiguous benchmark item; an item only "
                                              "one model misses is more likely that model's error; neither label is established without human answers"}
    out["items"] = items
    return out


def build_gallery(dataset_root: Path, analysis: Dict[str, Any], out_dir: Path, only_errors: bool = True,
                  limit: Optional[int] = None) -> List[Dict[str, Any]]:
    """One panel per clearance item that at least one model got wrong: objects outlined, the measured gap drawn."""
    import cv2
    from PIL import Image

    from ..demo import result_panel
    dataset_root, out_dir = Path(dataset_root), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    chosen = [i for i in analysis["items"] if i["expected_behavior"] == "answer" and "gap_segment_px" in i
              and (not only_errors or any(not m["correct"] for m in i["models"].values()))]
    chosen.sort(key=lambda i: (i["template"], i.get("ratio", i.get("edge_ratio", 0))))
    for item in chosen[:limit] if limit else chosen:
        img = np.asarray(Image.open(dataset_root / item["image_path"]).convert("RGB")).copy()
        base = item["scene_id"].split("_")[0]
        mask = cv2.imread(str(dataset_root / "annotations" / base / f"{item['scene_id']}_mask.png"), cv2.IMREAD_UNCHANGED)
        if mask is None:
            mask = np.zeros(img.shape[:2], np.uint8)
        (u0, v0), (u1, v1) = item["gap_segment_px"]
        p0, p1 = (int(round(u0)), int(round(v0))), (int(round(u1)), int(round(v1)))
        cv2.line(img, p0, p1, (0, 0, 0), 5, cv2.LINE_AA)
        cv2.line(img, p0, p1, (255, 235, 59), 2, cv2.LINE_AA)
        for pt in (p0, p1):
            cv2.circle(img, pt, 5, (0, 0, 0), -1, cv2.LINE_AA)
            cv2.circle(img, pt, 3, (255, 235, 59), -1, cv2.LINE_AA)
        if item["template"] in PASSAGE_TEMPLATES:
            truth = (f"Measured gap {item['gap_m']:.2f} m (yellow line); needed {item['required_m']:.2f} m; ratio {item['ratio']:.2f}; "
                     f"reference: {item['reference_answer']}")
        else:
            truth = f"Measured gap {item['gap_m']:.2f} m (yellow line); reference: {item['reference_answer']}"
        view = (f"View {item['view']}: camera {item['camera_distance_m']:.1f} m away, gap spans {item['gap_px']:.0f} px, "
                f"{item['gap_angle_to_line_of_sight_deg']:.0f} deg from the line of sight. "
                f"Flags: {', '.join(item['flags']) or 'none'}")
        lines = [f"Q: {item['question']}", truth, view]
        for m, r in item["models"].items():
            said = (r["reasoning_summary"] or "")[:170].replace("\u2013", "-").replace("\u2014", "-").replace("\u2019", "'")   # the panel font is ASCII
            lines.append(f"{m}: {r['answer']} ({'correct' if r['correct'] else 'WRONG'}, confidence {r['confidence']}) - {said}")
        all_ok = all(r["correct"] for r in item["models"].values())
        panel = result_panel(img, mask, item.get("pair_instance_ids", []), lines, all_ok)
        path = out_dir / f"{item['template']}__{item['task_id']}.png"
        Image.fromarray(panel).save(path)
        records.append({"task_id": item["task_id"], "template": item["template"], "panel": str(path), "flags": item["flags"],
                        "ratio": item.get("ratio"), "gap_m": item["gap_m"], "reference_answer": item["reference_answer"],
                        "answers": {m: r["answer"] for m, r in item["models"].items()},
                        "correct": {m: r["correct"] for m, r in item["models"].items()}})
    return records
