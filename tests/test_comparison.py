"""Paired cross-model comparison and the geometric clearance investigation."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

from visiprobe.cli import main
from visiprobe.evaluation import compare as C
from visiprobe.evaluation import runner as R
from visiprobe.evaluation.clearance import analyse_clearance, build_gallery, describe_item
from visiprobe.evaluation.providers import ModelSpec
from visiprobe.scene import Camera

from test_evaluation import _ecfg, _tasks


# ---------------------------------------------------------------- statistics with known answers
def test_exact_mcnemar_and_clopper_pearson_known_values():
    assert C.mcnemar_exact(10, 0) == pytest.approx(2 / 2 ** 10)
    assert C.mcnemar_exact(5, 5) == 1.0 and C.mcnemar_exact(0, 0) == 1.0
    assert C.mcnemar_exact(8, 2) == pytest.approx(2 * (1 + 10 + 45) / 1024)
    assert C.clopper_pearson(0, 10) == [0.0, pytest.approx(1 - 0.025 ** 0.1, abs=1e-4)]
    assert C.clopper_pearson(5, 10) == [pytest.approx(0.1871, abs=1e-4), pytest.approx(0.8129, abs=1e-4)]
    assert C.clopper_pearson(10, 10)[1] == 1.0 and C.clopper_pearson(0, 0) == [0.0, 1.0]


def test_holm_adjustment():
    adj = C.holm({"x": 0.01, "y": 0.04, "z": 0.03, "missing": None})
    assert adj == {"x": 0.03, "y": 0.06, "z": 0.06, "missing": None}      # 3*0.01, 2*0.03, then monotone
    assert C.holm({"a": 0.5, "b": 0.9}) == {"a": 1.0, "b": 1.0}


def _rows(spec):
    """spec: list of (scene, a, b, count)."""
    rows = []
    for scene, a, b, count in spec:
        rows += [{"base_scene_id": scene, "a": float(a), "b": float(b)} for _ in range(count)]
    return rows


def test_paired_statistics_and_effect_sizes():
    rows = _rows([(f"s{i}", 1, 1, 6) for i in range(10)] + [(f"s{i}", 1, 0, 1) for i in range(10)] + [(f"s{i}", 0, 1, 1) for i in range(2)]
                 + [(f"s{i}", 0, 0, 1) for i in range(10)])
    p = C.paired(rows, n_boot=400)
    assert p["n"] == 82 and p["table"] == {"both_correct": 60, "only_a_correct": 10, "only_b_correct": 2, "both_wrong": 10}
    assert p["a"]["k"] == 70 and p["b"]["k"] == 62 and p["difference_a_minus_b"] == pytest.approx(8 / 82, abs=1e-4)
    assert p["mcnemar_exact_p"] == pytest.approx(C.mcnemar_exact(10, 2), abs=1e-5)
    es = p["effect_sizes"]
    assert es["matched_odds_ratio_a_over_b"] == 5.0 and es["cohens_g"] == pytest.approx(10 / 12 - 0.5, abs=1e-4)
    assert es["share_of_discordant_pairs_won_by_a"]["value"] == pytest.approx(10 / 12, abs=1e-4)
    lo, hi = p["difference_ci95_cluster_bootstrap"]
    assert lo <= p["difference_a_minus_b"] <= hi
    assert C.paired([], 10) == {"n": 0}
    none = C.paired(_rows([("s0", 1, 1, 5), ("s1", 0, 0, 5), ("s2", 1, 1, 5), ("s3", 1, 1, 5), ("s4", 0, 0, 5)]), 100)
    assert none["discordant_pairs"] == 0 and none["cluster_permutation_p"] == 1.0 and none["effect_sizes"]["cohens_g"] is None
    assert not none["ci_excludes_zero"]


def test_clustering_changes_the_conclusion():
    """Ten tasks won by A: spread over ten scenes that is strong evidence; inside one scene it is one observation."""
    spread = _rows([(f"s{i}", 1, 0, 1) for i in range(10)] + [(f"t{i}", 1, 1, 3) for i in range(10)])
    lumped = _rows([("s0", 1, 0, 10)] + [(f"t{i}", 1, 1, 3) for i in range(10)])
    assert C.mcnemar_exact(10, 0) < 0.01                                  # McNemar cannot tell the two apart
    assert C.cluster_permutation_p(spread) < 0.01
    assert C.cluster_permutation_p(lumped) == 1.0                         # one scene: flipping its sign never lowers |T|
    assert C.paired(spread, 400)["ci_excludes_zero"] and not C.paired(lumped, 400)["ci_excludes_zero"]


# ---------------------------------------------------------------- two runs through the real runner
def _two_runs(tmp_path, profile_b="first_option"):
    tasks = _tasks(tmp_path, 6)
    scenes = [dict(t, base_scene_id=f"s{i % 6}", scene_id=f"s{i % 6}_v0", split="test") for i, t in enumerate(tasks)]
    cfg_a, cfg_b = _ecfg(tmp_path), _ecfg(tmp_path)
    cfg_a["results_root"], cfg_b["results_root"] = str(tmp_path / "res_a"), str(tmp_path / "exp" / "res_b")
    R.run_model(ModelSpec("SIMULATED-oracle", "mock", "simulated/oracle", {"profile": "oracle"}), scenes, tmp_path / "ds", cfg_a, progress=lambda *_: None)
    R.run_model(ModelSpec("SIMULATED-b", "mock", "simulated/b", {"profile": profile_b, "seed": 3}), scenes, tmp_path / "ds", cfg_b, progress=lambda *_: None)
    return scenes, Path(cfg_a["results_root"]), Path(cfg_b["results_root"])


def test_compare_runs_end_to_end_keeps_the_first_run_untouched(tmp_path):
    scenes, ra, rb = _two_runs(tmp_path)
    before = {p: p.read_bytes() for p in ra.rglob("*") if p.is_file()}
    comp = C.compare_runs(ra, "SIMULATED-oracle", rb, "SIMULATED-b", n_boot=200, label_a="A", label_b="B")
    assert comp["status"] == "ok" and comp["comparability"]["same_task_ids"] and comp["comparability"]["simulated"]
    t = comp["overall"]["table"]
    assert sum(t.values()) == len(scenes) == comp["n_pairs_scored_by_both"] and comp["overall"]["a"]["k"] == len(scenes)
    assert t["only_b_correct"] == 0 and comp["agreement"]["errors_a"] == 0
    assert comp["verdict"]["rule"].startswith("a model is called better only if")
    assert set(comp["by_capability"]) >= {"spatial_reasoning", "recognition_control"}
    assert {p: p.read_bytes() for p in ra.rglob("*") if p.is_file()} == before          # model A's files are read, never written
    json.dumps(comp)                                                                   # everything is serialisable


def test_missing_or_mismatched_second_run_is_reported_not_papered_over(tmp_path):
    scenes, ra, rb = _two_runs(tmp_path)
    missing = C.compare_runs(ra, "SIMULATED-oracle", tmp_path / "nowhere", "gemini-x", n_boot=50)
    assert missing["status"] == "not_comparable" and "gemini-x" in missing["reason"] and "overall" not in missing
    # a second run on fewer tasks must be flagged
    cfg = _ecfg(tmp_path); cfg["results_root"] = str(tmp_path / "res_c")
    R.run_model(ModelSpec("SIMULATED-c", "mock", "simulated/c", {"profile": "oracle"}), scenes[:4], tmp_path / "ds", cfg, progress=lambda *_: None)
    partial = C.compare_runs(ra, "SIMULATED-oracle", tmp_path / "res_c", "SIMULATED-c", n_boot=50)
    assert partial["status"] == "compared_with_disclosed_differences"
    assert any("task ids differ" in p for p in partial["comparability"]["problems"]) and partial["n_pairs_scored_by_both"] == 4


def test_failed_calls_are_excluded_from_pairs_and_counted_as_wrong_in_the_strict_row(tmp_path):
    scenes, ra, rb = _two_runs(tmp_path, profile_b="oracle")
    path = rb / "predictions" / "SIMULATED-b.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[0].update({"outcome": "no_response", "correct": False, "failure_type": "api_error"})
    path.write_text("\n".join(json.dumps(r) for r in rows))
    comp = C.compare_runs(ra, "SIMULATED-oracle", rb, "SIMULATED-b", n_boot=100)
    assert comp["b"]["n_failed"] == 1 and comp["n_pairs_excluded_for_failed_calls"] == 1
    assert comp["overall"]["n"] == len(scenes) - 1 and comp["overall"]["table"]["only_a_correct"] == 0
    assert comp["overall_strict_failures_as_wrong"]["n"] == len(scenes) and comp["overall_strict_failures_as_wrong"]["table"]["only_a_correct"] == 1


# ---------------------------------------------------------------- clearance descriptors
def _ann(points_extra=None):
    cam = Camera(position=[0.0, -5.0, 3.0], target=[0.0, 5.0, 0.0])
    fx, fy, cx, cy = cam.intrinsics()
    objs = [{"uid": "obj_a", "label": "A11", "bottom_z": 0.0, "footprint": [[-2, 1], [-1, 1], [-1, 2], [-2, 2]]},
            {"uid": "obj_b", "label": "B22", "bottom_z": 0.0, "footprint": [[1, 1], [2, 1], [2, 2], [1, 2]]}]
    return {"camera": {"position": cam.position, "rotation_world_to_cam": cam.rotation().tolist(), "fx": fx, "fy": fy, "cx": cx, "cy": cy},
            "objects": objs + (points_extra or []), "instance_ids": {"obj_a": 10, "obj_b": 11}}


def _task(gap, required, p, q, template="passage_numeric", vis=(1.0, 1.0)):
    return {"task_id": "t1", "scene_id": "s000_v0", "template": template, "expected_behavior": "answer", "difficulty": "easy",
            "reference_answer": "yes" if gap >= required else "no", "image_path": "images/x.png", "question": "q",
            "evidence": {"gap_m": gap, "required_m": required, "robot_width_m": required - 0.2, "closest_points": [p, q],
                         "objects": {"A11": {"uid": "obj_a", "class": "box", "visibility": vis[0]}, "B22": {"uid": "obj_b", "class": "box", "visibility": vis[1]}},
                         "observability_contract": {"floor_gap": [["obj_a", "obj_b"]]}}}


def test_clearance_descriptors_and_flags():
    lateral = describe_item(_task(2.0, 0.8, [-1.0, 1.5], [1.0, 1.5]), _ann())
    assert lateral["ratio"] == 2.5 and lateral["truth_passable"] and lateral["depth_alignment"] == pytest.approx(0.0, abs=1e-6)
    assert lateral["flags"] == [] and not lateral["potentially_ambiguous"] and lateral["pair_instance_ids"] == [10, 11]
    (u0, v0), (u1, v1) = lateral["gap_segment_px"]
    assert v0 == pytest.approx(v1, abs=0.2) and u0 < 480 < u1 and lateral["gap_px"] == pytest.approx(u1 - u0, abs=0.2)   # symmetric about the image centre
    depth = describe_item(_task(1.0, 0.8, [0.0, 2.0], [0.0, 3.0]), _ann())
    assert depth["depth_alignment"] == pytest.approx(1.0, abs=1e-6) and set(depth["flags"]) == {"near_threshold", "depth_aligned"}
    assert depth["gap_px"] < lateral["gap_px"] / 2                         # the same metre is far shorter on screen when it points away
    far = describe_item(_task(1.0, 0.76, [-0.5, 1.5], [0.5, 1.5]), _ann())
    assert far["ratio"] == pytest.approx(1.3158, abs=1e-3) and "near_threshold" not in far["flags"]
    hidden = describe_item(_task(2.0, 0.8, [-1.0, 1.5], [1.0, 1.5], vis=(1.0, 0.3)), _ann())
    assert hidden["flags"] == ["low_visibility"] and hidden["min_pair_visibility"] == 0.3
    blocker = [{"uid": "obj_c", "label": "C33", "bottom_z": 0.0, "footprint": [[-0.2, 1.3], [0.2, 1.3], [0.2, 1.7], [-0.2, 1.7]]},
               {"uid": "obj_d", "label": "D44", "bottom_z": 1.2, "footprint": [[-0.2, 1.3], [0.2, 1.3], [0.2, 1.7], [-0.2, 1.7]]}]
    blocked = describe_item(_task(2.0, 0.8, [-1.0, 1.5], [1.0, 1.5]), _ann(blocker))
    assert blocked["third_objects_in_gap"] == ["C33"] and "third_object_in_gap" in blocked["flags"]      # the shelf-height object does not block
    edge = describe_item(dict(_task(0.6, 0.8, [-0.3, 1.5], [0.3, 1.5], template="gap_bin"), reference_answer="between 0.5 m and 1 m"), _ann())
    assert edge["nearest_bin_edge_m"] == 0.5 and edge["flags"] == ["near_threshold"] and "ratio" not in edge
    assert describe_item({**_task(1, 1, [0, 0], [1, 1], template="wider_gap"), "evidence": {"gap_m": {"x": 1.0}}}, None)["flags"] == []


def test_clearance_tables_separate_false_passes_from_false_fails(tmp_path):
    from PIL import Image
    root = tmp_path / "ds"
    (root / "images").mkdir(parents=True); (root / "annotations" / "s000").mkdir(parents=True)
    Image.new("RGB", (960, 720), (150, 150, 150)).save(root / "images" / "x.png")
    Image.fromarray(np.zeros((720, 960), np.uint8)).save(root / "annotations" / "s000" / "s000_v0_mask.png")
    (root / "annotations" / "s000" / "s000_v0.json").write_text(json.dumps(_ann()))
    specs = [(1.16, "yes", "no"), (1.4, "yes", "no"), (2.2, "yes", "yes"), (2.5, "yes", "yes"), (0.6, "no", "no"), (0.7, "no", "yes")]
    tasks, a, b = [], [], []
    for i, (ratio, truth, ans_a) in enumerate(specs):
        t = dict(_task(0.8 * ratio, 0.8, [-0.4 * ratio, 1.5], [0.4 * ratio, 1.5]), task_id=f"t{i}", base_scene_id=f"s{i:03d}", view="v0")
        tasks.append(t)
        row = {"task_id": t["task_id"], "base_scene_id": t["base_scene_id"], "outcome": "x", "abstain": False, "confidence": 0.6, "reasoning_summary": "r"}
        a.append(dict(row, answer=ans_a, correct=ans_a == truth))
        b.append(dict(row, answer=truth, correct=True))
    b[0].update(answer="no", correct=False)                                # both models miss the near-threshold item
    an = analyse_clearance(root, tasks, {"A": a, "B": b}, n_boot=100)
    pa = an["per_model"]["A"]["passability"]
    assert (pa["false_fail"]["k"], pa["false_fail"]["n"]) == (2, 4) and (pa["false_pass"]["k"], pa["false_pass"]["n"]) == (1, 2)
    assert an["per_model"]["A"]["threshold"]["errors_near_threshold"] == 1 and an["per_model"]["A"]["threshold"]["largest_ratio_answered_wrong"] == 1.4
    assert an["per_model"]["A"]["by_gap_to_requirement_ratio"]["1-1.2x"]["k"] == 0
    ea = an["paired"]["error_attribution"]
    assert ea["missed_by_both"] == ["t0"] and ea["missed_by_both_and_flagged"] == ["t0"] and ea["missed_only_by_a"] == ["t1", "t5"] and ea["missed_only_by_b"] == []
    assert an["paired"]["passability"]["table"]["only_b_correct"] == 2
    gallery = build_gallery(root, an, tmp_path / "gal")
    assert sorted(g["task_id"] for g in gallery) == ["t0", "t1", "t5"] and all(Path(g["panel"]).exists() for g in gallery)
    assert math.isfinite(an["items"][0]["gap_px"])


def test_compare_command_reports_a_model_that_could_not_be_run(tmp_path, capsys):
    """The Phase 3 situation: model B failed its provider check. The report must say so and compare nothing."""
    scenes, ra, _ = _two_runs(tmp_path)
    ds = tmp_path / "ds"
    (ds / "questions").mkdir(parents=True, exist_ok=True)
    (ds / "questions" / "tasks.jsonl").write_text("\n".join(json.dumps(t) for t in scenes))
    check = tmp_path / "checks.json"
    check.write_text(json.dumps({"checks": {"gemini-x": {"passed": False, "checked_at": "2026-11-21T01:35:07", "steps": {
        "credentials": {"ok": True}, "request": {"ok": False, "error": "HTTP 429 quota (no_quota): this project has no quota for gemini-x (limit 0)"}}}}}))
    out = tmp_path / "exp" / "comparison"
    code = main(["compare", "--root", str(ds), "--a", str(ra), "--run-a", "SIMULATED-oracle", "--b", str(tmp_path / "exp" / "none"),
                 "--run-b", "gemini-x", "--b-check", str(check), "--out", str(out), "--bootstrap", "50"])
    assert code == 0
    text = (out / "COMPARISON_REPORT.md").read_text()
    assert "NO COMPARISON: `gemini-x` HAS NOT BEEN EVALUATED" in text and "limit 0" in text and "No other model was substituted" in text
    assert "Not available: `gemini-x` has no results." in text
    assert json.loads((out / "comparison.json").read_text())["status"] == "not_comparable"


def test_cross_model_report_with_a_complete_an_incomplete_and_a_missing_model(tmp_path, capsys):
    """Three situations at once: a model that ran, one that stopped part-way, one that never ran. None may be dressed up."""
    from visiprobe.evaluation.cross_model import cross_model, false_confident, summary_row
    scenes, ra, rb = _two_runs(tmp_path, profile_b="first_option")
    ds = tmp_path / "ds"
    (ds / "questions").mkdir(parents=True, exist_ok=True)
    (ds / "questions" / "tasks.jsonl").write_text("\n".join(json.dumps(t) for t in scenes))
    cfg = _ecfg(tmp_path); cfg["results_root"] = str(tmp_path / "res_partial")
    R.run_model(ModelSpec("SIMULATED-partial", "mock", "simulated/p", {"profile": "oracle"}), scenes, tmp_path / "ds", cfg, progress=lambda *_: None)
    path = tmp_path / "res_partial" / "predictions" / "SIMULATED-partial.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    for r in rows[:2]:                                            # two tasks never got an answer (time budget, say)
        r.update({"outcome": "no_response", "correct": False, "failure_type": "api_error"})
    path.write_text("\n".join(json.dumps(r) for r in rows))
    assert false_confident({"outcome": "wrong_answer", "confidence": 0.9}, 0.8) and not false_confident({"outcome": "wrong_answer", "confidence": 0.5}, 0.8)
    assert not false_confident({"outcome": "correct_answer", "confidence": 0.99}, 0.8) and false_confident({"outcome": "hallucinated_answer", "confidence": 0.8}, 0.8)
    row = summary_row("x", rows, None, 0.8)
    assert row["n_tasks"] == len(scenes) and row["n_scored"] == len(scenes) - 2 and row["complete"] is False
    out = tmp_path / "exp4" / "comparison"
    code = main(["cross-model", "--root", str(ds), "--reference", f"ref={ra}:SIMULATED-oracle", "--model", f"b={rb}:SIMULATED-b",
                 "--model", f"partial={tmp_path / 'res_partial'}:SIMULATED-partial", "--model", f"gated={tmp_path / 'none'}:gemma-x",
                 "--not-run", "gated=licence-gated repository, no token supplied", "--out", str(out), "--bootstrap", "50"])
    assert code == 0
    cm = json.loads((out / "cross_model.json").read_text())
    assert [r["label"] for r in cm["summary"]] == ["ref", "b", "partial", "gated"] and set(cm["pairs"]) == {"b", "partial"}
    assert cm["not_compared"] == {"gated": "no predictions for gated"} and cm["pairs"]["partial"]["n_pairs_excluded_for_failed_calls"] == 2
    assert cm["pairs"]["b"]["false_confident"]["n"] == len(scenes)
    text = (out / "CROSS_MODEL_REPORT.md").read_text()
    assert "NOT EVALUATED: `gated`" in text and "licence-gated repository, no token supplied" in text
    assert f"`partial`: {len(scenes) - 2} of {len(scenes)} tasks scored" in text and "INCOMPLETE RUNS" in text
    assert "this design cannot attribute it to any single one of those properties, model size included" in text
    assert "| gated | not run |" in text
