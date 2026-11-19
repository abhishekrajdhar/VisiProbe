"""Exact 2D/3D geometry primitives shared by the generator and the ground-truth engine.

World frame: X right, Y forward, Z up, metres. Every solid in VisiProbe is a
*vertical prism* (a yaw-rotated box or a vertical cylinder), so footprints are
convex polygons and 3D distances decompose into a floor-plane polygon distance
plus a vertical interval distance. That is what makes the reference answers exact.
"""
from __future__ import annotations

import math
from typing import Optional, Tuple

import numpy as np

CYL_SEGMENTS = 24  # cylinders are 24-gon prisms everywhere (render, geometry)


def rot_z(yaw: float) -> np.ndarray:
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def rect_footprint(cx: float, cy: float, sx: float, sy: float, yaw: float) -> np.ndarray:
    """Counter-clockwise rectangle footprint, shape (4, 2)."""
    hx, hy = sx / 2.0, sy / 2.0
    local = np.array([[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]])
    c, s = math.cos(yaw), math.sin(yaw)
    rot = np.array([[c, -s], [s, c]])
    return local @ rot.T + np.array([cx, cy])


def circle_footprint(cx: float, cy: float, r: float, yaw: float = 0.0, n: int = CYL_SEGMENTS) -> np.ndarray:
    """Counter-clockwise regular n-gon inscribed in the circle, shape (n, 2)."""
    ang = yaw + np.arange(n) * (2.0 * math.pi / n)
    return np.stack([cx + r * np.cos(ang), cy + r * np.sin(ang)], axis=1)


def polygon_area(poly: np.ndarray) -> float:
    """Signed shoelace area (positive for counter-clockwise polygons)."""
    if poly is None or len(poly) < 3:
        return 0.0
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def clip_convex(subject: np.ndarray, clip: np.ndarray) -> np.ndarray:
    """Sutherland-Hodgman clipping of a convex polygon by a convex CCW polygon."""
    out = [tuple(p) for p in subject]
    n = len(clip)
    for i in range(n):
        if not out:
            break
        a, b = clip[i], clip[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        inp, out = out, []
        m = len(inp)
        for j in range(m):
            p, q = inp[j], inp[(j + 1) % m]
            dp = ex * (p[1] - a[1]) - ey * (p[0] - a[0])
            dq = ex * (q[1] - a[1]) - ey * (q[0] - a[0])
            if dp >= 0:
                out.append(p)
            if (dp >= 0) != (dq >= 0):
                t = dp / (dp - dq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return np.array(out, dtype=float).reshape(-1, 2)


def convex_overlap_area(p: np.ndarray, q: np.ndarray) -> float:
    return abs(polygon_area(clip_convex(p, q)))


def sat_separation(p: np.ndarray, q: np.ndarray) -> float:
    """Separating-axis test for convex CCW polygons.

    Returns the largest separation over all edge normals: > 0 means disjoint
    (a lower bound on the true distance), <= 0 means overlapping (the value is
    minus the penetration depth).
    """
    best = -math.inf
    for a, b in ((p, q), (q, p)):
        edges = np.roll(a, -1, axis=0) - a
        normals = np.stack([edges[:, 1], -edges[:, 0]], axis=1)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-15
        # outward normal of a CCW polygon; a's own max projection is on the edge
        own = np.einsum("ij,ij->i", normals, a)
        other = (b @ normals.T).min(axis=0)
        best = max(best, float(np.max(other - own)))
    return best


def point_segment_closest(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> Tuple[float, np.ndarray]:
    ab = b - a
    denom = float(ab @ ab)
    t = 0.0 if denom < 1e-18 else min(1.0, max(0.0, float((p - a) @ ab) / denom))
    c = a + t * ab
    return float(np.linalg.norm(p - c)), c


def polygon_distance(p: np.ndarray, q: np.ndarray) -> Tuple[float, Optional[np.ndarray], Optional[np.ndarray]]:
    """Exact distance between two convex polygons and the closest point pair.

    Returns (0.0, None, None) when they overlap or touch within 1e-9.
    """
    if sat_separation(p, q) <= 1e-9:
        return 0.0, None, None
    best = (math.inf, None, None)
    for a, b, flip in ((p, q, False), (q, p, True)):
        nb = len(b)
        for v in a:
            for j in range(nb):
                d, c = point_segment_closest(v, b[j], b[(j + 1) % nb])
                if d < best[0]:
                    best = (d, c, v.copy()) if flip else (d, v.copy(), c)
    return best


def point_in_convex(pt: np.ndarray, poly: np.ndarray, tol: float = 0.0) -> bool:
    a = poly
    b = np.roll(poly, -1, axis=0)
    cross = (b[:, 0] - a[:, 0]) * (pt[1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (pt[0] - a[:, 0])
    return bool(np.all(cross >= -tol))


def interval_gap(lo1: float, hi1: float, lo2: float, hi2: float) -> float:
    """Gap between two closed intervals (0 when they overlap or touch)."""
    return max(0.0, max(lo1, lo2) - min(hi1, hi2))


def interval_overlap(lo1: float, hi1: float, lo2: float, hi2: float) -> float:
    return max(0.0, min(hi1, hi2) - max(lo1, lo2))


def prism_distance(fp1: np.ndarray, z1: Tuple[float, float], fp2: np.ndarray, z2: Tuple[float, float]) -> float:
    """Exact 3D distance between two vertical prisms (footprint + z interval)."""
    dxy = polygon_distance(fp1, fp2)[0]
    dz = interval_gap(z1[0], z1[1], z2[0], z2[1])
    return math.hypot(dxy, dz)


def sample_polygon_boundary(poly: np.ndarray, step: float) -> np.ndarray:
    """Points every `step` metres along a polygon boundary (used by independent checks)."""
    pts = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        length = float(np.linalg.norm(b - a))
        k = max(1, int(math.ceil(length / step)))
        t = np.arange(k) / k
        pts.append(a[None, :] + t[:, None] * (b - a)[None, :])
    return np.concatenate(pts, axis=0)


def segment_hits_polygon(a: np.ndarray, b: np.ndarray, poly: np.ndarray, pad: float = 0.0) -> bool:
    """True when the segment a-b comes within `pad` of a convex polygon."""
    seg = np.stack([a, b])
    width = max(pad, 1e-6)
    d = b - a
    n = np.array([-d[1], d[0]])
    n = n / (np.linalg.norm(n) + 1e-15) * width
    strip = np.array([a - n, b - n, b + n, a + n])
    if polygon_area(strip) < 0:
        strip = strip[::-1]
    del seg
    return sat_separation(strip, poly) <= 1e-9
