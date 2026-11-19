"""Scene representation: the single source of truth every other module reads.

A scene is a list of rigid objects, each made of primitive *parts* (yaw-rotated
boxes or vertical cylinders), a pinhole camera, a room and a light. Nothing in
here knows about questions or answers.
"""
from __future__ import annotations

import copy
import math
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from . import geometry as geo

GENERATOR_VERSION = "1.0.0"

# Instance ids written into the segmentation mask.
ID_BACKGROUND, ID_FLOOR, ID_WALL, ID_CEILING = 0, 1, 2, 3
FIRST_OBJECT_ID = 10

CLASS_NAMES = {
    "box": "cardboard box",
    "crate": "plastic crate",
    "barrel": "barrel",
    "pallet": "wooden pallet",
    "shelf": "shelf rack",
    "robot": "mobile robot",
    "divider": "partition screen",
    "bollard": "safety bollard",
    "entrance": "entrance doorway",
}


@dataclass
class Part:
    shape: str                      # "box" | "cyl"
    offset: List[float]             # part centre relative to object centre, object frame
    size: List[float]               # box: sx, sy, sz ; cyl: diameter, diameter, height
    color: List[float]              # linear-ish rgb in 0..1
    material: str = "plain"


@dataclass
class SceneObject:
    uid: str
    cls: str
    center: List[float]
    size: List[float]               # bounding dimensions (sx, sy, sz)
    yaw: float
    parts: List[Part]
    shape: str = "box"              # overall footprint shape: "box" | "cyl"
    role: str = "item"              # item | robot | structure | occluder | entrance
    label: Optional[str] = None     # randomized tag such as "K52"
    color_name: Optional[str] = None
    movable: bool = True
    collides: bool = True
    gen: Dict[str, Any] = field(default_factory=dict)   # generator hints, never read by ground truth

    # ---- derived geometry -------------------------------------------------
    @property
    def bottom(self) -> float:
        return self.center[2] - self.size[2] / 2.0

    @property
    def top(self) -> float:
        return self.center[2] + self.size[2] / 2.0

    def footprint(self) -> np.ndarray:
        if self.shape == "cyl":
            return geo.circle_footprint(self.center[0], self.center[1], self.size[0] / 2.0, self.yaw)
        return geo.rect_footprint(self.center[0], self.center[1], self.size[0], self.size[1], self.yaw)

    def part_world(self, part: Part) -> Tuple[np.ndarray, float]:
        """World centre of a part (parts share the object's yaw)."""
        c = np.asarray(self.center) + geo.rot_z(self.yaw) @ np.asarray(part.offset)
        return c, self.yaw

    def part_footprint(self, part: Part) -> np.ndarray:
        c, yaw = self.part_world(part)
        if part.shape == "cyl":
            return geo.circle_footprint(c[0], c[1], part.size[0] / 2.0, yaw)
        return geo.rect_footprint(c[0], c[1], part.size[0], part.size[1], yaw)

    def part_z(self, part: Part) -> Tuple[float, float]:
        cz = self.center[2] + part.offset[2]
        return cz - part.size[2] / 2.0, cz + part.size[2] / 2.0

    def corners(self) -> np.ndarray:
        """8 corners of the bounding box, shape (8, 3)."""
        hx, hy, hz = np.asarray(self.size) / 2.0
        local = np.array([[sx * hx, sy * hy, sz * hz] for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)])
        return local @ geo.rot_z(self.yaw).T + np.asarray(self.center)

    def volume(self) -> float:
        v = 0.0
        for p in self.parts:
            if p.shape == "cyl":
                v += math.pi * (p.size[0] / 2.0) ** 2 * p.size[2]
            else:
                v += p.size[0] * p.size[1] * p.size[2]
        return v


@dataclass
class Camera:
    position: List[float]
    target: List[float]
    fov_y_deg: float = 58.0
    width: int = 960
    height: int = 720

    def rotation(self) -> np.ndarray:
        """Rows are the camera axes (right, down, forward) expressed in world coordinates."""
        f = np.asarray(self.target, float) - np.asarray(self.position, float)
        f /= np.linalg.norm(f)
        r = np.cross(f, np.array([0.0, 0.0, 1.0]))
        r /= np.linalg.norm(r)
        d = np.cross(f, r)
        return np.stack([r, d, f])

    def intrinsics(self) -> Tuple[float, float, float, float]:
        fy = (self.height / 2.0) / math.tan(math.radians(self.fov_y_deg) / 2.0)
        return fy, fy, self.width / 2.0, self.height / 2.0

    def world_to_cam(self, pts: np.ndarray) -> np.ndarray:
        return (np.asarray(pts, float) - np.asarray(self.position, float)) @ self.rotation().T

    def project(self, pts: np.ndarray) -> np.ndarray:
        """World points (N,3) -> (N,3) of pixel u, pixel v, camera depth z."""
        pc = self.world_to_cam(pts)
        fx, fy, cx, cy = self.intrinsics()
        z = pc[:, 2]
        safe = np.where(np.abs(z) < 1e-9, 1e-9, z)
        return np.stack([fx * pc[:, 0] / safe + cx, fy * pc[:, 1] / safe + cy, z], axis=1)

    def unproject(self, u: np.ndarray, v: np.ndarray, z: np.ndarray) -> np.ndarray:
        fx, fy, cx, cy = self.intrinsics()
        pc = np.stack([(u - cx) / fx * z, (v - cy) / fy * z, z], axis=-1)
        return pc @ self.rotation() + np.asarray(self.position, float)


@dataclass
class Scene:
    scene_id: str
    base_scene_id: str
    seed: int
    difficulty: str
    room: Dict[str, Any]
    objects: List[SceneObject]
    camera: Camera
    light: Dict[str, Any]
    appearance: Dict[str, Any] = field(default_factory=dict)
    view: str = "v0"
    variant: str = "camera"         # camera | ablation
    meta: Dict[str, Any] = field(default_factory=dict)

    def get(self, uid: str) -> SceneObject:
        for o in self.objects:
            if o.uid == uid:
                return o
        raise KeyError(uid)

    def by_label(self, label: str) -> Optional[SceneObject]:
        for o in self.objects:
            if o.label == label:
                return o
        return None

    def instance_ids(self) -> Dict[str, int]:
        ids = {"background": ID_BACKGROUND, "floor": ID_FLOOR, "wall": ID_WALL, "ceiling": ID_CEILING}
        for i, o in enumerate(self.objects):
            ids[o.uid] = FIRST_OBJECT_ID + i
        return ids

    def clone(self) -> "Scene":
        return copy.deepcopy(self)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["generator_version"] = GENERATOR_VERSION
        return d

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Scene":
        d = copy.deepcopy(d)
        d.pop("generator_version", None)
        objs = []
        for od in d.pop("objects"):
            parts = [Part(**p) for p in od.pop("parts")]
            objs.append(SceneObject(parts=parts, **od))
        cam = Camera(**d.pop("camera"))
        return Scene(objects=objs, camera=cam, **d)


# --------------------------------------------------------------------------
# Object factories. Each returns an object resting with its bottom at z = base_z.
# --------------------------------------------------------------------------
def _obj(uid, cls, x, y, base_z, size, yaw, parts, **kw) -> SceneObject:
    return SceneObject(uid=uid, cls=cls, center=[float(x), float(y), float(base_z + size[2] / 2.0)],
                       size=[float(s) for s in size], yaw=float(yaw), parts=parts, **kw)


def make_box(uid, x, y, base_z, size, yaw, color, color_name=None) -> SceneObject:
    return _obj(uid, "box", x, y, base_z, size, yaw,
                [Part("box", [0, 0, 0], list(size), list(color), "cardboard")], color_name=color_name)


def make_crate(uid, x, y, base_z, size, yaw, color, color_name) -> SceneObject:
    return _obj(uid, "crate", x, y, base_z, size, yaw,
                [Part("box", [0, 0, 0], list(size), list(color), "plastic")], color_name=color_name)


def make_barrel(uid, x, y, base_z, diameter, height, color, color_name) -> SceneObject:
    size = [diameter, diameter, height]
    return _obj(uid, "barrel", x, y, base_z, size, 0.0,
                [Part("cyl", [0, 0, 0], size, list(color), "drum")], shape="cyl", color_name=color_name)


def make_bollard(uid, x, y, base_z=0.0) -> SceneObject:
    size = [0.18, 0.18, 1.0]
    return _obj(uid, "bollard", x, y, base_z, size, 0.0,
                [Part("cyl", [0, 0, 0], size, [0.95, 0.78, 0.08], "bollard")], shape="cyl",
                color_name="yellow", movable=False)


def make_pallet(uid, x, y, base_z, yaw, size=(1.2, 1.0, 0.15), color=(0.72, 0.56, 0.36)) -> SceneObject:
    return _obj(uid, "pallet", x, y, base_z, size, yaw,
                [Part("box", [0, 0, 0], list(size), list(color), "pallet")])


SHELF_BOARD_TOPS = (0.30, 1.15, 2.00)   # heights of the three load surfaces
SHELF_BOARD_THICK = 0.06


def make_shelf(uid, x, y, yaw, width=2.2, depth=0.7, height=2.15) -> SceneObject:
    size = [width, depth, height]
    post = 0.08
    parts: List[Part] = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(Part("box", [sx * (width - post) / 2, sy * (depth - post) / 2, 0.0],
                              [post, post, height], [0.13, 0.27, 0.62], "rack_post"))
    for top in SHELF_BOARD_TOPS:
        parts.append(Part("box", [0, 0, top - SHELF_BOARD_THICK / 2 - height / 2],
                          [width, depth, SHELF_BOARD_THICK], [0.90, 0.47, 0.10], "rack_board"))
    return _obj(uid, "shelf", x, y, 0.0, size, yaw, parts, role="structure", movable=False)


def make_robot(uid, x, y, yaw, color, color_name) -> SceneObject:
    length, width, body_h, deck_h, beacon_h = 0.90, 0.62, 0.26, 0.04, 0.14
    total = body_h + deck_h + beacon_h
    size = [length, width, total]
    parts = [
        Part("box", [0, 0, body_h / 2 - total / 2], [length, width, body_h], [0.16, 0.17, 0.19], "robot_body"),
        Part("box", [0, 0, body_h + deck_h / 2 - total / 2], [length * 0.92, width * 0.9, deck_h], list(color), "robot_deck"),
        Part("cyl", [length * 0.32, 0, body_h + deck_h + beacon_h / 2 - total / 2], [0.14, 0.14, beacon_h],
             [0.98, 0.62, 0.08], "beacon"),
    ]
    return _obj(uid, "robot", x, y, 0.0, size, yaw, parts, role="robot", color_name=color_name, movable=False)


def make_divider(uid, x, y, yaw, width, height, thickness=0.06) -> SceneObject:
    size = [width, thickness, height]
    return _obj(uid, "divider", x, y, 0.0, size, yaw,
                [Part("box", [0, 0, 0], size, [0.78, 0.80, 0.82], "screen")],
                role="occluder", movable=False)


def make_entrance(uid, x, wall_y, width=2.6, height=2.8, thickness=0.06) -> SceneObject:
    """A doorway panel flush against the back wall (purely visual, no collision)."""
    size = [width, thickness, height]
    return _obj(uid, "entrance", x, wall_y - thickness / 2 - 0.005, 0.0, size, 0.0,
                [Part("box", [0, 0, 0], size, [0.10, 0.11, 0.13], "door")],
                role="entrance", movable=False, collides=False)
