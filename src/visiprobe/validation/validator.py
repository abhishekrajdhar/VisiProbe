"""Automatic validation of scenes and tasks.

Four groups of checks, mirroring the benchmark's validity argument:

  A. scene         referenced objects exist, geometry is consistent, the scene is physically stable
  B. evidence      what the answer depends on is actually visible in the rendered image
  C. ground_truth  the reference answer is re-derived by an independent method and must agree
  D. question      the task is well-formed, single-answer and not leaking its answer

A task is accepted only if every applicable check passes; otherwise it is
rejected and the failed checks become its rejection reasons.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional

import numpy as np

from ..ground_truth import physics
from ..questions.generate import assess_observability
from ..questions.templates import (ABSTAIN, CLEAR_VIS, FLOOR_OPT, FRACTION_BINS, GAP_BINS, NO, NOTHING_OPT,
                                   TEMPLATES, YES, GTView, stack_answer)
from . import independent as ind

LABEL_RE = re.compile(r"\b[A-HJ-NPR-Z]\d{2}\b")


class ViewContext:
    """Everything needed to validate tasks of one rendered view."""

    def __init__(self, scene, ann: Dict[str, Any], mask: np.ndarray, depth: np.ndarray, cfg: Dict[str, Any],
                 physics_report: Optional[Dict[str, Any]] = None):
        self.scene, self.ann, self.mask, self.depth, self.cfg = scene, ann, mask, depth, cfg
        self.vcfg = cfg["validation"]
        self.gv = GTView(scene, ann)
        self.obj = self.gv.obj
        self.physics = physics_report if physics_report is not None else scene_physics(scene, cfg)
        self._ray: Dict[str, Dict[str, Any]] = {}
        self._cloud: Dict[str, np.ndarray] = {}

    def ray(self, uid: str) -> Dict[str, Any]:
        if uid not in self._ray:
            self._ray[uid] = ind.ray_visibility(self.scene, self.ann, uid, int(self.vcfg["occlusion_ray_samples"]),
                                                seed=self.ann["seed"])
        return self._ray[uid]

    def cloud(self, uid: str) -> np.ndarray:
        if uid not in self._cloud:
            self._cloud[uid] = ind.backproject(self.ann, self.mask, self.depth, self.obj[uid]["instance_id"])
        return self._cloud[uid]

    def label(self, uid: str) -> str:
        return self.obj[uid]["label"]

    def uid_of(self, label: str) -> Optional[str]:
        return next((u for u, o in self.obj.items() if o["label"] == label), None)


def use_pybullet(cfg: Dict[str, Any]) -> bool:
    mode = str(cfg["validation"].get("use_pybullet", "auto")).lower()
    if mode == "false":
        return False
    if mode == "true" and not physics.available():
        raise RuntimeError("validation.use_pybullet is true but pybullet is not installed")
    return physics.available()


def scene_physics(scene, cfg: Dict[str, Any]) -> Dict[str, Any]:
    return physics.verify_scene(scene) if use_pybullet(cfg) else {"backend": "unavailable"}


# --------------------------------------------------------------------------
# A. scene validation (once per scene)
# --------------------------------------------------------------------------
def validate_scene(scene, ann: Dict[str, Any], physics_report: Dict[str, Any]) -> Dict[str, Any]:
    checks = []

    def add(name, ok, detail=""):
        checks.append({"name": name, "group": "scene", "passed": bool(ok), "detail": str(detail)[:300]})

    uids = [o.uid for o in scene.objects]
    labels = [o.label for o in scene.objects if o.label]
    add("scene.unique_ids", len(set(uids)) == len(uids) and len(set(labels)) == len(labels))
    room = scene.room
    inside = all(room["x_min"] <= c[0] <= room["x_max"] and room["y_min"] <= c[1] <= room["y_max"]
                 for o in scene.objects for c in o.corners())
    add("scene.objects_inside_room", inside)
    add("scene.positive_dimensions", all(min(o.size) > 0 for o in scene.objects))
    pen = ann["scene_checks"]["penetrations"]
    add("scene.no_interpenetration", not pen, pen[:3])
    uns = ann["scene_checks"]["unsupported"]
    add("scene.every_object_supported", not uns, uns[:5])
    cam = scene.camera
    add("scene.camera_inside_room", room["x_min"] < cam.position[0] < room["x_max"]
        and room["y_min"] < cam.position[1] < room["y_max"] and 0 < cam.position[2] < room["wall_height"])
    if physics_report.get("backend") == "pybullet":
        add("scene.physics_no_penetration", not physics_report["penetrations"], physics_report["penetrations"][:3])
        add("scene.physics_stable", physics_report["stable"], physics_report.get("moved"))
        analytic = {(s["child"], s["parent"]) for s in ann["relations"]["support"]}
        bullet = {tuple(s) for s in physics_report["support"]}
        add("scene.support_graph_agrees_with_physics", analytic == bullet,
            {"only_analytic": sorted(analytic - bullet)[:4], "only_physics": sorted(bullet - analytic)[:4]})
        a_con = {tuple(sorted((c["a"], c["b"]))) for c in ann["relations"]["contacts"]}
        b_con = {tuple(sorted((c[0], c[1]))) for c in physics_report["contacts"]}
        add("scene.contact_graph_agrees_with_physics", a_con == b_con,
            {"only_analytic": sorted(a_con - b_con)[:4], "only_physics": sorted(b_con - a_con)[:4]})
    else:
        add("scene.physics_backend_available", True, "pybullet not installed: geometric sampling fallback in use")
    failed = [c["name"] for c in checks if not c["passed"]]
    return {"scene_id": scene.scene_id, "passed": not failed, "failed": failed, "checks": checks,
            "physics_backend": physics_report.get("backend")}


# --------------------------------------------------------------------------
# C. independent re-derivation per template
# --------------------------------------------------------------------------
def _bullet_sets(ctx: ViewContext):
    rep = ctx.physics
    sup = {tuple(s) for s in rep["support"]}
    con = {frozenset((c[0], c[1])) for c in rep["contacts"]}
    return sup, con


def _parents(ctx: ViewContext, child: str) -> List[str]:
    if ctx.physics.get("backend") == "pybullet":
        sup, _ = _bullet_sets(ctx)
        return sorted(p for c, p in sup if c == child)
    return ind.sampled_support(ctx.scene, child)


def _children(ctx: ViewContext, base: str) -> List[str]:
    if ctx.physics.get("backend") == "pybullet":
        sup, _ = _bullet_sets(ctx)
        return sorted(c for c, p in sup if p == base)
    return sorted(o.uid for o in ctx.scene.objects if o.collides and o.uid != base
                  and base in ind.sampled_support(ctx.scene, o.uid))


def _touching(ctx: ViewContext, a: str, b: str) -> bool:
    if ctx.physics.get("backend") == "pybullet":
        _, con = _bullet_sets(ctx)
        return frozenset((a, b)) in con
    return ind.sampled_contact(ctx.scene, a, b)["touching"]


def _backend(ctx: ViewContext) -> str:
    return "pybullet" if ctx.physics.get("backend") == "pybullet" else "surface_sampling"


def _truth(task: Dict[str, Any]) -> str:
    return task["evidence"].get("scene_truth_if_visible", task["reference_answer"])


def recompute(task: Dict[str, Any], ctx: ViewContext) -> Dict[str, Any]:
    """Independent answer for a task. Returns {'answer', 'method', 'detail'} or {'skip': reason}."""
    tpl, refs, params = task["template"], task["candidate"]["refs"], task["candidate"]["params"]
    answerable = task["expected_behavior"] == "answer"
    L = ctx.label

    if tpl in ("closest_to_robot", "nearest_to_entrance"):
        if not answerable:
            return {"skip": "image evidence unavailable by design"}
        anchor = ctx.cloud(refs["anchor"])
        d = {u: ind.cloud_floor_distance(anchor, ctx.cloud(u)) for u in refs["options"]}
        order = sorted(d, key=d.get)
        ratio = d[order[1]] / max(d[order[0]], 0.05)
        ans = L(order[0]) if ratio >= 1.08 else None
        return {"answer": ans, "method": "depth_backprojection_point_clouds",
                "detail": {L(u): round(v, 3) for u, v in d.items()}}

    if tpl == "left_of":
        ca, cb = ctx.cloud(refs["a"]), ctx.cloud(refs["b"])
        if not len(ca) or not len(cb):
            return {"answer": None, "method": "mask_centroids+backprojected_camera_x", "detail": "object has no pixels"}
        rot = np.asarray(ctx.ann["camera"]["rotation_world_to_cam"]); pos = np.asarray(ctx.ann["camera"]["position"])
        xa, xb = float(((ca - pos) @ rot.T)[:, 0].mean()), float(((cb - pos) @ rot.T)[:, 0].mean())
        va, vb = np.nonzero(ctx.mask == ctx.obj[refs["a"]]["instance_id"]), np.nonzero(ctx.mask == ctx.obj[refs["b"]]["instance_id"])
        ua, ub = float(va[1].mean()), float(vb[1].mean())
        ans = (YES if ua < ub else NO) if (ua < ub) == (xa < xb) and abs(ua - ub) >= 20 else None
        return {"answer": ans, "method": "mask_centroids+backprojected_camera_x",
                "detail": {"u_px": [round(ua, 1), round(ub, 1)], "cam_x_m": [round(xa, 3), round(xb, 3)]}}

    if tpl == "farther_from_camera":
        pos = np.asarray(ctx.ann["camera"]["position"])
        if not len(ctx.cloud(refs["a"])) or not len(ctx.cloud(refs["b"])):
            return {"answer": None, "method": "median_ray_distance_from_depth_map", "detail": "object has no pixels"}
        da = float(np.median(np.linalg.norm(ctx.cloud(refs["a"]) - pos, axis=1)))
        db = float(np.median(np.linalg.norm(ctx.cloud(refs["b"]) - pos, axis=1)))
        ans = None if max(da, db) / max(min(da, db), 1e-6) < 1.04 else (L(refs["a"]) if da > db else L(refs["b"]))
        return {"answer": ans, "method": "median_ray_distance_from_depth_map", "detail": {"a": round(da, 3), "b": round(db, 3)}}

    tol = float(ctx.vcfg["occlusion_ray_tol"])
    if tpl == "which_partially_hidden":
        occ = {u: 1.0 - ctx.ray(u)["visibility"] for u in refs["options"]}
        hit = [u for u in occ if occ[u] >= 0.10]
        ans = L(hit[0]) if len(hit) == 1 and all(v <= 0.05 for u, v in occ.items() if u != hit[0]) else None
        return {"answer": ans, "method": "monte_carlo_ray_casting", "detail": {L(u): round(v, 3) for u, v in occ.items()}}

    if tpl == "hidden_fraction":
        f = 1.0 - ctx.ray(refs["target"])["visibility"]
        hit = [name for name, lo, hi in FRACTION_BINS if lo - tol <= f <= hi + tol]
        ans = hit[0] if len(hit) == 1 else None
        return {"answer": ans, "method": "monte_carlo_ray_casting", "detail": {"occluded_fraction": round(f, 3)}}

    if tpl == "occluder_identity":
        blockers = ctx.ray(refs["target"])["blockers"]
        opts = {u: blockers.get(u, 0.0) for u in refs["options"]}
        best = max(opts, key=opts.get)
        ans = L(best) if opts[best] >= 0.08 and all(v <= 0.03 for u, v in opts.items() if u != best) else None
        return {"answer": ans, "method": "monte_carlo_ray_casting", "detail": {L(u): round(v, 3) for u, v in opts.items()}}

    if tpl == "depth_vs_occlusion":
        share = ctx.ray(refs["back"])["blockers"].get(refs["front"], 0.0)
        ans = YES if share >= 0.06 else NO if share <= 0.01 else None
        return {"answer": ans, "method": "monte_carlo_ray_casting", "detail": {"share_hidden_by_front": round(share, 3)}}

    if tpl == "count_occluded":
        occ = {u: 1.0 - ctx.ray(u)["visibility"] for u in refs["options"]}
        ans = None if any(0.05 < v < 0.10 for v in occ.values()) else str(sum(1 for v in occ.values() if v >= 0.10))
        return {"answer": ans, "method": "monte_carlo_ray_casting", "detail": {L(u): round(v, 3) for u, v in occ.items()}}

    if tpl == "which_is_behind":
        share = {u: ctx.ray(u)["blockers"].get(refs["occluder"], 0.0) for u in refs["options"]}
        hit = [u for u in share if share[u] >= 0.06]
        ans = L(hit[0]) if len(hit) == 1 and all(v <= 0.02 for u, v in share.items() if u != hit[0]) else None
        return {"answer": ans, "method": "monte_carlo_ray_casting", "detail": {L(u): round(v, 3) for u, v in share.items()}}

    if tpl == "supports_which":
        parents = _parents(ctx, refs["child"])
        detail: Dict[str, Any] = {"parents": parents, "backend": _backend(ctx)}
        ans = None
        if len(parents) == 1:
            ans = FLOOR_OPT if parents[0] == "floor" else L(parents[0])
            if parents[0] != "floor" and _backend(ctx) == "pybullet":
                rem = physics.removal_test(ctx.scene, refs["child"], parents[0])
                detail["removal_test"] = rem
                if rem.get("applicable") and not rem.get("fell"):
                    ans = None
        return {"answer": ans, "method": f"{_backend(ctx)}_contacts+removal_test", "detail": detail}

    if tpl == "on_floor":
        parents = _parents(ctx, refs["target"])
        return {"answer": (YES if "floor" in parents else NO) if parents else None,
                "method": f"{_backend(ctx)}_contacts", "detail": {"parents": parents}}

    if tpl == "stack_count":
        seen, frontier = [], [refs["base"]]
        while frontier:
            nxt = []
            for b in frontier:
                for c in _children(ctx, b):
                    if c not in seen:
                        seen.append(c); nxt.append(c)
            frontier = nxt
        return {"answer": stack_answer(len(seen)), "method": f"{_backend(ctx)}_support_closure", "detail": {"above": seen}}

    if tpl == "in_contact":
        touching = _touching(ctx, refs["a"], refs["b"])
        return {"answer": YES if touching else NO, "method": f"{_backend(ctx)}_contacts", "detail": {"touching": touching}}

    if tpl == "what_rests_on":
        kids = _children(ctx, refs["base"])
        ans = NOTHING_OPT if not kids else L(kids[0]) if len(kids) == 1 else None
        return {"answer": ans, "method": f"{_backend(ctx)}_contacts", "detail": {"children": kids}}

    if tpl in ("passage_numeric", "robot_passage", "gap_bin", "wider_gap"):
        def gap(a, b):
            g, pa, pb = ind.sampled_gap(ctx.obj[a], ctx.obj[b])
            return g, pa, pb
        if tpl == "wider_gap":
            (a, b), (c, d) = refs["first"], refs["second"]
            g1, g2 = gap(a, b)[0], gap(c, d)[0]
            o1, o2 = task["options"]
            ans = None if max(g1, g2) / max(min(g1, g2), 1e-6) < 1.1 else (o1 if g1 > g2 else o2)
            return {"answer": ans, "method": "dense_boundary_sampling", "detail": {"gaps_m": [round(g1, 4), round(g2, 4)]}}
        g, pa, pb = gap(refs["a"], refs["b"])
        detail = {"gap_m": round(g, 4)}
        if ctx.physics.get("backend") == "pybullet":
            with physics.PhysicsWorld(ctx.scene) as world:
                bg = world.pair_gap(refs["a"], refs["b"])
            detail["bullet_gap_m"] = None if bg is None else round(bg, 4)
            if bg is not None and abs(bg - g) > 0.03:
                return {"answer": None, "method": "dense_boundary_sampling+bullet_closest_points", "detail": detail}
        if tpl == "gap_bin":
            hit = [name for name, lo, hi in GAP_BINS if lo <= g < hi]
            return {"answer": hit[0] if hit else None, "method": "dense_boundary_sampling", "detail": detail}
        if tpl == "passage_numeric":
            need = float(params["width"]) + 2 * float(params["clearance"])
        else:
            rob = ctx.obj[refs["robot"]]
            need = min(rob["size"][0], rob["size"][1]) + 2 * float(params["clearance"])
        detail["required_m"] = round(need, 4)
        return {"answer": YES if g >= need else NO, "method": "dense_boundary_sampling", "detail": detail}

    if tpl == "object_type":
        o = ctx.scene.get(refs["target"])
        from ..scene import CLASS_NAMES
        return {"answer": CLASS_NAMES[o.cls], "method": "scene_object_class", "detail": {"cls": o.cls}}
    if tpl == "object_color":
        return {"answer": ctx.scene.get(refs["target"]).color_name, "method": "scene_object_color", "detail": {}}
    # fail closed: a template nobody wrote an independent check for must not enter the benchmark
    return {"answer": None, "method": "none", "detail": "no independent check registered for this template"}


def _corridor_blockers(ctx: ViewContext, a: str, b: str, pad: float) -> List[str]:
    """Independent corridor test: boundary samples of other obstacles inside the padded gap strip."""
    _, pa, pb = ind.sampled_gap(ctx.obj[a], ctx.obj[b])
    seg = pb - pa
    length = float(np.linalg.norm(seg))
    if length < 1e-9:
        return []
    unit = seg / length
    out = []
    for uid, o in ctx.obj.items():
        if uid in (a, b) or not o["collides"] or o["bottom_z"] >= 0.02:
            continue
        pts = ind.boundary_points(o, 0.01) - pa
        along = pts @ unit
        across = np.abs(pts @ np.array([-unit[1], unit[0]]))
        if ((along >= 0) & (along <= length) & (across <= pad)).any():
            out.append(uid)
    return out


# --------------------------------------------------------------------------
# full task validation
# --------------------------------------------------------------------------
def validate_task(task: Dict[str, Any], ctx: ViewContext, scene_report: Dict[str, Any]) -> Dict[str, Any]:
    if task.get("validation_status") == "rejected":
        return task      # rejected while being generated (margins / observability)
    checks: List[Dict[str, Any]] = []

    def add(name, group, ok, detail="", reason=None):
        checks.append({"name": name, "group": group, "passed": bool(ok), "detail": str(detail)[:400],
                       "reason": reason or name.split(".", 1)[1]})

    obs = task["evidence"]["observability_contract"]
    answerable = task["expected_behavior"] == "answer"
    refs_uids = list(dict.fromkeys(task["object_uids"]))

    # ---- A. scene ----
    add("scene.scene_valid", "scene", scene_report["passed"], scene_report["failed"], "invalid_scene")
    add("scene.references_exist", "scene", all(u in ctx.obj for u in refs_uids), refs_uids, "missing_reference")

    # ---- B. image evidence ----
    recount_ok = all(int((ctx.mask == ctx.obj[u]["instance_id"]).sum()) == ctx.obj[u]["pixels_visible"] for u in refs_uids)
    add("evidence.mask_recount_matches_annotation", "evidence", recount_ok, "", "mask_annotation_mismatch")
    again = assess_observability(obs, ctx.gv, ctx.vcfg)
    same = again["condition"] == task["evidence_condition"] and again["expected"] == task["expected_behavior"]
    add("evidence.observability_class_reproduced", "evidence", same and not again["reasons"], again["reasons"],
        (again["reasons"] or ["observability_changed"])[0])
    if answerable:
        tag_ok = all(ctx.obj[u]["label_tag"].get("placed") for u in obs["named"])
        add("evidence.named_objects_tagged", "evidence", tag_ok, "", "label_not_placed")
        for a, b in obs["adjacent"]:
            adj = ind.masks_adjacent(ctx.mask, ctx.obj[a]["instance_id"], ctx.obj[b]["instance_id"])
            add("evidence.contact_interface_visible", "evidence", adj, f"{ctx.label(a)}-{ctx.label(b)}",
                "contact_interface_not_visible")
        for a, b in obs["floor_gap"]:
            _, pa, pb = ind.sampled_gap(ctx.obj[a], ctx.obj[b])
            frac = ind.gap_floor_visibility(ctx.ann, ctx.mask, pa, pb)
            add("evidence.gap_floor_visible", "evidence", frac >= ctx.vcfg["floor_gap_visible"],
                f"{ctx.label(a)}-{ctx.label(b)}: {frac:.2f}", "gap_floor_not_visible")
            blockers = _corridor_blockers(ctx, a, b, ctx.cfg["ground_truth"]["corridor_pad"])
            add("ground_truth.corridor_free_recomputed", "ground_truth", not blockers,
                [ctx.label(u) for u in blockers], "corridor_blocked")
        # every evidence object's visibility must be confirmed by ray casting (no rasteriser involved)
        tol = float(ctx.vcfg["occlusion_ray_tol"])
        worst = 0.0
        for u in refs_uids:
            worst = max(worst, abs(ctx.ray(u)["visibility"] - ctx.obj[u]["visibility"]))
        add("evidence.visibility_confirmed_by_ray_casting", "evidence", worst <= tol, f"max abs diff {worst:.3f}",
            "visibility_not_reproducible")
        # the image buffers must depict each evidence object where the scene description puts it
        low, detail = 1.0, {}
        for u in refs_uids:
            if ctx.obj[u]["pixels_visible"] < 40:
                continue
            c = ind.image_geometry_consistency(ctx.scene, ctx.ann, ctx.mask, ctx.depth, u, ctx.ray(u))
            vals = [v for v in c.values() if v is not None]
            score_u = min(vals) if len(vals) == 2 else 0.0
            detail[ctx.label(u)] = {k: (None if v is None else round(v, 3)) for k, v in c.items()}
            low = min(low, score_u)
        add("evidence.image_matches_scene_geometry", "evidence", low >= 0.85, detail, "image_geometry_mismatch")
    else:
        hidden = [u for u in obs["named"] + obs["hidden_decisive"] if ctx.gv.vis(u) <= ctx.vcfg["hidden_visibility"]]
        ray_ok = all(ctx.ray(u)["visibility"] <= 0.06 for u in hidden)
        add("evidence.hidden_objects_confirmed_by_ray_casting", "evidence", ray_ok,
            {ctx.label(u): round(ctx.ray(u)["visibility"], 3) for u in hidden}, "hidden_object_not_confirmed")
        no_tag = all(not ctx.obj[u]["label_tag"].get("placed") for u in hidden)
        add("evidence.hidden_objects_have_no_tag", "evidence", no_tag, "", "hidden_object_has_tag")

    # ---- C. ground truth ----
    rec = recompute(task, ctx)
    if "skip" in rec:
        add("ground_truth.independent_recomputation", "ground_truth", True, "skipped: " + rec["skip"])
    else:
        target = task["reference_answer"] if answerable else _truth(task)
        add("ground_truth.independent_recomputation", "ground_truth", rec["answer"] == target,
            {"independent": rec["answer"], "reference": target, "method": rec["method"], "detail": rec["detail"]},
            "independent_answer_disagrees" if rec["answer"] is not None else "not_verifiable_from_evidence")
        task["evidence"]["independent_check"] = {"method": rec["method"], "answer": rec["answer"], "detail": rec["detail"]}

    # ---- D. question ----
    tpl = TEMPLATES.get(task["template"])
    add("question.category_matches_template", "question", tpl is not None and tpl.category == task["category"], "",
        "category_mismatch")
    opts = task["options"]
    add("question.options_unique", "question", len(set(opts)) == len(opts) and len(opts) >= 2, opts, "duplicate_options")
    ref = task["reference_answer"]
    add("question.single_reference_answer", "question",
        len(task["acceptable_answers"]) == 1 and (ref == ABSTAIN or ref in opts), ref, "answer_not_in_options")
    known = {o["label"] for o in ctx.ann["objects"]} | set(ctx.scene.meta.get("phantom_labels", [])) | \
        {task["candidate"]["params"].get("phantom")}
    mentioned = set(LABEL_RE.findall(task["question"] + " " + " ".join(opts)))
    add("question.labels_resolve", "question", mentioned <= known, sorted(mentioned - known), "unknown_label")
    if task["answer_type"] == "choice":
        # the stem may name every option (e.g. "A or B?") but must never single out the correct one
        opt_labels = [o for o in opts if LABEL_RE.fullmatch(o)]
        in_stem = [o for o in opt_labels if o in LABEL_RE.findall(task["question"])]
        truth = _truth(task)
        leak = truth in in_stem and len(in_stem) < len(opt_labels)
        add("question.no_answer_leak_in_stem", "question", not leak, in_stem, "answer_leak")

    failed = [c for c in checks if not c["passed"]]
    task["validation"] = {"checks": checks, "n_checks": len(checks), "n_failed": len(failed)}
    if failed:
        task["validation_status"] = "rejected"
        task["rejection_stage"] = "validation"
        task["rejection_reasons"] = sorted({c["reason"] for c in failed})
    else:
        task["validation_status"] = "passed"
    return task
