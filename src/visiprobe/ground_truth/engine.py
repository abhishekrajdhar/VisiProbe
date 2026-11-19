"""Deterministic ground-truth engine.

Everything here is computed from the scene representation (exact geometry) and
from the reference renderer's pixel buffers. No model, no heuristics from the
generator, no 2D bounding-box shortcuts:

  * spatial     -> camera transform + Euclidean distances
  * physical    -> face-height + footprint-overlap contact analysis of the prisms
  * geometric   -> exact convex-polygon distances between obstacle footprints
  * occlusion   -> per-pixel comparison of amodal silhouettes, depth and the instance mask
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .. import geometry as geo
from ..scene import CLASS_NAMES, GENERATOR_VERSION, Scene, SceneObject

FLOOR = "floor"


# --------------------------------------------------------------------------
# Physical relationships (analytic)
# --------------------------------------------------------------------------
def physical_relations(scene: Scene, contact_tol: float = 0.004, min_overlap: float = 0.02) -> Dict[str, Any]:
    objs = [o for o in scene.objects if o.collides]
    support: List[Dict[str, Any]] = []
    contacts: List[Dict[str, Any]] = []
    penetrations: List[Dict[str, Any]] = []
    parts = {o.uid: [(o.part_footprint(p), o.part_z(p)) for p in o.parts] for o in objs}

    for a in objs:
        base_parts = [(fp, z) for fp, z in parts[a.uid] if abs(z[0] - a.bottom) < 1e-6]
        base_area = sum(abs(geo.polygon_area(fp)) for fp, _ in base_parts)
        if abs(a.bottom) <= contact_tol:
            support.append({"child": a.uid, "parent": FLOOR, "overlap_area": round(base_area, 5)})
        elif a.bottom < -contact_tol:
            penetrations.append({"a": a.uid, "b": FLOOR, "depth": round(-a.bottom, 4)})
        for b in objs:
            if b.uid == a.uid:
                continue
            area = 0.0
            for fpa, za in base_parts:
                for fpb, zb in parts[b.uid]:
                    if abs(za[0] - zb[1]) <= contact_tol:
                        area += geo.convex_overlap_area(fpa, fpb)
            if area >= max(1e-4, min_overlap * base_area):
                support.append({"child": a.uid, "parent": b.uid, "overlap_area": round(area, 5)})

    supported = {(s["child"], s["parent"]) for s in support}
    for i, a in enumerate(objs):
        for b in objs[i + 1:]:
            if (a.uid, b.uid) in supported or (b.uid, a.uid) in supported:
                contacts.append({"a": a.uid, "b": b.uid, "kind": "vertical"})
                # a supported pair may still interpenetrate elsewhere: fall through to the check below
            lateral = False
            for fpa, za in parts[a.uid]:
                for fpb, zb in parts[b.uid]:
                    zov = geo.interval_overlap(za[0], za[1], zb[0], zb[1])
                    if zov <= 1e-6:
                        continue
                    sep = geo.sat_separation(fpa, fpb)
                    if sep < -contact_tol and zov > contact_tol:
                        penetrations.append({"a": a.uid, "b": b.uid, "depth": round(min(-sep, zov), 4)})
                    elif zov > 0.01 and sep <= contact_tol and geo.polygon_distance(fpa, fpb)[0] <= contact_tol:
                        lateral = True
            if lateral and not ((a.uid, b.uid) in supported or (b.uid, a.uid) in supported):
                contacts.append({"a": a.uid, "b": b.uid, "kind": "lateral"})

    children: Dict[str, List[str]] = {}
    parents: Dict[str, List[str]] = {o.uid: [] for o in objs}
    for s in support:
        parents[s["child"]].append(s["parent"])
        if s["parent"] != FLOOR:
            children.setdefault(s["parent"], []).append(s["child"])

    def above(uid: str, seen=None) -> List[str]:
        seen = seen if seen is not None else []
        for c in sorted(children.get(uid, [])):
            if c not in seen:
                seen.append(c)
                above(c, seen)
        return seen

    return {
        "support": support,
        "parents": parents,
        "children": {k: sorted(v) for k, v in children.items()},
        "on_floor": sorted(o.uid for o in objs if FLOOR in parents[o.uid]),
        "stack_above": {o.uid: above(o.uid) for o in objs},
        "contacts": contacts,
        "penetrations": penetrations,
        "unsupported": sorted(o.uid for o in objs if not parents[o.uid]),
    }


def object_distance_3d(a: SceneObject, b: SceneObject) -> float:
    """Exact surface-to-surface distance (min over part pairs; parts are vertical prisms)."""
    best = math.inf
    for pa in a.parts:
        for pb in b.parts:
            best = min(best, geo.prism_distance(a.part_footprint(pa), a.part_z(pa), b.part_footprint(pb), b.part_z(pb)))
    return best


# --------------------------------------------------------------------------
# Geometric relationships: clearances between floor-standing obstacles
# --------------------------------------------------------------------------
def clearance_relations(scene: Scene, corridor_pad: float = 0.45, max_gap: float = 4.0) -> List[Dict[str, Any]]:
    obstacles = [o for o in scene.objects if o.collides and o.bottom < 0.02]
    fps = {o.uid: o.footprint() for o in obstacles}
    gaps = []
    for i, a in enumerate(obstacles):
        for b in obstacles[i + 1:]:
            d, pa, pb = geo.polygon_distance(fps[a.uid], fps[b.uid])
            if pa is None or d > max_gap:
                continue
            blockers = [c.uid for c in obstacles if c.uid not in (a.uid, b.uid)
                        and geo.segment_hits_polygon(pa, pb, fps[c.uid], corridor_pad)]
            gaps.append({"a": a.uid, "b": b.uid, "gap": round(float(d), 4),
                         "closest_a": [round(float(v), 4) for v in pa], "closest_b": [round(float(v), 4) for v in pb],
                         "corridor_free": not blockers, "blockers": blockers})
    return gaps


# --------------------------------------------------------------------------
# Spatial relationships
# --------------------------------------------------------------------------
def spatial_relations(scene: Scene) -> Dict[str, Any]:
    cam = scene.camera
    out = {}
    pos = np.asarray(cam.position, float)
    for o in scene.objects:
        c = np.asarray(o.center, float)
        pc = cam.world_to_cam(c[None, :])[0]
        out[o.uid] = {"camera_xyz": [round(float(v), 4) for v in pc],
                      "distance_to_camera": round(float(np.linalg.norm(c - pos)), 4)}
    return out


def floor_distance(a: SceneObject, b: SceneObject) -> Tuple[float, float]:
    """(centre-to-centre, surface-to-surface) distances measured on the floor plane."""
    centre = float(np.hypot(a.center[0] - b.center[0], a.center[1] - b.center[1]))
    surface = float(geo.polygon_distance(a.footprint(), b.footprint())[0])
    return centre, surface


# --------------------------------------------------------------------------
# Occlusion (pixel evidence)
# --------------------------------------------------------------------------
def occlusion_relations(scene: Scene, mask: np.ndarray, amodal: Dict[str, Any]) -> Dict[str, Any]:
    ids = scene.instance_ids()
    out: Dict[str, Any] = {}
    uids = [o.uid for o in scene.objects]
    for uid in uids:
        am = amodal[uid]
        x0, y0, x1, y1 = am.bbox
        n_am = int(am.mask.sum()) if am.mask.size else 0
        vis_mask = (mask[y0:y1, x0:x1] == ids[uid]) if n_am else np.zeros((0, 0), bool)
        n_vis = int(vis_mask.sum())
        rec: Dict[str, Any] = {
            "pixels_amodal": n_am, "pixels_visible": n_vis,
            "visibility": round(n_vis / n_am, 4) if n_am else 0.0,
            "in_frame_fraction": round(float(am.in_frame_fraction), 4),
            "behind_camera": bool(am.behind_camera),
            "bbox_amodal": [int(x0), int(y0), int(x1), int(y1)] if n_am else None,
            "bbox_visible": None, "mask_centroid": None, "median_depth": None, "occluded_by": {},
            "base_visibility": None,
        }
        rec["effective_visibility"] = round(rec["visibility"] * rec["in_frame_fraction"], 4)
        if n_vis:
            ys, xs = np.nonzero(vis_mask)
            rec["bbox_visible"] = [int(x0 + xs.min()), int(y0 + ys.min()), int(x0 + xs.max()) + 1, int(y0 + ys.max()) + 1]
            rec["mask_centroid"] = [round(float(x0 + xs.mean()), 2), round(float(y0 + ys.mean()), 2)]
            rec["median_depth"] = round(float(np.median(am.depth[vis_mask])), 4)
        if n_am:
            # how much of the object's lowest silhouette band (where it meets its support) is visible
            rows = np.nonzero(am.mask.any(axis=1))[0]
            band = max(2, int(math.ceil(0.22 * (rows.max() - rows.min() + 1))))
            low = np.zeros_like(am.mask)
            low[rows.max() - band + 1: rows.max() + 1] = am.mask[rows.max() - band + 1: rows.max() + 1]
            n_low = int(low.sum())
            rec["base_visibility"] = round(float((low & vis_mask).sum() / n_low), 4) if n_low else 0.0
        out[uid] = rec

    # pairwise: pixels of A's silhouette where B's surface is nearer to the camera
    for a in uids:
        am_a = amodal[a]
        if not am_a.mask.size:
            continue
        ax0, ay0, ax1, ay1 = am_a.bbox
        for b in uids:
            if a == b or not amodal[b].mask.size:
                continue
            am_b = amodal[b]
            bx0, by0, bx1, by1 = am_b.bbox
            ix0, iy0, ix1, iy1 = max(ax0, bx0), max(ay0, by0), min(ax1, bx1), min(ay1, by1)
            if ix1 <= ix0 or iy1 <= iy0:
                continue
            sa = (slice(iy0 - ay0, iy1 - ay0), slice(ix0 - ax0, ix1 - ax0))
            sb = (slice(iy0 - by0, iy1 - by0), slice(ix0 - bx0, ix1 - bx0))
            hidden = am_a.mask[sa] & am_b.mask[sb] & (am_b.depth[sb] < am_a.depth[sa])
            n = int(hidden.sum())
            if n:
                out[a]["occluded_by"][b] = n
    return out


# --------------------------------------------------------------------------
# Annotation record for one rendered view
# --------------------------------------------------------------------------
def build_annotations(scene: Scene, render, cfg: Optional[dict] = None, physics: Optional[dict] = None,
                      paths: Optional[dict] = None) -> Dict[str, Any]:
    cfg = cfg or {}
    gt = cfg.get("ground_truth", {})
    phys = physical_relations(scene, gt.get("contact_tol", 0.004), gt.get("support_min_overlap", 0.02))
    gaps = clearance_relations(scene, gt.get("corridor_pad", 0.45))
    spatial = spatial_relations(scene)
    occ = occlusion_relations(scene, render.mask, render.amodal)
    ids = scene.instance_ids()
    cam = scene.camera
    fx, fy, cx, cy = cam.intrinsics()
    objects = []
    for o in scene.objects:
        rec = {
            "uid": o.uid, "label": o.label, "cls": o.cls, "class_name": CLASS_NAMES.get(o.cls, o.cls),
            "role": o.role, "shape": o.shape, "color_name": o.color_name, "instance_id": ids[o.uid],
            "center": [round(float(v), 4) for v in o.center], "size": [round(float(v), 4) for v in o.size],
            "yaw": round(float(o.yaw), 5), "bottom_z": round(float(o.bottom), 4), "top_z": round(float(o.top), 4),
            "footprint": [[round(float(v), 4) for v in p] for p in o.footprint()] if o.shape == "box" else None,
            "collides": o.collides,
        }
        rec.update(spatial[o.uid])
        rec.update(occ[o.uid])
        tag = render.labels.get(o.uid)
        rec["label_tag"] = tag if tag else {"placed": False}
        rec["tag_cover"] = round(float(render.tag_cover.get(o.uid, 0.0)), 4)
        objects.append(rec)
    return {
        "scene_id": scene.scene_id, "base_scene_id": scene.base_scene_id, "view": scene.view,
        "variant": scene.variant, "seed": scene.seed, "difficulty": scene.difficulty,
        "generator_version": GENERATOR_VERSION,
        "image": {"width": cam.width, "height": cam.height, **(paths or {})},
        "camera": {"position": list(cam.position), "target": list(cam.target), "fov_y_deg": cam.fov_y_deg,
                   "fx": fx, "fy": fy, "cx": cx, "cy": cy, "rotation_world_to_cam": cam.rotation().tolist(),
                   "depth_convention": "camera-space z in metres (0 = no surface)"},
        "room": scene.room, "light": scene.light,
        "instance_ids": ids,
        "objects": objects,
        "relations": {
            "support": phys["support"], "on_floor": phys["on_floor"], "contacts": phys["contacts"],
            "stack_above": phys["stack_above"], "children": phys["children"], "parents": phys["parents"],
            "gaps": gaps,
            "occlusion": [{"occluded": a, "occluder": b, "pixels": n,
                           "fraction_of_occluded": round(n / max(occ[a]["pixels_amodal"], 1), 4)}
                          for a in occ for b, n in sorted(occ[a]["occluded_by"].items())],
            "camera_order": sorted((o.uid for o in scene.objects), key=lambda u: spatial[u]["distance_to_camera"]),
        },
        "scene_checks": {"penetrations": phys["penetrations"], "unsupported": phys["unsupported"]},
        "physics": physics or {"backend": "not_run"},
        "render": {"backend": render.backend, **{k: v for k, v in render.backend_info.items()}},
        "meta": {k: v for k, v in scene.meta.items() if k != "cameras"},
    }
