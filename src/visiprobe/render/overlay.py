"""Label tags: every referable object gets a randomized identifier drawn onto the image.

Tags are anchored at the point of the *visible* mask that is farthest from the
mask boundary, so a tag is never ambiguous about which object it names. Small
objects get the tag next to them with a leader line. Placement is deterministic.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

_FONT_CACHE: Dict[int, ImageFont.ImageFont] = {}


def get_font(size: int) -> ImageFont.ImageFont:
    if size not in _FONT_CACHE:
        try:
            _FONT_CACHE[size] = ImageFont.load_default(size=size)
        except TypeError:  # very old Pillow
            _FONT_CACHE[size] = ImageFont.load_default()
    return _FONT_CACHE[size]


def _overlaps(box, boxes, margin=2) -> bool:
    x0, y0, x1, y1 = box
    for bx0, by0, bx1, by1 in boxes:
        if x0 < bx1 + margin and bx0 < x1 + margin and y0 < by1 + margin and by0 < y1 + margin:
            return True
    return False


def plan_labels(mask: np.ndarray, labelled: List[Tuple[str, int, str]], font_size: int = 15,
                min_pixels: int = 90) -> Dict[str, dict]:
    """Decide where each tag goes.

    labelled: list of (uid, instance_id, label text). Returns uid -> placement dict.
    """
    h, w = mask.shape
    font = get_font(font_size)
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    cands = []
    for uid, iid, text in labelled:
        m = (mask == iid)
        n = int(m.sum())
        if n < min_pixels:
            continue
        padded = np.pad(m.astype(np.uint8), 1)
        dist = cv2.distanceTransform(padded, cv2.DIST_L2, 5)[1:-1, 1:-1]
        ay, ax = np.unravel_index(int(np.argmax(dist)), dist.shape)
        l, t, r, b = probe.textbbox((0, 0), text, font=font)
        cands.append(dict(uid=uid, iid=iid, text=text, pixels=n, anchor=(int(ax), int(ay)),
                          radius=float(dist[ay, ax]), tw=int(r - l) + 8, th=int(b - t) + 6, mask=m))
    cands.sort(key=lambda c: (c["pixels"], c["uid"]))   # small objects first: fewest options

    placed: Dict[str, dict] = {}
    boxes: List[Tuple[int, int, int, int]] = []
    anchors = [c["anchor"] for c in cands]
    for c in cands:
        ax, ay = c["anchor"]
        tw, th = c["tw"], c["th"]
        options = []
        if c["radius"] >= th * 0.6 and c["pixels"] >= 4.0 * tw * th:
            options.append(("inside", ax, ay))
        reach = int(c["radius"]) + th // 2 + 6
        for k in (1.0, 1.6, 2.3):
            dy, dx = int(reach * k), int((c["radius"] + tw // 2 + 6) * k)
            options += [("leader", ax, ay - dy), ("leader", ax, ay + dy), ("leader", ax + dx, ay),
                        ("leader", ax - dx, ay), ("leader", ax + dx, ay - dy), ("leader", ax - dx, ay - dy),
                        ("leader", ax + dx, ay + dy), ("leader", ax - dx, ay + dy)]
        if not options or options[0][0] != "inside":
            options.append(("inside", ax, ay))
        choice = None
        for mode, cx, cy in options:
            box = (cx - tw // 2, cy - th // 2, cx - tw // 2 + tw, cy - th // 2 + th)
            if box[0] < 1 or box[1] < 1 or box[2] > w - 1 or box[3] > h - 1:
                continue
            if _overlaps(box, boxes):
                continue
            if any((other != (ax, ay)) and box[0] - 3 <= other[0] <= box[2] + 3 and box[1] - 3 <= other[1] <= box[3] + 3
                   for other in anchors):
                continue
            choice = (mode, box)
            break
        if choice is None:
            continue
        mode, box = choice
        boxes.append(box)
        placed[c["uid"]] = dict(placed=True, label=c["text"], anchor=[ax, ay], box=list(box), mode=mode)
    return placed


def tag_cover_fractions(mask: np.ndarray, placements: Dict[str, dict], ids: Dict[str, int]) -> Dict[str, float]:
    """Share of each object's visible pixels hidden under any tag."""
    cover = np.zeros(mask.shape, bool)
    for p in placements.values():
        x0, y0, x1, y1 = p["box"]
        cover[y0:y1, x0:x1] = True
    out = {}
    for uid, iid in ids.items():
        m = mask == iid
        n = int(m.sum())
        out[uid] = float((m & cover).sum() / n) if n else 0.0
    return out


def draw_labels(rgb: np.ndarray, placements: Dict[str, dict], font_size: int = 15) -> np.ndarray:
    img = Image.fromarray(rgb).convert("RGB")
    draw = ImageDraw.Draw(img)
    font = get_font(font_size)
    for uid in sorted(placements):
        p = placements[uid]
        x0, y0, x1, y1 = p["box"]
        ax, ay = p["anchor"]
        if p["mode"] == "leader":
            cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            draw.line([(ax, ay), (cx, cy)], fill=(0, 0, 0), width=3)
            draw.line([(ax, ay), (cx, cy)], fill=(255, 255, 255), width=1)
            draw.ellipse([ax - 3, ay - 3, ax + 3, ay + 3], fill=(255, 255, 255), outline=(0, 0, 0))
    for uid in sorted(placements):
        p = placements[uid]
        x0, y0, x1, y1 = p["box"]
        draw.rounded_rectangle([x0, y0, x1 - 1, y1 - 1], radius=4, fill=(255, 255, 255), outline=(0, 0, 0), width=1)
        l, t, r, b = draw.textbbox((0, 0), p["label"], font=font)
        draw.text((x0 + ((x1 - x0) - (r - l)) / 2 - l, y0 + ((y1 - y0) - (b - t)) / 2 - t), p["label"],
                  fill=(0, 0, 0), font=font)
    return np.asarray(img)


def highlight_objects(rgb: np.ndarray, mask: np.ndarray, iids: List[int],
                      colors: Optional[List[Tuple[int, int, int]]] = None) -> np.ndarray:
    """Outline the given instances (used by the dashboard and failure visualisations)."""
    palette = colors or [(255, 60, 60), (60, 200, 255), (80, 255, 120), (255, 200, 40), (220, 90, 255), (255, 140, 60)]
    out = rgb.copy()
    for k, iid in enumerate(iids):
        m = (mask == iid).astype(np.uint8)
        if not m.any():
            continue
        contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(out, contours, -1, (0, 0, 0), 5)
        cv2.drawContours(out, contours, -1, palette[k % len(palette)], 2)
    return out


def colorize_mask(mask: np.ndarray) -> np.ndarray:
    """Stable pseudo-colour view of an instance mask."""
    lut = np.zeros((256, 3), np.uint8)
    for i in range(256):
        lut[i] = [(i * 67 + 40) % 256, (i * 151 + 90) % 256, (i * 29 + 170) % 256]
    lut[0], lut[1], lut[2], lut[3] = (0, 0, 0), (70, 70, 70), (110, 110, 120), (40, 40, 50)
    return lut[mask]


def colorize_depth(depth: np.ndarray) -> np.ndarray:
    valid = depth > 0
    if not valid.any():
        return np.zeros(depth.shape + (3,), np.uint8)
    lo, hi = float(depth[valid].min()), float(np.percentile(depth[valid], 99))
    norm = np.clip((depth - lo) / max(hi - lo, 1e-6), 0, 1)
    img = cv2.applyColorMap((255 - norm * 255).astype(np.uint8), cv2.COLORMAP_TURBO)[:, :, ::-1].copy()
    img[~valid] = 0
    return img
