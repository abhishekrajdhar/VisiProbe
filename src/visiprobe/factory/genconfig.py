"""Generation settings a user can choose, mapped onto the existing dataset configuration.

Only settings the generator genuinely implements are offered. Each maps to a key of `visiprobe.config.DEFAULTS`; the
built config is written next to the job, so the dataset can be rebuilt from it with the command line
(`visiprobe generate --config <job>/config.yaml`).

Task families are applied when the dataset is assembled (`factory` section, not part of the content hash): the
generator still proposes every family per view, so that its answer balancing is unchanged, and the dataset keeps only
the families asked for. Unobservable-evidence tasks come mainly from the evidence-ablation views; switching them off
also stops those views being rendered.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Tuple

from ..config import DEFAULTS, config_hash, load_config
from ..questions.templates import CATEGORIES, CONTROL_CATEGORY, TEMPLATES

FAMILIES = {CONTROL_CATEGORY: "Recognition", "spatial_reasoning": "Spatial reasoning", "physical_reasoning": "Physical reasoning",
            "occlusion_reasoning": "Occlusion and visibility", "geometric_reasoning": "Geometric clearance"}
DIFFICULTIES = ["easy", "medium", "hard"]

DEFAULT_FORM: Dict[str, Any] = {
    "name": "my-warehouse-benchmark",
    "seed": 20261201,
    "scenes": 6,
    "difficulties": ["easy", "medium", "hard"],
    "camera_views": 3,
    "families": list(FAMILIES),
    "unobservable": True,
    "dev_fraction": 0.2,
    "workers": 1,
    "fault_injection": True,
    "items": {d: list(DEFAULTS["difficulty"][d]["items"]) for d in DIFFICULTIES},
    "occluders": {d: list(DEFAULTS["difficulty"][d]["occluders"]) for d in DIFFICULTIES},
    "rack_prob": {d: float(DEFAULTS["difficulty"][d]["rack_prob"]) for d in DIFFICULTIES},
}
LIMITS = {"scenes": (1, 200), "seed": (0, 2 ** 31 - 1), "camera_views": (1, 3), "workers": (1, 8), "items": (2, 18), "occluders": (0, 4)}


def templates_by_family() -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {f: [] for f in FAMILIES}
    for name, t in TEMPLATES.items():
        out.setdefault(t.category, []).append(name)
    return out


def validate_form(form: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Return (cleaned form, problems). Nothing is clamped silently: a value out of range is a problem."""
    f = copy.deepcopy(DEFAULT_FORM)
    f.update({k: v for k, v in form.items() if k in DEFAULT_FORM})
    problems: List[str] = []

    def int_in(key, lo, hi):
        try:
            v = int(f[key])
        except (TypeError, ValueError):
            problems.append(f"{key} must be a whole number")
            return
        if not lo <= v <= hi:
            problems.append(f"{key} must be between {lo} and {hi} (got {v})")
        f[key] = v
    for key in ("scenes", "seed", "camera_views", "workers"):
        int_in(key, *LIMITS[key])
    name = str(f["name"]).strip()
    if not name or len(name) > 60 or not all(c.isalnum() or c in "-_ ." for c in name):
        problems.append("name: 1 to 60 letters, digits, spaces, '-', '_' or '.'")
    f["name"] = name
    f["difficulties"] = [d for d in DIFFICULTIES if d in (f.get("difficulties") or [])]
    if not f["difficulties"]:
        problems.append("choose at least one difficulty")
    f["families"] = [k for k in FAMILIES if k in (f.get("families") or [])]
    if not f["families"]:
        problems.append("choose at least one task family")
    try:
        f["dev_fraction"] = float(f["dev_fraction"])
        if not 0.0 <= f["dev_fraction"] <= 0.5:
            problems.append("dev_fraction must be between 0 and 0.5")
    except (TypeError, ValueError):
        problems.append("dev_fraction must be a number")
    f["unobservable"], f["fault_injection"] = bool(f["unobservable"]), bool(f["fault_injection"])
    for d in DIFFICULTIES:
        lo, hi = (int(x) for x in f["items"][d])
        if not (LIMITS["items"][0] <= lo <= hi <= LIMITS["items"][1]):
            problems.append(f"objects per scene ({d}): need {LIMITS['items'][0]} <= min <= max <= {LIMITS['items'][1]}")
        f["items"][d] = [lo, hi]
        olo, ohi = (int(x) for x in f["occluders"][d])
        if not (LIMITS["occluders"][0] <= olo <= ohi <= LIMITS["occluders"][1]):
            problems.append(f"occluders ({d}): need 0 <= min <= max <= {LIMITS['occluders'][1]}")
        f["occluders"][d] = [olo, ohi]
        rp = float(f["rack_prob"][d])
        if not 0.0 <= rp <= 1.0:
            problems.append(f"rack probability ({d}) must be between 0 and 1")
        f["rack_prob"][d] = rp
    return f, problems


def build_config(form: Dict[str, Any], dataset_root: str) -> Dict[str, Any]:
    """A full dataset configuration (defaults plus the chosen settings), ready to write as YAML."""
    f, problems = validate_form(form)
    if problems:
        raise ValueError("; ".join(problems))
    over: Dict[str, Any] = {
        "dataset": {"name": f["name"], "root": dataset_root, "base_seed": f["seed"], "num_base_scenes": f["scenes"],
                    "difficulty_cycle": f["difficulties"], "camera_views": f["camera_views"],
                    "ablation_levels": list(DEFAULTS["dataset"]["ablation_levels"]) if f["unobservable"] else [],
                    "dev_fraction": f["dev_fraction"]},
        "difficulty": {d: {"items": f["items"][d], "occluders": f["occluders"][d], "rack_prob": f["rack_prob"][d]} for d in DIFFICULTIES},
    }
    cfg = load_config(None, over)
    cfg["factory"] = {"families": f["families"], "include_unobservable": f["unobservable"], "form": f}
    return cfg


def describe(cfg: Dict[str, Any]) -> Dict[str, Any]:
    ds = cfg["dataset"]
    per_scene = int(ds["camera_views"]) + len(ds["ablation_levels"])
    return {"config_hash": config_hash(cfg), "images_expected": int(ds["num_base_scenes"]) * per_scene,
            "views_per_scene": per_scene, "families": cfg.get("factory", {}).get("families"), "seed": ds["base_seed"],
            # measured: about 8 s per scene of 5 views on one CPU worker, about 25 s of fault injection, a few s of checks
            "estimated_seconds": round(1.7 * int(ds["num_base_scenes"]) * per_scene / max(1, int(cfg.get("factory", {}).get("form", {}).get("workers", 1)))
                                       + (25 if cfg.get("factory", {}).get("form", {}).get("fault_injection", True) else 0) + 8)}
