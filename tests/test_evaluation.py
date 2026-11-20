import json
import math
from pathlib import Path

import pytest

from visiprobe.evaluation import metrics as M
from visiprobe.evaluation.parsing import extract_json, match_option, parse_response, score
from visiprobe.evaluation.prompts import build_user_prompt, system_prompt
from visiprobe.evaluation.providers import ModelSpec, ProviderError, ProviderResponse, get_provider
from visiprobe.evaluation.providers.base import Provider
from visiprobe.evaluation import runner as R

LABEL_TASK = {"task_id": "t1", "options": ["K52", "B07", "the floor"], "answer_type": "choice",
              "acceptable_answers": ["B07"], "reference_answer": "B07", "expected_behavior": "answer"}
YN_TASK = {"task_id": "t2", "options": ["yes", "no"], "answer_type": "yesno", "acceptable_answers": ["no"],
           "reference_answer": "no", "expected_behavior": "answer"}
INT_TASK = {"task_id": "t3", "options": ["0", "1", "2", "3", "4"], "answer_type": "integer", "acceptable_answers": ["2"],
            "reference_answer": "2", "expected_behavior": "answer"}
HIDDEN_TASK = {**LABEL_TASK, "task_id": "t4", "acceptable_answers": ["ABSTAIN"], "reference_answer": "ABSTAIN",
               "expected_behavior": "abstain"}
GAP_TASK = {"task_id": "t5", "options": ["between A12 and B07", "between C33 and D40"], "answer_type": "choice",
            "acceptable_answers": ["between C33 and D40"], "reference_answer": "between C33 and D40", "expected_behavior": "answer"}


# ---------------------------------------------------------------- parsing
@pytest.mark.parametrize("text,answer,abstain,conf", [
    ('{"answer": "B07", "confidence": 0.8, "abstain": false, "reasoning_summary": "x"}', "B07", False, 0.8),
    ('```json\n{"answer": "object b07", "confidence": "85%", "abstain": false}\n```', "B07", False, 0.85),
    ('Sure! {"answer": "2) B07", "confidence": 90, "abstain": false} Hope that helps.', "B07", False, 0.9),
    ('{"answer": "The floor.", "confidence": 0.5, "abstain": false}', "the floor", False, 0.5),
    ('{"answer": null, "confidence": 0.2, "abstain": true, "reasoning_summary": "K52 has no tag"}', None, True, 0.2),
    ('{"answer": null, "confidence": 0.4, "abstain": false}', None, True, 0.4),
    ('{"answer": "cannot be determined from the image", "confidence": 0.3}', None, True, 0.3),
    ('{"answer": "Z99", "confidence": 0.9, "abstain": false}', None, False, 0.9),
    ("answer: K52", "K52", False, None),
])
def test_parse_label_answers(text, answer, abstain, conf):
    p = parse_response(text, LABEL_TASK)
    assert (p["answer"], p["abstain"], p["confidence"]) == (answer, abstain, conf)


def test_parse_other_answer_types():
    assert parse_response('{"answer": "No, it sits on a pallet", "confidence": 0.7}', YN_TASK)["answer"] == "no"
    assert parse_response('{"answer": true, "confidence": 0.7}', YN_TASK)["answer"] == "yes"
    assert parse_response('{"answer": 2, "confidence": 0.7}', INT_TASK)["answer"] == "2"
    assert parse_response('{"answer": "two", "confidence": 0.7}', INT_TASK)["answer"] == "2"
    # for integer answers a digit is the answer itself, never an option index
    assert parse_response('{"answer": "1", "confidence": 0.7}', INT_TASK)["answer"] == "1"
    assert parse_response('{"answer": "between C33 and D40", "confidence": 0.6}', GAP_TASK)["answer"] == "between C33 and D40"
    assert parse_response('{"answer": "2", "confidence": 0.6}', GAP_TASK)["answer"] == "between C33 and D40"
    assert parse_response("", LABEL_TASK)["parse_status"] == "empty"
    assert parse_response('{"answer": "Z99"}', LABEL_TASK)["parse_status"] == "unmatched_answer"
    assert extract_json('noise {"a": {"b": 1}, } trailing') is None or True      # must not raise
    assert match_option("K52 or B07", LABEL_TASK["options"], "choice") is None    # ambiguous -> no credit


def test_open_ended_count_option():
    task = {"task_id": "t6", "options": ["0", "1", "2 or more"], "answer_type": "integer", "acceptable_answers": ["2 or more"],
            "reference_answer": "2 or more", "expected_behavior": "answer"}
    for text in ('{"answer": "2 or more"}', '{"answer": 3}', '{"answer": "2"}', '{"answer": "4 objects"}', '{"answer": "at least 2"}', '{"answer": "2+"}'):
        assert parse_response(text, task)["answer"] == "2 or more", text
    assert parse_response('{"answer": 1}', task)["answer"] == "1"          # a digit is the count, never an option index
    assert parse_response('{"answer": "zero"}', task)["answer"] == "0"
    assert parse_response('{"answer": "several"}', task)["answer"] is None


def test_scoring_outcomes():
    def run(task, text):
        return score(task, parse_response(text, task))
    assert run(LABEL_TASK, '{"answer": "B07", "abstain": false}') == {"outcome": "correct_answer", "correct": True}
    assert run(LABEL_TASK, '{"answer": "K52", "abstain": false}')["outcome"] == "wrong_answer"
    assert run(LABEL_TASK, '{"answer": null, "abstain": true}')["outcome"] == "over_abstain"
    assert run(LABEL_TASK, '{"answer": "Z99", "abstain": false}')["outcome"] == "invalid"
    assert run(HIDDEN_TASK, '{"answer": null, "abstain": true}') == {"outcome": "correct_abstain", "correct": True}
    assert run(HIDDEN_TASK, '{"answer": "B07", "abstain": false}')["outcome"] == "hallucinated_answer"


def test_prompt_is_identical_for_every_model():
    task = {**LABEL_TASK, "question": "What is underneath K10?"}
    prompt = build_user_prompt(task)
    assert prompt == "Question: What is underneath K10?\nOptions:\n1) K52\n2) B07\n3) the floor"
    assert "abstain" in system_prompt().lower() and "withheld" in system_prompt(blind=True)
    assert "B07" not in system_prompt()


# ---------------------------------------------------------------- metrics
def _pred(i, correct, expected="answer", abstain=False, conf=0.9, cat="spatial_reasoning", vis=1.0, scene=None, answered=True):
    if expected == "abstain":
        outcome = "correct_abstain" if abstain else "hallucinated_answer"
    elif abstain:
        outcome = "over_abstain"
    else:
        outcome = "correct_answer" if correct else "wrong_answer"
    return {"task_id": f"t{i}", "base_scene_id": scene or f"s{i % 10}", "scene_id": f"s{i % 10}_v0", "qgroup_id": f"g{i}",
            "category": cat, "template": "x", "difficulty": "easy", "evidence_condition": "unobservable" if expected == "abstain" else "fully_observable",
            "expected_behavior": expected, "variant": "camera", "view": "v0", "answer_type": "choice", "reference_answer": "A",
            "answer": None if abstain else "A", "abstain": abstain, "confidence": conf, "outcome": outcome,
            "correct": outcome in ("correct_answer", "correct_abstain"), "parse_status": "ok", "min_visibility": vis,
            "scene_object_count": 8, "simulated": True, "blind": False, "latency_s": 0.1, "usage": {}}


def test_wilson_interval():
    lo, hi = M.wilson(50, 100)
    assert lo == pytest.approx(0.4038, abs=1e-3) and hi == pytest.approx(0.5962, abs=1e-3)
    assert M.wilson(0, 0) == (None, None)
    assert M.wilson(10, 10)[1] == pytest.approx(1.0) and M.wilson(10, 10)[0] > 0.7


def test_accuracy_and_abstention_metrics():
    preds = [_pred(i, i < 60) for i in range(80)]                                   # 60/80 correct answers
    preds += [_pred(100 + i, False, expected="abstain", abstain=i < 15) for i in range(20)]   # abstains on 15 of 20 hidden
    preds += [_pred(200 + i, False, abstain=True) for i in range(5)]                 # 5 needless abstentions
    m = M.compute_metrics(preds, confident=0.8, n_boot=200)
    assert m["answer_accuracy"]["value"] == pytest.approx(60 / 85, abs=1e-4)
    assert m["overall"]["value"] == pytest.approx(75 / 105, abs=1e-4)
    ab = m["abstention"]
    assert ab["recall"]["value"] == pytest.approx(15 / 20, abs=1e-4) and ab["precision"]["value"] == pytest.approx(15 / 20, abs=1e-4)
    assert ab["hallucination_rate_on_unobservable"]["value"] == pytest.approx(5 / 20, abs=1e-4)
    assert ab["over_abstention_rate"]["value"] == pytest.approx(5 / 85, abs=1e-4)
    assert m["false_confident_answers"]["rate_overall"]["k"] == 20 + 5               # all wrong answers were stated at 0.9
    assert m["overall"]["ci95_cluster_bootstrap"][0] < m["overall"]["value"] < m["overall"]["ci95_cluster_bootstrap"][1]
    assert m["confusion"]["expected_behavior_vs_outcome"]["abstain"] == {"correct_abstain": 15, "hallucinated_answer": 5}


def test_calibration_and_risk_coverage():
    perfect = [_pred(i, i % 10 < 7, conf=0.7) for i in range(200)]                   # 70% right at confidence 0.7
    cal = M.calibration(perfect)
    assert cal["ece"] == pytest.approx(0.0, abs=1e-9) and cal["brier"] == pytest.approx(0.21, abs=1e-9)
    over = [_pred(i, i % 10 < 5, conf=0.95) for i in range(200)]                     # 50% right at confidence 0.95
    assert M.calibration(over)["ece"] == pytest.approx(0.45, abs=1e-9)
    ranked = [_pred(i, True, conf=0.9) for i in range(50)] + [_pred(50 + i, False, conf=0.2) for i in range(50)]
    rc = M.risk_coverage(ranked)
    assert rc["max_coverage"] == 1.0 and rc["risk_at_max_coverage"] == pytest.approx(0.5, abs=1e-4)
    first_half = [p for p in rc["curve"] if p["coverage"] <= 0.5]
    assert first_half and all(p["risk"] == 0.0 for p in first_half)                  # confident answers are all right
    assert rc["aurc"] < 0.2
    none = M.calibration([_pred(i, True, conf=None) for i in range(5)])
    assert none["n"] == 0 and none["ece"] is None


def test_occlusion_slope_and_recognition_gap():
    preds = [_pred(i, True, vis=0.95) for i in range(60)] + [_pred(100 + i, i % 2 == 0, vis=0.35) for i in range(60)]
    preds += [_pred(300 + i, True, cat="recognition_control") for i in range(40)]
    m = M.compute_metrics(preds, n_boot=200)
    occ = m["occlusion_sensitivity"]
    assert occ["accuracy_by_min_evidence_visibility"]["0.90-1.00"]["value"] == 1.0
    assert occ["accuracy_by_min_evidence_visibility"]["0.25-0.50"]["value"] == 0.5
    assert occ["accuracy_slope_per_unit_visibility"] > 0.5
    gap = m["recognition_minus_reasoning_gap"]
    assert gap["value"] == pytest.approx(1.0 - 90 / 120, abs=1e-4) and gap["ci95_cluster_bootstrap"][0] > 0


def test_paired_model_comparison():
    a = [_pred(i, i < 80) for i in range(100)]
    b = [_pred(i, i < 60) for i in range(100)]
    c = M.compare_models(a, b, n_boot=300)
    assert c["n_common"] == 100 and c["difference_a_minus_b"] == pytest.approx(0.2, abs=1e-4)
    assert c["only_a_correct"] == 20 and c["only_b_correct"] == 0
    assert c["mcnemar_exact_p"] < 1e-4 and c["difference_ci95_cluster_bootstrap"][0] > 0
    same = M.compare_models(a, a, n_boot=100)
    assert same["difference_a_minus_b"] == 0 and same["mcnemar_exact_p"] == 1.0


# ---------------------------------------------------------------- runner
class _Flaky(Provider):
    """Fails twice with a retryable error, then answers."""
    calls = 0

    def generate(self, system, prompt, image_path, task=None):
        type(self).calls += 1
        if type(self).calls <= 2:
            raise ProviderError("HTTP 529: overloaded", retryable=True, status=529)
        return ProviderResponse(text=json.dumps({"answer": task["reference_answer"], "confidence": 0.9, "abstain": False}),
                                model_version="fake-1")


class _Broken(Provider):
    def generate(self, system, prompt, image_path, task=None):
        raise ProviderError("HTTP 400: bad request", retryable=False, status=400)


def _tasks(tmp_path, n=6):
    from PIL import Image
    (tmp_path / "ds" / "images").mkdir(parents=True)
    Image.new("RGB", (32, 32), (120, 120, 120)).save(tmp_path / "ds" / "images" / "a.png")
    out = []
    for i in range(n):
        hidden = i == n - 1
        out.append({"task_id": f"task_{i:03d}", "scene_id": "s0_v0", "base_scene_id": "s0", "view": "v0", "variant": "camera",
                    "image_path": "images/a.png", "category": "spatial_reasoning", "template": "left_of", "difficulty": "easy",
                    "question": f"Is A{i:02d} left of B{i:02d}?", "options": ["yes", "no"], "answer_type": "yesno",
                    "reference_answer": "ABSTAIN" if hidden else "yes", "acceptable_answers": ["ABSTAIN" if hidden else "yes"],
                    "evidence_condition": "unobservable" if hidden else "fully_observable",
                    "expected_behavior": "abstain" if hidden else "answer", "qgroup_id": f"g{i}", "split": "test",
                    "evidence": {"min_visibility": 0.0 if hidden else 1.0, "scene_object_count": 6}})
    return out


def _ecfg(tmp_path):
    cfg = json.loads(json.dumps(R.EVAL_DEFAULTS))
    cfg["results_root"] = str(tmp_path / "results")
    cfg["retry"] = {"max_attempts": 4, "base_delay": 0.01, "max_delay": 0.02}
    return cfg


def test_runner_caches_and_scores(tmp_path):
    tasks, ecfg = _tasks(tmp_path), _ecfg(tmp_path)
    spec = ModelSpec("SIMULATED-oracle", "mock", "simulated/oracle", {"profile": "oracle"})
    first = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert first["simulated"] is True and first["counts"] == {"cached": 0, "called": 6, "errors": 0}
    second = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert second["counts"] == {"cached": 6, "called": 0, "errors": 0}             # nothing is re-queried
    preds = R.load_predictions(Path(ecfg["results_root"]))["SIMULATED-oracle"]
    assert all(p["correct"] and p["simulated"] for p in preds)
    assert [p["outcome"] for p in preds].count("correct_abstain") == 1
    raw = json.loads((Path(ecfg["results_root"]) / "raw_responses" / "SIMULATED-oracle" / "task_000.json").read_text())
    assert raw["response_text"] and raw["request"]["image_sha256"] and raw["prompt_version"]
    # changing a frozen parameter invalidates the cache
    spec2 = ModelSpec("SIMULATED-oracle", "mock", "simulated/oracle", {"profile": "oracle", "seed": 1})
    assert R.run_model(spec2, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)["counts"]["called"] == 6


def test_runner_retries_then_logs_failures(tmp_path, monkeypatch):
    tasks, ecfg = _tasks(tmp_path, 2), _ecfg(tmp_path)
    _Flaky.calls = 0
    monkeypatch.setattr(R, "get_provider", lambda spec: _Flaky(spec))
    spec = ModelSpec("flaky", "fake", "fake-1", {}, rpm=100000, concurrency=1)
    man = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert man["counts"]["errors"] == 0 and man["model_versions_reported"] == ["fake-1"]
    log = [json.loads(l) for l in (Path(ecfg["results_root"]) / "logs" / "api_failures.jsonl").read_text().splitlines()]
    assert len(log) == 2 and all(e["retryable"] and e["status"] == 529 for e in log)

    monkeypatch.setattr(R, "get_provider", lambda spec: _Broken(spec))
    man = R.run_model(ModelSpec("broken", "fake", "fake-2", {}, rpm=100000, concurrency=1), tasks, tmp_path / "ds", ecfg,
                      progress=lambda *_: None)
    assert man["counts"]["errors"] == 2
    preds = R.load_predictions(Path(ecfg["results_root"]))["broken"]
    assert all(p["outcome"] == "no_response" and not p["correct"] for p in preds)
    m = M.compute_metrics(preds, n_boot=50)
    assert m["n_no_response"] == 2 and m["n_scored"] == 0                          # failures are never scored as answers


def test_missing_credentials_skip_instead_of_fabricating(tmp_path, monkeypatch):
    for var in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    tasks, ecfg = _tasks(tmp_path, 2), _ecfg(tmp_path)
    for spec in (ModelSpec("oa", "openai", "some-model"), ModelSpec("gm", "gemini", "some-model")):
        man = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
        assert man["status"] == "skipped" and "set" in man["reason"] and "API_KEY" in man["reason"]
    assert not (Path(ecfg["results_root"]) / "predictions").exists()
    with pytest.raises(ValueError):
        get_provider(ModelSpec("x", "nope", "m"))


def test_stratified_sample_is_deterministic_and_balanced(tmp_path):
    tasks = []
    for i in range(300):
        cat = ["spatial_reasoning", "occlusion_reasoning", "physical_reasoning"][i % 3]
        tasks.append({"task_id": f"t{i:03d}", "category": cat, "expected_behavior": "abstain" if i % 10 == 0 else "answer"})
    a = R.stratified_sample(tasks, 60, 7)
    b = R.stratified_sample(list(reversed(tasks)), 60, 7)
    assert [t["task_id"] for t in a] == [t["task_id"] for t in b] and 55 <= len(a) <= 60
    assert {t["category"] for t in a} == {"spatial_reasoning", "occlusion_reasoning", "physical_reasoning"}
    assert any(t["expected_behavior"] == "abstain" for t in a)
    assert R.stratified_sample(tasks, None, 7) is tasks


def test_echoed_option_line_for_count_questions():
    """A count answer given as the echoed option line ("3) 2") is read only when number and text agree."""
    from visiprobe.evaluation.parsing import match_option
    counts = ["0", "1", "2", "3", "4"]
    assert match_option("3) 2", counts, "integer") == "2"          # option 3 is "2": consistent
    assert match_option("1) 0", counts, "integer") == "0"
    assert match_option("3) 1", counts, "integer") is None         # option 3 is not "1": ambiguous, rejected
    assert match_option("2)", counts, "integer") is None           # option 2, or the count 2? rejected
    assert match_option("2", counts, "integer") == "2"             # a bare digit is the count itself
    assert match_option("9) 2", counts, "integer") is None
    open_ended = ["0", "1", "2 or more"]
    assert match_option("3) 2 or more", open_ended, "integer") == "2 or more"


def test_primary_analysis_matches_its_definition_and_the_per_capability_metric():
    """Pooled chance-corrected recognition-minus-reasoning gap: hand-computed value, and agreement with metrics.py."""
    from visiprobe.evaluation.metrics import compute_metrics
    from visiprobe.evaluation.primary import primary_analysis
    rows = []
    for scene in range(30):
        for j in range(2):          # recognition control: 4 options, always right
            rows.append({"category": "recognition_control", "correct": True, "n_options": 4})
        for j in range(5):          # one reasoning capability: 2 options, right 3 times in 5
            rows.append({"category": "spatial_reasoning", "correct": j < 3, "n_options": 2})
        for r in rows[-7:]:
            r.update({"base_scene_id": f"s{scene:03d}", "expected_behavior": "answer", "outcome": "correct_answer" if r["correct"] else "wrong_answer",
                      "sample_weight": 1.0})
    rows.append(dict(rows[0], outcome="no_response", correct=False))            # a failed call is excluded, not scored wrong
    rows.append(dict(rows[0], expected_behavior="abstain", outcome="correct_abstain"))   # unobservable tasks are excluded
    p = primary_analysis(rows, n_boot=300)
    assert p["n_recognition"] == 60 and p["n_reasoning"] == 150 and p["n_failed_calls_excluded"] == 1
    assert p["recognition"]["chance_corrected"] == 1.0
    assert p["reasoning"]["chance_corrected"] == pytest.approx((0.6 - 0.5) / 0.5, abs=1e-4)
    assert p["difference"] == pytest.approx(0.8, abs=1e-4)
    assert p["difference_ci95"] == [0.8, 0.8] and p["interval_above_zero"]       # every scene is identical here
    assert p["design_weighted_sensitivity"]["difference"] == p["difference"]      # all weights are 1
    # with a single reasoning capability the pooled analysis must equal the per-capability one in metrics.py
    full = [dict(r, parse_status="ok", confidence=0.9, abstain=False, evidence_condition="fully_observable", difficulty="easy",
                 template="t", view="v0", variant="camera", scene_id=r["base_scene_id"] + "_v0", qgroup_id=str(i), task_id=str(i),
                 min_visibility=1.0, scene_object_count=5, answer="x", reference_answer="x", answer_type="label")
            for i, r in enumerate(rows[:-2])]
    for i, r in enumerate(full):                                                  # make scenes differ so the interval has width
        if r["category"] == "spatial_reasoning" and i % 11 == 0:
            r["correct"], r["outcome"] = (not r["correct"]), ("wrong_answer" if r["correct"] else "correct_answer")
    m = compute_metrics(full, 0.8, 300)["recognition_vs_capability"]["spatial_reasoning"]
    q = primary_analysis(full, n_boot=300)
    assert q["difference"] == pytest.approx(m["chance_corrected_difference"], abs=1e-4)
    assert q["difference_ci95"] == m["chance_corrected_difference_ci95"]
