import hashlib
import math

import numpy as np
import pytest

from visiprobe import scene as S
from visiprobe.ground_truth import engine, physics
from visiprobe.render import blender_backend, raster, render_scene
from visiprobe.validation import independent as ind

from conftest import annotate, box, make_scene, requires_pybullet


# ---------------------------------------------------------------- renderer
def test_render_is_deterministic(cfg, built):
    scene = built["contexts"][0].scene
    a = render_scene(scene, cfg["render"])
    b = render_scene(scene, cfg["render"])
    for name in ("labelled", "mask", "depth"):
        assert hashlib.sha256(getattr(a, name).tobytes()).hexdigest() == hashlib.sha256(getattr(b, name).tobytes()).hexdigest()


def test_buffers_are_consistent(cfg, built):
    ctx = built["contexts"][0]
    rend = built["renders"][ctx.scene.scene_id]
    h, w = cfg["render"]["height"], cfg["render"]["width"]
    assert rend.mask.shape == (h, w) and rend.depth.shape == (h, w) and rend.labelled.shape == (h, w, 3)
    ids = ctx.scene.instance_ids()
    for o in ctx.scene.objects:
        am = rend.amodal[o.uid]
        visible = rend.mask == ids[o.uid]
        if am.mask.size:
            x0, y0, x1, y1 = am.bbox
            # the visible mask is a subset of the amodal silhouette, with identical depth where visible
            assert not visible[:y0].any() and not visible[y1:].any()
            sub = visible[y0:y1, x0:x1]
            assert (sub & ~am.mask).sum() == 0
            assert np.allclose(rend.depth[y0:y1, x0:x1][sub], am.depth[sub], atol=1e-4)
        else:
            assert not visible.any()
    assert (rend.depth[rend.mask >= 1] > 0).all()


def test_depth_of_floor_matches_plane_equation(cfg):
    scene = make_scene([box("obj_000", 0, 6)])
    rend = render_scene(scene, cfg["render"])
    cam = scene.camera
    vs, us = np.nonzero(rend.mask == S.ID_FLOOR)
    pts = cam.unproject(us + 0.5, vs + 0.5, rend.depth[vs, us].astype(float))
    assert np.abs(pts[:, 2]).max() < 2e-3          # every floor pixel back-projects onto z = 0


def test_project_unproject_roundtrip():
    cam = S.Camera([1.0, -2.0, 3.0], [0.5, 6.0, 0.4], 52.0, 640, 480)
    pts = np.array([[0.0, 5.0, 0.0], [2.0, 8.0, 1.5], [-3.0, 4.0, 0.7]])
    uvz = cam.project(pts)
    assert np.allclose(cam.unproject(uvz[:, 0], uvz[:, 1], uvz[:, 2]), pts, atol=1e-9)
    # looking along +y: +x is to the right of the image, +z is up (smaller v)
    cam2 = S.Camera([0, 0, 1], [0, 10, 1], 60.0, 640, 480)
    assert cam2.project(np.array([[1.0, 5, 1]]))[0, 0] > 320 and cam2.project(np.array([[0.0, 5, 2]]))[0, 1] < 240


def test_blender_id_encoding_roundtrip():
    """The id-pass colour code used to cross-check Blender must be lossless."""
    ids = np.arange(0, 60).reshape(6, 10)
    levels = np.array([0, 51, 102, 153, 204, 255])
    img = np.stack([levels[ids % 6], levels[(ids // 6) % 6], levels[(ids // 36) % 6]], axis=-1).astype(np.uint8)
    noisy = np.clip(img.astype(int) + 9, 0, 255).astype(np.uint8)
    assert (blender_backend.decode_ids(noisy) == ids).all()
    rep = blender_backend.silhouette_agreement(np.full((40, 40), 12), np.full((40, 40), 12))
    assert rep["pixel_agreement"] == 1.0 and rep["min_object_iou"] == 1.0


def test_blender_fallback_never_breaks_generation(cfg, built, monkeypatch):
    """With no Blender available, backend 'auto' must silently use the reference renderer."""
    monkeypatch.setattr(blender_backend, "find_blender", lambda c: (_ for _ in ()).throw(blender_backend.BlenderUnavailable("none")))
    rend = render_scene(built["contexts"][0].scene, {**cfg["render"], "backend": "auto"})
    assert rend.backend == "numpy" and "blender_error" in rend.backend_info


# ---------------------------------------------------------------- spatial
def test_spatial_distances_and_camera_frame(cfg):
    a, b, r = box("obj_000", -2.0, 6.0), box("obj_001", 1.5, 8.0), S.make_robot("obj_002", 1.5, 5.0, 0.0, (0.1, 0.6, 0.6), "green")
    scene = make_scene([a, b, r])
    _, ann = annotate(scene, cfg)
    centre, surface = engine.floor_distance(r, b)
    assert centre == pytest.approx(3.0)
    assert surface == pytest.approx(3.0 - 0.31 - 0.3)          # robot half-width 0.31, box half-depth 0.3
    objs = {o["uid"]: o for o in ann["objects"]}
    assert objs["obj_000"]["camera_xyz"][0] < objs["obj_001"]["camera_xyz"][0]      # a is left of b
    assert objs["obj_000"]["mask_centroid"][0] < objs["obj_001"]["mask_centroid"][0]
    assert objs["obj_001"]["distance_to_camera"] == pytest.approx(math.dist([0, -1, 3.2], b.center), abs=1e-3)
    assert ann["relations"]["camera_order"].index("obj_002") < ann["relations"]["camera_order"].index("obj_001")


# ---------------------------------------------------------------- occlusion
def test_occlusion_ratio_and_attribution(cfg):
    back = box("obj_000", 0.0, 7.0, size=(1.0, 0.4, 1.0))
    front = box("obj_001", 0.3, 5.6, size=(0.8, 0.4, 0.9))          # nearer to the camera and overlapping in the image
    aside = box("obj_002", -2.6, 5.0, size=(0.6, 0.6, 0.6))         # nearer still, but hides nothing
    scene = make_scene([back, front, aside])
    rend, ann = annotate(scene, cfg)
    objs = {o["uid"]: o for o in ann["objects"]}
    assert 0.15 < 1 - objs["obj_000"]["visibility"] < 0.85
    assert objs["obj_001"]["visibility"] == 1.0 and objs["obj_002"]["visibility"] == 1.0
    assert set(objs["obj_000"]["occluded_by"]) == {"obj_001"}
    hidden = objs["obj_000"]["pixels_amodal"] - objs["obj_000"]["pixels_visible"]
    assert objs["obj_000"]["occluded_by"]["obj_001"] == hidden
    # depth order is not occlusion: the side box is nearer than the back box yet occludes nothing
    assert objs["obj_002"]["distance_to_camera"] < objs["obj_000"]["distance_to_camera"]
    assert "obj_002" not in objs["obj_000"]["occluded_by"]
    # independent estimate without the rasteriser
    ray = ind.ray_visibility(scene, ann, "obj_000", 1500, seed=3)
    assert ray["visibility"] == pytest.approx(objs["obj_000"]["visibility"], abs=0.05)
    assert set(ray["blockers"]) == {"obj_001"}


def test_fully_hidden_object_has_zero_visibility(cfg):
    small = box("obj_000", 0.0, 7.5, size=(0.4, 0.4, 0.4))
    wall = S.make_divider("obj_001", 0.0, 6.6, 0.0, 2.4, 2.2)
    scene = make_scene([small, wall])
    _, ann = annotate(scene, cfg)
    o = {x["uid"]: x for x in ann["objects"]}["obj_000"]
    assert o["pixels_visible"] == 0 and o["visibility"] == 0.0 and o["pixels_amodal"] > 0
    assert not o["label_tag"]["placed"]
    assert ind.ray_visibility(scene, ann, "obj_000", 400)["visibility"] == 0.0


# ---------------------------------------------------------------- physical
def test_support_contact_and_stack_relations():
    pallet = S.make_pallet("obj_000", 0, 6, 0.0, 0.0)
    b1 = box("obj_001", -0.25, 6, pallet.top, size=(0.5, 0.6, 0.4))
    b2 = box("obj_002", 0.25, 6, pallet.top, size=(0.5, 0.6, 0.5))       # flush against b1
    top = box("obj_003", 0.25, 6, pallet.top + 0.5, size=(0.4, 0.4, 0.3))
    lone = box("obj_004", 3.0, 6)
    near = box("obj_005", 3.9, 6)                                        # 0.3 m gap to `lone`: not touching
    rel = engine.physical_relations(make_scene([pallet, b1, b2, top, lone, near]))
    sup = {(s["child"], s["parent"]) for s in rel["support"]}
    assert sup == {("obj_000", "floor"), ("obj_001", "obj_000"), ("obj_002", "obj_000"), ("obj_003", "obj_002"),
                   ("obj_004", "floor"), ("obj_005", "floor")}
    assert rel["on_floor"] == ["obj_000", "obj_004", "obj_005"]
    assert rel["stack_above"]["obj_000"] == ["obj_001", "obj_002", "obj_003"]
    kinds = {frozenset((c["a"], c["b"])): c["kind"] for c in rel["contacts"]}
    assert kinds[frozenset(("obj_001", "obj_002"))] == "lateral"
    assert kinds[frozenset(("obj_003", "obj_002"))] == "vertical"
    assert frozenset(("obj_004", "obj_005")) not in kinds
    assert frozenset(("obj_003", "obj_001")) not in kinds        # same pallet, different column: no contact
    assert rel["penetrations"] == [] and rel["unsupported"] == []


def test_contact_is_not_inferred_from_2d_overlap(cfg):
    """Two boxes that overlap in the image but stand 1.6 m apart in depth do not touch."""
    near, far = box("obj_000", 0.0, 5.0, size=(0.7, 0.5, 0.8)), box("obj_001", 0.1, 7.1, size=(0.7, 0.5, 1.2))
    scene = make_scene([near, far], cam_pos=(0.0, -1.0, 1.5), cam_target=(0.0, 6.0, 0.5))
    _, ann = annotate(scene, cfg)
    o = {x["uid"]: x for x in ann["objects"]}
    a, b = o["obj_000"]["bbox_amodal"], o["obj_001"]["bbox_amodal"]
    assert a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]          # the 2D boxes do overlap
    assert ann["relations"]["contacts"] == []
    assert engine.object_distance_3d(near, far) == pytest.approx(1.6, abs=1e-6)


def test_floating_and_penetrating_objects_are_flagged():
    base, floater = box("obj_000", 0, 6), box("obj_001", 0, 6, 0.58, size=(0.4, 0.4, 0.3))     # 8 cm above the box
    rel = engine.physical_relations(make_scene([base, floater]))
    assert rel["unsupported"] == ["obj_001"]
    sunk = box("obj_001", 0, 6, 0.44, size=(0.4, 0.4, 0.3))                                    # 6 cm inside the box
    assert engine.physical_relations(make_scene([base, sunk]))["penetrations"]


@requires_pybullet
def test_physics_engine_agrees_and_removal_test_works():
    pallet = S.make_pallet("obj_000", 0, 6, 0.0, 0.3)
    b1 = box("obj_001", 0, 6, pallet.top, size=(0.6, 0.6, 0.5), yaw=0.3)
    b2 = box("obj_002", 0, 6, pallet.top + 0.5, size=(0.4, 0.4, 0.3), yaw=0.3)
    barrel = S.make_barrel("obj_003", 2.5, 6, 0.0, 0.58, 0.88, (0.1, 0.3, 0.8), "blue")
    scene = make_scene([pallet, b1, b2, barrel])
    rep = physics.verify_scene(scene)
    analytic = {(s["child"], s["parent"]) for s in engine.physical_relations(scene)["support"]}
    assert {tuple(s) for s in rep["support"]} == analytic
    assert rep["stable"] and rep["penetrations"] == []
    assert physics.removal_test(scene, "obj_002", "obj_001")["fell"] is True       # pull the box out: the top one drops
    assert physics.removal_test(scene, "obj_003", "obj_001")["fell"] is False      # unrelated barrel stays put
    floating = make_scene([box("obj_000", 0, 6), box("obj_001", 0, 6, 0.9, size=(0.4, 0.4, 0.3))])
    assert physics.verify_scene(floating)["stable"] is False


def test_sampling_fallback_matches_analytic_contacts():
    pallet = S.make_pallet("obj_000", 0, 6, 0.0, 0.2)
    b1 = box("obj_001", -0.2, 6.05, pallet.top, size=(0.5, 0.6, 0.4), yaw=0.2)
    lone = box("obj_002", 2.0, 6)
    scene = make_scene([pallet, b1, lone])
    assert ind.sampled_support(scene, "obj_001") == ["obj_000"]
    assert ind.sampled_support(scene, "obj_002") == ["floor"]
    assert ind.sampled_contact(scene, "obj_001", "obj_000")["touching"]
    assert not ind.sampled_contact(scene, "obj_001", "obj_002")["touching"]


# ---------------------------------------------------------------- geometric
def test_clearance_between_obstacles():
    a, b = box("obj_000", -1.0, 6, size=(0.6, 0.6, 0.5)), box("obj_001", 0.5, 6, size=(0.6, 0.6, 0.5))
    blocker = S.make_barrel("obj_002", -0.25, 6.0, 0.0, 0.3, 0.9, (0.8, 0.1, 0.1), "red")
    gaps = {frozenset((g["a"], g["b"])): g for g in engine.clearance_relations(make_scene([a, b]))}
    g = gaps[frozenset(("obj_000", "obj_001"))]
    assert g["gap"] == pytest.approx(0.9) and g["corridor_free"]
    blocked = {frozenset((g["a"], g["b"])): g for g in engine.clearance_relations(make_scene([a, b, blocker]))}
    assert not blocked[frozenset(("obj_000", "obj_001"))]["corridor_free"]
    # independent boundary-sampling estimate agrees within the sampling step
    est, _, _ = ind.sampled_gap({"center": a.center, "size": a.size, "yaw": a.yaw, "shape": "box"},
                                {"center": b.center, "size": b.size, "yaw": b.yaw, "shape": "box"})
    assert est == pytest.approx(0.9, abs=0.01)
