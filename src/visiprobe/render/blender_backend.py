"""Optional Blender beauty renderer.

Ground truth never comes from Blender. The scene is exported as the *exact
triangles* of the reference mesh, Blender renders the RGB image, and a second
flat "id pass" is decoded and compared with the reference instance mask. If the
two disagree on more than a small share of pixels the Blender image is refused
and the caller falls back to the NumPy renderer, so a camera-model or version
mismatch can never produce an image that contradicts its annotations.

Blender is located through, in order: `render.blender_bin`, $BLENDER_BIN,
`blender` on PATH, or a Python interpreter that can `import bpy`
(`render.blender_python` / $BLENDER_PYTHON).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

from ..scene import ID_BACKGROUND, Scene
from . import raster

SCRIPT = Path(__file__).with_name("blender_script.py")
ROUGHNESS = {"floor": 0.85, "wall": 0.9, "ceiling": 0.9, "cardboard": 0.8, "plastic": 0.35, "drum": 0.3,
             "pallet": 0.85, "rack_post": 0.4, "rack_board": 0.7, "robot_body": 0.45, "robot_deck": 0.4,
             "beacon": 0.3, "screen": 0.6, "door": 0.6, "bollard": 0.4}


class BlenderUnavailable(RuntimeError):
    pass


def find_blender(cfg: Dict[str, Any]) -> List[str]:
    """Command prefix that runs blender_script.py, or raise BlenderUnavailable."""
    binary = cfg.get("blender_bin") or os.environ.get("BLENDER_BIN") or shutil.which("blender")
    if binary and Path(binary).exists():
        return [str(binary), "-b", "--factory-startup", "-noaudio", "-P", str(SCRIPT), "--"]
    py = cfg.get("blender_python") or os.environ.get("BLENDER_PYTHON")
    if py and Path(py).exists():
        return [str(py), str(SCRIPT)]
    try:
        import bpy  # noqa: F401
        return [sys.executable, str(SCRIPT)]
    except Exception:
        raise BlenderUnavailable("no blender binary and no Python with the bpy module was found") from None


def export_job(scene: Scene, mesh: raster.Mesh, engine: str, tmp: Path) -> Dict[str, Any]:
    """One Blender mesh per part of the reference mesh (identical vertices), plus thin floor-grid strips."""
    parts = []
    order = np.argsort(mesh.part, kind="stable")
    names = raster.MATERIALS
    for pidx in np.unique(mesh.part):
        tri_idx = order[mesh.part[order] == pidx]
        tris = mesh.tris[tri_idx]
        mat = names[int(mesh.part_mat[pidx])]
        parts.append({"vertices": tris.reshape(-1, 3).round(6).tolist(),
                      "faces": [[3 * i, 3 * i + 1, 3 * i + 2] for i in range(len(tris))],
                      "color": [float(v) for v in mesh.part_color[pidx]], "roughness": ROUGHNESS.get(mat, 0.7),
                      "iid": int(mesh.inst[tri_idx[0]]), "material": mat})
    room = scene.room
    floor_col = [0.62 * c for c in scene.appearance.get("floor_color", [0.56, 0.56, 0.54])]
    half, z = 0.014, 0.002
    for x in np.arange(np.ceil(room["x_min"]), room["x_max"] + 1e-9):
        v = [[x - half, room["y_min"], z], [x + half, room["y_min"], z], [x + half, room["y_max"], z], [x - half, room["y_max"], z]]
        parts.append({"vertices": v, "faces": [[0, 1, 2], [0, 2, 3]], "color": floor_col, "roughness": 0.85,
                      "iid": 1, "material": "grid"})
    for y in np.arange(np.ceil(room["y_min"]), room["y_max"] + 1e-9):
        v = [[room["x_min"], y - half, z], [room["x_max"], y - half, z], [room["x_max"], y + half, z], [room["x_min"], y + half, z]]
        parts.append({"vertices": v, "faces": [[0, 1, 2], [0, 2, 3]], "color": floor_col, "roughness": 0.85,
                      "iid": 1, "material": "grid"})
    cam = scene.camera
    return {"parts": parts, "engine": engine,
            "camera": {"position": list(cam.position), "rotation_world_to_cam": cam.rotation().tolist(),
                       "fov_y_deg": cam.fov_y_deg, "width": cam.width, "height": cam.height},
            "light": scene.light, "beauty_path": str(tmp / "beauty.png"), "id_path": str(tmp / "ids.png"),
            "result_path": str(tmp / "result.json")}


def decode_ids(img: np.ndarray) -> np.ndarray:
    """Inverse of blender_script.id_color: three base-6 digits in the 8-bit channels."""
    q = np.clip(np.rint(img[:, :, :3].astype(np.float32) / 51.0), 0, 5).astype(np.int32)
    return q[:, :, 0] + 6 * q[:, :, 1] + 36 * q[:, :, 2]


def silhouette_agreement(ids: np.ndarray, reference: np.ndarray) -> Dict[str, Any]:
    agree = float((ids == reference).mean())
    ious = {}
    for iid in np.unique(reference):
        if iid < 10:
            continue
        a, b = ids == iid, reference == iid
        union = int((a | b).sum())
        if union >= 150:
            ious[int(iid)] = float((a & b).sum() / union)
    return {"pixel_agreement": round(agree, 5), "min_object_iou": round(min(ious.values()), 4) if ious else None,
            "mean_object_iou": round(float(np.mean(list(ious.values()))), 4) if ious else None}


def render(scene: Scene, cfg: Dict[str, Any], reference_mask: Optional[np.ndarray] = None) -> Tuple[np.ndarray, Dict[str, Any]]:
    cmd = find_blender(cfg)
    mesh = raster.build_mesh(scene)
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="visiprobe_blender_") as tmp:
        tmp_path = Path(tmp)
        job = export_job(scene, mesh, str(cfg.get("blender_engine", "eevee")).lower(), tmp_path)
        (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
        proc = subprocess.run(cmd + [str(tmp_path / "job.json")], capture_output=True, text=True,
                              timeout=float(cfg.get("blender_timeout", 300)))
        if not Path(job["result_path"]).exists() or not Path(job["beauty_path"]).exists():
            tail = (proc.stderr or proc.stdout or "")[-400:]
            raise RuntimeError(f"Blender produced no image (exit {proc.returncode}): {tail}")
        result = json.loads(Path(job["result_path"]).read_text(encoding="utf-8"))
        rgb = np.asarray(Image.open(job["beauty_path"]).convert("RGB")).copy()
        info: Dict[str, Any] = {"blender_engine": result["engine"], "blender_version": result.get("blender_version"),
                                "blender_seconds": round(time.time() - t0, 2)}
        if reference_mask is not None:
            if not result.get("id_pass") or not Path(job["id_path"]).exists():
                raise RuntimeError("Blender id pass failed, cannot verify the image against the reference masks")
            ids = decode_ids(np.asarray(Image.open(job["id_path"]).convert("RGB")))
            info.update(silhouette_agreement(ids, reference_mask))
            floor = float(cfg.get("blender_min_agreement", 0.985))
            if info["pixel_agreement"] < floor:
                raise RuntimeError(f"Blender silhouettes disagree with the reference masks "
                                   f"(pixel agreement {info['pixel_agreement']:.4f} < {floor})")
    if rgb.shape[:2] != (scene.camera.height, scene.camera.width):
        raise RuntimeError(f"unexpected Blender image size {rgb.shape}")
    return rgb, info
