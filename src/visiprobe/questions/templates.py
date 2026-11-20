"""Rule-based question templates.

Each template has
  * `propose(gv, rng, cfg)`  -> candidate object tuples drawn from verified relations,
  * `build(cand, gv, cfg)`   -> question text, options, reference answer and the
                               observability contract, or raises `Reject` with a reason.

Reference answers come only from the ground-truth engine's relations (`GTView`).
No language model is involved anywhere in this file.

Scope "base" templates ask about view-invariant facts (support, gaps, nearest
object) and are instantiated for every camera of a base scene, which is what
makes the camera-variation experiment possible. Scope "view" templates depend
on the viewpoint (left/right, occlusion).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from ..ground_truth import engine
from ..scene import CLASS_NAMES, Scene

YES, NO = "yes", "no"
FLOOR_OPT, NOTHING_OPT = "the floor", "nothing"
ABSTAIN = "ABSTAIN"
CLEAR_VIS = 0.985           # an object this visible counts as "not occluded"
COLOR_NAMES = ["red", "blue", "green", "yellow", "purple", "white"]


class Reject(Exception):
    def __init__(self, reason: str, detail: str = ""):
        super().__init__(reason)
        self.reason, self.detail = reason, detail


@dataclass
class Candidate:
    template: str
    refs: Dict[str, Any]
    params: Dict[str, Any] = field(default_factory=dict)

    def key(self) -> str:
        blob = json.dumps([self.template, self.refs, self.params], sort_keys=True, default=str)
        return hashlib.sha1(blob.encode()).hexdigest()[:10]


class GTView:
    """Read-only lookup over one view's annotations plus the scene geometry."""

    def __init__(self, scene: Scene, ann: Dict[str, Any]):
        self.scene, self.ann = scene, ann
        self.obj = {o["uid"]: o for o in ann["objects"]}
        rel = ann["relations"]
        self.parents: Dict[str, List[str]] = rel["parents"]
        self.children: Dict[str, List[str]] = rel["children"]
        self.stack_above: Dict[str, List[str]] = rel["stack_above"]
        self.contact = {frozenset((c["a"], c["b"])): c["kind"] for c in rel["contacts"]}
        self.gaps = {frozenset((g["a"], g["b"])): g for g in rel["gaps"]}
        self.occ = {(r["occluded"], r["occluder"]): r for r in rel["occlusion"]}

    def so(self, uid: str):
        return self.scene.get(uid)

    def label(self, uid: str) -> str:
        return self.obj[uid]["label"]

    def vis(self, uid: str) -> float:
        return float(self.obj[uid]["effective_visibility"])

    def occluded(self, uid: str) -> float:
        return 1.0 - float(self.obj[uid]["visibility"])

    def tagged(self, uid: str) -> bool:
        return bool(self.obj[uid]["label_tag"].get("placed"))

    def in_frame(self, uid: str) -> bool:
        return self.obj[uid]["in_frame_fraction"] >= 0.97 and not self.obj[uid]["behind_camera"]

    def of_role(self, *roles: str) -> List[str]:
        return [o.uid for o in self.scene.objects if o.role in roles]

    def floor_standing(self, *roles: str) -> List[str]:
        return [o.uid for o in self.scene.objects if o.role in roles and o.bottom < 0.02 and o.collides]

    def occ_frac(self, occluded: str, occluder: str) -> float:
        r = self.occ.get((occluded, occluder))
        return float(r["fraction_of_occluded"]) if r else 0.0


def _obs(named=(), silent=(), base_of=(), hidden_decisive=(), adjacent=(), floor_gap=()) -> Dict[str, Any]:
    return {"named": list(named), "silent": list(silent), "base_of": list(base_of),
            "hidden_decisive": list(hidden_decisive), "adjacent": [list(p) for p in adjacent],
            "floor_gap": [list(p) for p in floor_gap]}


def _pick(rng: np.random.Generator, pool: List[str], k: int) -> List[str]:
    return [str(v) for v in rng.choice(pool, size=k, replace=False)] if len(pool) >= k else []


def _collect(make: Callable[[], Optional[Candidate]], build, gv, cfg, limit: int = 2, tries: int = 30) -> List[Candidate]:
    out, seen = [], set()
    for _ in range(tries):
        cand = make()
        if cand is None or cand.key() in seen:
            continue
        seen.add(cand.key())
        try:
            build(cand, gv, cfg)
        except Reject:
            continue
        out.append(cand)
        if len(out) >= limit:
            break
    return out


def _m(cfg) -> Dict[str, float]:
    return cfg["questions"]["margins"]


# ==========================================================================
# SPATIAL
# ==========================================================================
def _build_closest(cand, gv, cfg, anchor_phrase: str):
    anchor, options = cand.refs["anchor"], cand.refs["options"]
    a = gv.so(anchor)
    dist = {u: engine.floor_distance(a, gv.so(u)) for u in options}
    by_surface = sorted(options, key=lambda u: dist[u][1])
    by_centre = sorted(options, key=lambda u: dist[u][0])
    best = by_surface[0]
    ratio = _m(cfg)["distance_ratio"]
    ms = dist[by_surface[1]][1] / max(dist[best][1], 0.05)
    mc = dist[by_centre[1]][0] / max(dist[by_centre[0]][0], 0.05)
    if by_centre[0] != best or ms < ratio or mc < ratio:
        raise Reject("ambiguous_margin", f"surface ratio {ms:.2f}, centre ratio {mc:.2f}")
    q = (f"Which of the listed objects is closest to the {anchor_phrase} tagged {gv.label(anchor)}? "
         f"Compare distances along the floor.")
    return {
        "question": q, "options": [gv.label(u) for u in options], "answer": gv.label(best),
        "answer_type": "choice", "method": "euclidean_floor_distance",
        "observability": _obs(named=[anchor] + options),
        "evidence": {"anchor": gv.label(anchor),
                     "distances_m": {gv.label(u): {"centre": round(dist[u][0], 3), "surface": round(dist[u][1], 3)} for u in options},
                     "margin_ratio_surface": round(ms, 3), "margin_ratio_centre": round(mc, 3)},
    }


def _propose_closest(gv, rng, cfg, role: str):
    anchors = gv.of_role(role)
    pool = [u for u in gv.floor_standing("item", "structure")]
    if not anchors or len(pool) < 3:
        return lambda: None
    k = min(int(cfg["questions"]["option_count"]), len(pool))
    return lambda: Candidate("", {"anchor": anchors[0], "options": _pick(rng, pool, k)})


def b_closest_to_robot(c, gv, cfg):
    return _build_closest(c, gv, cfg, "mobile robot")


def p_closest_to_robot(gv, rng, cfg):
    return _collect(_propose_closest(gv, rng, cfg, "robot"), b_closest_to_robot, gv, cfg)


def b_nearest_to_entrance(c, gv, cfg):
    return _build_closest(c, gv, cfg, "entrance doorway")


def p_nearest_to_entrance(gv, rng, cfg):
    return _collect(_propose_closest(gv, rng, cfg, "entrance"), b_nearest_to_entrance, gv, cfg)


def b_left_of(c, gv, cfg):
    a, b = c.refs["a"], c.refs["b"]
    oa, ob = gv.obj[a], gv.obj[b]
    if not oa["mask_centroid"] or not ob["mask_centroid"]:
        raise Reject("referent_not_visible")
    du = ob["mask_centroid"][0] - oa["mask_centroid"][0]
    dx = ob["camera_xyz"][0] - oa["camera_xyz"][0]
    if abs(du) < _m(cfg)["left_right_px"] or abs(dx) < 0.3 or (du > 0) != (dx > 0):
        raise Reject("ambiguous_margin", f"du={du:.1f}px dx={dx:.2f}m")
    q = (f"From the camera's viewpoint, is object {gv.label(a)} to the left of object {gv.label(b)}?")
    return {"question": q, "options": [YES, NO], "answer": YES if du > 0 else NO, "answer_type": "yesno",
            "method": "camera_frame_x_coordinate", "observability": _obs(named=[a, b]),
            "evidence": {"camera_x_m": {gv.label(a): oa["camera_xyz"][0], gv.label(b): ob["camera_xyz"][0]},
                         "image_centroid_u_px": {gv.label(a): oa["mask_centroid"][0], gv.label(b): ob["mask_centroid"][0]}}}


def p_left_of(gv, rng, cfg):
    pool = [u for u in gv.of_role("item", "structure", "robot") if gv.tagged(u) and gv.vis(u) >= 0.5]
    pairs = _collect(lambda: (lambda p: Candidate("", {"a": p[0], "b": p[1]}) if p else None)(_pick(rng, pool, 2)),
                     b_left_of, gv, cfg)
    # asking the same pair the other way round flips the answer, so both answers are always on offer
    return pairs + [Candidate("", {"a": c.refs["b"], "b": c.refs["a"]}) for c in pairs]


def b_farther(c, gv, cfg):
    a, b = c.refs["a"], c.refs["b"]
    oa, ob = gv.obj[a], gv.obj[b]
    if oa["median_depth"] is None or ob["median_depth"] is None:
        raise Reject("referent_not_visible")
    da, db = oa["distance_to_camera"], ob["distance_to_camera"]
    far, near = (a, b) if da > db else (b, a)
    r_centre = max(da, db) / max(min(da, db), 1e-6)
    r_depth = gv.obj[far]["median_depth"] / max(gv.obj[near]["median_depth"], 1e-6)
    if r_centre < _m(cfg)["depth_ratio"] or r_depth < 1.08:
        raise Reject("ambiguous_margin", f"centre ratio {r_centre:.2f}, visible depth ratio {r_depth:.2f}")
    q = f"Which object is farther from the camera: {gv.label(a)} or {gv.label(b)}?"
    return {"question": q, "options": [gv.label(a), gv.label(b)], "answer": gv.label(far), "answer_type": "choice",
            "method": "camera_euclidean_distance", "observability": _obs(named=[a, b]),
            "evidence": {"distance_to_camera_m": {gv.label(a): da, gv.label(b): db},
                         "median_visible_depth_m": {gv.label(a): oa["median_depth"], gv.label(b): ob["median_depth"]},
                         "margin_ratio": round(r_centre, 3)}}


def p_farther(gv, rng, cfg):
    pool = [u for u in gv.of_role("item", "structure", "robot") if gv.tagged(u) and gv.vis(u) >= 0.5]
    return _collect(lambda: (lambda p: Candidate("", {"a": p[0], "b": p[1]}) if p else None)(_pick(rng, pool, 2)),
                    b_farther, gv, cfg)


# ==========================================================================
# OCCLUSION (view scope; pixel evidence)
# ==========================================================================
def _occ_pool(gv) -> List[str]:
    return [u for u in gv.of_role("item", "structure", "robot")
            if gv.tagged(u) and gv.in_frame(u) and gv.obj[u]["pixels_visible"] >= 200]


def _state(gv, u: str) -> str:
    f = gv.occluded(u)
    if f <= 1.0 - CLEAR_VIS:
        return "clear"
    if 0.15 <= f <= 0.78:
        return "partial"
    return "unclear"


def b_which_partially_hidden(c, gv, cfg):
    opts = c.refs["options"]
    states = {u: _state(gv, u) for u in opts}
    partial = [u for u in opts if states[u] == "partial"]
    if len(partial) != 1 or any(s == "unclear" for s in states.values()):
        raise Reject("ambiguous_margin", str(states))
    q = "Exactly one of the listed objects is partially hidden behind another object. Which one?"
    return {"question": q, "options": [gv.label(u) for u in opts], "answer": gv.label(partial[0]),
            "answer_type": "choice", "method": "amodal_vs_visible_mask_ratio", "observability": _obs(named=opts),
            "evidence": {"occluded_fraction": {gv.label(u): round(gv.occluded(u), 3) for u in opts}}}


def p_which_partially_hidden(gv, rng, cfg):
    pool = _occ_pool(gv)
    part = [u for u in pool if _state(gv, u) == "partial"]
    clear = [u for u in pool if _state(gv, u) == "clear"]
    if not part or len(clear) < 2:
        return []

    def make():
        opts = _pick(rng, part, 1) + _pick(rng, clear, min(3, len(clear)))
        return Candidate("", {"options": [str(v) for v in rng.permutation(opts)]})
    return _collect(make, b_which_partially_hidden, gv, cfg)


FRACTION_BINS = [("none of it (fully visible)", 0.0, 0.015), ("less than half of it", 0.12, 0.40),
                 ("more than half of it", 0.60, 0.92)]


def b_hidden_fraction(c, gv, cfg):
    t = c.refs["target"]
    f = gv.occluded(t)
    hit = [name for name, lo, hi in FRACTION_BINS if lo <= f <= hi]
    if not hit or not gv.in_frame(t):
        raise Reject("ambiguous_margin", f"occluded fraction {f:.3f} is near a bin edge")
    q = (f"How much of object {gv.label(t)} is hidden behind other objects, as seen from the camera? "
         f"Consider only the part of it that would be visible if nothing stood in front.")
    return {"question": q, "options": [b[0] for b in FRACTION_BINS], "answer": hit[0], "answer_type": "choice",
            "method": "per_pixel_visibility_ratio", "observability": _obs(named=[t]),
            "evidence": {"occluded_fraction": round(f, 4), "pixels_visible": gv.obj[t]["pixels_visible"],
                         "pixels_amodal": gv.obj[t]["pixels_amodal"],
                         "occluders": {gv.label(b): n for b, n in gv.obj[t]["occluded_by"].items()}}}


def p_hidden_fraction(gv, rng, cfg):
    pool = _occ_pool(gv)
    by_bin: Dict[str, List[str]] = {}
    for u in pool:
        for name, lo, hi in FRACTION_BINS:
            if lo <= gv.occluded(u) <= hi:
                by_bin.setdefault(name, []).append(u)
    # one candidate per answer that this view can support; selection balances them across the dataset
    return [Candidate("", {"target": str(rng.choice(by_bin[b[0]]))}) for b in FRACTION_BINS if by_bin.get(b[0])]


def b_occluder_identity(c, gv, cfg):
    t, opts = c.refs["target"], c.refs["options"]
    rec = gv.obj[t]
    hidden = rec["pixels_amodal"] - rec["pixels_visible"]
    f = gv.occluded(t)
    if not (0.15 <= f <= 0.80) or hidden <= 0:
        raise Reject("ambiguous_margin", f"occluded fraction {f:.3f}")
    occ = rec["occluded_by"]
    main = max(occ, key=occ.get) if occ else None
    if main is None or main not in opts or occ[main] < 0.9 * hidden:
        raise Reject("no_dominant_occluder")
    if any(n > 0.10 * occ[main] for b, n in occ.items() if b != main):
        raise Reject("multiple_occluders")
    if any(u != main and occ.get(u, 0) > 0 for u in opts):
        raise Reject("distractor_also_occludes")
    q = f"Object {gv.label(t)} is partially hidden. Which of the listed objects is hiding part of it from the camera?"
    return {"question": q, "options": [gv.label(u) for u in opts], "answer": gv.label(main), "answer_type": "choice",
            "method": "depth_ordered_mask_overlap", "observability": _obs(named=[t] + opts),
            "evidence": {"occluded_fraction": round(f, 4), "pixels_hidden_by": {gv.label(b): n for b, n in occ.items()},
                         "distance_to_camera_m": {gv.label(u): gv.obj[u]["distance_to_camera"] for u in [t] + opts}}}


def p_occluder_identity(gv, rng, cfg):
    pool = _occ_pool(gv)
    out = []
    for t in [str(v) for v in rng.permutation(pool)]:
        occ = gv.obj[t]["occluded_by"]
        if not occ or not (0.15 <= gv.occluded(t) <= 0.80):
            continue
        main = max(occ, key=occ.get)
        if main not in pool:
            continue
        others = [u for u in pool if u not in (t, main) and occ.get(u, 0) == 0]
        # prefer distractors that are nearer to the camera than the target: depth order alone must not suffice
        others.sort(key=lambda u: (gv.obj[u]["distance_to_camera"] > gv.obj[t]["distance_to_camera"], str(rng.random())))
        if len(others) < 2:
            continue
        opts = [str(v) for v in rng.permutation([main] + others[:3])]
        cand = Candidate("", {"target": t, "options": opts})
        try:
            b_occluder_identity(cand, gv, cfg)
            out.append(cand)
        except Reject:
            continue
        if len(out) >= 2:
            break
    return out


def b_depth_vs_occlusion(c, gv, cfg):
    front, back = c.refs["front"], c.refs["back"]
    of, ob = gv.obj[front], gv.obj[back]
    if of["distance_to_camera"] * 1.08 > ob["distance_to_camera"]:
        raise Reject("ambiguous_margin", "front object is not clearly nearer")
    frac = gv.occ_frac(back, front)
    if frac >= 0.12:
        ans = YES
    elif frac == 0.0 and gv.occ_frac(front, back) == 0.0:
        ans = NO
    else:
        raise Reject("ambiguous_margin", f"overlap fraction {frac:.3f}")
    q = (f"Object {gv.label(front)} is nearer to the camera than object {gv.label(back)}. "
         f"Is any part of {gv.label(back)} hidden behind {gv.label(front)} in this image?")
    return {"question": q, "options": [YES, NO], "answer": ans, "answer_type": "yesno",
            "method": "depth_ordered_mask_overlap", "observability": _obs(named=[front, back]),
            "evidence": {"fraction_of_back_object_hidden_by_front": round(frac, 4),
                         "distance_to_camera_m": {gv.label(front): of["distance_to_camera"], gv.label(back): ob["distance_to_camera"]},
                         "note": "nearer-to-camera does not imply occlusion; the answer is decided per pixel"}}


def p_depth_vs_occlusion(gv, rng, cfg):
    pool = _occ_pool(gv)
    yes, no = [], []
    for back in pool:
        for front in pool:
            if front == back or gv.obj[front]["distance_to_camera"] * 1.08 > gv.obj[back]["distance_to_camera"]:
                continue
            frac = gv.occ_frac(back, front)
            if frac >= 0.12:
                yes.append((front, back))
            elif frac == 0.0 and gv.occ_frac(front, back) == 0.0:
                ca, cb = gv.obj[front]["mask_centroid"], gv.obj[back]["mask_centroid"]
                no.append((float(np.hypot(ca[0] - cb[0], ca[1] - cb[1])), front, back))
    no.sort()
    no_pairs = [(f, b) for _, f, b in no[:6]]        # hard negatives: close together in the image
    first, second = (yes, no_pairs) if rng.random() < 0.5 else (no_pairs, yes)
    out = []
    for group in (first, second):
        if group:
            f, b = group[int(rng.integers(len(group)))]
            out.append(Candidate("", {"front": f, "back": b}))
    return out


def b_count_occluded(c, gv, cfg):
    opts = c.refs["options"]
    states = {u: _state(gv, u) for u in opts}
    if any(s == "unclear" for s in states.values()):
        raise Reject("ambiguous_margin", str(states))
    n = sum(1 for s in states.values() if s == "partial")
    labels = ", ".join(gv.label(u) for u in opts)
    q = f"How many of these objects are partially hidden behind another object: {labels}?"
    return {"question": q, "options": [str(i) for i in range(len(opts) + 1)], "answer": str(n),
            "answer_type": "integer", "method": "amodal_vs_visible_mask_ratio", "observability": _obs(named=opts),
            "evidence": {"occluded_fraction": {gv.label(u): round(gv.occluded(u), 3) for u in opts}}}


def p_count_occluded(gv, rng, cfg):
    pool = [u for u in _occ_pool(gv) if _state(gv, u) != "unclear"]
    if len(pool) < 3:
        return []
    k = min(4, len(pool))
    out, seen = [], set()
    for _ in range(40):                     # keep one option set per distinct count
        opts = _pick(rng, pool, k)
        n = sum(1 for u in opts if _state(gv, u) == "partial")
        if n not in seen:
            seen.add(n)
            out.append(Candidate("", {"options": opts}))
    return out


def b_which_is_behind(c, gv, cfg):
    occluder, opts = c.refs["occluder"], c.refs["options"]
    fr = {u: gv.occ_frac(u, occluder) for u in opts}
    hit = [u for u in opts if fr[u] >= 0.12]
    if len(hit) != 1 or any(0.0 < fr[u] < 0.12 for u in opts):
        raise Reject("ambiguous_margin", str(fr))
    if gv.vis(hit[0]) < 0.25:
        raise Reject("ambiguous_margin", "occluded object barely visible")
    q = f"Which of the listed objects is partly hidden behind object {gv.label(occluder)}, as seen from the camera?"
    return {"question": q, "options": [gv.label(u) for u in opts], "answer": gv.label(hit[0]), "answer_type": "choice",
            "method": "depth_ordered_mask_overlap", "observability": _obs(named=[occluder] + opts),
            "evidence": {"fraction_hidden_by_occluder": {gv.label(u): round(fr[u], 4) for u in opts},
                         "occluder_class": gv.obj[occluder]["class_name"]}}


def p_which_is_behind(gv, rng, cfg):
    pool = _occ_pool(gv)
    occluders = [u for u in gv.of_role("item", "structure", "robot", "occluder") if gv.tagged(u)]
    out = []
    for occ in [str(v) for v in rng.permutation(occluders)]:
        behind = [u for u in pool if u != occ and gv.occ_frac(u, occ) >= 0.12 and gv.vis(u) >= 0.25]
        free = [u for u in pool if u != occ and gv.occ_frac(u, occ) == 0.0]
        if not behind or len(free) < 2:
            continue
        opts = [str(v) for v in rng.permutation([str(rng.choice(behind))] + _pick(rng, free, min(3, len(free))))]
        cand = Candidate("", {"occluder": occ, "options": opts})
        try:
            b_which_is_behind(cand, gv, cfg)
            out.append(cand)
        except Reject:
            continue
        if len(out) >= 2:
            break
    return out


# ==========================================================================
# PHYSICAL (base scope; contact geometry, verified with PyBullet)
# ==========================================================================
def b_supports_which(c, gv, cfg):
    child = c.refs["child"]
    parents = gv.parents.get(child, [])
    if len(parents) != 1:
        raise Reject("non_unique_support", str(parents))
    parent = parents[0]
    options, uids = [], []
    for tok in c.params["order"]:
        if tok == "@floor":
            options.append(FLOOR_OPT)
        elif tok == "@phantom":
            options.append(c.params["phantom"])
        else:
            options.append(gv.label(tok)); uids.append(tok)
    if parent != engine.FLOOR and parent not in uids:
        raise Reject("support_changed")
    ans = FLOOR_OPT if parent == engine.FLOOR else gv.label(parent)
    q = (f"What is directly underneath object {gv.label(child)}, bearing its weight? "
         f"Answer \"{FLOOR_OPT}\" if it stands directly on the floor.")
    obs = _obs(named=[child], base_of=[child], hidden_decisive=[] if parent == engine.FLOOR else [parent],
               adjacent=[] if parent == engine.FLOOR else [[child, parent]])
    return {"question": q, "options": options, "answer": ans, "answer_type": "choice",
            "method": "contact_geometry+pybullet", "observability": obs,
            "evidence": {"child": gv.label(child), "supporter": ans, "child_bottom_z_m": gv.obj[child]["bottom_z"],
                         "supporter_top_z_m": 0.0 if parent == engine.FLOOR else None,
                         "support_uid": parent}}


def p_supports_which(gv, rng, cfg):
    movable = [u for u in gv.of_role("item") if len(gv.parents.get(u, [])) == 1]
    stacked = [u for u in movable if gv.parents[u][0] != engine.FLOOR]
    floor = [u for u in movable if gv.parents[u][0] == engine.FLOOR]
    labelled = gv.of_role("item", "structure")
    phantom = gv.scene.meta["phantom_labels"][0]

    def maker(pool):
        def make():
            if not pool:
                return None
            child = str(rng.choice(pool))
            parent = gv.parents[child][0]
            near = sorted((u for u in labelled if u not in (child, parent)),
                          key=lambda u: engine.floor_distance(gv.so(child), gv.so(u))[0])
            distract = near[:4]
            k = 2 if parent != engine.FLOOR else 3
            picks = _pick(rng, distract, min(k, len(distract)))
            toks = picks + ([parent] if parent != engine.FLOOR else []) + ["@phantom", "@floor"]
            return Candidate("", {"child": child}, {"order": [str(v) for v in rng.permutation(toks)], "phantom": phantom})
        return make
    # one candidate whose answer is an object and one whose answer is the floor
    return (_collect(maker(stacked), b_supports_which, gv, cfg, limit=2, tries=10)
            + _collect(maker(floor), b_supports_which, gv, cfg, limit=1, tries=8))


def b_on_floor(c, gv, cfg):
    t = c.refs["target"]
    parents = gv.parents.get(t, [])
    if not parents:
        raise Reject("unsupported_object")
    on = engine.FLOOR in parents
    q = f"Is object {gv.label(t)} resting directly on the floor (and not on top of another object)?"
    return {"question": q, "options": [YES, NO], "answer": YES if on else NO, "answer_type": "yesno",
            "method": "contact_geometry+pybullet",
            "observability": _obs(named=[t], base_of=[t], adjacent=[[t, p] for p in parents if p != engine.FLOOR]),
            "evidence": {"bottom_z_m": gv.obj[t]["bottom_z"], "supported_by": [engine.FLOOR if p == engine.FLOOR else gv.label(p) for p in parents]}}


def p_on_floor(gv, rng, cfg):
    items = gv.of_role("item")
    on = [u for u in items if engine.FLOOR in gv.parents.get(u, [])]
    off = [u for u in items if gv.parents.get(u) and engine.FLOOR not in gv.parents[u]]
    return [Candidate("", {"target": u}) for g in (on, off) for u in _pick(rng, g, min(2, len(g)))]


STACK_OPTIONS = ["0", "1", "2 or more"]      # taller stacks are too rare to be answer classes of their own


def stack_answer(count: int) -> str:
    return str(count) if count < 2 else STACK_OPTIONS[2]


def b_stack_count(c, gv, cfg):
    base = c.refs["base"]
    above = gv.stack_above.get(base, [])
    q = (f"How many objects are stacked on top of object {gv.label(base)}? Count every object that rests on it "
         f"directly or on something that rests on it.")
    return {"question": q, "options": list(STACK_OPTIONS), "answer": stack_answer(len(above)), "answer_type": "integer",
            "method": "support_graph_transitive_closure+pybullet",
            "observability": _obs(named=[base], silent=above),
            "evidence": {"objects_above": [gv.label(u) for u in above], "count": len(above)}}


def p_stack_count(gv, rng, cfg):
    by_class: Dict[str, List[str]] = {}
    for u in gv.floor_standing("item", "structure"):
        by_class.setdefault(stack_answer(len(gv.stack_above.get(u, []))), []).append(u)
    # up to two candidates per answer that occurs in the scene, so a scarce answer survives one failed validation
    return [Candidate("", {"base": u}) for cls in STACK_OPTIONS[::-1] for u in _pick(rng, by_class.get(cls, []), min(2, len(by_class.get(cls, []))))]


def b_in_contact(c, gv, cfg):
    a, b = c.refs["a"], c.refs["b"]
    kind = gv.contact.get(frozenset((a, b)))
    d = engine.object_distance_3d(gv.so(a), gv.so(b))
    if kind is None and d < 0.20:
        raise Reject("ambiguous_margin", f"separate but only {d:.3f} m apart")
    q = f"Are objects {gv.label(a)} and {gv.label(b)} physically touching each other?"
    return {"question": q, "options": [YES, NO], "answer": YES if kind else NO, "answer_type": "yesno",
            "method": "contact_geometry+pybullet",
            "observability": _obs(named=[a, b], adjacent=[[a, b]] if kind else []),
            "evidence": {"contact_kind": kind, "surface_distance_m": round(d, 4)}}


def p_in_contact(gv, rng, cfg):
    items = gv.of_role("item", "structure")
    pos = [tuple(sorted(k)) for k in gv.contact if all(u in items for u in k)]
    neg = []
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            if frozenset((a, b)) in gv.contact:
                continue
            d = engine.object_distance_3d(gv.so(a), gv.so(b))
            if 0.20 <= d <= 1.0:
                neg.append((d, a, b))
    neg.sort()
    neg_pairs = [(a, b) for _, a, b in neg[:6]]      # hard negatives: the nearest non-touching pairs
    lateral = [p for p in pos if gv.contact[frozenset(p)] == "lateral"]
    pos_pool = lateral if (lateral and rng.random() < 0.6) else pos
    order = [pos_pool, neg_pairs] if rng.random() < 0.5 else [neg_pairs, pos_pool]
    out = []
    for g in order:
        for k in [int(v) for v in rng.permutation(len(g))[:2]]:       # up to two pairs per answer
            a, b = g[k]
            pair = [a, b] if rng.random() < 0.5 else [b, a]
            out.append(Candidate("", {"a": pair[0], "b": pair[1]}))
    return out


def b_what_rests_on(c, gv, cfg):
    base = c.refs["base"]
    kids = gv.children.get(base, [])
    if len(kids) > 1:
        raise Reject("non_unique_answer")
    opts_u = c.refs["options"]
    if kids and kids[0] not in opts_u:
        raise Reject("support_changed")
    if any(u in gv.stack_above.get(base, []) and u not in kids for u in opts_u):
        raise Reject("indirect_stack_member_in_options")
    options = [gv.label(u) for u in opts_u]
    options.insert(min(int(c.params.get("nothing_pos", len(options))), len(options)), NOTHING_OPT)   # shuffled slot
    ans = gv.label(kids[0]) if kids else NOTHING_OPT
    q = (f"Which of the listed objects rests directly on top of object {gv.label(base)}? "
         f"Answer \"{NOTHING_OPT}\" if nothing rests on it.")
    return {"question": q, "options": options, "answer": ans, "answer_type": "choice",
            "method": "contact_geometry+pybullet",
            "observability": _obs(named=[base], silent=kids, adjacent=[[k, base] for k in kids]),
            "evidence": {"resting_on_it": [gv.label(k) for k in kids], "base_top_z_m": gv.obj[base]["top_z"]}}


def p_what_rests_on(gv, rng, cfg):
    items = gv.of_role("item")
    one = [u for u in items if len(gv.children.get(u, [])) == 1]
    none = [u for u in items if not gv.children.get(u)]
    out = []
    # several bases that carry something (the scarce answer class) and a couple that carry nothing
    for base in _pick(rng, one, min(3, len(one))) + _pick(rng, none, min(2, len(none))):
        kids = gv.children.get(base, [])
        near = sorted((u for u in items if u != base and u not in gv.stack_above.get(base, [])),
                      key=lambda u: engine.floor_distance(gv.so(base), gv.so(u))[0])[:5]
        picks = _pick(rng, near, min(3 - len(kids), len(near)))
        opts = [str(v) for v in rng.permutation(kids + picks)]
        if len(opts) >= 2:
            out.append(Candidate("", {"base": base, "options": opts}, {"nothing_pos": int(rng.integers(0, len(opts) + 1))}))
    return out


# ==========================================================================
# GEOMETRIC (base scope; exact footprint distances)
# ==========================================================================
GEOM_NOTE = ("Consider static geometry only: the narrowest point of the gap, measured along the floor between the "
             "two objects' nearest edges.")


def _gap(gv, a: str, b: str) -> Dict[str, Any]:
    g = gv.gaps.get(frozenset((a, b)))
    if g is None:
        raise Reject("no_gap_record")
    if not g["corridor_free"]:
        raise Reject("corridor_blocked", ",".join(g["blockers"]))
    return g


def _passage_margin_ok(gap: float, need: float, cfg) -> bool:
    m = _m(cfg)
    return abs(gap - need) >= max(m["passage_abs"], m["passage_rel"] * need)


def b_passage_numeric(c, gv, cfg):
    a, b = c.refs["a"], c.refs["b"]
    g = _gap(gv, a, b)
    width, clear = float(c.params["width"]), float(c.params["clearance"])
    need = width + 2 * clear
    if not _passage_margin_ok(g["gap"], need, cfg):
        raise Reject("ambiguous_margin", f"gap {g['gap']:.3f} vs required {need:.3f}")
    q = (f"A robot whose body is {width:.2f} m wide must drive straight through the gap between object "
         f"{gv.label(a)} and object {gv.label(b)}, keeping at least {clear:.2f} m free on each side. "
         f"Is the gap wide enough? {GEOM_NOTE} The floor grid lines are 1 m apart.")
    return {"question": q, "options": [YES, NO], "answer": YES if g["gap"] >= need else NO, "answer_type": "yesno",
            "method": "polygon_distance_vs_required_width",
            "observability": _obs(named=[a, b], floor_gap=[[a, b]]),
            "evidence": {"gap_m": g["gap"], "required_m": round(need, 3), "robot_width_m": width, "clearance_m": clear,
                         "closest_points": [g["closest_a"], g["closest_b"]],
                         "scope": "geometric passage feasibility, not dynamic navigability"}}


def p_passage_numeric(gv, rng, cfg):
    clear = cfg["ground_truth"]["robot_clearance"]
    pairs = [g for g in gv.ann["relations"]["gaps"] if g["corridor_free"] and 0.3 <= g["gap"] <= 3.0
             and all(gv.so(u).role in ("item", "structure") for u in (g["a"], g["b"]))]
    widths = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.5]
    out = []
    want = [YES, NO] if rng.random() < 0.5 else [NO, YES]
    for target in want:
        opts = []
        for g in pairs:
            for w in widths:
                need = w + 2 * clear
                if _passage_margin_ok(g["gap"], need, cfg) and ((g["gap"] >= need) == (target == YES)):
                    opts.append((abs(g["gap"] - need), g["a"], g["b"], w))
        if opts:
            opts.sort()
            _, a, b, w = opts[int(rng.integers(min(4, len(opts))))]     # prefer near-threshold cases
            out.append(Candidate("", {"a": a, "b": b}, {"width": w, "clearance": clear}))
    return out


def b_robot_passage(c, gv, cfg):
    a, b, robot = c.refs["a"], c.refs["b"], c.refs["robot"]
    g = _gap(gv, a, b)
    clear = float(c.params["clearance"])
    rw = float(min(gv.so(robot).size[0], gv.so(robot).size[1]))
    need = rw + 2 * clear
    if not _passage_margin_ok(g["gap"], need, cfg):
        raise Reject("ambiguous_margin", f"gap {g['gap']:.3f} vs required {need:.3f}")
    q = (f"Could the mobile robot tagged {gv.label(robot)} drive straight through the gap between object "
         f"{gv.label(a)} and object {gv.label(b)}, travelling nose-first so that its narrower side must fit, "
         f"with at least {clear:.2f} m free on each side? {GEOM_NOTE}")
    return {"question": q, "options": [YES, NO], "answer": YES if g["gap"] >= need else NO, "answer_type": "yesno",
            "method": "polygon_distance_vs_robot_width",
            "observability": _obs(named=[a, b, robot], floor_gap=[[a, b]]),
            "evidence": {"gap_m": g["gap"], "required_m": round(need, 3), "robot_width_m": round(rw, 3), "clearance_m": clear,
                         "closest_points": [g["closest_a"], g["closest_b"]],
                         "scope": "geometric passage feasibility, not dynamic navigability"}}


def p_robot_passage(gv, rng, cfg):
    robots = gv.of_role("robot")
    if not robots:
        return []
    clear = cfg["ground_truth"]["robot_clearance"]
    rw = float(min(gv.so(robots[0]).size[:2]))
    need = rw + 2 * clear
    pairs = [g for g in gv.ann["relations"]["gaps"] if g["corridor_free"] and 0.25 <= g["gap"] <= 2.6
             and all(gv.so(u).role in ("item", "structure") for u in (g["a"], g["b"]))
             and _passage_margin_ok(g["gap"], need, cfg)]
    yes = [g for g in pairs if g["gap"] >= need]
    no = [g for g in pairs if g["gap"] < need]
    order = [yes, no] if rng.random() < 0.5 else [no, yes]
    out = []
    for grp in order:
        if grp:
            grp = sorted(grp, key=lambda g: abs(g["gap"] - need))[:4]
            g = grp[int(rng.integers(len(grp)))]
            out.append(Candidate("", {"a": g["a"], "b": g["b"], "robot": robots[0]}, {"clearance": clear}))
    return out


GAP_BINS = [("less than 0.5 m", 0.0, 0.5), ("between 0.5 m and 1 m", 0.5, 1.0),
            ("between 1 m and 2 m", 1.0, 2.0), ("more than 2 m", 2.0, 99.0)]


def _gap_bin(gap: float, rel: float) -> Optional[str]:
    for name, lo, hi in GAP_BINS:
        if lo <= gap < hi:
            if (lo > 0 and gap < lo * (1 + rel)) or (hi < 99 and gap > hi * (1 - rel)):
                return None
            return name
    return None


def b_gap_bin(c, gv, cfg):
    a, b = c.refs["a"], c.refs["b"]
    g = _gap(gv, a, b)
    name = _gap_bin(g["gap"], _m(cfg)["gap_bin_rel"])
    if name is None or g["gap"] < 0.08:
        raise Reject("ambiguous_margin", f"gap {g['gap']:.3f} m is near a bin edge")
    q = (f"What is the minimum clearance between object {gv.label(a)} and object {gv.label(b)}, i.e. the width of "
         f"the gap between their nearest edges along the floor? The floor grid lines are 1 m apart.")
    return {"question": q, "options": [x[0] for x in GAP_BINS], "answer": name, "answer_type": "choice",
            "method": "exact_convex_polygon_distance", "observability": _obs(named=[a, b], floor_gap=[[a, b]]),
            "evidence": {"gap_m": g["gap"], "closest_points": [g["closest_a"], g["closest_b"]]}}


def p_gap_bin(gv, rng, cfg):
    by: Dict[str, List[dict]] = {}
    for g in gv.ann["relations"]["gaps"]:
        if g["corridor_free"] and g["gap"] >= 0.08 and all(gv.so(u).role in ("item", "structure", "robot") for u in (g["a"], g["b"])):
            name = _gap_bin(g["gap"], _m(cfg)["gap_bin_rel"])
            if name:
                by.setdefault(name, []).append(g)
    out = []
    for name in [str(v) for v in rng.permutation(list(by))]:      # one candidate per width class present
        g = by[name][int(rng.integers(len(by[name])))]
        out.append(Candidate("", {"a": g["a"], "b": g["b"]}))
    return out


def b_wider_gap(c, gv, cfg):
    (a, b), (cc, d) = c.refs["first"], c.refs["second"]
    g1, g2 = _gap(gv, a, b), _gap(gv, cc, d)
    lo, hi = sorted((g1["gap"], g2["gap"]))
    if lo < 0.10 or hi / lo < _m(cfg)["gap_ratio"]:
        raise Reject("ambiguous_margin", f"gaps {g1['gap']:.3f} and {g2['gap']:.3f}")
    o1 = f"between {gv.label(a)} and {gv.label(b)}"
    o2 = f"between {gv.label(cc)} and {gv.label(d)}"
    q = (f"Two routes are available: one passes between objects {gv.label(a)} and {gv.label(b)}, the other between "
         f"objects {gv.label(cc)} and {gv.label(d)}. Which route has more available space, i.e. the wider gap at its "
         f"narrowest point?")
    return {"question": q, "options": [o1, o2], "answer": o1 if g1["gap"] > g2["gap"] else o2, "answer_type": "choice",
            "method": "exact_convex_polygon_distance",
            "observability": _obs(named=[a, b, cc, d], floor_gap=[[a, b], [cc, d]]),
            "evidence": {"gap_m": {o1: g1["gap"], o2: g2["gap"]}, "ratio": round(hi / lo, 3)}}


def p_wider_gap(gv, rng, cfg):
    gaps = [g for g in gv.ann["relations"]["gaps"] if g["corridor_free"] and 0.10 <= g["gap"] <= 3.2
            and all(gv.so(u).role in ("item", "structure", "robot") for u in (g["a"], g["b"]))]

    def make():
        if len(gaps) < 2:
            return None
        i, j = [int(v) for v in rng.choice(len(gaps), size=2, replace=False)]
        g1, g2 = gaps[i], gaps[j]
        if {g1["a"], g1["b"]} & {g2["a"], g2["b"]}:
            return None
        return Candidate("", {"first": [g1["a"], g1["b"]], "second": [g2["a"], g2["b"]]})
    return _collect(make, b_wider_gap, gv, cfg, tries=40)


# ==========================================================================
# RECOGNITION CONTROL (not one of the four capabilities; the baseline the hypothesis is tested against)
# ==========================================================================
def b_object_type(c, gv, cfg):
    t = c.refs["target"]
    q = f"What kind of object is tagged {gv.label(t)}?"
    return {"question": q, "options": list(c.params["options"]), "answer": gv.obj[t]["class_name"],
            "answer_type": "choice", "method": "scene_metadata_class", "observability": _obs(named=[t]),
            "evidence": {"class": gv.obj[t]["cls"]}}


def p_object_type(gv, rng, cfg):
    pool = gv.of_role("item", "structure", "robot")
    names = [CLASS_NAMES[k] for k in ("box", "crate", "barrel", "pallet", "shelf", "robot", "divider", "bollard")]
    out = []
    by_cls: Dict[str, List[str]] = {}
    for u in pool:
        by_cls.setdefault(gv.obj[u]["cls"], []).append(u)
    for cls in [str(v) for v in rng.permutation(list(by_cls))][:2]:
        t = str(rng.choice(by_cls[cls]))
        truth = gv.obj[t]["class_name"]
        opts = [truth] + _pick(rng, [n for n in names if n != truth], 3)
        out.append(Candidate("", {"target": t}, {"options": [str(v) for v in rng.permutation(opts)]}))
    return out


def b_object_color(c, gv, cfg):
    t = c.refs["target"]
    name = gv.obj[t]["color_name"]
    if name not in COLOR_NAMES:
        raise Reject("no_named_color")
    q = f"What is the main colour of object {gv.label(t)}?"
    return {"question": q, "options": list(c.params["options"]), "answer": name, "answer_type": "choice",
            "method": "scene_metadata_color", "observability": _obs(named=[t]), "evidence": {"class": gv.obj[t]["cls"]}}


def p_object_color(gv, rng, cfg):
    pool = [u for u in gv.of_role("item") if gv.obj[u]["cls"] in ("crate", "barrel") and gv.obj[u]["color_name"] in COLOR_NAMES]
    out = []
    for t in _pick(rng, pool, min(2, len(pool))):
        truth = gv.obj[t]["color_name"]
        opts = [truth] + _pick(rng, [n for n in COLOR_NAMES if n != truth], 3)
        out.append(Candidate("", {"target": t}, {"options": [str(v) for v in rng.permutation(opts)]}))
    return out


# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Template:
    name: str
    category: str
    scope: str            # base | view
    propose: Callable
    build: Callable


TEMPLATES: Dict[str, Template] = {t.name: t for t in [
    Template("closest_to_robot", "spatial_reasoning", "base", p_closest_to_robot, b_closest_to_robot),
    Template("nearest_to_entrance", "spatial_reasoning", "base", p_nearest_to_entrance, b_nearest_to_entrance),
    Template("left_of", "spatial_reasoning", "view", p_left_of, b_left_of),
    Template("farther_from_camera", "spatial_reasoning", "view", p_farther, b_farther),
    Template("which_partially_hidden", "occlusion_reasoning", "view", p_which_partially_hidden, b_which_partially_hidden),
    Template("hidden_fraction", "occlusion_reasoning", "view", p_hidden_fraction, b_hidden_fraction),
    Template("occluder_identity", "occlusion_reasoning", "view", p_occluder_identity, b_occluder_identity),
    Template("depth_vs_occlusion", "occlusion_reasoning", "view", p_depth_vs_occlusion, b_depth_vs_occlusion),
    Template("count_occluded", "occlusion_reasoning", "view", p_count_occluded, b_count_occluded),
    Template("which_is_behind", "occlusion_reasoning", "view", p_which_is_behind, b_which_is_behind),
    Template("supports_which", "physical_reasoning", "base", p_supports_which, b_supports_which),
    Template("on_floor", "physical_reasoning", "base", p_on_floor, b_on_floor),
    Template("stack_count", "physical_reasoning", "base", p_stack_count, b_stack_count),
    Template("in_contact", "physical_reasoning", "base", p_in_contact, b_in_contact),
    Template("what_rests_on", "physical_reasoning", "base", p_what_rests_on, b_what_rests_on),
    Template("passage_numeric", "geometric_reasoning", "base", p_passage_numeric, b_passage_numeric),
    Template("robot_passage", "geometric_reasoning", "base", p_robot_passage, b_robot_passage),
    Template("gap_bin", "geometric_reasoning", "base", p_gap_bin, b_gap_bin),
    Template("wider_gap", "geometric_reasoning", "base", p_wider_gap, b_wider_gap),
    Template("object_type", "recognition_control", "base", p_object_type, b_object_type),
    Template("object_color", "recognition_control", "base", p_object_color, b_object_color),
]}

CATEGORIES = ["spatial_reasoning", "occlusion_reasoning", "physical_reasoning", "geometric_reasoning"]

# --------------------------------------------------------------------------
# Answer balancing. For each template: the mix of answers the benchmark aims for, and the answers that are in
# short supply and are therefore taken whenever a scene offers them. "object" stands for "the answer is some
# object's tag", as opposed to a constant option such as "the floor".
# --------------------------------------------------------------------------
_GAP = [b[0] for b in GAP_BINS]
_FRAC = [b[0] for b in FRACTION_BINS]
BALANCE: Dict[str, Tuple[List[str], List[str]]] = {
    "on_floor": ([YES, NO], []),
    "in_contact": ([YES, NO], []),
    "passage_numeric": ([YES, NO], []),
    "robot_passage": ([YES, NO], []),
    "left_of": ([YES, NO], []),
    "depth_vs_occlusion": ([YES, NO], []),
    "stack_count": (STACK_OPTIONS, [STACK_OPTIONS[2]]),
    "count_occluded": (["0", "1", "2", "3", "4"], ["4", "0"]),
    "gap_bin": (_GAP, [_GAP[0], _GAP[3]]),
    "hidden_fraction": (_FRAC, [_FRAC[2]]),
    "what_rests_on": (["object", "object", "object", NOTHING_OPT], ["object"]),
    "supports_which": (["object", "object", "object", "object", FLOOR_OPT], ["object"]),
}


def answer_class(task: Dict[str, Any]) -> Optional[str]:
    """The answer of a task as a balancing class (the scene truth, also for tasks that expect abstention)."""
    truth = (task.get("evidence") or {}).get("scene_truth_if_visible", task.get("reference_answer"))
    spec = BALANCE.get(task.get("template", ""))
    if truth is None or spec is None:
        return truth
    return truth if truth in spec[0] else "object"


def class_preference(template: str, index: int, view_idx: int = 0) -> List[str]:
    """Wanted answer for this (template, scene, view), then scarce answers, then the rest in a hashed order.

    Deterministic, with no state shared between workers. The wanted answer is block-randomized: a template comes
    up for selection once every `period` scenes (the number of templates it rotates with); consecutive turns are
    grouped into blocks of len(mix), and each block uses every entry of the mix exactly once in a hashed order.
    That keeps the answer mix exact over each block while avoiding any fixed tie between answer and difficulty.
    The hashed tail matters too: a fixed tail would hand every scene that lacks the wanted answer to the same
    common answer and recreate the skew this is meant to remove.
    """
    spec = BALANCE.get(template)
    if not spec:
        return []
    mix, scarce = spec
    tpl = TEMPLATES[template]
    period = sum(1 for t in TEMPLATES.values() if t.category == tpl.category and t.scope == tpl.scope)

    def h(salt: str) -> int:
        return int(hashlib.sha1(f"{template}:{salt}".encode()).hexdigest()[:8], 16)
    turn = (index + view_idx) // max(1, period)
    block, slot = divmod(turn, len(mix))
    order = sorted(range(len(mix)), key=lambda i: h(f"block:{block}:{i}"))
    wanted = mix[order[slot]]
    rest = sorted((c for c in dict.fromkeys(mix) if c != wanted and c not in scarce),
                  key=lambda c: h(f"tail:{index}:{view_idx}:{c}"))
    return [wanted] + [c for c in scarce if c != wanted] + rest


def class_penalty(task: Dict[str, Any], index: int, view_idx: int = 0) -> int:
    """0 when the task has the wanted answer, growing with distance down the fallback order."""
    pref = class_preference(task.get("template", ""), index, view_idx)
    if not pref:
        return 0
    cls = answer_class(task)
    return pref.index(cls) if cls in pref else len(pref)
CONTROL_CATEGORY = "recognition_control"


def propose(template: str, gv: GTView, rng: np.random.Generator, cfg: dict) -> List[Candidate]:
    out, seen = [], set()
    for c in TEMPLATES[template].propose(gv, rng, cfg):
        c.template = template
        if c.key() not in seen:          # the same object tuple proposed twice would become two identical tasks
            seen.add(c.key())
            out.append(c)
    return out
