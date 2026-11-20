"""Dataset pipeline: generate -> render -> ground truth -> questions -> validation -> dataset files.

Work is organised per *base scene* so that generation can run in batches, in
parallel, and resume after an interruption: a base scene whose manifest already
exists (same config hash, all files present) is skipped.
"""
from __future__ import annotations

import json
import math
import time
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from . import DATASET_VERSION
from .config import config_hash, dataset_root
from .generator.warehouse import generate_base_scene, make_ablation, make_views
from .ground_truth import engine
from .questions.generate import instantiate, propose_all
from .questions.templates import CATEGORIES, CONTROL_CATEGORY, TEMPLATES, Candidate, class_penalty
from .render import raster, render_scene
from .scene import Scene
from .validation.validator import ViewContext, scene_physics, validate_scene, validate_task


# --------------------------------------------------------------------------
# storage helpers
# --------------------------------------------------------------------------
def quantize_depth(depth: np.ndarray) -> np.ndarray:
    """Depth as stored on disk: uint16 millimetres (0 = no surface)."""
    return np.clip(np.round(depth * 1000.0), 0, 65535).astype(np.uint16)


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=_json_default), encoding="utf-8")
    tmp.replace(path)


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    return str(o)


def write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, default=_json_default) + "\n")
    tmp.replace(path)


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not Path(path).exists():
        return []
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_view(root: Path, base_id: str, scene_id: str):
    """Load (scene, annotation, mask, depth in metres) of a stored view."""
    ann = json.loads((root / "annotations" / base_id / f"{scene_id}.json").read_text(encoding="utf-8"))
    mask = cv2.imread(str(root / ann["image"]["mask_path"]), cv2.IMREAD_UNCHANGED)
    depth = cv2.imread(str(root / ann["image"]["depth_path"]), cv2.IMREAD_UNCHANGED).astype(np.float32) / 1000.0
    return Scene.from_dict(ann["scene"]), ann, mask, depth


# --------------------------------------------------------------------------
# one rendered view
# --------------------------------------------------------------------------
def process_view(scene: Scene, cfg: Dict[str, Any], root: Optional[Path], physics_report: Dict[str, Any]):
    """Render a view, compute annotations and (optionally) persist everything."""
    render = render_scene(scene, cfg["render"])
    base = scene.base_scene_id
    paths = {"path": f"images/{scene.scene_id}.png",
             "mask_path": f"annotations/{base}/{scene.scene_id}_mask.png",
             "depth_path": f"annotations/{base}/{scene.scene_id}_depth.png"}
    ann = engine.build_annotations(scene, render, cfg, physics_report, paths)
    ann["scene"] = scene.to_dict()
    depth_q = quantize_depth(render.depth)
    if root is not None:
        (root / "images").mkdir(parents=True, exist_ok=True)
        (root / "annotations" / base).mkdir(parents=True, exist_ok=True)
        Image.fromarray(render.labelled).save(root / paths["path"], optimize=True)
        cv2.imwrite(str(root / paths["mask_path"]), render.mask)
        cv2.imwrite(str(root / paths["depth_path"]), depth_q)
        if cfg["render"].get("save_unlabelled"):
            (root / "images_raw").mkdir(parents=True, exist_ok=True)
            Image.fromarray(render.rgb).save(root / "images_raw" / f"{scene.scene_id}.png", optimize=True)
        write_json(root / "annotations" / base / f"{scene.scene_id}.json", ann)
    # validate against exactly what is stored on disk (millimetre depth)
    ctx = ViewContext(scene, ann, render.mask, depth_q.astype(np.float32) / 1000.0, cfg, physics_report)
    return ctx, render


# --------------------------------------------------------------------------
# evidence ablation
# --------------------------------------------------------------------------
def _target_visibility(sc: Scene, target_uid: str, screen_uid: str) -> float:
    mini = sc.clone()
    mini.objects = [o for o in mini.objects if o.uid in (target_uid, screen_uid)]
    gt = raster.render_gt_buffers(mini)
    am = gt.amodal[target_uid]
    n = int(am.mask.sum()) if am.mask.size else 0
    if n == 0:
        return 0.0
    return float((gt.mask == mini.instance_ids()[target_uid]).sum() / n)


def build_ablations(view0: Scene, target_uid: str, cfg: Dict[str, Any], index: int) -> List[Scene]:
    """A fully hidden variant and a partially hidden variant of view 0 for `target_uid`."""
    out: List[Scene] = []
    levels = cfg["dataset"]["ablation_levels"]
    if "full" in levels:
        for scale in (1.0, 1.35):
            sc = make_ablation(view0, target_uid, "a_full", 0.0, scale)
            if sc is not None and _target_visibility(sc, target_uid, sc.meta["ablation"]["screen"]) <= 0.005:
                sc.meta["ablation"]["level"] = "full"
                out.append(sc)
                break
    if "partial" in levels:
        targets = cfg["dataset"]["partial_visibility_targets"]
        want = float(targets[index % len(targets)])
        for sign in ((1.0, -1.0) if index % 2 == 0 else (-1.0, 1.0)):
            lo, hi, best = 0.0, 1.3, None
            for _ in range(8):
                mid = (lo + hi) / 2
                sc = make_ablation(view0, target_uid, "a_part", sign * mid, 1.0)
                if sc is None:
                    hi = mid          # collision at this offset: try nearer to the target
                    continue
                v = _target_visibility(sc, target_uid, sc.meta["ablation"]["screen"])
                if best is None or abs(v - want) < abs(best[0] - want):
                    best = (v, sc)
                if v < want:
                    lo = mid
                else:
                    hi = mid
            if best is not None and abs(best[0] - want) <= 0.12:
                best[1].meta["ablation"].update({"level": "partial", "target_visibility_goal": want})
                out.append(best[1])
                break
    return out


def _ablation_targets(selected: List[Dict[str, Any]], gv, index: int) -> List[str]:
    """Objects worth hiding, most informative first (rotating so the dataset covers all kinds)."""
    support, anchors, named = [], [], []
    for tasks in selected:
        t = next((x for x in tasks if x.get("question")), None)
        if t is None:
            continue
        obs = t["evidence"]["observability_contract"]
        support += [u for u in obs["hidden_decisive"]]
        refs = t["candidate"]["refs"]
        if "anchor" in refs:
            anchors.append(refs["anchor"])
        named += [u for u in obs["named"] if gv.so(u).role in ("item", "robot", "structure")]
    groups = [support, anchors, named]
    k = index % 3
    order = groups[k:] + groups[:k]
    flat = [u for g in order for u in g if gv.so(u).bottom < 0.02 or True]
    return list(dict.fromkeys(flat))


# --------------------------------------------------------------------------
# selection of questions (avoid near-duplicates, balance categories and templates)
# --------------------------------------------------------------------------
def _rotation(names: List[str], k: int) -> Dict[str, int]:
    return {n: (i - k) % len(names) for i, n in enumerate(names)}


def _select_base(groups: Dict[str, List[Dict[str, Any]]], index: int, n_views: int) -> List[str]:
    """Pick base-scope question groups: one per capability (+ control on alternate scenes)."""
    by_cat: Dict[str, List[Tuple[int, str, str, int]]] = {}
    for key, tasks in groups.items():
        tpl = TEMPLATES[tasks[0]["template"]]
        if tpl.scope != "base":
            continue
        ok = [t for t in tasks if t["validation_status"] == "passed" and t["variant"] == "camera"]
        if ok:
            # how far this group's answer is from the answer wanted for this scene (keeps answer priors flat)
            by_cat.setdefault(tpl.category, []).append((len(ok), tasks[0]["template"], key, class_penalty(ok[0], index)))
    chosen: List[str] = []
    plan = [("spatial_reasoning", 1), ("physical_reasoning", 1), ("geometric_reasoning", 2)]
    plan.append((CONTROL_CATEGORY, 1) if index % 2 == 0 else ("physical_reasoning", 2))
    for cat, n in plan:
        names = [t.name for t in TEMPLATES.values() if t.category == cat and t.scope == "base"]
        rank = _rotation(names, index // 2 if cat == CONTROL_CATEGORY else index)
        enough = min(2, n_views)        # prefer groups that survive validation from at least two cameras
        cands = sorted(by_cat.get(cat, []), key=lambda c: (-(c[0] >= enough), rank[c[1]], c[3], -c[0], c[2]))
        used = {TEMPLATES[k.split(":")[1]].name for k in chosen if TEMPLATES[k.split(":")[1]].category == cat}
        for passes, tname, key, _penalty in cands:
            if tname in used or key in chosen:
                continue
            used.add(tname)
            chosen.append(key)
            if len(used) >= n:
                break
    return chosen


def _select_view(tasks: List[Dict[str, Any]], index: int, view_idx: int, n_occ: int, n_spatial: int) -> List[str]:
    out: List[str] = []
    for cat, n in (("occlusion_reasoning", n_occ), ("spatial_reasoning", n_spatial)):
        names = [t.name for t in TEMPLATES.values() if t.category == cat and t.scope == "view"]
        rank = _rotation(names, index + view_idx)
        ok = sorted((t for t in tasks if t["category"] == cat and t["scope"] == "view" and t["validation_status"] == "passed"),
                    key=lambda t: (rank[t["template"]], class_penalty(t, index, view_idx), t["task_id"]))
        used = set()
        for t in ok:
            if t["template"] in used:
                continue
            used.add(t["template"])
            out.append(t["task_id"])
            if len(used) >= n:
                break
    return out


# --------------------------------------------------------------------------
# one base scene, end to end
# --------------------------------------------------------------------------
def build_base_scene(index: int, cfg: Dict[str, Any], persist: bool = True, seed: Optional[int] = None,
                     difficulty: Optional[str] = None) -> Dict[str, Any]:
    """Build one base scene end to end. `seed` / `difficulty` overrides are for interactive use (persist=False)."""
    ds = cfg["dataset"]
    root = dataset_root(cfg) if persist else None
    base_id = f"s{index:04d}"
    chash = config_hash(cfg)
    if root is not None:
        man_path = root / "annotations" / base_id / "manifest.json"
        if man_path.exists():
            man = json.loads(man_path.read_text(encoding="utf-8"))
            if man.get("config_hash") == chash and all((root / f).exists() for f in man.get("files", [])):
                man["resumed"] = True
                return man
    t0 = time.time()
    difficulty = difficulty or ds["difficulty_cycle"][index % len(ds["difficulty_cycle"])]
    seed = int(ds["base_seed"]) + index if seed is None else int(seed)

    # ---- generate until the scene itself is valid ----
    rejected_attempts = []
    base = None
    for attempt in range(int(ds["max_scene_attempts"])):
        cand = generate_base_scene(seed, difficulty, cfg, base_id, attempt)
        phys = engine.physical_relations(cand, cfg["ground_truth"]["contact_tol"], cfg["ground_truth"]["support_min_overlap"])
        report = scene_physics(cand, cfg)
        problems = []
        if phys["penetrations"]:
            problems.append("interpenetration")
        if phys["unsupported"]:
            problems.append("unsupported_object")
        if report.get("backend") == "pybullet":
            if not report["stable"]:
                problems.append("physically_unstable")
            if report["penetrations"]:
                problems.append("physics_penetration")
            if {(s["child"], s["parent"]) for s in phys["support"]} != {tuple(s) for s in report["support"]}:
                problems.append("support_graph_disagrees_with_physics")
        if not problems:
            base, base_physics = cand, report
            break
        rejected_attempts.append({"attempt": attempt, "reasons": problems})
    if base is None:
        man = {"base_scene_id": base_id, "index": index, "seed": seed, "difficulty": difficulty, "config_hash": chash,
               "status": "scene_rejected", "rejected_attempts": rejected_attempts, "files": [], "scene_ids": []}
        if root is not None:
            write_json(root / "annotations" / base_id / "manifest.json", man)
        return man

    # ---- camera views ----
    views = make_views(base)
    ctxs: List[ViewContext] = []
    scene_reports: Dict[str, Dict[str, Any]] = {}
    renders: Dict[str, Any] = {}
    for v in views:
        ctx, rend = process_view(v, cfg, root, base_physics)
        ctxs.append(ctx)
        if root is None:
            renders[v.scene_id] = rend
        scene_reports[v.scene_id] = validate_scene(v, ctx.ann, base_physics)

    rng = np.random.default_rng([seed, 4242])
    base_cands = propose_all("base", ctxs[0].gv, rng, cfg)
    tasks: List[Dict[str, Any]] = []
    for ctx in ctxs:
        view_cands = propose_all("view", ctx.gv, np.random.default_rng([seed, 4243, len(tasks)]), cfg)
        for cand in base_cands + view_cands:
            t = instantiate(cand, ctx.scene, ctx.ann, cfg, ctx.ann["image"]["path"], ctx.gv)
            tasks.append(validate_task(t, ctx, scene_reports[ctx.scene.scene_id]))

    groups: Dict[str, List[Dict[str, Any]]] = {}
    for t in tasks:
        groups.setdefault(t["qgroup_id"], []).append(t)
    chosen_groups = _select_base(groups, index, len(views))
    selected_ids = set()
    for key in chosen_groups:
        selected_ids |= {t["task_id"] for t in groups[key]}
    for k, ctx in enumerate(ctxs):
        mine = [t for t in tasks if t["scene_id"] == ctx.scene.scene_id]
        selected_ids |= set(_select_view(mine, index, k, 2, 1))

    # ---- evidence-ablation variants of view 0 ----
    ablation_info: List[Dict[str, Any]] = []
    used_backends = {c.ann["render"]["backend"] for c in ctxs}
    ctxs_extra: List[ViewContext] = []
    if ds["ablation_levels"] and chosen_groups:
        chosen_cands = {key: Candidate(groups[key][0]["template"], groups[key][0]["candidate"]["refs"],
                                       groups[key][0]["candidate"]["params"]) for key in chosen_groups}
        variants: List[Scene] = []
        target = None
        for target in _ablation_targets([groups[k] for k in chosen_groups], ctxs[0].gv, index):
            variants = build_ablations(views[0], target, cfg, index)
            if variants:
                break
        for sc in variants:
            rep = scene_physics(sc, cfg)
            actx, rend = process_view(sc, cfg, root, rep)
            if root is None:
                renders[sc.scene_id] = rend
                ctxs_extra.append(actx)
            sreport = validate_scene(sc, actx.ann, rep)
            scene_reports[sc.scene_id] = sreport
            tvis = actx.gv.vis(target)
            used_backends.add(actx.ann["render"]["backend"])
            ablation_info.append({"scene_id": sc.scene_id, "target": target, "target_label": actx.gv.label(target),
                                  "level": sc.meta["ablation"]["level"], "target_visibility": round(tvis, 4)})
            mine: List[Dict[str, Any]] = []
            for key, cand in chosen_cands.items():
                t = instantiate(cand, sc, actx.ann, cfg, actx.ann["image"]["path"], actx.gv)
                t["ablation"] = {"target_label": actx.gv.label(target), "target_visibility": round(tvis, 4),
                                 "level": sc.meta["ablation"]["level"], "involves_target": target in t.get("object_uids", [])
                                 or target in json.dumps(t["candidate"]["refs"])}
                mine.append(validate_task(t, actx, sreport))
            vc = propose_all("view", actx.gv, np.random.default_rng([seed, 4244, len(tasks)]), cfg)
            extra = [validate_task(instantiate(c, sc, actx.ann, cfg, actx.ann["image"]["path"], actx.gv), actx, sreport)
                     for c in vc if TEMPLATES[c.template].category == "occlusion_reasoning"]
            tasks += mine + extra
            cap = int(cfg["questions"]["max_per_ablation_view"])
            ordered = sorted((t for t in mine if t["validation_status"] == "passed"),
                             key=lambda t: (not t["ablation"]["involves_target"], t["task_id"]))
            picked = [t["task_id"] for t in ordered[:cap - 1]]
            picked += _select_view(extra, index, 7, 1, 0)
            selected_ids |= set(picked)

    # ---- cap per camera view, keep cross-view groups intact where possible ----
    cap = int(cfg["questions"]["max_per_view"])
    for ctx in ctxs:
        mine = sorted((t for t in tasks if t["scene_id"] == ctx.scene.scene_id and t["task_id"] in selected_ids
                       and t["validation_status"] == "passed"),
                      key=lambda t: (t["category"] == CONTROL_CATEGORY, t["scope"] != "base", t["task_id"]))
        for t in mine[cap:]:
            selected_ids.discard(t["task_id"])
    for t in tasks:
        t["selected"] = bool(t["task_id"] in selected_ids and t["validation_status"] == "passed")
        t["split"] = split_of(index, cfg)
        t["dataset_version"] = DATASET_VERSION

    files = []
    scene_ids = [c.scene.scene_id for c in ctxs] + [a["scene_id"] for a in ablation_info]
    for sid in scene_ids:
        files += [f"images/{sid}.png", f"annotations/{base_id}/{sid}.json", f"annotations/{base_id}/{sid}_mask.png",
                  f"annotations/{base_id}/{sid}_depth.png"]
    man = {
        "base_scene_id": base_id, "index": index, "seed": seed, "difficulty": difficulty, "config_hash": chash,
        "status": "ok", "attempt": base.meta["attempt"], "rejected_attempts": rejected_attempts,
        "scene_ids": scene_ids, "ablations": ablation_info, "split": split_of(index, cfg),
        "object_count": len(base.objects), "physics_backend": base_physics.get("backend"),
        "render_backend": "+".join(sorted(used_backends)), "render_backend_requested": cfg["render"]["backend"],
        "scene_reports": {k: {"passed": v["passed"], "failed": v["failed"]} for k, v in scene_reports.items()},
        "n_candidates": len(tasks), "n_passed": sum(t["validation_status"] == "passed" for t in tasks),
        "n_selected": sum(t["selected"] for t in tasks), "seconds": round(time.time() - t0, 2),
        "files": files + [f"questions/by_scene/{base_id}.jsonl"],
    }
    if root is not None:
        write_jsonl(root / "questions" / "by_scene" / f"{base_id}.jsonl", tasks)
        write_json(root / "annotations" / base_id / "scene_validation.json", scene_reports)
        write_json(root / "annotations" / base_id / "manifest.json", man)
    else:
        man["tasks"] = tasks
        man["contexts"] = ctxs + ctxs_extra
        man["renders"] = renders
    return man


def split_of(index: int, cfg: Dict[str, Any]) -> str:
    """Scene-level split: every k-th base scene (and all of its views/variants) goes to dev."""
    frac = float(cfg["dataset"]["dev_fraction"])
    if frac <= 0:
        return "test"
    k = max(2, int(round(1.0 / frac)))
    return "dev" if index % k == k - 1 else "test"


def _worker(args):
    index, cfg = args
    try:
        return build_base_scene(index, cfg)
    except Exception as exc:   # keep the batch alive; the failure is reported and can be retried
        return {"base_scene_id": f"s{index:04d}", "index": index, "status": "error",
                "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()[-1500:]}


def generate_dataset(cfg: Dict[str, Any], start: int = 0, count: Optional[int] = None, workers: int = 1,
                     progress=print) -> List[Dict[str, Any]]:
    n = int(cfg["dataset"]["num_base_scenes"]) if count is None else int(count)
    indices = list(range(start, start + n))
    root = dataset_root(cfg)
    root.mkdir(parents=True, exist_ok=True)
    results = []
    t0 = time.time()
    if workers > 1:
        import multiprocessing as mp
        with mp.get_context("spawn").Pool(workers) as pool:
            for k, man in enumerate(pool.imap_unordered(_worker, [(i, cfg) for i in indices]), 1):
                results.append(man)
                progress(_line(k, len(indices), man, t0))
    else:
        for k, i in enumerate(indices, 1):
            man = _worker((i, cfg))
            results.append(man)
            progress(_line(k, len(indices), man, t0))
    return sorted(results, key=lambda m: m["index"])


def _line(k, n, man, t0) -> str:
    tag = "resumed" if man.get("resumed") else man.get("status")
    extra = f"selected={man.get('n_selected', 0)} passed={man.get('n_passed', 0)}/{man.get('n_candidates', 0)}" \
        if man.get("status") == "ok" else str(man.get("error") or man.get("rejected_attempts"))[:120]
    return f"[{k}/{n}] {man['base_scene_id']} {tag:<8} {extra}  ({time.time() - t0:.0f}s)"
