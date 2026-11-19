"""Independent physics verification with PyBullet.

The analytic engine (engine.physical_relations) decides support and contact from
face heights and footprint overlap. This module rebuilds the same scene as rigid
bodies in Bullet and re-derives the relationships from the *collision solver*:

  1. no interpenetration (narrow-phase contact distances),
  2. contact pairs and support pairs from contact normals,
  3. static stability: the scene must not move when gravity is switched on,
  4. removal test: delete a claimed supporter and check that the child falls.

It is optional: when PyBullet is not installed, `available()` is False and the
validators fall back to a sampling-based geometric check (validation/independent.py).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..scene import Scene

try:  # pragma: no cover - import guard
    import pybullet as pb
    _HAVE = True
except Exception:  # pragma: no cover
    pb = None
    _HAVE = False

FLOOR = "floor"


def available() -> bool:
    return _HAVE


class PhysicsWorld:
    """A headless Bullet world mirroring a Scene (one compound body per object)."""

    def __init__(self, scene: Scene, skip: Tuple[str, ...] = ()):
        if not _HAVE:
            raise RuntimeError("pybullet is not installed")
        self.cid = pb.connect(pb.DIRECT)
        pb.setGravity(0, 0, -9.81, physicsClientId=self.cid)
        pb.setPhysicsEngineParameter(numSolverIterations=80, physicsClientId=self.cid)
        plane = pb.createCollisionShape(pb.GEOM_PLANE, physicsClientId=self.cid)
        self.floor = pb.createMultiBody(0, plane, physicsClientId=self.cid)
        pb.changeDynamics(self.floor, -1, lateralFriction=1.0, physicsClientId=self.cid)
        self.bodies: Dict[str, int] = {}
        self.start: Dict[str, np.ndarray] = {}
        for o in scene.objects:
            if not o.collides or o.uid in skip:
                continue
            types, half, radii, heights, frames = [], [], [], [], []
            for p in o.parts:
                if p.shape == "cyl":
                    types.append(pb.GEOM_CYLINDER); half.append([0, 0, 0])
                    radii.append(p.size[0] / 2.0); heights.append(p.size[2])
                else:
                    types.append(pb.GEOM_BOX); half.append([s / 2.0 for s in p.size])
                    radii.append(0.0); heights.append(0.0)
                frames.append(list(p.offset))
            shape = pb.createCollisionShapeArray(shapeTypes=types, halfExtents=half, radii=radii, lengths=heights,
                                                 collisionFramePositions=frames, physicsClientId=self.cid)
            mass = 40.0 * o.volume() if o.movable else 0.0
            quat = pb.getQuaternionFromEuler([0, 0, o.yaw])
            body = pb.createMultiBody(mass, shape, basePosition=list(o.center), baseOrientation=quat,
                                      physicsClientId=self.cid)
            pb.changeDynamics(body, -1, lateralFriction=0.9, restitution=0.0, linearDamping=0.05,
                              angularDamping=0.05, physicsClientId=self.cid)
            self.bodies[o.uid] = body
            self.start[o.uid] = np.asarray(o.center, float)
        self.names = {v: k for k, v in self.bodies.items()}
        self.names[self.floor] = FLOOR

    def close(self) -> None:
        try:
            pb.disconnect(physicsClientId=self.cid)
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ---- queries ------------------------------------------------------------
    def closest(self, a: str, b: str, max_dist: float = 0.05):
        ba = self.floor if a == FLOOR else self.bodies[a]
        bb = self.floor if b == FLOOR else self.bodies[b]
        return pb.getClosestPoints(ba, bb, max_dist, physicsClientId=self.cid)

    def pair_gap(self, a: str, b: str, max_dist: float = 5.0) -> Optional[float]:
        pts = self.closest(a, b, max_dist)
        return min(p[8] for p in pts) if pts else None

    def contact_graph(self, touch_tol: float = 0.006) -> Dict[str, Any]:
        """Contacts, support pairs and penetrations straight from the narrow phase."""
        names = list(self.bodies)
        contacts, support, penetrations = [], [], []
        for a in names:
            pts = self.closest(a, FLOOR, 0.02)
            if pts:
                d = min(p[8] for p in pts)
                if d < -0.006:
                    penetrations.append({"a": a, "b": FLOOR, "depth": round(-d, 4)})
                if d <= touch_tol:
                    support.append((a, FLOOR))
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                pts = self.closest(a, b, 0.02)
                if not pts:
                    continue
                d = min(p[8] for p in pts)
                if d < -0.006:
                    penetrations.append({"a": a, "b": b, "depth": round(-d, 4)})
                if d > touch_tol:
                    continue
                close = [p for p in pts if p[8] <= touch_tol]
                # contactNormalOnB points from b towards a
                nz = float(np.mean([p[7][2] for p in close]))
                if nz > 0.7:
                    support.append((a, b)); contacts.append((a, b, "vertical"))
                elif nz < -0.7:
                    support.append((b, a)); contacts.append((a, b, "vertical"))
                else:
                    contacts.append((a, b, "lateral"))
        return {"contacts": contacts, "support": support, "penetrations": penetrations}

    def settle(self, seconds: float = 1.0) -> Dict[str, float]:
        """Simulate under gravity; return each body's displacement from its start pose."""
        for _ in range(int(seconds * 240)):
            pb.stepSimulation(physicsClientId=self.cid)
        out = {}
        for uid, body in self.bodies.items():
            pos, _ = pb.getBasePositionAndOrientation(body, physicsClientId=self.cid)
            out[uid] = float(np.linalg.norm(np.asarray(pos) - self.start[uid]))
        return out


def verify_scene(scene: Scene) -> Dict[str, Any]:
    """Scene-level physics report used by scene validation."""
    if not _HAVE:
        return {"backend": "unavailable"}
    with PhysicsWorld(scene) as world:
        graph = world.contact_graph()
        moved = world.settle(1.0)
    worst = max(moved.values()) if moved else 0.0
    return {
        "backend": "pybullet",
        "support": sorted([list(s) for s in graph["support"]]),
        "contacts": sorted([list(c) for c in graph["contacts"]]),
        "penetrations": graph["penetrations"],
        "max_displacement": round(worst, 4),
        "stable": bool(worst < 0.02),
        "moved": {k: round(v, 4) for k, v in moved.items() if v >= 0.02},
    }


def removal_test(scene: Scene, child: str, parent: str, seconds: float = 0.6) -> Dict[str, Any]:
    """Does `child` fall when `parent` is removed? (Direct causal test of support.)"""
    if not _HAVE:
        return {"backend": "unavailable"}
    if parent == FLOOR:
        return {"backend": "pybullet", "applicable": False}
    with PhysicsWorld(scene, skip=(parent,)) as world:
        if child not in world.bodies:
            return {"backend": "pybullet", "applicable": False}
        z0 = world.start[child][2]
        world.settle(seconds)
        pos, _ = pb.getBasePositionAndOrientation(world.bodies[child], physicsClientId=world.cid)
    drop = float(z0 - pos[2])
    return {"backend": "pybullet", "applicable": True, "drop": round(drop, 4), "fell": bool(drop > 0.03)}
