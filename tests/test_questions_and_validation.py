import ast
import copy
import re
from collections import Counter
from pathlib import Path

import pytest

import visiprobe.validation.independent as independent
from visiprobe import scene as S
from visiprobe.questions.generate import assess_observability, instantiate
from visiprobe.questions.templates import ABSTAIN, CATEGORIES, TEMPLATES, Candidate, GTView
from visiprobe.validation.selftest import run_selftest
from visiprobe.validation.validator import ViewContext, validate_scene, validate_task

from conftest import annotate, box, make_scene


def _fresh(task, ctx, cfg):
    cand = Candidate(task["template"], task["candidate"]["refs"], task["candidate"]["params"])
    return instantiate(cand, ctx.scene, ctx.ann, cfg, task["image_path"], ctx.gv)


# ---------------------------------------------------------------- question generation
def test_every_capability_gets_questions(built):
    passed = [t for t in built["tasks"] if t["validation_status"] == "passed"]
    assert set(CATEGORIES) <= {t["category"] for t in passed}
    assert len({t["template"] for t in passed}) >= 12


def test_task_records_are_well_formed(built):
    for t in built["tasks"]:
        if t["validation_status"] != "passed":
            assert t["rejection_reasons"], t["task_id"]
            continue
        assert TEMPLATES[t["template"]].category == t["category"]
        assert len(t["options"]) == len(set(t["options"])) >= 2
        assert t["acceptable_answers"] == [t["reference_answer"]]
        assert t["verification_method"] and t["evidence"]["observability_contract"]["named"]
        if t["expected_behavior"] == "abstain":
            assert t["reference_answer"] == ABSTAIN and t["evidence_condition"] == "unobservable"
            assert t["evidence"]["scene_truth_if_visible"] in t["options"] and t["evidence"]["why_unobservable"]
        else:
            assert t["reference_answer"] in t["options"]
            assert t["evidence_condition"] in ("fully_observable", "partially_observable")
            assert t["evidence"]["min_visibility"] >= 0.25


def test_questions_use_tags_not_semantic_names(built):
    """Label-choice options are bare tags; the stem never singles out the correct tag."""
    tag = re.compile(r"^[A-HJ-NPR-Z]\d{2}$")
    for t in built["tasks"]:
        if t["validation_status"] != "passed" or t["expected_behavior"] != "answer":
            continue
        if tag.match(t["reference_answer"]):
            stem_tags = set(re.findall(r"\b[A-HJ-NPR-Z]\d{2}\b", t["question"]))
            option_tags = {o for o in t["options"] if tag.match(o)}
            assert t["reference_answer"] not in stem_tags or option_tags <= stem_tags, t["question"]


def test_selection_avoids_near_duplicates(built):
    selected = [t for t in built["tasks"] if t["selected"]]
    assert selected and all(t["validation_status"] == "passed" for t in selected)
    per_view = Counter((t["scene_id"], t["template"]) for t in selected)
    assert max(per_view.values()) == 1                      # never two questions of one template on one image
    assert len({t["task_id"] for t in selected}) == len(selected)


def test_base_questions_are_shared_across_cameras(built):
    """View-invariant questions keep the same options and the same answer from every camera."""
    groups = {}
    for t in built["tasks"]:
        if t["validation_status"] == "passed" and t["scope"] == "base" and t["variant"] == "camera" and t["expected_behavior"] == "answer":
            groups.setdefault(t["qgroup_id"], []).append(t)
    multi = [g for g in groups.values() if len(g) >= 2]
    assert multi
    for g in multi:
        assert len({tuple(t["options"]) for t in g}) == 1
        assert len({t["reference_answer"] for t in g}) == 1
        assert len({t["scene_id"] for t in g}) == len(g)


def test_ablation_creates_unobservable_counterparts(built):
    abstain = [t for t in built["tasks"] if t["validation_status"] == "passed" and t["expected_behavior"] == "abstain"
               and t["variant"] == "ablation"]
    assert abstain, "the fully-hidden ablation variant should yield abstention tasks"
    answerable = {t["qgroup_id"] for t in built["tasks"] if t["validation_status"] == "passed"
                  and t["expected_behavior"] == "answer" and t["variant"] == "camera"}
    assert any(t["qgroup_id"] in answerable for t in abstain)      # the same question is answerable without the screen


# ---------------------------------------------------------------- observability
def test_observability_classes_on_a_controlled_scene(cfg):
    target = box("obj_000", 0.0, 7.5, size=(0.5, 0.5, 0.5))
    other = box("obj_001", 2.5, 6.0)
    obs = {"named": ["obj_000", "obj_001"], "silent": [], "base_of": [], "hidden_decisive": [], "adjacent": [], "floor_gap": []}

    def cls(extra):
        scene = make_scene([copy.deepcopy(target), copy.deepcopy(other)] + extra)
        _, ann = annotate(scene, cfg)
        return assess_observability(obs, GTView(scene, ann), cfg["validation"])

    assert cls([])["condition"] == "fully_observable"
    full = cls([S.make_divider("obj_002", 0.0, 6.7, 0.0, 2.2, 2.2)])
    assert full["condition"] == "unobservable" and full["expected"] == "abstain"
    # slide a screen sideways: the class must follow the measured visibility of the target, with no gaps
    seen = set()
    for offset in [round(0.05 * k, 2) for k in range(0, 34)]:
        res = cls([S.make_divider("obj_002", offset, 6.7, 0.0, 0.9, 2.2)])
        vis = res["visibility"]["A10"]
        if vis <= 0.02:
            kind = "unobservable"
            assert res["expected"] == "abstain"
        elif vis < 0.25:
            kind = "ambiguous"
            assert "ambiguous_partial_visibility" in res["reasons"]        # neither clearly visible nor clearly hidden
        else:
            kind = "fully" if vis >= 0.9 else "partially"
            assert res["expected"] == "answer" and res["condition"] == f"{kind}_observable" and not res["reasons"]
        seen.add(kind)
    assert seen == {"unobservable", "ambiguous", "partially", "fully"}


# ---------------------------------------------------------------- validation
def test_independent_module_does_not_reuse_the_ground_truth_engine():
    tree = ast.parse(Path(independent.__file__).read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
            imported |= {a.name for a in node.names}
        elif isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
    assert not any("ground_truth" in m or m in ("geometry", "engine") or m.endswith(".geometry") for m in imported), imported


def test_valid_tasks_revalidate(built, cfg):
    ctx = built["contexts"][0]
    srep = validate_scene(ctx.scene, ctx.ann, ctx.physics)
    assert srep["passed"]
    mine = [t for t in built["tasks"] if t["scene_id"] == ctx.scene.scene_id and t["validation_status"] == "passed"]
    assert len(mine) >= 10
    for t in mine:
        again = validate_task(_fresh(t, ctx, cfg), ctx, srep)
        assert again["validation_status"] == "passed", (t["template"], again.get("rejection_reasons"))
        assert again["reference_answer"] == t["reference_answer"]


def test_wrong_reference_answers_are_rejected(built, cfg):
    ctx = built["contexts"][0]
    srep = validate_scene(ctx.scene, ctx.ann, ctx.physics)
    mine = [t for t in built["tasks"] if t["scene_id"] == ctx.scene.scene_id and t["validation_status"] == "passed"
            and t["expected_behavior"] == "answer"]
    for t in mine:
        bad = _fresh(t, ctx, cfg)
        wrong = next(o for o in bad["options"] if o != bad["reference_answer"])
        bad["reference_answer"], bad["acceptable_answers"] = wrong, [wrong]
        out = validate_task(bad, ctx, srep)
        assert out["validation_status"] == "rejected", t["template"]
        assert "independent_answer_disagrees" in out["rejection_reasons"]


def test_tampered_image_evidence_is_rejected(built, cfg):
    ctx = built["contexts"][0]
    srep = validate_scene(ctx.scene, ctx.ann, ctx.physics)
    t = next(t for t in built["tasks"] if t["scene_id"] == ctx.scene.scene_id and t["validation_status"] == "passed"
             and t["expected_behavior"] == "answer")
    mask = ctx.mask.copy()
    mask[mask == ctx.obj[t["object_uids"][0]]["instance_id"]] = 1
    bad_ctx = ViewContext(ctx.scene, ctx.ann, mask, ctx.depth, cfg, ctx.physics)
    out = validate_task(_fresh(t, bad_ctx, cfg), bad_ctx, srep)
    assert out["validation_status"] == "rejected"
    assert {"mask_annotation_mismatch", "image_geometry_mismatch"} & set(out["rejection_reasons"])


def test_invalid_scene_rejects_its_tasks(built, cfg):
    ctx = built["contexts"][0]
    t = next(t for t in built["tasks"] if t["scene_id"] == ctx.scene.scene_id and t["validation_status"] == "passed")
    broken = {"passed": False, "failed": ["scene.no_interpenetration"]}
    out = validate_task(_fresh(t, ctx, cfg), ctx, broken)
    assert out["validation_status"] == "rejected" and "invalid_scene" in out["rejection_reasons"]


@pytest.mark.slow
def test_fault_injection_detects_everything(cfg):
    res = run_selftest(cfg, n_scenes=1, per_view=12)
    for name, f in res["faults"].items():
        if f["injected"]:
            assert f["detected"] == f["injected"], (name, f)
    assert res["faults"]["wrong_reference"]["injected"] >= 20
    assert res["control"]["rejected"] == 0
