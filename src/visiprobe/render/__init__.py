"""Rendering front-end.

`render_scene` always computes ground-truth buffers with the NumPy reference
rasteriser. The RGB "beauty" image comes from that same rasteriser by default, or
from Blender when requested and available (`backend="blender"` / `"auto"`), in
which case the Blender silhouettes are cross-checked against the reference masks.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import numpy as np

from ..scene import Scene
from . import overlay, raster


@dataclass
class RenderResult:
    rgb: np.ndarray                 # beauty image without tags
    labelled: np.ndarray            # image shown to the models (with tags)
    mask: np.ndarray
    depth: np.ndarray
    amodal: Dict[str, raster.Amodal]
    labels: Dict[str, dict]         # uid -> tag placement
    tag_cover: Dict[str, float]
    backend: str = "numpy"
    backend_info: Dict[str, Any] = field(default_factory=dict)


def render_scene(scene: Scene, cfg: Optional[dict] = None) -> RenderResult:
    cfg = cfg or {}
    backend = cfg.get("backend", "numpy")
    mesh = raster.build_mesh(scene)
    gt = raster.render_gt_buffers(scene, mesh)
    info: Dict[str, Any] = {}
    rgb = None
    used = "numpy"
    if backend in ("blender", "auto"):
        from . import blender_backend
        try:
            rgb, info = blender_backend.render(scene, cfg, reference_mask=gt.mask)
            used = "blender"
        except Exception as exc:  # documented fallback: never fail generation because Blender is missing
            info = {"blender_error": f"{type(exc).__name__}: {exc}"[:400]}
            if backend == "blender" and not cfg.get("allow_fallback", True):
                raise
    if rgb is None:
        rgb = raster.render_rgb(scene, mesh, supersample=int(cfg.get("supersample", 2)),
                                shadow_res=int(cfg.get("shadow_res", 1536)),
                                sensor_noise=float(cfg.get("sensor_noise", 0.0)))
    ids = scene.instance_ids()
    labelled = [(o.uid, ids[o.uid], o.label) for o in scene.objects if o.label]
    font = int(cfg.get("label_font_size", 15))
    placements = overlay.plan_labels(gt.mask, labelled, font_size=font,
                                     min_pixels=int(cfg.get("min_label_pixels", 90)))
    tagged = overlay.draw_labels(rgb, placements, font_size=font)
    cover = overlay.tag_cover_fractions(gt.mask, placements, {o.uid: ids[o.uid] for o in scene.objects})
    return RenderResult(rgb, tagged, gt.mask, gt.depth, gt.amodal, placements, cover, used, info)
