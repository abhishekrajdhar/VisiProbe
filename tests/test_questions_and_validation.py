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


def test_no_template_proposes_the_same_candidate_twice(built, cfg):
    import numpy as np
    from visiprobe.questions.generate import propose_all
    for ctx in built["contexts"]:
        for seed in range(6):
            for scope in ("base", "view"):
                cands = propose_all(scope, ctx.gv, np.random.default_rng(seed), cfg)
                keys = [(c.template, c.key()) for c in cands]
                assert len(keys) == len(set(keys)), [k for k in keys if keys.count(k) > 1][:3]
    ids = [t["task_id"] for t in built["tasks"]]
    assert len(ids) == len(set(ids))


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


# ---------------------------------------------------------------- answer balancing
def test_answer_classes_and_preferences_are_deterministic():
    from visiprobe.questions.templates import BALANCE, FLOOR_OPT, NOTHING_OPT, answer_class, class_penalty, class_preference
    assert answer_class({"template": "supports_which", "reference_answer": "K52"}) == "object"
    assert answer_class({"template": "supports_which", "reference_answer": FLOOR_OPT}) == FLOOR_OPT
    assert answer_class({"template": "what_rests_on", "reference_answer": "ABSTAIN",
                         "evidence": {"scene_truth_if_visible": NOTHING_OPT}}) == NOTHING_OPT
    assert answer_class({"template": "on_floor", "reference_answer": "no"}) == "no"
    assert class_preference("on_floor", 3) == class_preference("on_floor", 3)
    assert class_penalty({"template": "closest_to_robot", "reference_answer": "K52"}, 3) == 0     # no target mix: never penalised
    for name, (mix, scarce) in BALANCE.items():
        assert set(scarce) <= set(mix), name
        assert all(sorted(class_preference(name, i)) == sorted(set(mix)) for i in range(50)), name   # a full ordering
        wanted = Counter(class_preference(name, i)[0] for i in range(6000))
        for cls in set(mix):                                 # the wanted answer follows the target mix closely
            assert abs(wanted[cls] / 6000 - mix.count(cls) / len(mix)) < 0.01, (name, cls)
    # block randomisation: no fixed tie between the wanted answer and the difficulty cycle (index % 3)
    for name in ("stack_count", "hidden_fraction", "on_floor"):
        pairs = {(i % 3, class_preference(name, i)[0]) for i in range(600)}
        assert len(pairs) == 3 * len(set(BALANCE[name][0])), name


def test_selection_spreads_answers_and_shuffles_the_nothing_option(built):
    selected = [t for t in built["tasks"] if t["selected"]]
    assert selected
    for t in built["tasks"]:
        if t["template"] == "what_rests_on" and t.get("options"):
            assert "nothing" in t["options"] and "nothing_pos" in t["candidate"]["params"]
    # candidates now cover several answers per template, so the selector has something to balance with
    by_tpl = {}
    for t in built["tasks"]:
        if t["validation_status"] == "passed" and t["expected_behavior"] == "answer" and t["variant"] == "camera":
            by_tpl.setdefault(t["template"], set()).add(t["reference_answer"])
    assert len(by_tpl.get("left_of", ())) == 2
    assert sum(len(v) >= 2 for k, v in by_tpl.items() if k in ("stack_count", "gap_bin", "hidden_fraction", "on_floor")) >= 2


def _prior_task(i, template, answer, options, scene, scope="view"):
    return {"task_id": f"t{i:04d}", "qgroup_id": f"g{i:04d}", "template": template, "scope": scope, "base_scene_id": scene,
            "expected_behavior": "answer", "answer_type": "choice", "reference_answer": answer, "options": options,
            "acceptable_answers": [answer]}


def test_prior_audit_finds_constant_answers_and_positions():
    from visiprobe.dataset import language_prior_audit
    tasks = []
    for i in range(120):          # "nothing" is right 60% of the time and sits at a random position
        opts = ["A10", "B20", "C30"]
        opts.insert(i % 4, "nothing")
        tasks.append(_prior_task(i, "what_rests_on", "nothing" if i % 5 < 3 else "A10", opts, f"s{i % 30}"))
    for i in range(120):          # the correct tag is always listed first
        tasks.append(_prior_task(1000 + i, "closest_to_robot", f"K{i:02d}"[:3], [f"K{i:02d}"[:3], "Z01", "Z02", "Z03"], f"s{i % 30}"))
    for i in range(120):          # balanced yes/no
        tasks.append(_prior_task(2000 + i, "on_floor", "yes" if i % 2 else "no", ["yes", "no"], f"s{(i * 7) % 30}"))
    audit = language_prior_audit(tasks, 0.12)["templates"]
    assert audit["what_rests_on"]["best_strategy"] == "answer" and audit["what_rests_on"]["held_out_prior_accuracy"] == pytest.approx(0.6, abs=0.02)
    assert audit["closest_to_robot"]["held_out_prior_accuracy"] == 1.0 and audit["closest_to_robot"]["flagged"]
    # a balanced template must score at chance, not below it (leave-one-out scoring gets this wrong)
    assert abs(audit["on_floor"]["gain_over_chance"]) < 0.08 and not audit["on_floor"]["flagged"]
    assert audit["what_rests_on"]["flagged"]


def test_rebalance_caps_majority_answers_without_gutting_a_template():
    from visiprobe.dataset import rebalance
    tasks = [_prior_task(i, "robot_passage", "yes" if i < 80 else "no", ["yes", "no"], f"s{i}", scope="base") for i in range(100)]
    dropped = set(rebalance(tasks, 0.10))
    kept = [t for t in tasks if t["task_id"] not in dropped]
    share = sum(t["reference_answer"] == "yes" for t in kept) / len(kept)
    assert share <= 0.60 + 1e-9 and all(t["reference_answer"] == "yes" for t in tasks if t["task_id"] in dropped)
    assert len(kept) >= 50                                    # never removes more than half of a template
    assert sum(t["reference_answer"] == "no" for t in kept) == 20
    balanced = [_prior_task(i, "on_floor", "yes" if i % 2 else "no", ["yes", "no"], f"s{i}", scope="base") for i in range(100)]
    assert rebalance(balanced, 0.10) == []
    # only two of five counts exist: the rule adapts to what is present instead of deleting everything
    counts = [_prior_task(i, "stack_count", "0" if i % 2 else "1", ["0", "1", "2 or more"], f"s{i}", scope="base") for i in range(100)]
    assert rebalance(counts, 0.10) == []
