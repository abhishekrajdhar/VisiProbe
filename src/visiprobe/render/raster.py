"""Deterministic NumPy z-buffer renderer.

This is VisiProbe's reference renderer. One code path produces
  * the RGB image the models see,
  * the instance segmentation mask,
  * the depth map (camera-space z, metres),
  * per-object *amodal* masks (the object's silhouette with every other object removed),
so the pixel evidence used by the ground-truth engine is consistent with the
image by construction. It needs only NumPy and runs on CPU; Blender is optional
(see blender_backend.py) and is cross-checked against these masks.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from .. import geometry as geo
from ..scene import (FIRST_OBJECT_ID, ID_BACKGROUND, ID_CEILING, ID_FLOOR, ID_WALL, Camera, Scene)

MATERIALS = ["plain", "floor", "wall", "ceiling", "cardboard", "plastic", "drum", "pallet", "rack_post",
             "rack_board", "robot_body", "robot_deck", "beacon", "screen", "door", "bollard"]
MAT = {m: i for i, m in enumerate(MATERIALS)}

# face codes
F_PX, F_NX, F_PY, F_NY, F_PZ, F_NZ, F_SIDE = 0, 1, 2, 3, 4, 5, 6
NEAR = 0.05


# --------------------------------------------------------------------------
# Mesh construction
# --------------------------------------------------------------------------
@dataclass
class Mesh:
    tris: np.ndarray          # (T, 3, 3) world
    normals: np.ndarray       # (T, 3)
    inst: np.ndarray          # (T,) instance id
    part: np.ndarray          # (T,) index into part tables
    face: np.ndarray          # (T,) face code
    part_center: np.ndarray   # (P, 3)
    part_yaw: np.ndarray      # (P,)
    part_size: np.ndarray     # (P, 3)
    part_color: np.ndarray    # (P, 3)
    part_mat: np.ndarray      # (P,)
    part_seed: np.ndarray     # (P,) per-object appearance seed
    obj_slices: Dict[str, Tuple[int, int]] = field(default_factory=dict)  # uid -> triangle range


_BOX_FACES = [  # (corner sign triples in CCW order seen from outside, normal, code)
    ([(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)], (1, 0, 0), F_PX),
    ([(-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)], (-1, 0, 0), F_NX),
    ([(-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)], (0, 1, 0), F_PY),
    ([(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)], (0, -1, 0), F_NY),
    ([(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], (0, 0, 1), F_PZ),
    ([(-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1)], (0, 0, -1), F_NZ),
]


def box_mesh(center, size, yaw):
    h = np.asarray(size, float) / 2.0
    rot = geo.rot_z(yaw)
    tris, normals, faces = [], [], []
    for corners, n, code in _BOX_FACES:
        pts = np.array(corners, float) * h @ rot.T + np.asarray(center, float)
        nw = rot @ np.array(n, float)
        tris += [pts[[0, 1, 2]], pts[[0, 2, 3]]]
        normals += [nw, nw]
        faces += [code, code]
    return np.array(tris), np.array(normals), np.array(faces)


def cyl_mesh(center, size, yaw, n=geo.CYL_SEGMENTS):
    r, hz = size[0] / 2.0, size[2] / 2.0
    c = np.asarray(center, float)
    ang = yaw + np.arange(n + 1) * (2.0 * math.pi / n)
    ring = np.stack([r * np.cos(ang), r * np.sin(ang)], axis=1)
    tris, normals, faces = [], [], []
    for i in range(n):
        a, b = ring[i], ring[i + 1]
        p0 = c + [a[0], a[1], -hz]
        p1 = c + [b[0], b[1], -hz]
        p2 = c + [b[0], b[1], hz]
        p3 = c + [a[0], a[1], hz]
        mid = (a + b) / 2.0
        nrm = np.array([mid[0], mid[1], 0.0]) / (np.linalg.norm(mid) + 1e-12)
        tris += [np.array([p0, p1, p2]), np.array([p0, p2, p3])]
        normals += [nrm, nrm]
        faces += [F_SIDE, F_SIDE]
        top_c, bot_c = c + [0, 0, hz], c + [0, 0, -hz]
        tris += [np.array([top_c, p3, p2]), np.array([bot_c, p1, p0])]
        normals += [np.array([0, 0, 1.0]), np.array([0, 0, -1.0])]
        faces += [F_PZ, F_NZ]
    return np.array(tris), np.array(normals), np.array(faces)


def _quad(p0, p1, p2, p3, normal):
    return np.array([[p0, p1, p2], [p0, p2, p3]], float), np.array([normal, normal], float)


def build_mesh(scene: Scene, include_room: bool = True) -> Mesh:
    tris, normals, inst, part, face = [], [], [], [], []
    pc, py, ps, pcol, pmat, pseed = [], [], [], [], [], []

    def add_part(center, yaw, size, color, mat, seed):
        pc.append(center); py.append(yaw); ps.append(size); pcol.append(color); pmat.append(MAT.get(mat, 0))
        pseed.append(seed)
        return len(pc) - 1

    def add(t, n, f, iid, pidx):
        tris.append(t); normals.append(n); face.append(np.asarray(f))
        inst.append(np.full(len(t), iid)); part.append(np.full(len(t), pidx))

    room = scene.room
    app = scene.appearance
    if include_room:
        x0, x1, y0, y1, hw = room["x_min"], room["x_max"], room["y_min"], room["y_max"], room["wall_height"]
        pidx = add_part([0, 0, 0], 0.0, [x1 - x0, y1 - y0, 0], app.get("floor_color", [0.56, 0.56, 0.54]), "floor", 0)
        t, n = _quad([x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0], [0, 0, 1])
        add(t, n, [F_PZ, F_PZ], ID_FLOOR, pidx)
        wall_col = app.get("wall_color", [0.74, 0.75, 0.77])
        walls = [
            ([x0, y1, 0], [x1, y1, 0], [x1, y1, hw], [x0, y1, hw], [0, -1, 0]),   # back
            ([x1, y0, 0], [x0, y0, 0], [x0, y0, hw], [x1, y0, hw], [0, 1, 0]),    # front
            ([x0, y0, 0], [x0, y1, 0], [x0, y1, hw], [x0, y0, hw], [1, 0, 0]),    # left
            ([x1, y1, 0], [x1, y0, 0], [x1, y0, hw], [x1, y1, hw], [-1, 0, 0]),   # right
        ]
        for k, (a, b, c, d, nrm) in enumerate(walls):
            pidx = add_part([0, 0, 0], 0.0, [1, 1, hw], wall_col, "wall", k)
            t, n = _quad(a, b, c, d, nrm)
            add(t, n, [F_SIDE, F_SIDE], ID_WALL, pidx)
        pidx = add_part([0, 0, hw], 0.0, [1, 1, 1], app.get("ceiling_color", [0.20, 0.21, 0.23]), "ceiling", 0)
        t, n = _quad([x0, y0, hw], [x0, y1, hw], [x1, y1, hw], [x1, y0, hw], [0, 0, -1])
        add(t, n, [F_NZ, F_NZ], ID_CEILING, pidx)

    obj_slices: Dict[str, Tuple[int, int]] = {}
    count = sum(len(t) for t in tris)
    for i, obj in enumerate(scene.objects):
        iid = FIRST_OBJECT_ID + i
        start = count
        for p in obj.parts:
            c, yaw = obj.part_world(p)
            pidx = add_part(list(c), yaw, p.size, p.color, p.material, i + 1)
            t, n, f = (cyl_mesh if p.shape == "cyl" else box_mesh)(c, p.size, yaw)
            add(t, n, f, iid, pidx)
            count += len(t)
        obj_slices[obj.uid] = (start, count)

    return Mesh(np.concatenate(tris), np.concatenate(normals), np.concatenate(inst).astype(np.int32),
                np.concatenate(part).astype(np.int32), np.concatenate(face).astype(np.int8),
                np.array(pc, float), np.array(py, float), np.array(ps, float), np.array(pcol, float),
                np.array(pmat, np.int32), np.array(pseed, np.int32), obj_slices)


# --------------------------------------------------------------------------
# Projection + rasterisation
# --------------------------------------------------------------------------
def project_tris(tris: np.ndarray, normals: np.ndarray, cam: Camera, scale: float = 1.0):
    """Backface-cull, near-clip and project. Returns (pixel tris (K,3,3), source index (K,))."""
    rot = cam.rotation()
    pos = np.asarray(cam.position, float)
    fx, fy, cx, cy = (v * scale for v in cam.intrinsics())
    front = np.einsum("ij,ij->i", normals, tris[:, 0, :] - pos) < 0
    idx = np.nonzero(front)[0]
    pc = (tris[idx] - pos) @ rot.T
    z = pc[:, :, 2]
    all_in = (z >= NEAR).all(axis=1)
    any_in = (z >= NEAR).any(axis=1)
    out, src = [pc[all_in]], [idx[all_in]]
    for k in np.nonzero(any_in & ~all_in)[0]:
        tri = pc[k]
        pts = []
        for i in range(3):
            a, b = tri[i], tri[(i + 1) % 3]
            ia, ib = a[2] >= NEAR, b[2] >= NEAR
            if ia:
                pts.append(a)
            if ia != ib:
                t = (NEAR - a[2]) / (b[2] - a[2])
                pts.append(a + t * (b - a))
        if len(pts) == 3:
            out.append(np.array([pts])); src.append(np.array([idx[k]]))
        elif len(pts) == 4:
            out.append(np.array([[pts[0], pts[1], pts[2]], [pts[0], pts[2], pts[3]]]))
            src.append(np.array([idx[k], idx[k]]))
    pc = np.concatenate(out)
    src = np.concatenate(src)
    px = np.empty_like(pc)
    px[:, :, 0] = fx * pc[:, :, 0] / pc[:, :, 2] + cx
    px[:, :, 1] = fy * pc[:, :, 1] / pc[:, :, 2] + cy
    px[:, :, 2] = pc[:, :, 2]
    return px, src


def rasterize(px: np.ndarray, src: np.ndarray, zbuf: np.ndarray, tbuf: np.ndarray,
              persp: bool = True, origin: Tuple[int, int] = (0, 0)) -> None:
    """Z-buffer triangles into (zbuf, tbuf) in place, sampling at pixel centres.

    `origin` is the pixel coordinate of buffer element [0, 0] (for sub-rectangle buffers).
    """
    h, w = zbuf.shape
    ox, oy = origin
    xs, ys = px[:, :, 0], px[:, :, 1]
    x0 = np.clip(np.ceil(xs.min(axis=1) - 0.5) - ox, 0, w).astype(np.int64)
    x1 = np.clip(np.floor(xs.max(axis=1) - 0.5) + 1 - ox, 0, w).astype(np.int64)
    y0 = np.clip(np.ceil(ys.min(axis=1) - 0.5) - oy, 0, h).astype(np.int64)
    y1 = np.clip(np.floor(ys.max(axis=1) - 0.5) + 1 - oy, 0, h).astype(np.int64)
    area = (xs[:, 1] - xs[:, 0]) * (ys[:, 2] - ys[:, 0]) - (xs[:, 2] - xs[:, 0]) * (ys[:, 1] - ys[:, 0])
    ok = (x1 > x0) & (y1 > y0) & (np.abs(area) > 1e-10)
    with np.errstate(divide="ignore", invalid="ignore"):
        for k in np.nonzero(ok)[0]:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = px[k]
            xx = np.arange(x0[k], x1[k]) + (ox + 0.5)
            yy = (np.arange(y0[k], y1[k]) + (oy + 0.5))[:, None]
            inv = 1.0 / area[k]
            w0 = ((bx - xx) * (cy - yy) - (cx - xx) * (by - yy)) * inv
            w1 = ((cx - xx) * (ay - yy) - (ax - xx) * (cy - yy)) * inv
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9)
            if persp:
                zz = 1.0 / (w0 / az + w1 / bz + w2 / cz)
            else:
                zz = w0 * az + w1 * bz + w2 * cz
            sub = zbuf[y0[k]:y1[k], x0[k]:x1[k]]
            m = inside & (zz < sub)
            if m.any():
                sub[m] = zz[m]
                tbuf[y0[k]:y1[k], x0[k]:x1[k]][m] = src[k]


# --------------------------------------------------------------------------
# Ground-truth buffers: instance mask, depth, amodal masks
# --------------------------------------------------------------------------
@dataclass
class Amodal:
    bbox: Tuple[int, int, int, int]      # x0, y0, x1, y1 (exclusive), clipped to the image
    mask: np.ndarray                     # bool (h, w): silhouette with all other objects removed
    depth: np.ndarray                    # float32 (h, w): inf outside the silhouette
    behind_camera: bool = False          # some vertex is behind the near plane
    in_frame_fraction: float = 1.0       # share of the unclipped silhouette that lies inside the frame


@dataclass
class GTBuffers:
    mask: np.ndarray                     # uint8 instance ids
    depth: np.ndarray                    # float32 camera z, 0 where nothing was hit
    amodal: Dict[str, Amodal]


def render_gt_buffers(scene: Scene, mesh: Optional[Mesh] = None, pad_factor: float = 0.5) -> GTBuffers:
    mesh = mesh or build_mesh(scene)
    cam = scene.camera
    w, h = cam.width, cam.height
    zbuf = np.full((h, w), np.inf)
    tbuf = np.full((h, w), -1, np.int64)
    first_obj = min((s for s, _ in mesh.obj_slices.values()), default=len(mesh.tris))
    px, src = project_tris(mesh.tris[:first_obj], mesh.normals[:first_obj], cam)
    rasterize(px, src, zbuf, tbuf)
    mask = np.where(tbuf >= 0, mesh.inst[np.clip(tbuf, 0, None)], ID_BACKGROUND).astype(np.uint8)

    amodal: Dict[str, Amodal] = {}
    pad = int(max(w, h) * pad_factor)
    for i, obj in enumerate(scene.objects):
        s, e = mesh.obj_slices[obj.uid]
        tr, nr = mesh.tris[s:e], mesh.normals[s:e]
        behind = bool((cam.world_to_cam(obj.corners())[:, 2] < NEAR).any())
        px, src = project_tris(tr, nr, cam)
        if len(px) == 0:
            amodal[obj.uid] = Amodal((0, 0, 0, 0), np.zeros((0, 0), bool), np.zeros((0, 0), np.float32), behind, 0.0)
            continue
        # padded canvas so the in-frame fraction of the silhouette is measurable
        bx0 = int(max(-pad, math.floor(px[:, :, 0].min())))
        bx1 = int(min(w + pad, math.ceil(px[:, :, 0].max()) + 1))
        by0 = int(max(-pad, math.floor(px[:, :, 1].min())))
        by1 = int(min(h + pad, math.ceil(px[:, :, 1].max()) + 1))
        if bx1 <= bx0 or by1 <= by0:
            amodal[obj.uid] = Amodal((0, 0, 0, 0), np.zeros((0, 0), bool), np.zeros((0, 0), np.float32), behind, 0.0)
            continue
        zo = np.full((by1 - by0, bx1 - bx0), np.inf)
        to = np.full(zo.shape, -1, np.int64)
        rasterize(px, src, zo, to, origin=(bx0, by0))
        full = np.isfinite(zo)
        total = int(full.sum())
        # crop to the image frame
        cx0, cy0, cx1, cy1 = max(bx0, 0), max(by0, 0), min(bx1, w), min(by1, h)
        if cx1 <= cx0 or cy1 <= cy0 or total == 0:
            amodal[obj.uid] = Amodal((0, 0, 0, 0), np.zeros((0, 0), bool), np.zeros((0, 0), np.float32), behind, 0.0)
            continue
        zc = zo[cy0 - by0:cy1 - by0, cx0 - bx0:cx1 - bx0]
        mc = np.isfinite(zc)
        inside = int(mc.sum())
        amodal[obj.uid] = Amodal((cx0, cy0, cx1, cy1), mc, zc.astype(np.float32), behind,
                                 inside / total if total else 0.0)
        # composite into the scene buffers
        sub = zbuf[cy0:cy1, cx0:cx1]
        win = mc & (zc < sub)
        sub[win] = zc[win]
        mask[cy0:cy1, cx0:cx1][win] = FIRST_OBJECT_ID + i

    depth = np.where(np.isfinite(zbuf), zbuf, 0.0).astype(np.float32)
    return GTBuffers(mask, depth, amodal)


# --------------------------------------------------------------------------
# Shading
# --------------------------------------------------------------------------
def _hash(ix, iy, iz, seed):
    salt = np.uint32((int(seed) * 3266489917) % (2 ** 32))
    h = (ix.astype(np.uint32) * np.uint32(374761393) + iy.astype(np.uint32) * np.uint32(668265263)
         + iz.astype(np.uint32) * np.uint32(2246822519) + salt)
    h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    h = h ^ (h >> np.uint32(16))
    return (h & np.uint32(0xFFFF)).astype(np.float32) / 65535.0


def value_noise(p: np.ndarray, freq: float, seed: int) -> np.ndarray:
    """Trilinear value noise in [0, 1] for points (N, 3)."""
    q = p * freq
    i = np.floor(q).astype(np.int64)
    f = (q - i).astype(np.float32)
    f = f * f * (3.0 - 2.0 * f)
    out = np.zeros(len(p), np.float32)
    for dx in (0, 1):
        wx = f[:, 0] if dx else 1.0 - f[:, 0]
        for dy in (0, 1):
            wy = f[:, 1] if dy else 1.0 - f[:, 1]
            for dz in (0, 1):
                wz = f[:, 2] if dz else 1.0 - f[:, 2]
                out += wx * wy * wz * _hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out


def _light_basis(direction: np.ndarray):
    fwd = -direction / np.linalg.norm(direction)
    up = np.array([0.0, 0.0, 1.0]) if abs(fwd[2]) < 0.95 else np.array([0.0, 1.0, 0.0])
    right = np.cross(fwd, up); right /= np.linalg.norm(right)
    down = np.cross(fwd, right)
    return right, down, fwd


def render_shadow_map(scene: Scene, mesh: Mesh, res: int):
    light_dir = np.asarray(scene.light["direction"], float)
    right, down, fwd = _light_basis(light_dir)
    first_obj = min((s for s, _ in mesh.obj_slices.values()), default=len(mesh.tris))
    tris, nrm = mesh.tris[first_obj:], mesh.normals[first_obj:]
    room = scene.room
    corners = np.array([[x, y, z] for x in (room["x_min"], room["x_max"]) for y in (room["y_min"], room["y_max"])
                        for z in (0.0, 3.0)])
    if len(tris):
        corners = np.concatenate([corners[:0], tris.reshape(-1, 3),
                                  np.array([[-6, -1, 0], [6, -1, 0], [6, 14, 0], [-6, 14, 0]], float)])
    u, v = corners @ right, corners @ down
    u0, u1, v0, v1 = u.min() - 0.5, u.max() + 0.5, v.min() - 0.5, v.max() + 0.5
    scale = res / max(u1 - u0, v1 - v0)
    zmap = np.full((res, res), np.inf)
    if len(tris):
        keep = (nrm @ fwd) < 0
        t = tris[keep]
        px = np.stack([(t @ right - u0) * scale, (t @ down - v0) * scale, t @ fwd], axis=2)
        rasterize(px, np.arange(len(px)), zmap, np.full((res, res), -1, np.int64), persp=False)
    return zmap, (right, down, fwd, u0, v0, scale)


def shade(scene: Scene, mesh: Mesh, zbuf: np.ndarray, tbuf: np.ndarray, scale: float,
          shadow: Optional[Tuple] = None) -> np.ndarray:
    """Deferred shading of an SS-resolution (zbuf, tbuf) into linear RGB float32 (H, W, 3)."""
    cam = scene.camera
    h, w = zbuf.shape
    app = scene.appearance
    seed = int(app.get("texture_seed", scene.seed))
    out = np.empty((h, w, 3), np.float32)
    # background (only seen when the camera looks past the room) - dark ceiling tone
    out[:] = np.asarray(app.get("ceiling_color", [0.2, 0.21, 0.23]), np.float32) ** 2.2
    valid = tbuf >= 0
    if not valid.any():
        return out
    vv, uu = np.nonzero(valid)
    t = tbuf[valid]
    z = zbuf[valid]
    fx, fy, cx, cy = (k * scale for k in cam.intrinsics())
    rot = cam.rotation()
    pc = np.stack([(uu + 0.5 - cx) / fx * z, (vv + 0.5 - cy) / fy * z, z], axis=1)
    pw = (pc @ rot + np.asarray(cam.position, float)).astype(np.float32)

    part = mesh.part[t]
    face = mesh.face[t]
    mat = mesh.part_mat[part]
    nrm = mesh.normals[t].astype(np.float32)
    d = pw - mesh.part_center[part].astype(np.float32)
    cyaw = np.cos(mesh.part_yaw[part]).astype(np.float32)
    syaw = np.sin(mesh.part_yaw[part]).astype(np.float32)
    lx = cyaw * d[:, 0] + syaw * d[:, 1]
    ly = -syaw * d[:, 0] + cyaw * d[:, 1]
    lz = d[:, 2]
    half = (mesh.part_size[part] / 2.0).astype(np.float32)
    hx, hy, hz = half[:, 0], half[:, 1], half[:, 2]
    albedo = mesh.part_color[part].astype(np.float32).copy()
    pseed = mesh.part_seed[part]

    # smooth normals on cylinder sides (but not on walls, which reuse F_SIDE)
    cyl = (face == F_SIDE) & (mat != MAT["wall"])
    if cyl.any():
        rr = np.sqrt(lx[cyl] ** 2 + ly[cyl] ** 2) + 1e-9
        nlx, nly = lx[cyl] / rr, ly[cyl] / rr
        nrm[cyl, 0] = cyaw[cyl] * nlx - syaw[cyl] * nly
        nrm[cyl, 1] = syaw[cyl] * nlx + cyaw[cyl] * nly
        nrm[cyl, 2] = 0.0

    # in-face coordinates: (a, b) span the face, (ha, hb) are its half extents
    side_x = (face == F_PX) | (face == F_NX)
    side_y = (face == F_PY) | (face == F_NY)
    topbot = (face == F_PZ) | (face == F_NZ)
    a = np.where(side_x, ly, lx)
    ha = np.where(side_x, hy, hx)
    b = np.where(topbot, ly, lz)
    hb = np.where(topbot, hy, hz)
    ang = np.arctan2(ly, lx)
    a = np.where(cyl, ang * hx, a)
    ha = np.where(cyl, np.float32(1e3), ha)
    edge = np.minimum(ha - np.abs(a), hb - np.abs(b))

    noise = value_noise(pw + pseed[:, None].astype(np.float32) * 7.31, 5.5, seed)
    shade_mul = np.ones(len(t), np.float32)

    # ---- floor ----
    m = mat == MAT["floor"]
    if m.any():
        p = pw[m]
        low = value_noise(p, 0.45, seed + 11)
        shade_mul[m] *= 0.86 + 0.16 * low + 0.10 * (noise[m] - 0.5)
        gx = np.abs((p[:, 0] + 0.5) % 1.0 - 0.5)
        gy = np.abs((p[:, 1] + 0.5) % 1.0 - 0.5)
        line = (gx < 0.014) | (gy < 0.014)
        sm = shade_mul[m]; sm[line] *= 0.62; shade_mul[m] = sm
        for ax in app.get("aisle_lines_x", []):
            paint = np.abs(p[:, 0] - ax) < 0.05
            al = albedo[m]; al[paint] = [0.93, 0.76, 0.12]; albedo[m] = al
    # ---- walls ----
    m = mat == MAT["wall"]
    if m.any():
        p = pw[m]
        tang = np.where(np.abs(nrm[m, 0]) > 0.5, p[:, 1], p[:, 0])
        sm = shade_mul[m]
        sm[p[:, 2] < 1.1] *= 0.80
        sm[np.abs(p[:, 2] - 1.1) < 0.03] *= 0.6
        sm[np.abs((tang + 1.25) % 2.5 - 1.25) < 0.02] *= 0.82
        shade_mul[m] = sm * (0.95 + 0.1 * noise[m])
    # ---- cardboard ----
    m = mat == MAT["cardboard"]
    if m.any():
        sm = shade_mul[m] * (0.90 + 0.20 * noise[m])
        tape = (np.abs(ly[m]) < 0.032) & ((face[m] == F_PZ) | (side_x[m] & (lz[m] > hz[m] - 0.14)))
        al = albedo[m]
        al[tape] = al[tape] * 0.45 + np.array([0.80, 0.70, 0.52], np.float32) * 0.55
        albedo[m] = al
        sm[edge[m] < 0.012] *= 0.80
        shade_mul[m] = sm
    # ---- plastic crate ----
    m = mat == MAT["plastic"]
    if m.any():
        sm = shade_mul[m] * (0.96 + 0.08 * noise[m])
        side = ~topbot[m]
        sm[side & (lz[m] > hz[m] - 0.05)] *= 0.72
        rib = side & (np.abs((a[m] + 10.0) % 0.16 - 0.08) < 0.011)
        sm[rib] *= 0.84
        inner = (face[m] == F_PZ) & (edge[m] > 0.035)
        sm[inner] *= 0.62
        shade_mul[m] = sm
    # ---- drum ----
    m = mat == MAT["drum"]
    if m.any():
        sm = shade_mul[m] * (0.95 + 0.10 * noise[m])
        rel = lz[m] / (hz[m] + 1e-9)
        band = cyl[m] & ((np.abs(rel - 0.33) < 0.035) | (np.abs(rel + 0.33) < 0.035))
        sm[band] *= 0.70
        rad = np.sqrt(lx[m] ** 2 + ly[m] ** 2) / (hx[m] + 1e-9)
        sm[(face[m] == F_PZ) & (rad > 0.84)] *= 0.72
        sm[(face[m] == F_PZ) & (rad < 0.84)] *= 0.88
        shade_mul[m] = sm
    # ---- pallet ----
    m = mat == MAT["pallet"]
    if m.any():
        sm = shade_mul[m] * (0.86 + 0.26 * noise[m])
        top = face[m] == F_PZ
        sm[top & (np.abs((ly[m] + 10.0) % 0.2 - 0.1) < 0.022)] *= 0.34
        side = ~topbot[m]
        hole = side & (np.abs(lz[m]) < 0.04) & (np.abs((a[m] + 10.0) % 0.42 - 0.21) < 0.13)
        sm[hole] *= 0.22
        shade_mul[m] = sm
    # ---- rack ----
    m = mat == MAT["rack_board"]
    if m.any():
        sm = shade_mul[m] * (0.92 + 0.14 * noise[m])
        top = face[m] == F_PZ
        al = albedo[m]; al[top] = [0.62, 0.50, 0.36]; albedo[m] = al
        shade_mul[m] = sm
    # ---- robot ----
    m = mat == MAT["robot_body"]
    if m.any():
        sm = shade_mul[m].copy()
        al = albedo[m]
        front = face[m] == F_PX
        lamp = front & (np.abs(np.abs(ly[m]) - hy[m] * 0.6) < 0.05) & (np.abs(lz[m]) < 0.045)
        al[lamp] = [0.98, 0.96, 0.80]
        bumper = (~topbot[m]) & (lz[m] < -hz[m] + 0.06)
        al[bumper] = [0.92, 0.72, 0.10]
        albedo[m] = al
        shade_mul[m] = sm
    m = mat == MAT["robot_deck"]
    if m.any():
        sm = shade_mul[m].copy()
        arrow = (face[m] == F_PZ) & (lx[m] > 0.0) & (np.abs(ly[m]) < (hx[m] - lx[m]) * 0.45)
        sm[arrow] *= 0.55
        shade_mul[m] = sm
    # ---- partition screen ----
    m = mat == MAT["screen"]
    if m.any():
        al = albedo[m]
        sm = shade_mul[m] * (0.97 + 0.06 * noise[m])
        frame = (~topbot[m]) & (edge[m] < 0.07)
        al[frame] = [0.93, 0.74, 0.10]
        grid = (~topbot[m]) & ~frame & ((np.abs((a[m] + 10.0) % 0.5 - 0.25) < 0.008))
        sm[grid] *= 0.86
        albedo[m] = al; shade_mul[m] = sm
    # ---- entrance door ----
    m = mat == MAT["door"]
    if m.any():
        al = albedo[m]
        sm = shade_mul[m].copy()
        frontf = face[m] == F_NY
        frame = frontf & ((ha[m] - np.abs(a[m]) < 0.20) | (hb[m] - b[m] < 0.20))
        stripe = ((a[m] + b[m] + 20.0) % 0.44) < 0.22
        al[frame & stripe] = [0.95, 0.78, 0.08]
        al[frame & ~stripe] = [0.07, 0.07, 0.07]
        inner = frontf & ~frame
        al[inner] = [0.16, 0.34, 0.30]
        sm[inner & (np.abs((b[m] + 10.0) % 0.22 - 0.11) < 0.012)] *= 0.62
        albedo[m] = al; shade_mul[m] = sm
    # ---- bollard ----
    m = mat == MAT["bollard"]
    if m.any():
        al = albedo[m]
        al[((lz[m] + 10.0) % 0.34) < 0.12] = [0.08, 0.08, 0.08]
        albedo[m] = al

    # ---- lighting ----
    ldir = np.asarray(scene.light["direction"], np.float32)
    ldir = ldir / np.linalg.norm(ldir)
    ndl = np.clip(nrm @ ldir, 0.0, 1.0)
    lit = np.ones(len(t), np.float32)
    if shadow is not None:
        zmap, (right, down, fwd, u0, v0, sscale) = shadow
        res = zmap.shape[0]
        su = (pw @ right.astype(np.float32) - u0) * sscale
        sv = (pw @ down.astype(np.float32) - v0) * sscale
        sd = pw @ fwd.astype(np.float32)
        bias = 0.035 + 0.06 * (1.0 - ndl)
        acc = np.zeros(len(t), np.float32)
        for du, dv in ((-0.6, -0.6), (0.6, -0.6), (-0.6, 0.6), (0.6, 0.6)):
            iu = np.clip((su + du).astype(np.int64), 0, res - 1)
            iv = np.clip((sv + dv).astype(np.int64), 0, res - 1)
            acc += (sd <= zmap[iv, iu] + bias)
        lit = acc / 4.0
    fill_dir = np.array([-ldir[0], -ldir[1], 0.45], np.float32)
    fill_dir /= np.linalg.norm(fill_dir)
    amb = float(scene.light.get("ambient", 0.36))
    sun = float(scene.light.get("intensity", 0.95))
    sky = 0.5 + 0.5 * nrm[:, 2]
    irr = amb * (0.72 + 0.28 * sky) + sun * ndl * lit + 0.16 * np.clip(nrm @ fill_dir, 0.0, 1.0)
    tint = np.asarray(scene.light.get("color", [1.0, 0.98, 0.94]), np.float32)
    col = (np.clip(albedo, 0.0, 1.0) ** 2.2) * (shade_mul * irr)[:, None] * tint[None, :]
    haze = (1.0 - np.exp(-z / 70.0)).astype(np.float32)[:, None]
    col = col * (1.0 - haze) + np.float32(0.55) * haze
    out[valid] = col
    return out


def render_rgb(scene: Scene, mesh: Optional[Mesh] = None, supersample: int = 2, shadow_res: int = 1536,
               sensor_noise: float = 0.0) -> np.ndarray:
    """Beauty render (no labels). Returns uint8 (H, W, 3)."""
    mesh = mesh or build_mesh(scene)
    cam = scene.camera
    ss = int(supersample)
    w, h = cam.width * ss, cam.height * ss
    zbuf = np.full((h, w), np.inf)
    tbuf = np.full((h, w), -1, np.int64)
    px, src = project_tris(mesh.tris, mesh.normals, cam, scale=ss)
    rasterize(px, src, zbuf, tbuf)
    shadow = render_shadow_map(scene, mesh, shadow_res) if shadow_res else None
    lin = shade(scene, mesh, zbuf, tbuf, ss, shadow)
    # subtle crease lines where the visible face changes on an object
    key = np.where(tbuf >= 0, mesh.part[np.clip(tbuf, 0, None)] * 8 + mesh.face[np.clip(tbuf, 0, None)], -1)
    is_obj = np.where(tbuf >= 0, mesh.inst[np.clip(tbuf, 0, None)] >= FIRST_OBJECT_ID, False)
    crease = np.zeros((h, w), bool)
    dx = (key[:, 1:] != key[:, :-1]) & (is_obj[:, 1:] | is_obj[:, :-1])
    dy = (key[1:, :] != key[:-1, :]) & (is_obj[1:, :] | is_obj[:-1, :])
    crease[:, 1:] |= dx
    crease[1:, :] |= dy
    lin[crease] *= 0.55
    lin = lin.reshape(cam.height, ss, cam.width, ss, 3).mean(axis=(1, 3))
    # camera model: exposure, vignette, sensor noise, gamma
    yy, xx = np.mgrid[0:cam.height, 0:cam.width]
    r2 = ((xx - cam.width / 2) / (cam.width / 2)) ** 2 + ((yy - cam.height / 2) / (cam.height / 2)) ** 2
    lin = lin * float(scene.light.get("exposure", 1.0)) * (1.0 - 0.10 * r2)[:, :, None]
    if sensor_noise > 0:
        rng = np.random.default_rng(int(scene.appearance.get("texture_seed", scene.seed)) + 977)
        lin = lin + rng.normal(0.0, sensor_noise, lin.shape)
    img = np.clip(lin, 0.0, 1.0) ** (1.0 / 2.2)
    return (img * 255.0 + 0.5).astype(np.uint8)
