"""Phase 5: the image ablation, exercised end to end with a fake backend (no model, no GPU, no network)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from visiprobe.evaluation import ablation as ab
from visiprobe.evaluation import ablation_backends, prompts
from visiprobe.evaluation.protocol import CODE_FILES
from visiprobe.evaluation.providers.base import ModelSpec, ProviderError

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "dataset_v3"
SUBSET = ROOT / "experiments/phase5_validation/ablation/dev_ablation_subset.json"
needs_data = pytest.mark.skipif(not (DATA / "questions" / "tasks.jsonl").exists() or not SUBSET.exists(), reason="v3 dataset or ablation subset not present")


def _annotation():
    obj = lambda label, vis, amodal, tag: {"label": label, "bbox_visible": vis, "bbox_amodal": amodal, "in_frame_fraction": 1.0 if amodal else 0.0,  # noqa: E731
                                           "label_tag": {"placed": bool(tag), "box": tag} if tag else {"placed": False}}
    return {"image": {"width": 960, "height": 720},
            "objects": [obj("A11", [100, 200, 180, 260], [100, 200, 180, 260], [120, 180, 156, 196]),
                        obj("B22", None, [400, 300, 460, 380], None),                      # hidden: only the box it would occupy
                        obj("C33", None, None, None)]}                                      # out of frame


def _task(question, **kw):
    return {"task_id": "t1", "question": question, "options": ["yes", "no"], "answer_type": "yesno", "category": "geometric_reasoning", "template": "passage_numeric",
            "expected_behavior": "answer", "reference_answer": "yes", "acceptable_answers": ["yes"], "split": "dev", "base_scene_id": "s1", "scene_id": "s1_v0",
            "image_path": "images/s1_v0.png", **kw}


def test_crop_box_holds_every_named_object_and_its_tag_and_uses_the_hidden_objects_place():
    box = ab.relevant_box(_task("Is the gap between object A11 and object B22 wide enough?"), _annotation())
    x0, y0, x1, y1 = box["box"]
    assert x0 <= 100 and y0 <= 180 and x1 >= 460 and y1 >= 380            # both objects, the tag above A11, and padding
    assert box["objects_in_crop"] == ["A11", "B22"] and box["named_objects_without_a_box"] == []
    assert 0 <= x0 < x1 <= 960 and 0 <= y0 < y1 <= 720


def test_crop_box_is_none_when_nothing_named_is_in_frame_and_small_boxes_are_widened():
    assert ab.relevant_box(_task("What is object C33?"), _annotation()) is None
    small = ab.relevant_box(_task("What is object A11?"), _annotation())["box"]
    assert small[2] - small[0] >= ab.CROP_MIN_SIDE and small[3] - small[1] >= ab.CROP_MIN_SIDE


def test_ablation_refuses_tasks_that_are_not_development_tasks(tmp_path):
    spec = ModelSpec(name="m", provider="hf_local", model="x")
    with pytest.raises(ValueError, match="development tasks only"):
        ab.run_ablation(spec, object(), [_task("Q A11?", split="test")], tmp_path, tmp_path / "out", ["full"])
    with pytest.raises(ValueError, match="unknown condition"):
        ab.run_ablation(spec, object(), [_task("Q A11?")], tmp_path, tmp_path / "out", ["sharpened"])


def test_ablation_code_is_outside_every_frozen_protocol():
    pinned = {Path(f).name for f in CODE_FILES}
    assert "ablation.py" not in pinned and "ablation_backends.py" not in pinned
    for proto in sorted((ROOT / "protocol").glob("eval_protocol_v*.json")):
        text = proto.read_text()
        assert "ablation" not in text


class FakeBackend:
    """Answers from the reference: right on `crop` and `full_plus_crop`, 'yes' to everything otherwise. Records what it was sent."""

    calls = []

    def __init__(self, spec):
        self.spec = spec

    def generate_images(self, system, prompt, image_paths, processor_call=None):
        FakeBackend.calls.append({"system": system, "prompt": prompt, "images": [Path(p) for p in image_paths], "processor_call": dict(processor_call or {})})
        if "FAIL" in self.spec.name and len(image_paths) == 2:
            raise ProviderError("CUDA out of memory during generation (2 image(s))", retryable=False)
        options = [line.split(") ", 1)[1] for line in prompt.split("Options:\n", 1)[1].splitlines() if ") " in line[:4]]
        zoomed = len(image_paths) == 2 or "__crop" in image_paths[0].name
        last = Path(image_paths[-1]).name                              # a crop file is named after its task, a full image after its scene
        question = prompt.split("\nOptions:")[0][len("Question: "):]
        task = FakeBackend.tasks[last.split("__crop")[0]] if "__crop" in last else FakeBackend.tasks[(question, last)]
        if zoomed:
            answer = None if task["expected_behavior"] == "abstain" else task["acceptable_answers"][0]
        else:
            answer = "yes" if "yes" in options else options[0]
        body = {"answer": answer, "confidence": 0.9, "abstain": answer is None, "reasoning_summary": "fake"}
        return {"text": json.dumps(body), "finish_reason": "stop", "input_tokens": 300 * len(image_paths) + (500 if processor_call else 0), "output_tokens": 20,
                "meta": {"peak_vram_mb": 1000, "pixel_values_shape": [len(image_paths), 3, 896, 896]}, "model_version": "fake@0"}


@needs_data
def test_ablation_end_to_end_with_a_fake_backend(tmp_path):
    from PIL import Image
    tasks = {t["task_id"]: t for t in ab._load_tasks(DATA)}
    subset = json.loads(SUBSET.read_text())
    chosen = [tasks[i] for i in subset["task_ids"]]
    assert len(chosen) == 90 and all(t["split"] == "dev" for t in chosen)
    held_out = set(json.loads((ROOT / "protocol/subsets/test_pilot_300_seed7.json").read_text())["task_ids"])
    assert not held_out & set(subset["task_ids"])
    balance = subset["composition"]["geometric_reference_balance"]
    assert balance["robot_passage"] == {"no": 6, "yes": 6} and balance["passage_numeric"] == {"no": 6, "yes": 6}

    FakeBackend.calls = []
    FakeBackend.tasks = {**{t["task_id"]: t for t in chosen}, **{(t["question"], Path(t["image_path"]).name): t for t in chosen}}
    spec = ModelSpec(name="fake-model", provider="hf_local", model="fake/model", params={"max_new_tokens": 8})
    conditions = ["full", "full_hires", "crop", "full_plus_crop", "full_options_reversed"]
    out = tmp_path / "results"
    res = ab.run_ablation(spec, FakeBackend(spec), chosen, DATA, out, conditions, {"method": "pan_and_scan", "processor_call": {"do_pan_and_scan": True}}, log=lambda *_: None)
    n_yes_no = sum(1 for t in chosen if t["answer_type"] == "yesno")
    assert res["rows"] == 4 * 90 + n_yes_no and res["errors"] == 0

    by = {}
    for c in FakeBackend.calls:
        by.setdefault((len(c["images"]), bool(c["processor_call"]), ab.TWO_IMAGE_NOTE in c["prompt"]), []).append(c)
    frozen_system = prompts.system_prompt(False)
    assert all(c["system"] == frozen_system for c in FakeBackend.calls)                     # the frozen system prompt, every time
    assert len(by[(2, False, True)]) == 90                                                  # the two-image note only with two images
    assert len(by[(1, True, False)]) == 90                                                  # pan-and-scan only on full_hires
    assert not any(k[2] and k[0] == 1 for k in by)
    # the user prompt of full, full_hires and crop is byte-identical to the frozen builder's
    plain = {c["prompt"] for k, cs in by.items() if not k[2] for c in cs}
    assert {prompts.build_user_prompt(t) for t in chosen} <= plain
    assert sum(1 for c in FakeBackend.calls if "1) no\n2) yes" in c["prompt"]) == n_yes_no     # the reversed-option control, yes/no tasks only

    # the crop is a real, lossless cut-out of the original at the recorded box
    rec = json.loads((out / "raw_responses" / "fake-model" / "crop" / f"{chosen[0]['task_id']}.json").read_text())
    box = rec["request"]["transform"]["crop"]["box"]
    crop = Image.open(out / "image_cache" / rec["request"]["images"][0])
    full = Image.open(DATA / chosen[0]["image_path"]).convert("RGB")
    assert crop.size == (box[2] - box[0], box[3] - box[1]) and crop.tobytes() == full.crop(tuple(box)).tobytes()
    assert rec["request"]["transform"]["position_source"].startswith("scene annotation")

    rows = [json.loads(line) for line in (out / "predictions" / "fake-model.jsonl").read_text().splitlines()]
    s = ab.summarise(rows, n_boot=300)
    m = s["models"]["fake-model"]
    assert m["by_condition"]["crop"]["geometric"]["accuracy"] == 1.0 and m["by_condition"]["crop"]["abstention"]["accuracy"] == 1.0
    assert m["by_condition"]["full"]["abstention"]["accuracy"] == 0.0                       # 'yes' to everything never abstains
    assert m["yes_no"]["full"]["robot_passage"]["one_reply_throughout"] and m["yes_no"]["full"]["robot_passage"]["balanced_accuracy"] == 0.5
    assert not m["yes_no"]["crop"]["robot_passage"]["one_reply_throughout"] and m["yes_no"]["crop"]["robot_passage"]["balanced_accuracy"] == 1.0
    v = m["by_condition"]["crop"]["abstention"]["versus_full"]
    assert v["difference"] == 1.0 and v["ci95"][0] > 0 and v["only_full"] == 0
    assert m["full_hires_changed_the_model_input"] is True
    assert all(m["by_condition"][c]["evaluated"] and m["by_condition"][c]["answered"] == m["by_condition"][c]["requests"] for c in conditions)
    assert m["abstention"]["full"] == {"abstained_on_unobservable": [0, 20], "abstained_on_answerable": [0, 70]}
    assert m["abstention"]["crop"]["abstained_on_unobservable"] == [20, 20]
    # the fake says "yes" whatever the order, so in the option-order control every reply keeps its word and none its position
    oc = m["option_order_control"]["robot_passage"]
    assert oc["tasks"] == oc["answered_yes_or_no_in_both_orders"] == oc["same_word_in_both_orders"] and oc["same_position_in_both_orders"] == 0
    said = ab.findings(s)["fake-model"]
    assert any("Recognition under `crop`" in x and "higher than with the full image" in x for x in said)
    assert any("Option-order control, `robot_passage`" in x and "kept its position in 0" in x for x in said)
    # reversing the option order does not change how a 'yes' is scored
    assert m["by_condition"]["full_options_reversed"]["geometric"]["k"] == sum(
        1 for t in chosen if ab.stratum(t) == "geometric" and t["answer_type"] == "yesno" and "yes" in t["acceptable_answers"])
    ab.write_report(s, subset, tmp_path / "R.md")
    text = (tmp_path / "R.md").read_text()
    assert "Development tasks only" in text and "not distinguishable" in text or "higher than full" in text

    # resumable: nothing is requested twice
    before = len(FakeBackend.calls)
    ab.run_ablation(spec, FakeBackend(spec), chosen, DATA, out, conditions, {"method": "pan_and_scan"}, log=lambda *_: None)
    assert len(FakeBackend.calls) == before


@needs_data
def test_failed_requests_are_kept_and_reported_not_dropped(tmp_path):
    tasks = {t["task_id"]: t for t in ab._load_tasks(DATA)}
    chosen = [tasks[i] for i in json.loads(SUBSET.read_text())["task_ids"]][:6]
    FakeBackend.calls = []
    FakeBackend.tasks = {**{t["task_id"]: t for t in chosen}, **{(t["question"], Path(t["image_path"]).name): t for t in chosen}}
    spec = ModelSpec(name="fake-FAIL", provider="hf_local", model="fake/model")
    res = ab.run_ablation(spec, FakeBackend(spec), chosen, DATA, tmp_path, ["full", "full_plus_crop", "full_hires"], {}, log=lambda *_: None)
    assert res["errors"] == 12                                                              # 6 out-of-memory, 6 "not configured"
    rows = [json.loads(line) for line in (tmp_path / "predictions" / "fake-FAIL.jsonl").read_text().splitlines()]
    assert len(rows) == 18 and sum(r["status"] == "error" for r in rows) == 12 and not any(r["correct"] for r in rows if r["status"] == "error")
    s = ab.summarise(rows, n_boot=100)
    m = s["models"]["fake-FAIL"]
    assert m["by_condition"]["full_plus_crop"]["errors"] == 6 and m["by_condition"]["full_plus_crop"]["answered"] == 0
    assert m["failures"]["full_plus_crop"]["CUDA out of memory during generation"]["count"] == 6
    # a condition in which nothing was answered is "not evaluated": no accuracy, no comparison, never a 0% score
    for c in ("full_plus_crop", "full_hires"):
        assert m["by_condition"][c]["evaluated"] is False
        assert all(m["by_condition"][c][st]["accuracy"] is None and "versus_full" not in m["by_condition"][c][st] for st in ab.STRATA)
        assert c not in m["yes_no"] and c not in m["abstention"]
    assert m["by_condition"]["full"]["evaluated"] is True
    said = ab.findings(s)["fake-FAIL"]
    assert sum("was not evaluated: all 6 requests failed" in x for x in said) == 2
    subset = json.loads(SUBSET.read_text())
    ab.write_report(s, subset, tmp_path / "R.md")
    text = (tmp_path / "R.md").read_text()
    assert "**Not evaluated:**" in text and "A failed request is not a wrong answer" in text
    assert "| `full_plus_crop` | recognition" not in text                                     # no paired row for a condition that produced nothing


def test_the_backend_factory_names_unsupported_providers():
    with pytest.raises(ProviderError, match="no backend"):
        ablation_backends.make_backend(ModelSpec(name="g", provider="gemini", model="x"))


@needs_data
def test_phase5_audit_scripts_reproduce_their_stored_headline_numbers():
    """The stored Phase 5 reports must be regenerable: the cheap checks of each script, on the committed replies."""
    if not (ROOT / "results_real" / "predictions" / "claude-opus-5-5.jsonl").exists():
        pytest.skip("held-out replies not present")
    code = (
        "import sys, json; sys.path.insert(0, 'scripts'); import independent_audit as A, verify_passage_answers as V, validate_clearance as C\n"
        "tasks, ids, runs = A.load()\n"
        "bad = sum(bool(A.lenient_score(runs[k]['raw'][i].get('response_text') or '', tasks[i])['correct']) != bool(runs[k]['preds'][i]['correct']) for k in runs for i in ids)\n"
        "v, _ = V.verify()\n"
        "c = C.validate()\n"
        "print(json.dumps({'tasks': len(ids), 'runs': len(runs), 'scored_differently': bad, 'parser_excluded': v['findings']['parser_excluded'],\n"
        "  'yes': v['findings']['yes_answers_to_robot_passage_questions'], 'rederived': [c['reference_rederivation']['derived_reference_equals_stored'], c['reference_rederivation']['tasks_checked']],\n"
        "  'errors': c['reference_model_errors']['count']}))\n")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-800:]
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got == {"tasks": 300, "runs": 8, "scored_differently": 0, "parser_excluded": True, "yes": {"gemma-3-4b-it": 32, "gemma-3-4b-it-unquantized": 31},
                   "rederived": [71, 71], "errors": 14}
