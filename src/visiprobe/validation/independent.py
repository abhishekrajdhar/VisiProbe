"""Independent re-computation of reference answers.

IMPORTANT: this module must not import `visiprobe.ground_truth.engine` or
`visiprobe.geometry` (a unit test enforces it). Every function here derives the
answer a second time through a *different route* than the ground-truth engine:

  spatial    -> back-projected point clouds from the stored depth map + instance mask
  occlusion  -> Monte-Carlo ray casting against analytic primitives (no rasteriser)
  physical   -> the Bullet collision solver (contacts, removal test) or, without
                PyBullet, point-to-solid distance sampling
  geometric  -> dense boundary sampling of true circles/rectangles (+ Bullet closest points)

Inputs are the stored annotation record and pixel buffers, i.e. exactly what
ships in the dataset, so anyone can re-run these checks without the generator.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

FLOOR_ID = 1


# --------------------------------------------------------------------------
# camera helpers built from the annotation record only
# --------------------------------------------------------------------------
def _cam(ann):
    c = ann["camera"]
    return (np.asarray(c["rotation_world_to_cam"], float), np.asarray(c["position"], float),
            c["fx"], c["fy"], c["cx"], c["cy"])


def project(ann, pts: np.ndarray) -> np.ndarray:
    rot, pos, fx, fy, cx, cy = _cam(ann)
    pc = (np.asarray(pts, float) - pos) @ rot.T
    z = np.where(np.abs(pc[:, 2]) < 1e-9, 1e-9, pc[:, 2])
    return np.stack([fx * pc[:, 0] / z + cx, fy * pc[:, 1] / z + cy, pc[:, 2]], axis=1)


def backproject(ann, mask: np.ndarray, depth: np.ndarray, iid: int, max_points: int = 1500) -> np.ndarray:
    """World-space points of the visible surface of one instance."""
    rot, pos, fx, fy, cx, cy = _cam(ann)
    vs, us = np.nonzero(mask == iid)
    if len(us) == 0:
        return np.zeros((0, 3))
    if len(us) > max_points:
        sel = np.linspace(0, len(us) - 1, max_points).astype(int)
        us, vs = us[sel], vs[sel]
    z = depth[vs, us].astype(float)
    pc = np.stack([(us + 0.5 - cx) / fx * z, (vs + 0.5 - cy) / fy * z, z], axis=1)
    return pc @ rot + pos


def cloud_floor_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Smallest floor-plane distance between two point clouds."""
    if len(a) == 0 or len(b) == 0:
        return math.inf
    d = a[:, None, :2] - b[None, :, :2]
    return float(np.sqrt((d ** 2).sum(-1)).min())


# --------------------------------------------------------------------------
# primitives rebuilt from annotation fields (true circles, not polygons)
# --------------------------------------------------------------------------
def _parts(ann_obj, scene_obj) -> List[dict]:
    out = []
    c, s = math.cos(scene_obj.yaw), math.sin(scene_obj.yaw)
    for p in scene_obj.parts:
        ox, oy, oz = p.offset
        centre = np.array([scene_obj.center[0] + c * ox - s * oy, scene_obj.center[1] + s * ox + c * oy,
                           scene_obj.center[2] + oz])
        out.append({"shape": p.shape, "c": centre, "half": np.asarray(p.size, float) / 2.0, "yaw": scene_obj.yaw})
    return out


def _to_local(part, pts):
    d = pts - part["c"]
    c, s = math.cos(part["yaw"]), math.sin(part["yaw"])
    return np.stack([c * d[:, 0] + s * d[:, 1], -s * d[:, 0] + c * d[:, 1], d[:, 2]], axis=1)


def point_solid_distance(part, pts: np.ndarray) -> np.ndarray:
    """Distance from points to a solid box / cylinder (0 inside)."""
    loc = _to_local(part, pts)
    h = part["half"]
    if part["shape"] == "cyl":
        dr = np.maximum(np.hypot(loc[:, 0], loc[:, 1]) - h[0], 0.0)
        dz = np.maximum(np.abs(loc[:, 2]) - h[2], 0.0)
        return np.hypot(dr, dz)
    q = np.maximum(np.abs(loc) - h, 0.0)
    return np.linalg.norm(q, axis=1)


def surface_samples(part, step: float = 0.03, rng: Optional[np.random.Generator] = None, n: Optional[int] = None):
    """Points + outward normals on a part's surface.

    Deterministic grid when `n` is None, otherwise `n` area-uniform random samples.
    """
    h = part["half"]
    c, s = math.cos(part["yaw"]), math.sin(part["yaw"])
    rot = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    pts, nrm, area = [], [], []
    if part["shape"] == "cyl":
        r, hz = h[0], h[2]
        faces = [("side", 2 * math.pi * r * 2 * hz), ("top", math.pi * r * r), ("bot", math.pi * r * r)]
        total = sum(a for _, a in faces)
        for name, a in faces:
            k = max(4, int(round(n * a / total))) if n else None
            if name == "side":
                if n:
                    th, zz = rng.uniform(0, 2 * math.pi, k), rng.uniform(-hz, hz, k)
                else:
                    th, zz = np.meshgrid(np.arange(0, 2 * math.pi, max(step / r, 0.05)),
                                         np.linspace(-hz, hz, max(2, int(2 * hz / step) + 1)))
                    th, zz = th.ravel(), zz.ravel()
                pts.append(np.stack([r * np.cos(th), r * np.sin(th), zz], 1))
                nrm.append(np.stack([np.cos(th), np.sin(th), np.zeros_like(th)], 1))
            else:
                sign = 1.0 if name == "top" else -1.0
                if n:
                    rr, th = r * np.sqrt(rng.uniform(0, 1, k)), rng.uniform(0, 2 * math.pi, k)
                else:
                    g = np.arange(-r, r + 1e-9, step)
                    xx, yy = np.meshgrid(g, g)
                    keep = xx ** 2 + yy ** 2 <= r * r
                    rr, th = np.hypot(xx[keep], yy[keep]), np.arctan2(yy[keep], xx[keep])
                pts.append(np.stack([rr * np.cos(th), rr * np.sin(th), np.full_like(rr, sign * hz)], 1))
                nrm.append(np.tile([0, 0, sign], (len(rr), 1)))
            area.append(np.full(len(pts[-1]), a / len(pts[-1])))
    else:
        dims = [(0, 1, 2), (1, 2, 0), (0, 2, 1)]   # (u axis, v axis, normal axis)
        total = sum(8 * h[u] * h[v] for u, v, _ in dims)
        for u, v, w in dims:
            a = 4 * h[u] * h[v]
            for sign in (1.0, -1.0):
                if n:
                    k = max(4, int(round(n * a / total)))
                    uu, vv = rng.uniform(-h[u], h[u], k), rng.uniform(-h[v], h[v], k)
                else:
                    gu = np.linspace(-h[u], h[u], max(2, int(2 * h[u] / step) + 1))
                    gv_ = np.linspace(-h[v], h[v], max(2, int(2 * h[v] / step) + 1))
                    uu, vv = [m.ravel() for m in np.meshgrid(gu, gv_)]
                p = np.zeros((len(uu), 3)); p[:, u], p[:, v], p[:, w] = uu, vv, sign * h[w]
                nn = np.zeros((len(uu), 3)); nn[:, w] = sign
                pts.append(p); nrm.append(nn); area.append(np.full(len(uu), a / len(uu)))
    pts, nrm, area = np.concatenate(pts), np.concatenate(nrm), np.concatenate(area)
    return pts @ rot.T + part["c"], nrm @ rot.T, area


def ray_hits(part, origin: np.ndarray, targets: np.ndarray) -> np.ndarray:
    """Parameter t in (0, 1) of the first hit of each segment origin->target with a part (inf if none)."""
    o = _to_local(part, origin[None, :])[0]
    d = _to_local(part, targets) - o
    h = part["half"]
    n = len(targets)
    with np.errstate(divide="ignore", invalid="ignore"):
        if part["shape"] == "cyl":
            a = d[:, 0] ** 2 + d[:, 1] ** 2
            b = 2 * (o[0] * d[:, 0] + o[1] * d[:, 1])
            c = o[0] ** 2 + o[1] ** 2 - h[0] ** 2
            disc = b * b - 4 * a * c
            sq = np.sqrt(np.maximum(disc, 0))
            t0 = np.where(a > 1e-14, (-b - sq) / (2 * a), -np.inf)
            t1 = np.where(a > 1e-14, (-b + sq) / (2 * a), np.inf)
            tz0, tz1 = (-h[2] - o[2]) / d[:, 2], (h[2] - o[2]) / d[:, 2]
            tzn, tzf = np.minimum(tz0, tz1), np.maximum(tz0, tz1)
            flat = np.abs(d[:, 2]) < 1e-14
            tzn = np.where(flat, np.where(abs(o[2]) <= h[2], -np.inf, np.inf), tzn)
            tzf = np.where(flat, np.where(abs(o[2]) <= h[2], np.inf, -np.inf), tzf)
            tn, tf = np.maximum(t0, tzn), np.minimum(t1, tzf)
            ok = (disc >= 0) & (tn <= tf) & (tf > 1e-9)
        else:
            t1 = (-h - o) / d
            t2 = (h - o) / d
            lo, hi = np.minimum(t1, t2), np.maximum(t1, t2)
            par = np.abs(d) < 1e-14
            inside = np.abs(o) <= h
            lo = np.where(par, np.where(inside, -np.inf, np.inf), lo)
            hi = np.where(par, np.where(inside, np.inf, -np.inf), hi)
            tn, tf = lo.max(axis=1), hi.min(axis=1)
            ok = (tn <= tf) & (tf > 1e-9)
    t = np.where(ok, np.maximum(tn, 0.0), np.inf)
    return t.reshape(n)


def ray_visibility(scene, ann, target_uid: str, n: int = 500, seed: int = 0) -> Dict[str, Any]:
    """Monte-Carlo estimate of how much of `target_uid`'s silhouette is visible.

    Samples points on the target's surface, keeps those facing the camera, inside
    the frame and not hidden by the target itself, and tests the camera->point
    segment against every other object's primitives. Samples are weighted by
    projected area (cos(theta) / distance^2) so the estimate is comparable with a
    pixel ratio.
    """
    rng = np.random.default_rng([seed, 991])
    objs = {o.uid: o for o in scene.objects}
    parts = {u: _parts(None, o) for u, o in objs.items()}
    cam_pos = np.asarray(ann["camera"]["position"], float)
    width, height = ann["image"]["width"], ann["image"]["height"]
    pts, nrm, area = [], [], []
    tparts = parts[target_uid]
    tot_area = []
    for p in tparts:
        h = p["half"]
        tot_area.append(2 * math.pi * h[0] * 2 * h[2] + 2 * math.pi * h[0] ** 2 if p["shape"] == "cyl"
                        else 8 * (h[0] * h[1] + h[1] * h[2] + h[0] * h[2]))
    for p, a in zip(tparts, tot_area):
        q, nn, ar = surface_samples(p, rng=rng, n=max(40, int(n * 2.2 * a / sum(tot_area))))
        pts.append(q); nrm.append(nn); area.append(ar)
    pts, nrm, area = np.concatenate(pts), np.concatenate(nrm), np.concatenate(area)
    view = cam_pos - pts
    dist = np.linalg.norm(view, axis=1)
    cos = np.einsum("ij,ij->i", nrm, view) / dist
    uvz = project(ann, pts)
    keep = (cos > 1e-3) & (uvz[:, 2] > 0.05) & (uvz[:, 0] >= 0) & (uvz[:, 0] < width) & (uvz[:, 1] >= 0) & (uvz[:, 1] < height)
    pts, w = pts[keep], (area * cos / dist ** 2)[keep]
    if len(pts) == 0:
        return {"visibility": 0.0, "samples": 0, "blockers": {}, "visible_uv": np.zeros((0, 2))}
    eps = 2e-3
    self_block = np.zeros(len(pts), bool)
    for p in tparts:
        self_block |= ray_hits(p, cam_pos, pts) < 1.0 - eps
    pts, w = pts[~self_block], w[~self_block]
    if len(pts) == 0 or w.sum() <= 0:
        return {"visibility": 0.0, "samples": 0, "blockers": {}, "visible_uv": np.zeros((0, 2))}
    blocked_any = np.zeros(len(pts), bool)
    blockers: Dict[str, float] = {}
    for uid, plist in parts.items():
        if uid == target_uid:
            continue
        hit = np.zeros(len(pts), bool)
        for p in plist:
            hit |= ray_hits(p, cam_pos, pts) < 1.0 - eps
        if hit.any():
            blockers[uid] = float(w[hit].sum() / w.sum())
            blocked_any |= hit
    seen = project(ann, pts[~blocked_any])[:, :2]
    if len(seen) > 250:
        seen = seen[np.linspace(0, len(seen) - 1, 250).astype(int)]
    return {"visibility": float(w[~blocked_any].sum() / w.sum()), "samples": int(len(pts)), "blockers": blockers,
            "visible_uv": seen}


def image_geometry_consistency(scene, ann, mask: np.ndarray, depth: np.ndarray, uid: str, ray: Dict[str, Any],
                               tol: float = 0.05) -> Dict[str, Any]:
    """Does the stored image evidence depict the object where the scene description says it is?

    (a) pixels of the object's mask, back-projected with the depth map, must lie on the object's solid;
    (b) surface points that ray casting says are visible must project onto pixels carrying the object's id.
    A stale image, a wrong camera or a swapped depth map fails one or both.
    """
    obj = next(o for o in scene.objects if o.uid == uid)
    iid = next(o["instance_id"] for o in ann["objects"] if o["uid"] == uid)
    parts = _parts(None, obj)
    pts = backproject(ann, mask, depth, iid, 400)
    on_solid = None
    if len(pts):
        d = np.full(len(pts), np.inf)
        for part in parts:
            d = np.minimum(d, point_solid_distance(part, pts))
        on_solid = float((d <= tol).mean())
    on_mask = None
    uv = ray.get("visible_uv")
    if uv is not None and len(uv):
        h, w = mask.shape
        hits = 0
        for u, v in uv:
            iu, iv = int(math.floor(u)), int(math.floor(v))
            window = mask[max(iv - 1, 0):min(iv + 2, h), max(iu - 1, 0):min(iu + 2, w)]
            hits += bool((window == iid).any())
        on_mask = hits / len(uv)
    return {"mask_pixels_on_solid": on_solid, "visible_points_on_mask": on_mask}


# --------------------------------------------------------------------------
# physical relationships without Bullet: point-to-solid sampling
# --------------------------------------------------------------------------
def sampled_contact(scene, a_uid: str, b_uid: str, tol: float = 0.008) -> Dict[str, Any]:
    """Minimum distance from surface samples of A to the solid B (and vice versa)."""
    objs = {o.uid: o for o in scene.objects}
    pa, pb = _parts(None, objs[a_uid]), _parts(None, objs[b_uid])
    best, vertical, upper = math.inf, None, None
    for src, dst, src_obj, dst_obj in ((pa, pb, objs[a_uid], objs[b_uid]), (pb, pa, objs[b_uid], objs[a_uid])):
        for p in src:
            pts, nrm, _ = surface_samples(p, step=0.03)
            d = np.full(len(pts), np.inf)
            for q in dst:
                d = np.minimum(d, point_solid_distance(q, pts))
            k = int(np.argmin(d))
            if d[k] < best:
                best = float(d[k])
                vertical = abs(float(nrm[k][2])) > 0.9
                upper = src_obj.uid if nrm[k][2] < 0 else dst_obj.uid
    touching = best <= tol
    return {"distance": best, "touching": touching, "vertical": bool(vertical) if touching else None,
            "upper": upper if touching and vertical else None}


def sampled_support(scene, child_uid: str, tol: float = 0.008) -> List[str]:
    """Everything `child_uid` rests on, by sampling its lowest face."""
    objs = {o.uid: o for o in scene.objects}
    child = objs[child_uid]
    out = []
    if abs(child.center[2] - child.size[2] / 2.0) <= tol:
        out.append("floor")
    for uid, o in objs.items():
        if uid == child_uid or not o.collides:
            continue
        if o.center[2] - o.size[2] / 2.0 > child.center[2]:
            continue
        r = sampled_contact(scene, child_uid, uid, tol)
        if r["touching"] and r["vertical"] and r["upper"] == child_uid:
            out.append(uid)
    return sorted(out)


# --------------------------------------------------------------------------
# geometric: boundary sampling of the true shapes
# --------------------------------------------------------------------------
def boundary_points(ann_obj: Dict[str, Any], step: float = 0.004) -> np.ndarray:
    cx, cy = ann_obj["center"][0], ann_obj["center"][1]
    sx, sy = ann_obj["size"][0], ann_obj["size"][1]
    if ann_obj["shape"] == "cyl":
        r = sx / 2.0
        th = np.arange(0, 2 * math.pi, step / r)
        return np.stack([cx + r * np.cos(th), cy + r * np.sin(th)], axis=1)
    c, s = math.cos(ann_obj["yaw"]), math.sin(ann_obj["yaw"])
    hx, hy = sx / 2.0, sy / 2.0
    corners = np.array([[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]])
    pts = []
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        k = max(2, int(np.linalg.norm(b - a) / step))
        t = np.linspace(0, 1, k, endpoint=False)[:, None]
        pts.append(a + t * (b - a))
    loc = np.concatenate(pts)
    return np.stack([cx + c * loc[:, 0] - s * loc[:, 1], cy + s * loc[:, 0] + c * loc[:, 1]], axis=1)


def sampled_gap(a_obj: Dict[str, Any], b_obj: Dict[str, Any], step: float = 0.004):
    pa, pb = boundary_points(a_obj, step), boundary_points(b_obj, step)
    best, arg = math.inf, (0, 0)
    for i in range(0, len(pa), 512):
        d = np.sqrt(((pa[i:i + 512, None, :] - pb[None, :, :]) ** 2).sum(-1))
        k = int(np.argmin(d))
        if d.flat[k] < best:
            best = float(d.flat[k])
            arg = (i + k // len(pb), k % len(pb))
    return best, pa[arg[0]], pb[arg[1]]


def gap_floor_visibility(ann, mask: np.ndarray, pa: np.ndarray, pb: np.ndarray, n: int = 21) -> float:
    """Share of the floor segment across a gap that is actually visible as floor in the image."""
    t = np.linspace(0.08, 0.92, n)[:, None]
    seg = np.concatenate([pa[None, :] + t * (pb - pa)[None, :], np.full((n, 1), 0.0)], axis=1)
    uvz = project(ann, seg)
    h, w = mask.shape
    ok = 0
    for u, v, z in uvz:
        iu, iv = int(math.floor(u)), int(math.floor(v))
        if z > 0.05 and 0 <= iu < w and 0 <= iv < h and mask[iv, iu] == FLOOR_ID:
            ok += 1
    return ok / n


def masks_adjacent(mask: np.ndarray, iid_a: int, iid_b: int, reach: int = 3) -> bool:
    """Do two instances share a visible boundary (their contact interface is in view)?"""
    import cv2
    ma = (mask == iid_a).astype(np.uint8)
    mb = mask == iid_b
    if not ma.any() or not mb.any():
        return False
    kernel = np.ones((2 * reach + 1, 2 * reach + 1), np.uint8)
    return bool((cv2.dilate(ma, kernel) > 0)[mb].any())
