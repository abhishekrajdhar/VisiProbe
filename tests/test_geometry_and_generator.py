import json
import math

import numpy as np
import pytest

from visiprobe import geometry as geo
from visiprobe.generator.warehouse import generate_base_scene, make_ablation, make_views
from visiprobe.ground_truth import engine
from visiprobe.scene import Scene


# ---------------------------------------------------------------- geometry
def test_polygon_distance_axis_aligned_gap():
    a = geo.rect_footprint(0, 0, 1, 1, 0)
    b = geo.rect_footprint(2.3, 0.2, 1, 1, 0)
    d, pa, pb = geo.polygon_distance(a, b)
    assert d == pytest.approx(1.3, abs=1e-9)
    assert pa[0] == pytest.approx(0.5) and pb[0] == pytest.approx(1.8)


def test_polygon_distance_rotated_corner_to_edge():
    a = geo.rect_footprint(0, 0, 1, 1, 0)
    b = geo.rect_footprint(2, 0, 1, 1, math.pi / 4)      # diamond: nearest corner at x = 2 - sqrt(0.5)
    d, _, _ = geo.polygon_distance(a, b)
    assert d == pytest.approx(2 - math.sqrt(0.5) - 0.5, abs=1e-9)


def test_overlap_and_sat():
    a = geo.rect_footprint(0, 0, 2, 2, 0)
    b = geo.rect_footprint(1, 1, 2, 2, 0)
    assert geo.convex_overlap_area(a, b) == pytest.approx(1.0)
    assert geo.sat_separation(a, b) == pytest.approx(-1.0)
    assert geo.polygon_distance(a, b)[0] == 0.0
    c = geo.rect_footprint(5, 0, 2, 2, 0)
    assert geo.sat_separation(a, c) == pytest.approx(3.0)
    assert geo.convex_overlap_area(a, c) == 0.0


def test_prism_distance_combines_floor_and_height():
    a = geo.rect_footprint(0, 0, 1, 1, 0)
    b = geo.rect_footprint(3.5, 0, 1, 1, 0)                 # 2.5 m apart on the floor
    assert geo.prism_distance(a, (0, 1), b, (0, 1)) == pytest.approx(2.5)
    assert geo.prism_distance(a, (0, 1), b, (2, 3)) == pytest.approx(math.hypot(2.5, 1.0))
    assert geo.prism_distance(a, (0, 1), a, (1.4, 2)) == pytest.approx(0.4)   # directly above


def test_circle_footprint_is_inscribed_polygon():
    c = geo.circle_footprint(1, 2, 0.5)
    assert len(c) == geo.CYL_SEGMENTS
    assert np.allclose(np.hypot(c[:, 0] - 1, c[:, 1] - 2), 0.5)
    assert geo.polygon_area(c) > 0


# ---------------------------------------------------------------- generator
@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
def test_same_seed_gives_identical_scene(cfg, difficulty):
    a = generate_base_scene(777, difficulty, cfg, "x")
    b = generate_base_scene(777, difficulty, cfg, "x")
    assert json.dumps(a.to_dict(), sort_keys=True) == json.dumps(b.to_dict(), sort_keys=True)
    c = generate_base_scene(778, difficulty, cfg, "x")
    assert json.dumps(a.to_dict(), sort_keys=True) != json.dumps(c.to_dict(), sort_keys=True)


def test_scene_roundtrips_through_json(cfg):
    a = generate_base_scene(31, "hard", cfg, "x")
    b = Scene.from_dict(json.loads(json.dumps(a.to_dict())))
    assert json.dumps(a.to_dict(), sort_keys=True) == json.dumps(b.to_dict(), sort_keys=True)


def test_difficulty_controls_object_count(cfg):
    counts = {d: np.mean([sum(o.role == "item" for o in generate_base_scene(100 + i, d, cfg, "x").objects) for i in range(8)])
              for d in ("easy", "medium", "hard")}
    assert counts["easy"] < counts["medium"] < counts["hard"]


@pytest.mark.parametrize("seed", range(40, 52))
def test_object_placement_is_physically_consistent(cfg, seed):
    sc = generate_base_scene(seed, ["easy", "medium", "hard"][seed % 3], cfg, "x")
    rel = engine.physical_relations(sc)
    assert rel["penetrations"] == []
    assert rel["unsupported"] == []
    room = sc.room
    for o in sc.objects:
        c = o.corners()
        assert room["x_min"] <= c[:, 0].min() and c[:, 0].max() <= room["x_max"]
        assert room["y_min"] <= c[:, 1].min() and c[:, 1].max() <= room["y_max"]
        assert o.bottom >= -1e-9
    # floor-standing objects never overlap and are never ambiguously close unless they touch
    floor = [o for o in sc.objects if o.bottom < 0.02 and o.collides]
    for i, a in enumerate(floor):
        for b in floor[i + 1:]:
            d = geo.polygon_distance(a.footprint(), b.footprint())[0]
            assert d <= 0.004 or d >= 0.12, (a.uid, b.uid, d)


def test_labels_are_unique_random_tags(cfg):
    sc = generate_base_scene(5, "hard", cfg, "x")
    labels = [o.label for o in sc.objects]
    assert len(set(labels)) == len(labels)
    assert all(len(l) == 3 and l[0].isalpha() and l[1:].isdigit() for l in labels)
    assert not set(labels) & set(sc.meta["phantom_labels"])
    # tags carry no class information: boxes do not share a letter
    letters = {o.label[0] for o in sc.objects if o.cls == "box"}
    assert len(letters) > 1


def test_views_share_objects_but_not_cameras(cfg):
    base = generate_base_scene(9, "medium", cfg, "x")
    views = make_views(base)
    assert len(views) == cfg["dataset"]["camera_views"]
    assert len({tuple(v.camera.position) for v in views}) == len(views)
    for v in views:
        assert [o.uid for o in v.objects] == [o.uid for o in base.objects]
        assert [o.center for o in v.objects] == [o.center for o in base.objects]


def test_ablation_adds_only_a_screen(cfg):
    base = generate_base_scene(9, "medium", cfg, "x")
    target = next(o for o in base.objects if o.role == "robot")
    sc = make_ablation(base, target.uid, "a_full")
    assert sc is not None and sc.variant == "ablation"
    assert len(sc.objects) == len(base.objects) + 1 and sc.objects[-1].cls == "divider"
    assert [o.center for o in sc.objects[:-1]] == [o.center for o in base.objects]
    assert engine.physical_relations(sc)["penetrations"] == []
