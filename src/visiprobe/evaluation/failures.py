"""Rule-based failure taxonomy and failure gallery.

Every incorrect prediction is assigned to exactly one class by fixed rules. The rules look at what the model *did*
(unparseable output, answered when it should have abstained, named something that is not in the image) and
otherwise at *which kind of question it missed*. They do not diagnose why the model erred: "camera-frame
confusion" means "a camera-frame question was answered wrongly", nothing more. Reading the examples is still
required before saying anything about causes, which is what the gallery is for.

Order of the rules (first match wins):

  output_format              the reply could not be mapped to an option or an abstention
  failure_to_abstain         an answer was given although the decisive evidence is not in the image
  unnecessary_abstention     the model abstained although the task is answerable (reported, outside the nine classes)
  unsupported_inference      the chosen option is a tag that is not visible in the image (a phantom or hidden object)
  object_recognition         wrong answer to a recognition control question
  relative_spatial_relations wrong answer about nearest objects on the floor
  camera_frame_confusion     wrong answer about left/right or nearer/farther from the camera
  occlusion_and_visibility   wrong answer to an occlusion question
  depth_vs_physical_contact  wrong answer about support, stacking or touching
  geometric_clearance        wrong answer about gaps and passage
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..pipeline import read_jsonl, write_json
from .explain import explain

TAG = re.compile(r"^[A-HJ-NPR-Z]\d{2}$")
BY_TEMPLATE = {
    "object_type": "object_recognition", "object_color": "object_recognition",
    "closest_to_robot": "relative_spatial_relations", "nearest_to_entrance": "relative_spatial_relations",
    "left_of": "camera_frame_confusion", "farther_from_camera": "camera_frame_confusion",
    "which_partially_hidden": "occlusion_and_visibility", "hidden_fraction": "occlusion_and_visibility",
    "occluder_identity": "occlusion_and_visibility", "depth_vs_occlusion": "occlusion_and_visibility",
    "count_occluded": "occlusion_and_visibility", "which_is_behind": "occlusion_and_visibility",
    "supports_which": "depth_vs_physical_contact", "on_floor": "depth_vs_physical_contact",
    "stack_count": "depth_vs_physical_contact", "in_contact": "depth_vs_physical_contact",
    "what_rests_on": "depth_vs_physical_contact",
    "passage_numeric": "geometric_clearance", "robot_passage": "geometric_clearance",
    "gap_bin": "geometric_clearance", "wider_gap": "geometric_clearance",
}
CLASSES = ["object_recognition", "relative_spatial_relations", "camera_frame_confusion", "occlusion_and_visibility",
           "depth_vs_physical_contact", "geometric_clearance", "unsupported_inference", "failure_to_abstain",
           "output_format"]
EXTRA_CLASSES = ["unnecessary_abstention"]
LABELS = {
    "object_recognition": "Object recognition", "relative_spatial_relations": "Relative spatial relations",
    "camera_frame_confusion": "Camera-frame confusion", "occlusion_and_visibility": "Occlusion and visibility",
    "depth_vs_physical_contact": "Depth versus physical contact", "geometric_clearance": "Geometric clearance",
    "unsupported_inference": "Unsupported inference", "failure_to_abstain": "Failure to abstain",
    "output_format": "Output-format failure", "unnecessary_abstention": "Unnecessary abstention",
}


def classify_failure(pred: Dict[str, Any], task: Dict[str, Any], visible_tags: Optional[set] = None) -> Optional[str]:
    """Failure class of one prediction, or None when it is correct or was never scored (API failure)."""
    outcome = pred["outcome"]
    if pred["correct"] or outcome == "no_response":
        return None
    if outcome == "invalid":
        return "output_format"
    if outcome == "hallucinated_answer":
        return "failure_to_abstain"
    if outcome == "over_abstain":
        return "unnecessary_abstention"
    answer = pred.get("answer") or ""
    if visible_tags is not None and TAG.match(answer) and answer not in visible_tags:
        return "unsupported_inference"
    return BY_TEMPLATE.get(task["template"], "output_format")


def visible_tags_of(annotation: Dict[str, Any]) -> set:
    return {o["label"] for o in annotation["objects"] if o.get("label") and (o.get("label_tag") or {}).get("placed")}


def analyse_failures(dataset_root: Path, results_root: Path, run_id: str, per_class: int = 3,
                     make_panels: bool = True) -> Dict[str, Any]:
    """Classify every failure of a run, count the classes and build a small gallery of representative examples."""
    dataset_root, results_root = Path(dataset_root), Path(results_root)
    tasks = {t["task_id"]: t for t in read_jsonl(dataset_root / "questions" / "tasks.jsonl")}
    preds = read_jsonl(results_root / "predictions" / f"{run_id}.jsonl")
    ann_cache: Dict[str, Dict[str, Any]] = {}

    def ann_of(task):
        if task["scene_id"] not in ann_cache:
            p = dataset_root / "annotations" / task["base_scene_id"] / f"{task['scene_id']}.json"
            ann_cache[task["scene_id"]] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        return ann_cache[task["scene_id"]]

    counts: Counter = Counter()
    by_class: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    scored = wrong = 0
    for p in preds:
        t = tasks.get(p["task_id"])
        if t is None or p["outcome"] == "no_response":
            continue
        scored += 1
        ann = ann_of(t)
        cls = classify_failure(p, t, visible_tags_of(ann) if ann else None)
        if cls is None:
            continue
        wrong += 1
        counts[cls] += 1
        by_class[cls].append({"task_id": p["task_id"], "class": cls, "template": t["template"], "category": t["category"],
                              "difficulty": t["difficulty"], "evidence_condition": t["evidence_condition"],
                              "image_path": t["image_path"], "question": t["question"], "options": t["options"],
                              "reference_answer": t["reference_answer"],
                              "model_answer": "abstained" if p["abstain"] else (p["answer"] or f"unparseable: {p.get('answer_raw')}"),
                              "confidence": p.get("confidence"), "model_reasoning_summary": p.get("reasoning_summary"),
                              "ground_truth_explanation": explain(t)})
    gallery: List[Dict[str, Any]] = []
    out_dir = results_root / "failures" / run_id
    for cls in CLASSES + EXTRA_CLASSES:
        rows = sorted(by_class.get(cls, []), key=lambda r: (-(r["confidence"] or 0), r["task_id"]))
        picked, seen_tpl = [], set()
        for r in rows:                                  # most confident first, one per template before repeating
            if r["template"] not in seen_tpl:
                picked.append(r); seen_tpl.add(r["template"])
        picked = (picked + [r for r in rows if r not in picked])[:per_class]
        for r in picked:
            if make_panels:
                r["panel"] = _panel(dataset_root, ann_of(tasks[r["task_id"]]), tasks[r["task_id"]], r, run_id, out_dir)
            gallery.append(r)
    simulated = bool(preds and preds[0].get("simulated"))
    result = {"run_id": run_id, "simulated": simulated, "scored": scored, "incorrect": wrong,
              "counts": {c: counts.get(c, 0) for c in CLASSES + EXTRA_CLASSES},
              "share_of_incorrect": {c: round(counts.get(c, 0) / wrong, 4) if wrong else None for c in CLASSES + EXTRA_CLASSES},
              "labels": LABELS, "gallery": gallery,
              "note": "Classes are assigned by fixed rules from the task type and the outcome. They describe which kind "
                      "of question was missed, not the cause of the error."}
    write_json(out_dir / "index.json", result)
    return result


def _panel(dataset_root: Path, ann: Optional[Dict[str, Any]], task: Dict[str, Any], row: Dict[str, Any], run_id: str,
           out_dir: Path) -> Optional[str]:
    try:
        import cv2
        import numpy as np
        from PIL import Image
        from ..demo import result_panel
        img = np.asarray(Image.open(dataset_root / task["image_path"]).convert("RGB"))
        mask = cv2.imread(str(dataset_root / ann["image"]["mask_path"]), cv2.IMREAD_UNCHANGED) if ann else None
        iids = [ann["instance_ids"][v["uid"]] for v in task["evidence"].get("objects", {}).values()] if ann else []
        if mask is None:
            mask, iids = np.zeros(img.shape[:2], np.uint8), []
        panel = result_panel(img, mask, iids, [f"Q: {task['question']}", f"Reference: {task['reference_answer']}  |  {row['ground_truth_explanation']}",
                                               f"{run_id}: {row['model_answer']}  ->  {LABELS[row['class']]}"], False)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{row['class']}__{task['task_id']}.png"
        Image.fromarray(panel).save(path)
        return str(path)
    except Exception:
        return None
