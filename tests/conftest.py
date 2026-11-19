"""Shared fixtures. Tests use a low-resolution render configuration so the whole suite stays fast."""
from __future__ import annotations

import pytest

from visiprobe import scene as S
from visiprobe.config import load_config
from visiprobe.ground_truth import engine, physics
from visiprobe.render import render_scene

LOW_RES = {"render": {"width": 640, "height": 480, "supersample": 1, "shadow_res": 384, "label_font_size": 13,
                      "min_label_pixels": 60},
           "validation": {"min_visible_pixels": 110}}
ROOM = dict(x_min=-9.0, x_max=9.0, y_min=-3.0, y_max=16.0, wall_height=6.5)
LIGHT = dict(direction=[0.3, -0.4, 0.85], ambient=0.36, intensity=0.95)
CARD = (0.74, 0.58, 0.40)

requires_pybullet = pytest.mark.skipif(not physics.available(), reason="pybullet is not installed")


@pytest.fixture(scope="session")
def cfg():
    return load_config(None, LOW_RES)


def make_scene(objects, cam_pos=(0.0, -1.0, 3.2), cam_target=(0.0, 6.0, 0.4), width=640, height=480, labels=True):
    """Hand-built scene for exact, human-checkable ground truth."""
    if labels:
        for i, o in enumerate(objects):
            o.label = o.label or f"{'ABCDEFGHJKLMNPRSTUVWXYZ'[i]}{10 + i}"
    cam = S.Camera(list(cam_pos), list(cam_target), 55.0, width, height)
    return S.Scene("t_v0", "t", 1, "easy", dict(ROOM), list(objects), cam, dict(LIGHT), {},
                   meta={"phantom_labels": ["Z90", "Z91", "Z92", "Z93"]})


def annotate(scene, cfg):
    render = render_scene(scene, cfg["render"])
    return render, engine.build_annotations(scene, render, cfg)


@pytest.fixture(scope="session")
def built(cfg):
    """One medium base scene taken through the whole pipeline in memory."""
    from visiprobe.pipeline import build_base_scene
    man = build_base_scene(1, cfg, persist=False)
    assert man["status"] == "ok"
    return man


def box(uid, x, y, z=0.0, size=(0.6, 0.6, 0.5), yaw=0.0):
    return S.make_box(uid, x, y, z, list(size), yaw, CARD)
