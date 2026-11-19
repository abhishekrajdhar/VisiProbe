"""Procedural warehouse scene generator.

A base scene is assembled from *motifs* (single items, stacks, loaded pallets,
flush pairs, near-miss pairs, passages, shelf racks) that deliberately create the
relationships the benchmark asks about. Everything is driven by one seeded
`numpy.random.Generator`, so a (seed, difficulty, config) triple always yields
the same scene, byte for byte.

The generator records *hints* in `obj.gen`, but the ground-truth engine never
reads them: relationships are re-derived from geometry.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .. import geometry as geo
from .. import scene as S
from ..scene import Camera, Scene, SceneObject

PALETTE = {
    "red": (0.80, 0.13, 0.11), "blue": (0.11, 0.29, 0.78), "green": (0.12, 0.56, 0.24),
    "yellow": (0.94, 0.80, 0.10), "purple": (0.50, 0.21, 0.68), "white": (0.90, 0.90, 0.87),
}
LABEL_LETTERS = "ABCDEFGHJKLMNPRSTUVWXYZ"   # no I, O, Q
ROBOT_WIDTH = 0.62


class _Ctx:
    """Mutable generation state for one scene."""

    def __init__(self, rng: np.random.Generator, prof: dict, cfg: dict):
        self.rng, self.prof, self.cfg = rng, prof, cfg
        self.n = 0
        self.similar = rng.random() < prof["similar_prob"]
        self.sim_size = [float(rng.uniform(0.45, 0.6)), float(rng.uniform(0.45, 0.6)), float(rng.uniform(0.35, 0.5))]
        self.sim_card = self.cardboard(force=True)
        self.sim_color = str(rng.choice(list(PALETTE)))

    def uid(self) -> str:
        u = f"obj_{self.n:03d}"
        self.n += 1
        return u

    def cardboard(self, force: bool = False) -> Tuple[float, float, float]:
        if not force and self.similar:
            return self.sim_card
        j = self.rng.uniform(-0.07, 0.07, 3)
        base = np.array([0.74, 0.58, 0.40]) * (1.0 + self.rng.uniform(-0.12, 0.12))
        return tuple(float(v) for v in np.clip(base + j * [1.0, 0.8, 0.6], 0.2, 0.95))

    def color(self) -> str:
        return self.sim_color if self.similar else str(self.rng.choice(list(PALETTE)))

    # ---- items in a motif-local frame --------------------------------------
    def box(self, x, y, z, size=None, yaw=0.0) -> SceneObject:
        r = self.rng
        if size is None:
            size = self.sim_size if self.similar else [r.uniform(0.40, 0.75), r.uniform(0.40, 0.70), r.uniform(0.30, 0.60)]
        return S.make_box(self.uid(), x, y, z, [float(s) for s in size], yaw, self.cardboard())

    def crate(self, x, y, z, yaw=0.0, size=None) -> SceneObject:
        if size is None:
            size = [0.60, 0.40, 0.32] if self.rng.random() < 0.6 else [0.52, 0.52, 0.40]
        name = self.color()
        return S.make_crate(self.uid(), x, y, z, size, yaw, PALETTE[name], name)

    def barrel(self, x, y, z) -> SceneObject:
        name = self.color()
        return S.make_barrel(self.uid(), x, y, z, 0.58, 0.88, PALETTE[name], name)

    def item(self, x, y, z, kinds=("box", "box", "crate", "barrel")) -> SceneObject:
        k = str(self.rng.choice(list(kinds)))
        return self.box(x, y, z) if k == "box" else self.crate(x, y, z) if k == "crate" else self.barrel(x, y, z)


def _on_top(ctx: _Ctx, parent: SceneObject, kind: str = "box") -> Optional[SceneObject]:
    """A smaller item resting fully on top of `parent` (same yaw, centre of mass well inside)."""
    r = ctx.rng
    if parent.shape == "cyl":
        side = float(r.uniform(0.28, 0.36))
        size = [side, side, float(r.uniform(0.22, 0.36))]
        child = ctx.box(parent.center[0], parent.center[1], parent.top, size)
    else:
        px, py = parent.size[0], parent.size[1]
        sx = float(min(px - 0.04, max(0.30, px * r.uniform(0.6, 0.95))))
        sy = float(min(py - 0.04, max(0.28, py * r.uniform(0.6, 0.95))))
        if sx > px - 0.03 or sy > py - 0.03:
            return None
        ox = float(r.uniform(-1, 1) * (px - sx) / 2 * 0.8)
        oy = float(r.uniform(-1, 1) * (py - sy) / 2 * 0.8)
        size = [sx, sy, float(r.uniform(0.25, 0.5))]
        crate_dims = next((d for d in ([0.60, 0.40, 0.32], [0.52, 0.52, 0.40])
                           if px >= d[0] + 0.06 and py >= d[1] + 0.06), None)
        if kind == "crate" and crate_dims is not None:
            ox = float(r.uniform(-1, 1) * (px - crate_dims[0]) / 2 * 0.8)
            oy = float(r.uniform(-1, 1) * (py - crate_dims[1]) / 2 * 0.8)
            child = ctx.crate(parent.center[0] + ox, parent.center[1] + oy, parent.top, size=crate_dims)
        else:
            child = ctx.box(parent.center[0] + ox, parent.center[1] + oy, parent.top, size)
    child.gen["parent"] = parent.uid
    return child


# --------------------------------------------------------------------------
# Motifs: each returns objects laid out around the local origin with yaw 0.
# --------------------------------------------------------------------------
def m_single(ctx: _Ctx) -> List[SceneObject]:
    return [ctx.item(0, 0, 0)]


def m_stack(ctx: _Ctx, height: int = 2) -> List[SceneObject]:
    r = ctx.rng
    if r.random() < 0.25:
        base = ctx.barrel(0, 0, 0)
    else:
        base = ctx.box(0, 0, 0, [r.uniform(0.6, 0.85), r.uniform(0.55, 0.8), r.uniform(0.35, 0.6)])
    objs = [base]
    for _ in range(height - 1):
        child = _on_top(ctx, objs[-1], "crate" if r.random() < 0.25 else "box")
        if child is None or objs[-1].shape == "cyl" and len(objs) > 1:
            break
        objs.append(child)
        if child.cls == "crate" or child.size[0] < 0.36:
            break
    return objs


def m_pallet(ctx: _Ctx) -> List[SceneObject]:
    r = ctx.rng
    pallet = S.make_pallet(ctx.uid(), 0, 0, 0, 0.0)
    objs = [pallet]
    n = int(r.integers(1, 4))
    widths = [float(r.uniform(0.30, 0.42)) if n == 3 else float(r.uniform(0.40, 0.55)) for _ in range(n)]
    flush = r.random() < 0.5
    gaps = [0.0 if flush else float(r.uniform(0.10, 0.16)) for _ in range(n - 1)]
    total = sum(widths) + sum(gaps)
    if total > 1.16:
        widths, gaps, n = widths[:2], gaps[:1], 2
        total = sum(widths) + sum(gaps)
    x = -total / 2
    loaded = []
    for i, wdt in enumerate(widths):
        depth = float(r.uniform(0.45, 0.85))
        b = ctx.box(x + wdt / 2, float(r.uniform(-1, 1) * (1.0 - depth) / 2 * 0.7), pallet.top,
                    [wdt, depth, float(r.uniform(0.3, 0.55))])
        b.gen["parent"] = pallet.uid
        loaded.append(b)
        x += wdt + (gaps[i] if i < len(gaps) else 0.0)
    objs += loaded
    if r.random() < 0.4:
        top = _on_top(ctx, loaded[int(r.integers(len(loaded)))])
        if top is not None:
            objs.append(top)
    return objs


def m_flush_pair(ctx: _Ctx) -> List[SceneObject]:
    r = ctx.rng
    a = ctx.box(0, 0, 0)
    b = ctx.box(0, 0, 0)
    a.center[0] = -a.size[0] / 2
    b.center[0] = b.size[0] / 2
    b.center[1] = float(r.uniform(-0.12, 0.12))
    a.gen["touching"] = b.uid
    return [a, b]


def m_near_pair(ctx: _Ctx) -> List[SceneObject]:
    r = ctx.rng
    a, b = ctx.item(0, 0, 0), ctx.item(0, 0, 0)
    gap = float(r.uniform(0.25, 0.5))
    a.center[0] = -gap / 2 - a.size[0] / 2
    b.center[0] = gap / 2 + b.size[0] / 2
    b.center[1] = float(r.uniform(-0.15, 0.15))
    return [a, b]


def m_passage(ctx: _Ctx) -> List[SceneObject]:
    """Two obstacles separated by a controlled gap (narrow / feasible / wide)."""
    r = ctx.rng
    need = ROBOT_WIDTH + 2 * ctx.cfg["ground_truth"]["robot_clearance"]
    kind = r.choice(["narrow", "feasible", "wide"], p=[0.4, 0.4, 0.2])
    gap = {"narrow": r.uniform(0.38, need * 0.80), "feasible": r.uniform(need * 1.25, need * 1.9),
           "wide": r.uniform(2.0, 2.6)}[str(kind)]
    left = m_stack(ctx, 2) if r.random() < 0.35 else [ctx.item(0, 0, 0)]
    right = m_stack(ctx, 2) if r.random() < 0.35 else [ctx.item(0, 0, 0)]
    for group, sign in ((left, -1), (right, 1)):
        base = group[0]
        shift = sign * (gap / 2 + base.size[0] / 2) - base.center[0]
        dy = float(r.uniform(-0.2, 0.2)) if sign > 0 else 0.0
        for o in group:
            o.center[0] += shift
            o.center[1] += dy
    left[0].gen["passage"] = {"with": right[0].uid, "gap": float(gap)}
    return left + right


def m_rack(ctx: _Ctx) -> List[SceneObject]:
    r = ctx.rng
    shelf = S.make_shelf(ctx.uid(), 0, 0, 0.0)
    objs = [shelf]
    width, depth = shelf.size[0], shelf.size[1]
    for top in S.SHELF_BOARD_TOPS[:2] if r.random() < 0.6 else S.SHELF_BOARD_TOPS:
        if r.random() < 0.3:
            continue
        n = int(r.integers(1, 3))
        usable = width - 2 * 0.08 - 0.12
        slots = np.linspace(-usable / 2, usable / 2, n * 2 + 1)[1::2]
        for sx in slots:
            w = float(r.uniform(0.36, min(0.62, usable / n - 0.16)))
            d = float(r.uniform(0.38, depth - 0.12))
            b = ctx.box(float(sx + r.uniform(-0.05, 0.05)), 0.0, top, [w, d, float(r.uniform(0.28, 0.5))])
            b.gen["parent"] = shelf.uid
            objs.append(b)
    return objs


def m_bollards(ctx: _Ctx) -> List[SceneObject]:
    gap = float(ctx.rng.uniform(1.0, 1.6))
    return [S.make_bollard(ctx.uid(), -gap / 2 - 0.09, 0), S.make_bollard(ctx.uid(), gap / 2 + 0.09, 0)]


MOTIFS = {"single": m_single, "stack2": lambda c: m_stack(c, 2), "stack3": lambda c: m_stack(c, 3),
          "pallet": m_pallet, "flush_pair": m_flush_pair, "near_pair": m_near_pair, "passage": m_passage,
          "rack": m_rack, "bollards": m_bollards}

MOTIF_WEIGHTS = {
    "easy": {"single": 3, "stack2": 2, "pallet": 1.5, "flush_pair": 1, "near_pair": 1},
    "medium": {"single": 3, "stack2": 2, "stack3": 1, "pallet": 2, "flush_pair": 1.2, "near_pair": 1.2, "bollards": 0.5},
    "hard": {"single": 3, "stack2": 2, "stack3": 1.5, "pallet": 2.5, "flush_pair": 1.5, "near_pair": 1.5, "bollards": 0.6},
}


# --------------------------------------------------------------------------
# Placement
# --------------------------------------------------------------------------
def _transform(objs: List[SceneObject], x: float, y: float, yaw: float) -> None:
    c, s = math.cos(yaw), math.sin(yaw)
    for o in objs:
        ox, oy = o.center[0], o.center[1]
        o.center[0] = float(x + c * ox - s * oy)
        o.center[1] = float(y + s * ox + c * oy)
        o.yaw = float(o.yaw + yaw)


def _floor_polys(objs: List[SceneObject]) -> List[np.ndarray]:
    return [o.footprint() for o in objs if o.bottom < 0.02 and o.collides]


def _fits(polys: List[np.ndarray], placed: List[np.ndarray], min_gap: float, arena) -> bool:
    cx, cy, hx, hy = arena
    for p in polys:
        if (np.abs(p[:, 0] - cx) > hx).any() or (np.abs(p[:, 1] - cy) > hy).any():
            return False
        for q in placed:
            if geo.sat_separation(p, q) < min_gap and geo.polygon_distance(p, q)[0] < min_gap:
                return False
    return True


def _place(ctx: _Ctx, objs: List[SceneObject], placed: List[np.ndarray], arena, min_gap: float,
           yaw_jitter: float, tries: int = 80) -> bool:
    r = ctx.rng
    cx, cy, hx, hy = arena
    snapshot = [(list(o.center), o.yaw) for o in objs]
    for _ in range(tries):
        for o, (c, yw) in zip(objs, snapshot):
            o.center, o.yaw = list(c), yw
        if yaw_jitter >= 179:
            yaw = float(r.uniform(-math.pi, math.pi))
        else:
            yaw = float(r.choice([0.0, math.pi / 2, math.pi, -math.pi / 2]) + math.radians(r.uniform(-yaw_jitter, yaw_jitter)))
        _transform(objs, float(r.uniform(cx - hx, cx + hx)), float(r.uniform(cy - hy, cy + hy)), yaw)
        polys = _floor_polys(objs)
        if _fits(polys, placed, min_gap, arena):
            placed.extend(polys)
            return True
    for o, (c, yw) in zip(objs, snapshot):
        o.center, o.yaw = list(c), yw
    return False


def _camera(ctx: _Ctx, arena, az_range, height_range, radius_range, cfg, objects, low: bool = False) -> Camera:
    r = ctx.rng
    room = cfg["room"]
    cx, cy = arena[0], arena[1]
    rc = cfg["render"]
    polys = _floor_polys(objects)
    cam = None
    for _ in range(60):
        az = math.radians(r.uniform(*az_range))
        rad = float(r.uniform(*radius_range))
        hgt = float(r.uniform(1.25, 1.7)) if low else float(r.uniform(*height_range))
        pos = [cx + rad * math.sin(az), cy - rad * math.cos(az), hgt]
        if not (room["x_min"] + 0.8 < pos[0] < room["x_max"] - 0.8 and room["y_min"] + 0.8 < pos[1] < room["y_max"] - 0.8):
            continue
        pt = np.array(pos[:2])
        if any(geo.polygon_distance(np.array([pt, pt + [1e-3, 0], pt + [0, 1e-3]]), q)[0] < 1.6 for q in polys):
            continue
        tgt = [cx + float(r.uniform(-0.4, 0.4)), cy + float(r.uniform(-0.4, 0.4)), 0.45 if not low else 0.6]
        cam = Camera(pos, tgt, float(r.uniform(48.0, 56.0)), int(rc["width"]), int(rc["height"]))
        break
    if cam is None:
        cam = Camera([cx, cy - radius_range[1], height_range[1]], [cx, cy, 0.45], 54.0, int(rc["width"]), int(rc["height"]))
    return cam


def _add_occluders(ctx: _Ctx, objects: List[SceneObject], placed: List[np.ndarray], cam: Camera, arena, count: int):
    """Camera-aware items that partially hide an existing floor object from view 0."""
    r = ctx.rng
    cam_xy = np.array(cam.position[:2])
    targets = [o for o in objects if o.bottom < 0.02 and o.role in ("item", "robot", "structure")]
    r.shuffle(targets)
    added = 0
    for tgt in targets:
        if added >= count:
            break
        t_xy = np.array(tgt.center[:2])
        d = cam_xy - t_xy
        dist = float(np.linalg.norm(d))
        d /= dist
        perp = np.array([-d[1], d[0]])
        for _ in range(12):
            occ = ctx.item(0, 0, 0) if r.random() < 0.6 else None
            group = [occ] if occ is not None else m_stack(ctx, 2)
            base = group[0]
            reach = max(tgt.size[0], tgt.size[1]) / 2 + max(base.size[0], base.size[1]) / 2
            pos = t_xy + d * float(reach + r.uniform(0.25, 0.75)) + perp * float(r.uniform(-0.4, 0.4))
            snapshot = [(list(o.center), o.yaw) for o in group]
            _transform(group, float(pos[0]), float(pos[1]), float(r.uniform(-math.pi, math.pi)))
            polys = _floor_polys(group)
            if _fits(polys, placed, 0.15, arena):
                for o in group:
                    o.gen["occluder_of"] = tgt.uid
                objects.extend(group)
                placed.extend(polys)
                added += 1
                break
            ctx.n -= len(group)   # discard: reuse the uids so numbering stays dense
            del snapshot
    return added


def _labels(rng: np.random.Generator, n: int) -> List[str]:
    out, seen = [], set()
    while len(out) < n:
        lab = f"{LABEL_LETTERS[int(rng.integers(len(LABEL_LETTERS)))]}{int(rng.integers(1, 100)):02d}"
        if lab not in seen:
            seen.add(lab)
            out.append(lab)
    return out


def generate_base_scene(seed: int, difficulty: str, cfg: dict, base_id: Optional[str] = None,
                        attempt: int = 0) -> Scene:
    """Deterministically build one base scene (camera = view 0, other views in meta['cameras'])."""
    rng = np.random.default_rng([int(seed), int(attempt), 7919])
    prof = cfg["difficulty"][difficulty]
    ctx = _Ctx(rng, prof, cfg)
    room = {k: cfg["room"][k] for k in ("x_min", "x_max", "y_min", "y_max", "wall_height")}
    acx, acy = cfg["room"]["arena_center"]
    arena = (acx, acy, prof["arena_half"][0], prof["arena_half"][1])
    min_gap = 0.30
    objects: List[SceneObject] = []
    placed: List[np.ndarray] = []

    # 1. the robot
    rname = str(rng.choice(list(PALETTE)))
    robot = S.make_robot(ctx.uid(), 0, 0, 0.0, PALETTE[rname], rname)
    _place(ctx, [robot], placed, arena, min_gap, 180.0)
    objects.append(robot)

    # 2. one guaranteed passage, an optional rack, then weighted motifs up to the item budget
    budget = int(rng.integers(prof["items"][0], prof["items"][1] + 1))
    plan = ["passage"]
    if rng.random() < prof["rack_prob"]:
        plan.append("rack")
    names = list(MOTIF_WEIGHTS[difficulty])
    probs = np.array([MOTIF_WEIGHTS[difficulty][n] for n in names], float)
    probs /= probs.sum()
    n_items = 0
    guard = 0
    while n_items < budget and guard < 60:
        guard += 1
        name = plan.pop(0) if plan else str(rng.choice(names, p=probs))
        start_n = ctx.n
        group = MOTIFS[name](ctx)
        if n_items + len(group) > budget + 2 or not _place(ctx, group, placed, arena, min_gap, prof["yaw_jitter_deg"]):
            ctx.n = start_n
            continue
        for o in group:
            o.gen["motif"] = name
        objects.extend(group)
        n_items += sum(1 for o in group if o.role == "item")

    # 3. cameras (view 0 first: occluders are placed relative to it)
    cams: List[Camera] = []
    sign = 1.0 if rng.random() < 0.5 else -1.0
    n_views = int(cfg["dataset"]["camera_views"])
    for k in range(n_views):
        lo, hi = prof["view_azimuth"][k % len(prof["view_azimuth"])]
        az = (lo, hi) if k == 0 else tuple(sorted((sign * lo, sign * hi)))
        low = bool(prof["low_view"]) and k == n_views - 1 and n_views > 1
        cams.append(_camera(ctx, arena, az, prof["cam_height"], prof["cam_radius"], cfg, objects, low))

    # 4. camera-aware occluders
    n_occ = int(rng.integers(prof["occluders"][0], prof["occluders"][1] + 1))
    if n_occ:
        _add_occluders(ctx, objects, placed, cams[0], arena, n_occ)

    # 5. entrance on the back wall
    ex = float(rng.uniform(-4.5, 4.5))
    objects.append(S.make_entrance(ctx.uid(), ex, room["y_max"]))

    # 6. randomized identifiers (independent of class, colour and position)
    labels = _labels(rng, len(objects) + 4)
    for o, lab in zip(objects, labels):
        o.label = lab
    phantom = labels[len(objects):]

    # 7. lighting and appearance, independent of the layout
    az = rng.uniform(0, 2 * math.pi)
    el = math.radians(rng.uniform(48, 74))
    light = {"direction": [math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)],
             "ambient": float(rng.uniform(0.30, 0.44)), "intensity": float(rng.uniform(0.80, 1.05)),
             "color": [1.0, float(rng.uniform(0.95, 1.0)), float(rng.uniform(0.88, 1.0))],
             "exposure": float(rng.uniform(0.92, 1.08))}
    g = float(rng.uniform(0.50, 0.62))
    appearance = {"floor_color": [g, g, g - float(rng.uniform(0.0, 0.03))],
                  "wall_color": [float(rng.uniform(0.68, 0.80))] * 3,
                  "ceiling_color": [0.20, 0.21, 0.23],
                  "aisle_lines_x": [-5.2, 5.2] if rng.random() < 0.6 else [],
                  "texture_seed": int(rng.integers(1, 2 ** 30))}
    base_id = base_id or f"s{seed}"
    return Scene(scene_id=f"{base_id}_v0", base_scene_id=base_id, seed=int(seed), difficulty=difficulty, room=room,
                 objects=objects, camera=cams[0], light=light, appearance=appearance, view="v0", variant="camera",
                 meta={"cameras": [c.__dict__.copy() for c in cams], "phantom_labels": phantom,
                       "arena": list(arena), "attempt": int(attempt), "similar_objects": bool(ctx.similar),
                       "item_budget": budget})


def make_views(base: Scene) -> List[Scene]:
    """One scene per camera of the base scene (identical objects, different viewpoint)."""
    views = []
    for k, cam in enumerate(base.meta["cameras"]):
        sc = base.clone()
        sc.camera = Camera(**cam)
        sc.view = f"v{k}"
        sc.scene_id = f"{base.base_scene_id}_v{k}"
        views.append(sc)
    return views


def make_ablation(view: Scene, target_uid: str, tag: str, lateral: float = 0.0,
                  width_scale: float = 1.0) -> Optional[Scene]:
    """Insert a partition screen between the camera and `target_uid`.

    `lateral` shifts the screen sideways (in units of its own width) so that only
    part of the target is hidden; 0 hides it completely. Returns None when the
    screen cannot be placed without touching another object.
    """
    tgt = view.get(target_uid)
    cam = view.camera
    cam_xy, t_xy = np.array(cam.position[:2]), np.array(tgt.center[:2])
    d = cam_xy - t_xy
    dist = float(np.linalg.norm(d))
    d /= dist
    perp = np.array([-d[1], d[0]])
    corners = tgt.corners()[:, :2] - t_xy
    r_along = float(np.abs(corners @ d).max())
    r_lat = float(np.abs(corners @ perp).max())
    # hide everything stacked on the target's column too? no: only the target itself.
    others = [o.footprint() for o in view.objects if o.collides and o.bottom < 0.02]
    hc, top = cam.position[2], tgt.top
    for s in (r_along + 0.30, r_along + 0.5, r_along + 0.75, r_along + 1.0, r_along + 1.4):
        if dist - s < 1.3:
            continue
        need_h = hc - (hc - top) * (dist - s) / (dist + r_along) if hc > top else top + 0.3
        height = float(min(2.7, max(0.5, need_h + 0.18)))
        if need_h + 0.05 > 2.7:
            continue
        width = float((2 * r_lat * (dist - s) / max(dist - r_along, 0.5) + 0.35) * width_scale)
        pos = t_xy + d * s + perp * (lateral * width)
        yaw = math.atan2(perp[1], perp[0])
        screen = S.make_divider("obj_tmp", float(pos[0]), float(pos[1]), yaw, width, height)
        fp = screen.footprint()
        if all(geo.sat_separation(fp, q) > 0.05 for q in others):
            sc = view.clone()
            screen.uid = f"obj_{len(sc.objects):03d}"
            used = {o.label for o in sc.objects}
            screen.label = next(l for l in sc.meta["phantom_labels"][::-1] if l not in used)
            sc.meta["phantom_labels"] = [l for l in sc.meta["phantom_labels"] if l != screen.label]
            screen.gen["ablation_target"] = target_uid
            sc.objects.append(screen)
            sc.variant = "ablation"
            sc.view = tag
            sc.scene_id = f"{view.base_scene_id}_{tag}"
            sc.meta["ablation"] = {"target": target_uid, "lateral": float(lateral), "screen": screen.uid,
                                   "base_view": view.view}
            return sc
    return None
