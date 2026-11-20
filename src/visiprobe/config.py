"""Configuration: built-in defaults, YAML overrides, and a stable hash for reproducibility."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

DEFAULTS: Dict[str, Any] = {
    "dataset": {
        "name": "visiprobe-warehouse",
        "version": "1.0",
        "root": "dataset",
        "base_seed": 20261120,
        "num_base_scenes": 150,
        "difficulty_cycle": ["easy", "medium", "hard"],
        "camera_views": 3,
        "ablation_levels": ["partial", "full"],     # evidence-ablation variants per base scene
        "partial_visibility_targets": [0.75, 0.5, 0.3],
        "dev_fraction": 0.2,
        "max_scene_attempts": 6,
    },
    "render": {
        "backend": "numpy",            # numpy | blender | auto
        "width": 960,
        "height": 720,
        "supersample": 2,
        "shadow_res": 1536,
        "sensor_noise": 0.0,           # std of additive linear-light noise (0 keeps PNGs small)
        "label_font_size": 15,
        "min_label_pixels": 90,
        "blender_bin": None,
        "blender_engine": "eevee",
        "save_unlabelled": False,
    },
    "room": {"x_min": -9.0, "x_max": 9.0, "y_min": -3.0, "y_max": 16.0, "wall_height": 6.5,
             "arena_center": [0.0, 6.5]},
    "difficulty": {
        "easy": {"items": [4, 6], "arena_half": [2.6, 2.3], "yaw_jitter_deg": 8.0, "cam_height": [2.9, 4.0],
                 "cam_radius": [5.6, 6.4], "view_azimuth": [[-10, 10], [28, 50], [-50, -28]],
                 "occluders": [0, 0], "similar_prob": 0.0, "rack_prob": 0.0, "low_view": False},
        "medium": {"items": [7, 10], "arena_half": [3.1, 2.7], "yaw_jitter_deg": 180.0, "cam_height": [2.3, 3.4],
                   "cam_radius": [6.0, 7.0], "view_azimuth": [[-20, 20], [40, 75], [-110, -60]],
                   "occluders": [1, 2], "similar_prob": 0.25, "rack_prob": 0.45, "low_view": False},
        "hard": {"items": [11, 15], "arena_half": [3.5, 3.0], "yaw_jitter_deg": 180.0, "cam_height": [1.9, 3.0],
                 "cam_radius": [6.2, 7.4], "view_azimuth": [[-25, 25], [50, 95], [-150, -75]],
                 "occluders": [2, 3], "similar_prob": 0.6, "rack_prob": 0.8, "low_view": True},
    },
    "ground_truth": {
        "contact_tol": 0.004,          # metres: faces closer than this are "touching"
        "support_min_overlap": 0.02,   # fraction of the child's base area that must be over the support
        "robot_clearance": 0.10,       # metres required on each side of the robot
        "corridor_pad": 0.45,
    },
    "questions": {
        "max_per_view": 7,
        "balance_version": 2,          # answer-balanced selection (bumping this invalidates resumable manifests)
        "max_per_ablation_view": 4,
        "option_count": 4,
        "margins": {
            "distance_ratio": 1.25,
            "depth_ratio": 1.18,
            "left_right_px": 45,
            "gap_ratio": 1.30,
            "passage_rel": 0.15,
            "passage_abs": 0.12,
            "gap_bin_rel": 0.12,
        },
    },
    "validation": {
        "min_visible_pixels": 220,
        "full_visibility": 0.90,
        "partial_visibility": 0.25,
        "hidden_visibility": 0.02,
        "max_tag_cover": 0.55,
        "occlusion_ray_samples": 500,
        "occlusion_ray_tol": 0.08,
        "gap_recompute_tol": 0.02,
        "floor_gap_visible": 0.55,
        "use_pybullet": "auto",        # auto | true | false
        "max_prior_gain": 0.10,        # an answer may exceed its target share by at most this much (rebalancing)
        "prior_flag_gain": 0.12,       # audit flags a template when a blind prior beats chance by more than this
    },
}


def _merge(base: Dict[str, Any], over: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_config(path: Optional[str] = None, overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = copy.deepcopy(DEFAULTS)
    if path:
        with open(path, "r", encoding="utf-8") as fh:
            cfg = _merge(cfg, yaml.safe_load(fh) or {})
    if overrides:
        cfg = _merge(cfg, overrides)
    return cfg


def config_hash(cfg: Dict[str, Any], sections=("dataset", "render", "room", "difficulty", "ground_truth",
                                               "questions", "validation")) -> str:
    """Hash of everything that changes generated content (paths and worker counts excluded)."""
    sub = {k: copy.deepcopy(cfg[k]) for k in sections if k in cfg}
    for k in ("root", "num_base_scenes"):
        sub.get("dataset", {}).pop(k, None)
    sub.get("render", {}).pop("blender_bin", None)
    blob = json.dumps(sub, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:12]


def dataset_root(cfg: Dict[str, Any]) -> Path:
    return Path(cfg["dataset"]["root"])
