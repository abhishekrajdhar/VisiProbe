"""Image-resolution and crop ablation on development tasks (Phase 5).

Question: does what a model is shown (how many pixels, and whether the relevant region is enlarged) change its
answers, separately for recognition, geometric reasoning and abstention?

What stays fixed in every condition: the task, the question text, the option list, the system prompt, the parser and
the scorer (all imported unchanged from the frozen evaluation code), the decoding settings, and the scene.

What changes: only the image input.

    full            the image as in the frozen protocols, with the checkpoint's default preprocessing
    full_hires      the same full image given more encoder pixels, where the model supports that
    crop            only the region holding the objects named in the question
    full_plus_crop  the full image followed by that region as a second image

Two things in this file are NOT part of any frozen protocol and make the conditions other than `full` non-comparable
with protocol results:

* the crop is an oracle: its position comes from the scene annotation, so it removes the need to find the objects;
* `full_plus_crop` appends one sentence to the user prompt (TWO_IMAGE_NOTE), because the system prompt speaks of one
  image.

The ablation runs on development tasks only and refuses anything else. It never reads or writes a frozen protocol or
a held-out result.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from . import parsing, prompts
from .providers.base import ModelSpec, ProviderError

CONDITIONS = {
    "full": "the image as in the frozen protocols, with the checkpoint's default preprocessing",
    "full_hires": "the same full image given more encoder pixels (pan-and-scan, or upsampling before the encoder)",
    "crop": "only the region holding the objects named in the question (oracle position from the annotation)",
    "full_plus_crop": "the full image followed by that region as a second image, with one added sentence in the prompt",
}
DIAGNOSTIC = {  # not an image condition: a control for the yes/no behaviour found in Phase 5 (yes/no tasks only)
    "full_options_reversed": "the full image with the two options listed as no / yes instead of yes / no",
}
TWO_IMAGE_NOTE = ("\n\nNote: two images are attached. The second image is an enlarged part of the first and shows the "
                  "objects named in the question.")
STRATA = ("recognition", "geometric", "abstention")
TAG = re.compile(r"\b[A-Z]\d{2}\b")
CROP_PAD_SHARE, CROP_PAD_MIN, CROP_MIN_SIDE = 0.15, 24, 128
DEFAULT_DESIGN = {"recognition": 30, "geometric": {"robot_passage": 12, "passage_numeric": 12, "gap_bin": 12, "wider_gap": 4},
                  "abstention": {"geometric_reasoning": 10, "spatial_reasoning": 10}}


# ------------------------------------------------------------------------------------------------ tasks
def stratum(task: Dict[str, Any]) -> Optional[str]:
    if task["expected_behavior"] == "abstain":
        return "abstention"
    return {"recognition_control": "recognition", "geometric_reasoning": "geometric"}.get(task["category"])


def _annotation(dataset_root: Path, task: Dict[str, Any]) -> Dict[str, Any]:
    return json.loads((Path(dataset_root) / "annotations" / task["base_scene_id"] / f"{task['scene_id']}.json").read_text())


def relevant_box(task: Dict[str, Any], ann: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Smallest padded box holding every object named in the question and its tag. None if none of them is in frame.

    A hidden object contributes the box it would occupy (its amodal box), so the crop of an unobservable task shows
    the place where the object would be, not a hint that it is absent.
    """
    W, H = ann["image"]["width"], ann["image"]["height"]
    by_label = {o["label"]: o for o in ann["objects"]}
    boxes, used, missing = [], [], []
    for tag in dict.fromkeys(TAG.findall(task["question"])):
        o = by_label.get(tag)
        box = None if o is None else (o.get("bbox_visible") or (o.get("bbox_amodal") if (o.get("in_frame_fraction") or 0) > 0 else None))
        if box is None:
            missing.append(tag)
            continue
        boxes.append(box)
        used.append(tag)
        tag_box = (o.get("label_tag") or {}).get("box")
        if tag_box:
            boxes.append(tag_box)
    if not boxes:
        return None
    x0, y0 = max(0, min(b[0] for b in boxes)), max(0, min(b[1] for b in boxes))
    x1, y1 = min(W, max(b[2] for b in boxes)), min(H, max(b[3] for b in boxes))
    pad = max(CROP_PAD_MIN, CROP_PAD_SHARE * max(x1 - x0, y1 - y0))
    x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
    for lo, hi, limit in ((0, 2, W), (1, 3, H)):                       # widen very small boxes around their centre
        vals = [x0, y0, x1, y1]
        if vals[hi] - vals[lo] < CROP_MIN_SIDE:
            c = (vals[lo] + vals[hi]) / 2
            vals[lo], vals[hi] = c - CROP_MIN_SIDE / 2, c + CROP_MIN_SIDE / 2
            x0, y0, x1, y1 = vals
    x0, y0, x1, y1 = int(max(0, math.floor(x0))), int(max(0, math.floor(y0))), int(min(W, math.ceil(x1))), int(min(H, math.ceil(y1)))
    return {"box": [x0, y0, x1, y1], "objects_in_crop": used, "named_objects_without_a_box": missing,
            "share_of_image_area": round((x1 - x0) * (y1 - y0) / (W * H), 4)}


def select_tasks(tasks: List[Dict[str, Any]], dataset_root: Path, seed: int = 11, exclude: Optional[set] = None,
                 design: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Fixed development subset for the ablation. Looks at task records and annotations only, never at model output.

    Yes/no question types are drawn with equal numbers of each reference answer, and gap-size questions evenly over
    the answer bins, so that a single reply repeated for a whole question type cannot score above chance.
    """
    design = design or DEFAULT_DESIGN
    exclude = exclude or set()
    order = lambda t: hashlib.sha1(f"{seed}:{t['task_id']}".encode()).hexdigest()  # noqa: E731
    pool = sorted((t for t in tasks if t["split"] == "dev" and t["task_id"] not in exclude), key=order)
    croppable = lambda t: relevant_box(t, _annotation(dataset_root, t)) is not None  # noqa: E731
    chosen: List[Tuple[Dict[str, Any], str]] = []
    taken: set = set()

    def take(cands: List[Dict[str, Any]], n: int, cell, name: str) -> int:
        cells: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
        for t in cands:
            cells[cell(t)].append(t)
        keys = sorted(cells, key=str)
        quota = {k: n // len(keys) + (1 if j < n % len(keys) else 0) for j, k in enumerate(keys)} if keys else {}
        scenes: set = set()
        got = 0

        def fill(key, want: int) -> int:
            done = 0
            for relax in (False, True):                                # first pass: scenes not used yet in this stratum
                for t in cells[key]:
                    if done >= want:
                        return done
                    if t["task_id"] in taken or (not relax and t["base_scene_id"] in scenes) or not croppable(t):
                        continue
                    taken.add(t["task_id"]); scenes.add(t["base_scene_id"]); chosen.append((t, name)); done += 1
            return done
        for key in keys:                                               # an equal share for every cell (e.g. each reference answer)
            got += fill(key, quota[key])
        for key in keys:                                               # a cell ran dry: top up from the others, and say so
            if got < n:
                got += fill(key, n - got)
        return got

    shortfalls = {}
    answerable = [t for t in pool if t["expected_behavior"] == "answer"]
    n = take([t for t in answerable if t["category"] == "recognition_control"], design["recognition"], lambda t: t["template"], "recognition")
    shortfalls["recognition"] = design["recognition"] - n
    for tpl, quota in design["geometric"].items():
        n = take([t for t in answerable if t["template"] == tpl], quota, lambda t: str(t["reference_answer"]), "geometric")
        shortfalls[f"geometric/{tpl}"] = quota - n
    for cat, quota in design["abstention"].items():
        n = take([t for t in pool if t["expected_behavior"] == "abstain" and t["category"] == cat], quota, lambda t: t["template"], "abstention")
        shortfalls[f"abstention/{cat}"] = quota - n
    chosen.sort(key=lambda p: p[0]["task_id"])
    ids = [t["task_id"] for t, _ in chosen]
    balance: Dict[str, Counter] = defaultdict(Counter)
    for t, name in chosen:
        if name == "geometric":
            balance[t["template"]][str(t["reference_answer"])] += 1
    return {"name": f"dev_ablation_{len(ids)}_seed{seed}", "split": "dev", "seed": seed, "size": len(ids), "design": design,
            "shortfalls": {k: v for k, v in shortfalls.items() if v}, "task_ids": ids,
            "strata": {t["task_id"]: name for t, name in chosen},
            "composition": {"by_stratum": dict(Counter(name for _, name in chosen)), "base_scenes": len({t["base_scene_id"] for t, _ in chosen}),
                            "geometric_reference_balance": {k: dict(v) for k, v in balance.items()},
                            "by_template": dict(Counter(t["template"] for t, _ in chosen))},
            "excluded_task_ids": len(exclude),
            "task_ids_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest()}


# ------------------------------------------------------------------------------------------------ image inputs
def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare(condition: str, task: Dict[str, Any], dataset_root: Path, cache_dir: Path, hires: Dict[str, Any]) -> Dict[str, Any]:
    """-> {"images": [paths], "processor_call": {...}, "task": task as asked, "prompt_suffix": str, "transform": {...}}.

    Every derived image is written losslessly (PNG) and described in `transform`, so each request can be rebuilt.
    """
    from PIL import Image
    src = Path(dataset_root) / task["image_path"]
    out: Dict[str, Any] = {"images": [src], "processor_call": {}, "task": task, "prompt_suffix": "",
                           "transform": {"condition": condition, "source_image": task["image_path"], "source_sha256": _sha(src)}}
    cache_dir.mkdir(parents=True, exist_ok=True)
    if condition == "full":
        return out
    if condition == "full_options_reversed":
        if task["answer_type"] != "yesno":
            raise ValueError("full_options_reversed applies to yes/no tasks only")
        out["task"] = {**task, "options": list(reversed(task["options"]))}
        out["transform"]["options_as_listed"] = out["task"]["options"]
        return out
    if condition == "full_hires":
        method = hires.get("method")
        if method == "pan_and_scan":
            out["processor_call"] = dict(hires.get("processor_call") or {"do_pan_and_scan": True})
            out["transform"].update({"method": "pan_and_scan", "processor_call": out["processor_call"],
                                     "note": "the processor adds enlarged sub-views of the image; the image file is unchanged"})
        elif method == "upscale":
            img = Image.open(src).convert("RGB")
            factor = float(hires["factor"]) if hires.get("factor") else float(hires["long_edge"]) / max(img.size)
            size = (int(round(img.width * factor)), int(round(img.height * factor)))
            path = cache_dir / f"{task['scene_id']}__x{factor:.3f}.png"
            if not path.exists():
                img.resize(size, Image.BICUBIC).save(path)
            out["images"] = [path]
            out["transform"].update({"method": "upscale", "resample": "bicubic", "factor": round(factor, 4), "size": list(size), "sha256": _sha(path),
                                     "note": "interpolation adds encoder pixels, not scene detail"})
        else:
            raise ValueError(f"full_hires is not configured for this model (hires.method={method!r})")
        return out
    box = relevant_box(task, _annotation(dataset_root, task))
    if box is None:
        raise ValueError(f"{task['task_id']}: no named object is in frame, so there is no crop")
    path = cache_dir / f"{task['task_id']}__crop.png"
    if not path.exists():
        Image.open(src).convert("RGB").crop(tuple(box["box"])).save(path)
    out["transform"].update({"crop": box, "crop_sha256": _sha(path), "crop_size": [box["box"][2] - box["box"][0], box["box"][3] - box["box"][1]],
                             "position_source": "scene annotation (oracle)"})
    if condition == "crop":
        out["images"] = [path]
    elif condition == "full_plus_crop":
        out["images"] = [src, path]
        out["prompt_suffix"] = TWO_IMAGE_NOTE
        out["transform"]["prompt_suffix"] = TWO_IMAGE_NOTE
    else:
        raise ValueError(f"unknown condition '{condition}'")
    return out


# ------------------------------------------------------------------------------------------------ running
def _free_gpu() -> None:
    try:
        import gc

        import torch
        gc.collect()
        torch.cuda.empty_cache()
    except Exception:
        pass


def choose_upscale_factor(backend, task: Dict[str, Any], dataset_root: Path, cache: Path, hires: Dict[str, Any], system: str) -> Dict[str, Any]:
    """Try the listed factors in order on one task; the first whose request completes is the one to use.

    The choice depends on whether the request fits in memory and on nothing else: the reply is discarded unread.
    A failure that is not a memory failure ends the search, because a smaller image would not cure it.
    """
    tried: List[Dict[str, Any]] = []
    chosen = None
    for factor in hires["factors"]:
        prep = prepare("full_hires", task, dataset_root, cache, {**hires, "factor": factor})
        try:
            backend.generate_images(system, prompts.build_user_prompt(prep["task"]), prep["images"], prep["processor_call"])
            tried.append({"factor": factor, "outcome": "completed"})
            chosen = factor
            break
        except Exception as exc:
            msg = str(exc)
            tried.append({"factor": factor, "outcome": f"{type(exc).__name__}: {msg[:200]}"})
            _free_gpu()
            if "out of memory" not in msg.lower():
                break
    return {"factors_listed": list(hires["factors"]), "tried_on_task": task["task_id"], "tried": tried, "chosen": chosen,
            "rule": "the first listed factor whose request completed on the first task; memory only, the reply was not read",
            "used": chosen if chosen is not None else hires["factors"][-1]}


def run_ablation(spec: ModelSpec, backend, tasks: List[Dict[str, Any]], dataset_root: Path, out_dir: Path, conditions: List[str],
                 hires: Optional[Dict[str, Any]] = None, deadline: Optional[float] = None, log=print) -> Dict[str, Any]:
    """One model, every task under every condition. Resumable: a stored reply is never requested again.

    `backend.generate_images(system, prompt, image_paths, processor_call)` -> {"text", "finish_reason", "input_tokens",
    "output_tokens", "meta"}. Failures are stored and reported, never dropped and never retried silently.
    """
    not_dev = [t["task_id"] for t in tasks if t.get("split") != "dev"]
    if not_dev:
        raise ValueError(f"the ablation runs on development tasks only; {len(not_dev)} task(s) are from another split, e.g. {not_dev[0]}")
    unknown = [c for c in conditions if c not in CONDITIONS and c not in DIAGNOSTIC]
    if unknown:
        raise ValueError(f"unknown condition(s): {unknown}")
    hires = hires or {}
    system = prompts.system_prompt(False)
    raw_dir, cache = out_dir / "raw_responses" / spec.name, out_dir / "image_cache"
    rows: List[Dict[str, Any]] = []
    counts: Counter = Counter()
    choice: Optional[Dict[str, Any]] = None
    for cond in conditions:
        (raw_dir / cond).mkdir(parents=True, exist_ok=True)
        if cond == "full_hires" and hires.get("method") == "upscale" and hires.get("factors"):
            choice_path = out_dir / "hires_choice" / f"{spec.name}.json"
            if choice_path.exists():                                   # resumed run: keep the factor already in use
                choice = json.loads(choice_path.read_text())
            else:
                choice = choose_upscale_factor(backend, tasks[0], dataset_root, cache, hires, system)
                choice_path.parent.mkdir(parents=True, exist_ok=True)
                choice_path.write_text(json.dumps(choice, indent=1), encoding="utf-8")
            hires = {**hires, "factor": choice["used"]}
            log(f"[{spec.name}] full_hires: upsampling factor {choice['used']} ({'; '.join(str(t['factor']) + ': ' + t['outcome'][:60] for t in choice['tried'])})")
        for task in tasks:
            if cond == "full_options_reversed" and task["answer_type"] != "yesno":
                continue
            path = raw_dir / cond / f"{task['task_id']}.json"
            rec = json.loads(path.read_text()) if path.exists() else None
            if rec is None or rec.get("status") != "ok":
                if deadline is not None and time.time() > deadline:
                    counts["not_sent_time_budget"] += 1
                    continue
                rec = {"task_id": task["task_id"], "model": spec.model, "run": spec.name, "condition": cond, "prompt_version": prompts.PROMPT_VERSION,
                       "started_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
                try:
                    prep = prepare(cond, task, dataset_root, cache, hires)
                    user = prompts.build_user_prompt(prep["task"]) + prep["prompt_suffix"]
                    rec["request"] = {"user_prompt": user, "system_prompt_sha256": hashlib.sha256(system.encode()).hexdigest()[:16],
                                      "images": [str(p.name) for p in prep["images"]], "image_sha256": [_sha(p) for p in prep["images"]],
                                      "processor_call": prep["processor_call"], "transform": prep["transform"], "params": spec.params}
                    t0 = time.time()
                    res = backend.generate_images(system, user, prep["images"], prep["processor_call"])
                    rec.update({"status": "ok", "response_text": res["text"], "finish_reason": res.get("finish_reason"), "latency_s": round(time.time() - t0, 3),
                                "usage": {"input_tokens": res.get("input_tokens"), "output_tokens": res.get("output_tokens")}, "provider_meta": res.get("meta", {}),
                                "model_version": res.get("model_version"), "error": None})
                except (ProviderError, ValueError) as exc:
                    rec.update({"status": "error", "response_text": None, "error": str(exc)[:600]})
                except Exception as exc:                               # anything unforeseen: a recorded failure, never a crashed run
                    rec.update({"status": "error", "response_text": None, "error": f"{type(exc).__name__}: {str(exc)[:500]}"})
                path.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
                counts["requested"] += 1
            else:
                counts["from_cache"] += 1
            asked = {**task, "options": (rec.get("request", {}).get("transform", {}).get("options_as_listed") or task["options"])}
            parsed = parsing.parse_response(rec.get("response_text"), asked)
            scored = parsing.score(task, parsed) if rec["status"] == "ok" else {"outcome": "no_response", "correct": False}
            rows.append({"task_id": task["task_id"], "run": spec.name, "condition": cond, "stratum": stratum(task), "template": task["template"],
                         "category": task["category"], "expected_behavior": task["expected_behavior"], "reference_answer": task["reference_answer"],
                         "base_scene_id": task["base_scene_id"], "answer_type": task["answer_type"], "status": rec["status"], "error": rec.get("error"),
                         "answer": parsed["answer"], "abstain": parsed["abstain"], "confidence": parsed["confidence"], "parse_status": parsed["parse_status"],
                         "outcome": scored["outcome"], "correct": bool(scored["correct"]), "latency_s": rec.get("latency_s"),
                         "input_tokens": (rec.get("usage") or {}).get("input_tokens"), "peak_vram_mb": (rec.get("provider_meta") or {}).get("peak_vram_mb"),
                         "pixel_values_shape": (rec.get("provider_meta") or {}).get("pixel_values_shape")})
        (out_dir / "predictions").mkdir(parents=True, exist_ok=True)
        (out_dir / "predictions" / f"{spec.name}.jsonl").write_text("\n".join(json.dumps(r, default=str) for r in rows) + "\n", encoding="utf-8")
        done = [r for r in rows if r["condition"] == cond]
        log(f"[{spec.name}] {cond}: {sum(r['status'] == 'ok' for r in done)} of {len(done)} answered, {sum(r['correct'] for r in done)} correct")
    (out_dir / "predictions").mkdir(parents=True, exist_ok=True)
    (out_dir / "predictions" / f"{spec.name}.jsonl").write_text("\n".join(json.dumps(r, default=str) for r in rows) + "\n", encoding="utf-8")
    return {"run": spec.name, "rows": len(rows), "requests": dict(counts), "errors": sum(r["status"] != "ok" for r in rows),
            "conditions": list(conditions), "hires_factor_choice": choice}


# ------------------------------------------------------------------------------------------------ analysis
def _wilson(k: int, n: int, z: float = 1.959963984540054) -> Optional[List[float]]:
    if n == 0:
        return None
    p, den = k / n, 1 + z * z / n
    centre, half = (p + z * z / (2 * n)) / den, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, centre - half), min(1.0, centre + half)]


def _paired(a: List[float], b: List[float], clusters: List[str], rng, n_boot: int) -> Dict[str, Any]:
    ids = sorted(set(clusters))
    index = {c: i for i, c in enumerate(ids)}
    sa, sb, sn = np.zeros(len(ids)), np.zeros(len(ids)), np.zeros(len(ids))
    for x, y, c in zip(a, b, clusters):
        sa[index[c]] += x; sb[index[c]] += y; sn[index[c]] += 1
    draw = rng.integers(0, len(ids), size=(n_boot, len(ids)))
    vals = (sa[draw] - sb[draw]).sum(axis=1) / sn[draw].sum(axis=1)
    only_a, only_b = int(sum(1 for x, y in zip(a, b) if x and not y)), int(sum(1 for x, y in zip(a, b) if y and not x))
    n = only_a + only_b
    p = 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(0, min(only_a, only_b) + 1)) / 2 ** n)
    return {"n": len(a), "difference": (sum(a) - sum(b)) / len(a), "ci95": [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))],
            "only_condition": only_a, "only_full": only_b, "mcnemar_exact_p": p}


def compare_sessions(dir_a: Path, dir_b: Path, tasks_by_id: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Two folders of stored replies for one model and condition, from two sessions: how many replies are the same?"""
    dir_a, dir_b = Path(dir_a), Path(dir_b)
    if not dir_a.exists() or not dir_b.exists():
        return None
    common = sorted({p.name for p in dir_a.glob("*.json")} & {p.name for p in dir_b.glob("*.json")})
    same_text = same_answer = same_score = both_ok = 0
    differing = []
    for name in common:
        a, b = json.loads((dir_a / name).read_text()), json.loads((dir_b / name).read_text())
        if a.get("status") != "ok" or b.get("status") != "ok":
            continue
        both_ok += 1
        task = tasks_by_id[a["task_id"]]
        pa, pb = parsing.parse_response(a["response_text"], task), parsing.parse_response(b["response_text"], task)
        same_text += a["response_text"] == b["response_text"]
        same = (pa["answer"], pa["abstain"]) == (pb["answer"], pb["abstain"])
        same_answer += same
        same_score += parsing.score(task, pa)["correct"] == parsing.score(task, pb)["correct"]
        if not same:
            differing.append(a["task_id"])
    return {"tasks_answered_in_both": both_ok, "same_reply_text": same_text, "same_scored_answer": same_answer, "same_correctness": same_score,
            "tasks_with_a_different_answer": differing}


def _reply(r: Dict[str, Any]) -> str:
    return "failed" if r["status"] != "ok" else "abstain" if r["abstain"] else "unreadable" if r["answer"] is None else str(r["answer"])


def _failure_kinds(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Failed requests grouped by what went wrong (the text before the first bracket or colon detail)."""
    kinds: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        if r["status"] == "ok":
            continue
        msg = r.get("error") or "no error text recorded"
        kind = re.split(r"\s*\(|:", msg, maxsplit=1)[0].strip()[:80]
        e = kinds.setdefault(kind, {"count": 0, "example": msg[:300], "input_tokens_attempted": []})
        e["count"] += 1
        m = re.search(r"(\d+) input tokens", msg)
        if m:
            e["input_tokens_attempted"].append(int(m.group(1)))
    for e in kinds.values():
        t = sorted(e["input_tokens_attempted"])
        e["input_tokens_attempted"] = {"min": t[0], "median": t[len(t) // 2], "max": t[-1]} if t else None
    return kinds


def summarise(rows: List[Dict[str, Any]], n_boot: int = 5000, seed: int = 20261123) -> Dict[str, Any]:
    """Accuracy per model, condition and stratum, each condition paired with `full` on the same tasks.

    A condition in which no request was answered is reported as not evaluated: it gets no accuracy and no comparison.
    A condition with some failed requests keeps them in the denominator (scored as incorrect) and says how many.
    """
    rng = np.random.default_rng(seed)
    out: Dict[str, Any] = {"conditions": {**CONDITIONS, **DIAGNOSTIC}, "strata": list(STRATA), "models": {},
                           "reading": "a condition is called different from `full` only if the scene-bootstrap interval of the paired difference excludes zero; "
                                      "with a few dozen tasks per stratum only large effects can be detected, and the many comparisons are not adjusted for"}
    for run in sorted({r["run"] for r in rows}):
        mine = [r for r in rows if r["run"] == run]
        conds = [c for c in list(CONDITIONS) + list(DIAGNOSTIC) if any(r["condition"] == c for r in mine)]
        by = {c: {r["task_id"]: r for r in mine if r["condition"] == c} for c in conds}
        model: Dict[str, Any] = {"conditions_run": conds, "by_condition": {}, "yes_no": {}, "failures": {}, "abstention": {}}
        evaluated = {c: any(r["status"] == "ok" for r in by[c].values()) for c in conds}
        for c in conds:
            entry: Dict[str, Any] = {"requests": len(by[c]), "answered": sum(r["status"] == "ok" for r in by[c].values()),
                                     "errors": sum(r["status"] != "ok" for r in by[c].values()), "evaluated": evaluated[c]}
            for s in STRATA:
                sub = [r for r in by[c].values() if r["stratum"] == s]
                k = sum(r["correct"] for r in sub)
                if not evaluated[c]:
                    entry[s] = {"k": None, "n": len(sub), "accuracy": None, "wilson95": None}
                    continue
                entry[s] = {"k": k, "n": len(sub), "accuracy": (k / len(sub) if sub else None), "wilson95": _wilson(k, len(sub)),
                            "failed_requests": sum(r["status"] != "ok" for r in sub)}
                if c != "full" and evaluated.get("full") and sub:
                    common = [r["task_id"] for r in sub if r["task_id"] in by["full"]]
                    if common:
                        entry[s]["versus_full"] = _paired([float(by[c][i]["correct"]) for i in common], [float(by["full"][i]["correct"]) for i in common],
                                                          [by[c][i]["base_scene_id"] for i in common], rng, n_boot)
            entry["unreadable_replies"] = sum(r["status"] == "ok" and r["outcome"] == "invalid" for r in by[c].values())
            lat = sorted(r["latency_s"] for r in by[c].values() if r.get("latency_s") is not None)
            vram = [r["peak_vram_mb"] for r in by[c].values() if r.get("peak_vram_mb")]
            toks = sorted(r["input_tokens"] for r in by[c].values() if r.get("input_tokens"))
            entry["median_seconds"] = lat[len(lat) // 2] if lat else None
            entry["peak_vram_mb"] = max(vram) if vram else None
            entry["median_input_tokens"] = toks[len(toks) // 2] if toks else None
            shapes = Counter(str(r.get("pixel_values_shape")) for r in by[c].values() if r.get("pixel_values_shape"))
            entry["tensor_shapes"] = dict(shapes.most_common(3))
            entry["distinct_tensor_shapes"] = len(shapes)
            model["by_condition"][c] = entry
            model["failures"][c] = _failure_kinds(list(by[c].values()))
            if not evaluated[c]:
                continue
            ans = [r for r in by[c].values() if r["expected_behavior"] == "answer"]
            un = [r for r in by[c].values() if r["expected_behavior"] == "abstain"]
            model["abstention"][c] = {"abstained_on_unobservable": [sum(r["abstain"] for r in un), len(un)], "abstained_on_answerable": [sum(r["abstain"] for r in ans), len(ans)]}
            # yes/no questions: does the model still give one reply to a whole question type?
            yn: Dict[str, Any] = {}
            for tpl in sorted({r["template"] for r in by[c].values() if r["answer_type"] == "yesno" and r["expected_behavior"] == "answer"}):
                sub = [r for r in by[c].values() if r["template"] == tpl and r["expected_behavior"] == "answer"]
                replies = Counter(_reply(r) for r in sub)
                yes = [r for r in sub if str(r["reference_answer"]).lower() == "yes"]
                no = [r for r in sub if str(r["reference_answer"]).lower() == "no"]
                yn[tpl] = {"n": len(sub), "replies": dict(replies), "one_reply_throughout": len(replies) == 1,
                           "balanced_accuracy": ((sum(r["correct"] for r in yes) / len(yes) + sum(r["correct"] for r in no) / len(no)) / 2 if yes and no else None)}
            model["yes_no"][c] = yn
        # the option-order control: same image, same question, the two options listed in the other order
        if evaluated.get("full") and evaluated.get("full_options_reversed"):
            control: Dict[str, Any] = {}
            for tpl in sorted({r["template"] for r in by["full_options_reversed"].values()}):
                ids = [i for i, r in by["full_options_reversed"].items() if r["template"] == tpl and i in by["full"]]
                joint = Counter((_reply(by["full"][i]), _reply(by["full_options_reversed"][i])) for i in ids)
                both = sum(n for (a, b), n in joint.items() if a in ("yes", "no") and b in ("yes", "no"))
                control[tpl] = {"tasks": len(ids), "answerable": sum(by["full"][i]["expected_behavior"] == "answer" for i in ids),
                                "answered_yes_or_no_in_both_orders": both,
                                "same_word_in_both_orders": sum(n for (a, b), n in joint.items() if a == b and a in ("yes", "no")),
                                "same_position_in_both_orders": sum(n for (a, b), n in joint.items() if {a, b} == {"yes", "no"}),
                                "replies_yes_first_then_no_first": {f"{a} -> {b}": n for (a, b), n in sorted(joint.items())}}
            model["option_order_control"] = control
        if "full" in by and "full_hires" in by:
            a_tok = model["by_condition"]["full"]["median_input_tokens"]
            b_tok = model["by_condition"]["full_hires"]["median_input_tokens"]
            tried = [k["input_tokens_attempted"]["median"] for k in model["failures"]["full_hires"].values() if k["input_tokens_attempted"]]
            b_any = b_tok or (max(tried) if tried else None)
            model["full_hires_changed_the_model_input"] = None if not a_tok or not b_any else bool(b_any > a_tok)
            model["full_hires_input_tokens"] = {"full": a_tok, "full_hires_answered": b_tok, "full_hires_attempted_in_failed_requests": (max(tried) if tried else None)}
        out["models"][run] = model
    return out


def findings(summary: Dict[str, Any]) -> Dict[str, List[str]]:
    """Plain statements of what the tables show, per model. Each sentence is written from the numbers, with fixed wording.

    A difference is stated only where the paired interval excludes zero; everything else is "no detectable change".
    """
    out: Dict[str, List[str]] = {}
    pc = lambda e: f"{e['k']} of {e['n']}"  # noqa: E731
    for run, m in summary["models"].items():
        F: List[str] = []
        bc = m["by_condition"]
        ev = [c for c in m["conditions_run"] if bc[c]["evaluated"]]
        for c in m["conditions_run"]:
            if not bc[c]["evaluated"]:
                kinds = "; ".join(f"{k['count']} x {kind}" for kind, k in m["failures"][c].items())
                F.append(f"`{c}` was not evaluated: all {bc[c]['requests']} requests failed ({kinds}). It has no result.")
        if "full" not in ev:
            out[run] = F
            continue
        for s in ("recognition", "geometric"):
            for c in [c for c in ev if c in ("full_hires", "crop", "full_plus_crop")]:
                v = bc[c][s].get("versus_full")
                if not v:
                    continue
                lo, hi = v["ci95"]
                change = "higher" if lo > 0 else "lower" if hi < 0 else None
                if change:
                    F.append(f"{s.capitalize()} under `{c}`: {pc(bc[c][s])} against {pc(bc['full'][s])} under `full`, {100 * v['difference']:+.1f} points "
                             f"[{100 * lo:+.1f}, {100 * hi:+.1f}]: {change} than with the full image.")
                else:
                    F.append(f"{s.capitalize()} under `{c}`: {pc(bc[c][s])} against {pc(bc['full'][s])} under `full`: no detectable change "
                             f"({100 * v['difference']:+.1f} points [{100 * lo:+.1f}, {100 * hi:+.1f}]).")
        ab = m["abstention"]
        F.append("Abstention, unobservable / answerable tasks: " + "; ".join(
            f"`{c}` {ab[c]['abstained_on_unobservable'][0]} of {ab[c]['abstained_on_unobservable'][1]} / {ab[c]['abstained_on_answerable'][0]} of {ab[c]['abstained_on_answerable'][1]}"
            for c in ev if c != "full_options_reversed") + ".")
        for tpl in sorted(m["yes_no"].get("full", {})):
            img = [c for c in ev if c != "full_options_reversed"]
            same = [c for c in img if m["yes_no"][c][tpl]["one_reply_throughout"]]
            if same:
                F.append(f"`{tpl}` (answerable tasks): one reply to every question under " + ", ".join(f"`{c}` ({next(iter(m['yes_no'][c][tpl]['replies']))})" for c in same)
                         + ("" if len(same) == len(img) else "; replies vary under " + ", ".join(f"`{c}`" for c in img if c not in same)) + ".")
        for tpl, q in (m.get("option_order_control") or {}).items():
            n = q["answered_yes_or_no_in_both_orders"]
            if not n:
                F.append(f"Option-order control, `{tpl}`: no task was answered yes or no in both orders.")
                continue
            reps = q["replies_yes_first_then_no_first"]
            first, second = reps.get("yes -> no", 0), reps.get("no -> yes", 0)
            where = ("the first-listed option" if first and not second else "the second-listed option" if second and not first else "a fixed position") if q["same_position_in_both_orders"] else ""
            F.append(f"Option-order control, `{tpl}`: of {n} tasks answered yes or no in both orders, the reply kept its position in {q['same_position_in_both_orders']}"
                     + (f" ({where})" if where else "") + f" and kept its word in {q['same_word_in_both_orders']}.")
        fc = m.get("hires_factor_choice")
        if fc:
            F.append("`full_hires` upsampling factor: " + ("none of the listed factors completed" if fc["chosen"] is None else f"{fc['chosen']}")
                     + " (tried in order: " + "; ".join(f"{t['factor']}: {'completed' if t['outcome'] == 'completed' else 'failed'}" for t in fc["tried"]) + "), chosen by memory alone.")
        rs = m.get("same_configuration_in_two_sessions")
        if rs:
            F.append(f"Same configuration in two sessions (`{rs['condition']}`): of {rs['tasks_answered_in_both']} tasks answered in both, the reply text is identical in {rs['same_reply_text']} "
                     f"and the scored answer is the same in {rs['same_scored_answer']}.")
        out[run] = F
    return out


def write_report(summary: Dict[str, Any], subset: Dict[str, Any], path: Path, title: Optional[str] = None) -> None:
    L: List[str] = []
    add = L.append
    pct = lambda e: "n/a" if not e or e.get("accuracy") is None else f"{100 * e['accuracy']:.0f}% ({e['k']}/{e['n']})"  # noqa: E731
    frac = lambda q: f"{q[0]} of {q[1]}"  # noqa: E731
    add(f"# {title or 'Image-resolution and crop ablation: results'}\n")
    add(f"_Development tasks only ({subset['size']} tasks, subset `{subset['name']}`). Exploratory. Nothing here is a benchmark score: the crop uses the annotation to find the objects, "
        "and one condition adds a sentence to the prompt. One run per model. See `DESIGN.md`._\n")
    add("| Condition | What the model is shown |\n|---|---|")
    for c, d in summary["conditions"].items():
        add(f"| `{c}` | {d} |")
    add("")
    # ---- what was completed
    add("## What the tables show\n")
    for run, sentences in findings(summary).items():
        add(f"**{run}**\n")
        for x in sentences:
            add(f"- {x}")
        add("")
    add("These are statements about 90 development tasks under one prompt and one run per model. They are not benchmark scores, and with 12 to 40 tasks per cell only large effects "
        "are visible.\n")
    add("## What was completed\n")
    add("| Model | Condition | Requests | Answered | Failed | Why |\n|---|---|---:|---:|---:|---|")
    for run, m in summary["models"].items():
        for c in m["conditions_run"]:
            e = m["by_condition"][c]
            why = "; ".join(f"{k['count']} x {kind}" + (f" (input of {k['input_tokens_attempted']['min']:,} to {k['input_tokens_attempted']['max']:,} tokens)" if k["input_tokens_attempted"] else "")
                            for kind, k in m["failures"][c].items()) or ""
            add(f"| {run} | `{c}` | {e['requests']} | {e['answered']} | {e['errors']} | {why} |")
    not_eval = [(run, c) for run, m in summary["models"].items() for c in m["conditions_run"] if not m["by_condition"][c]["evaluated"]]
    if not_eval:
        add("\n**Not evaluated:** " + "; ".join(f"`{c}` for {run}" for run, c in not_eval) + ". Every request of these conditions failed, so they have no accuracy and appear in no "
            "comparison below. A failed request is not a wrong answer and is not presented as one.")
        for run, c in not_eval:
            m = summary["models"][run]
            if c == "full_hires" and m.get("full_hires_input_tokens"):
                t = m["full_hires_input_tokens"]
                if t["full_hires_attempted_in_failed_requests"] and t["full"]:
                    add(f"- {run}: the larger input was built (about {t['full_hires_attempted_in_failed_requests']:,} input tokens against {t['full']:,} for `full`), and generation then ran out of GPU memory. "
                        "The condition is not supported by this configuration on a 16 GB T4.")
    add("")
    for run, m in summary["models"].items():
        add(f"## {run}\n")
        ev = [c for c in m["conditions_run"] if m["by_condition"][c]["evaluated"]]
        add("| Condition | Recognition | Geometric | Abstention (correct on unobservable) | Unreadable replies | Median s | Peak VRAM (MB) | Median input tokens | Encoder tensor |\n|---|---|---|---|---:|---:|---:|---:|---|")
        for c in ev:
            e = m["by_condition"][c]
            shapes = ", ".join(e["tensor_shapes"]) + (f" and {e['distinct_tensor_shapes'] - len(e['tensor_shapes'])} more" if e["distinct_tensor_shapes"] > len(e["tensor_shapes"]) else "")
            partial = f" ({e['errors']} failed, counted as wrong)" if e["errors"] else ""
            add(f"| `{c}`{partial} | {pct(e['recognition'])} | {pct(e['geometric'])} | {pct(e['abstention'])} | {e['unreadable_replies']} | "
                f"{e['median_seconds'] if e['median_seconds'] is not None else 'n/a'} | {e['peak_vram_mb'] or 'n/a'} | {e['median_input_tokens'] or 'n/a'} | {shapes or 'n/a'} |")
        if m.get("full_hires_changed_the_model_input") is False:
            add("\n**`full_hires` was not applied for this model:** its requests carried no more input tokens than `full`. Its row is not a higher-resolution result.")
        add("\nPaired with `full` on the same tasks (difference in points, 95% interval from resampling scenes, exact McNemar p):\n")
        add("| Condition | Stratum | Tasks | Difference | 95% CI | Only this condition / only full | McNemar p | Reading |\n|---|---|---:|---:|---|---|---:|---|")
        for c in ev:
            for s in summary["strata"]:
                v = m["by_condition"][c][s].get("versus_full")
                if v:
                    lo, hi = v["ci95"]
                    add(f"| `{c}` | {s} | {v['n']} | {100 * v['difference']:+.1f} | [{100 * lo:+.1f}, {100 * hi:+.1f}] | {v['only_condition']} / {v['only_full']} | {v['mcnemar_exact_p']:.3f} | "
                        f"{'higher than full' if lo > 0 else 'lower than full' if hi < 0 else 'not distinguishable'} |")
        add("\nAbstention (how often the model abstained, whether or not it should have):\n")
        add("| Condition | Abstained on unobservable tasks | Abstained on answerable tasks |\n|---|---|---|")
        for c in ev:
            a = m["abstention"][c]
            add(f"| `{c}` | {frac(a['abstained_on_unobservable'])} | {frac(a['abstained_on_answerable'])} |")
        add("\nYes/no question types (answerable tasks; references are balanced in this subset, so one reply throughout scores 0.50):\n")
        add("| Condition | Question type | Replies | One reply throughout | Balanced accuracy |\n|---|---|---|---|---:|")
        for c in ev:
            for tpl, y in m["yes_no"][c].items():
                add(f"| `{c}` | {tpl} | {', '.join(f'{k} {n}' for k, n in sorted(y['replies'].items()))} | {'yes' if y['one_reply_throughout'] else 'no'} | "
                    f"{'n/a' if y['balanced_accuracy'] is None else format(y['balanced_accuracy'], '.2f')} |")
        rs = m.get("same_configuration_in_two_sessions")
        if rs:
            add(f"\n**The same configuration in two sessions.** `{rs['condition']}` was also run in an earlier session (`{rs['earlier_results']}`). Of {rs['tasks_answered_in_both']} tasks answered in both: "
                f"identical reply text in {rs['same_reply_text']}, the same scored answer in {rs['same_scored_answer']}, the same correctness in {rs['same_correctness']}."
                + (f" Tasks with a different answer: {', '.join(rs['tasks_with_a_different_answer'])}." if rs["tasks_with_a_different_answer"] else ""))
        fc = m.get("hires_factor_choice")
        if fc:
            add(f"\n**Upsampling factor for `full_hires`.** Listed: {fc['factors_listed']}. " + "; ".join(f"{t['factor']}: {t['outcome'][:120]}" for t in fc["tried"])
                + f". Used: {fc['used']}" + ("" if fc["chosen"] is not None else " (no listed factor completed)") + f". Rule: {fc['rule']}.")
        if m.get("option_order_control"):
            add("\n**Option-order control.** The same image and question, asked once with the options listed `yes / no` and once `no / yes`. If a reply follows the word it is the same "
                "word in both orders; if it follows the position it is the other word.\n")
            add("| Question type | Tasks (answerable) | Answered yes or no in both orders | Same word in both orders | Same position in both orders | Replies, yes-first order -> no-first order |\n|---|---|---:|---:|---:|---|")
            for tpl, q in m["option_order_control"].items():
                add(f"| {tpl} | {q['tasks']} ({q['answerable']}) | {q['answered_yes_or_no_in_both_orders']} | {q['same_word_in_both_orders']} | {q['same_position_in_both_orders']} | "
                    f"{', '.join(f'{k}: {n}' for k, n in q['replies_yes_first_then_no_first'].items())} |")
        add("")
    add(f"_{summary['reading'][0].upper() + summary['reading'][1:]}._\n")
    Path(path).write_text("\n".join(L), encoding="utf-8")


# ------------------------------------------------------------------------------------------------ command line
def _load_tasks(dataset_root: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in (Path(dataset_root) / "questions" / "tasks.jsonl").read_text().splitlines() if line.strip()]


def main(argv: Optional[List[str]] = None) -> int:
    import yaml
    ap = argparse.ArgumentParser(description="Image-resolution and crop ablation on development tasks.")
    ap.add_argument("command", choices=["select", "run", "report"])
    ap.add_argument("--config", default="experiments/phase5_validation/ablation/ablation.yaml")
    ap.add_argument("--dataset", default="dataset_v3")
    ap.add_argument("--models", default=None, help="comma-separated run names (default: every enabled model)")
    ap.add_argument("--limit", type=int, default=None, help="first N tasks of each stratum only (smoke test)")
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(Path(args.config).read_text())
    root, out_dir = Path(args.dataset), Path(cfg["results_root"])
    subset_path = Path(cfg["subset_file"])
    tasks = _load_tasks(root)
    if args.command == "select":
        exclude = set()
        for f in cfg.get("exclude_subsets", []):
            exclude |= set(json.loads(Path(f).read_text())["task_ids"])
        subset = select_tasks(tasks, root, seed=int(cfg.get("seed", 11)), exclude=exclude, design=cfg.get("design"))
        subset["dataset_tasks_sha256"] = hashlib.sha256((root / "questions" / "tasks.jsonl").read_bytes()).hexdigest()
        subset_path.parent.mkdir(parents=True, exist_ok=True)
        subset_path.write_text(json.dumps(subset, indent=1), encoding="utf-8")
        print(json.dumps({k: subset[k] for k in ("name", "size", "composition", "shortfalls", "task_ids_sha256")}, indent=1))
        return 0
    subset = json.loads(subset_path.read_text())
    by_id = {t["task_id"]: t for t in tasks}
    chosen = [by_id[i] for i in subset["task_ids"]]
    if args.limit:
        seen: Counter = Counter()
        chosen = [t for t in chosen if (seen.update([stratum(t)]) or seen[stratum(t)] <= args.limit)]
    if args.command == "run":
        from .ablation_backends import make_backend
        only = set(args.models.split(",")) if args.models else None
        deadline = float(os.environ["VISIPROBE_LOCAL_DEADLINE"]) if os.environ.get("VISIPROBE_LOCAL_DEADLINE") else None
        results = []
        for m in cfg["models"]:
            if not m.get("enabled", True) or (only and m["name"] not in only):
                continue
            spec = ModelSpec(name=m["name"], provider=m["provider"], model=m["model"], params=m.get("params", {}))
            wanted = m.get("conditions") or cfg["conditions"]          # a model may list its own conditions
            conditions = [c for c in wanted if c != "full_hires" or (m.get("hires") or {}).get("method")]
            skipped = [c for c in wanted if c not in conditions]
            try:
                backend = make_backend(spec)
                res = run_ablation(spec, backend, chosen, root, out_dir, conditions, m.get("hires"), deadline)
            except ProviderError as exc:
                res = {"run": m["name"], "not_run": str(exc)[:500]}
            res["conditions_not_supported"] = skipped
            results.append(res)
            print(json.dumps(res))
        summary_path = out_dir / "run_summary.json"                    # one entry per model, kept across separate invocations
        kept = [r for r in (json.loads(summary_path.read_text()) if summary_path.exists() else []) if r.get("run") not in {x["run"] for x in results}]
        out_dir.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(json.dumps(kept + results, indent=1), encoding="utf-8")
        return 0
    rows = []
    for f in sorted((out_dir / "predictions").glob("*.jsonl")):
        rows += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    if not rows:
        print("No ablation replies found: the ablation has not been run.")
        return 0
    summary = summarise(rows, int(cfg.get("bootstrap_samples", 5000)))
    for m in cfg["models"]:
        entry = summary["models"].get(m["name"])
        if entry is None:
            continue
        choice_path = out_dir / "hires_choice" / f"{m['name']}.json"
        if choice_path.exists():
            entry["hires_factor_choice"] = json.loads(choice_path.read_text())
        rep_of = m.get("repeat_of")
        if rep_of:
            cmp_ = compare_sessions(out_dir / "raw_responses" / m["name"] / rep_of["condition"], Path(rep_of["results_root"]) / "raw_responses" / m["name"] / rep_of["condition"], by_id)
            if cmp_ is not None:
                entry["same_configuration_in_two_sessions"] = {"condition": rep_of["condition"], "earlier_results": rep_of["results_root"], **cmp_}
    summary["findings"] = findings(summary)
    summary["subset"] = {k: subset[k] for k in ("name", "size", "split", "task_ids_sha256")}
    (out_dir / "ablation_results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    write_report(summary, subset, out_dir / "ABLATION_RESULTS.md", cfg.get("report_title"))
    print(f"wrote {out_dir / 'ABLATION_RESULTS.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
