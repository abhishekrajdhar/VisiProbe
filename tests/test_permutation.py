"""Phase 6: the option-permutation experiment, exercised with fake backends (no model, no GPU, no network)."""
import json
import re
from collections import Counter
from pathlib import Path

import pytest
import yaml

from visiprobe.evaluation import ablation_backends
from visiprobe.evaluation import permutation as pm
from visiprobe.evaluation.protocol import CODE_FILES
from visiprobe.evaluation.providers.base import ModelSpec, ProviderError

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "dataset_v3"
EXP = ROOT / "experiments/phase6_order_and_review/permutation"
needs_data = pytest.mark.skipif(not (DATA / "questions" / "tasks.jsonl").exists() or not (EXP / "dev_permutation_subset.json").exists(),
                                reason="v3 dataset or permutation subset not present")


def _options(prompt):
    return [re.sub(r"^\d+\) ", "", line) for line in prompt.split("\nOptions:\n", 1)[1].split("\n")]


class FirstListed:
    """Always the first-listed option, written as its text."""
    def __init__(self, spec):
        self.spec = spec

    def generate_images(self, system, prompt, image_paths, processor_call=None):
        return {"text": json.dumps({"answer": _options(prompt)[0], "confidence": 0.9, "abstain": False, "reasoning_summary": "first"}),
                "finish_reason": "stop", "input_tokens": 10, "output_tokens": 5, "model_version": "fake", "meta": {}}


class SameContent(FirstListed):
    """Always the alphabetically first option, wherever it is listed: position plays no part."""
    def generate_images(self, system, prompt, image_paths, processor_call=None):
        return {"text": json.dumps({"answer": sorted(_options(prompt))[0], "confidence": 0.9, "abstain": False, "reasoning_summary": "content"}),
                "finish_reason": "stop", "input_tokens": 10, "output_tokens": 5, "model_version": "fake", "meta": {}}


class FailsOnRotations(SameContent):
    """Fails every request that is not in the dataset order (and so is identifiable by its prompt)."""
    seen = set()

    def generate_images(self, system, prompt, image_paths, processor_call=None):
        q = prompt.split("\nOptions:")[0]
        if q in FailsOnRotations.seen:
            raise ProviderError("CUDA out of memory during generation (fake)", retryable=False)
        FailsOnRotations.seen.add(q)
        return super().generate_images(system, prompt, image_paths, processor_call)


def test_cyclic_orders_put_every_option_at_every_position_once():
    for k in (2, 3, 4, 5):
        opts = [f"o{i}" for i in range(k)]
        orders = pm.cyclic_orders(opts)
        assert orders[0] == opts and len(orders) == k
        for pos in range(k):
            assert sorted(o[pos] for o in orders) == sorted(opts)


def test_permutation_refuses_non_development_tasks(tmp_path):
    t = {"task_id": "t1", "split": "test", "options": ["yes", "no"], "template": "left_of"}
    with pytest.raises(ValueError, match="development tasks only"):
        pm.run_permutation(ModelSpec(name="m", provider="hf_local", model="x"), object(), [t], tmp_path, tmp_path / "out")


def test_permutation_code_is_outside_every_frozen_protocol():
    pinned = {Path(f).name for f in CODE_FILES}
    assert "permutation.py" not in pinned
    for proto in sorted((ROOT / "protocol").glob("eval_protocol_v*.json")):
        files = json.loads(proto.read_text())["code"]
        assert not any("permutation" in f for f in (files if isinstance(files, (list, dict)) else []))


def test_model_settings_are_read_from_the_frozen_protocols():
    cfg = yaml.safe_load((EXP / "permutation.yaml").read_text())
    specs = {s.name: s for s in pm.model_specs({**cfg, "models": [{**m, "enabled": True} for m in cfg["models"]]})}
    for m in cfg["models"]:
        proto = json.loads((ROOT / m["protocol"]).read_text())["models"][m["name"]]
        assert specs[m["name"]].params == proto["params"] and specs[m["name"]].model == proto["model"]
    assert [m["name"] for m in cfg["models"] if not m.get("enabled", True)] == ["claude-opus-5-5"]     # off unless the user says so


def test_answer_forms():
    assert pm.answer_form("yes", ["yes", "no"], "yesno") == "option_text"
    assert pm.answer_form("2", ["yes", "no"], "yesno") == "option_number"
    assert pm.answer_form("3", ["0", "1", "2 or more"], "integer") == "count_not_listed"
    assert pm.answer_form("1) barrel", ["barrel", "box"], "choice") == "numbered_line"
    assert pm.answer_form(None, ["a"], "choice") == "none"


@needs_data
def test_subset_is_development_only_and_disjoint_from_held_out_and_prompt_tuning_tasks():
    sub = json.loads((EXP / "dev_permutation_subset.json").read_text())
    tasks = {json.loads(l)["task_id"]: json.loads(l) for l in (DATA / "questions/tasks.jsonl").read_text().splitlines() if l.strip()}
    held = set(json.loads((ROOT / "protocol/subsets/test_pilot_300_seed7.json").read_text())["task_ids"])
    debug = set(json.loads((ROOT / "protocol/subsets/dev_debug_60_seed7.json").read_text())["task_ids"])
    ids = sub["task_ids"]
    assert all(tasks[i]["split"] == "dev" for i in ids) and not (set(ids) & held) and not (set(ids) & debug)
    assert sub["task_ids_sha256"] == pm._ids_sha(ids)
    assert sub["composition"]["requests_per_model"] == sum(len(tasks[i]["options"]) for i in ids)
    again = pm.select_tasks(list(tasks.values()), sub["design"], seed=sub["seed"], exclude=debug)
    assert again["task_ids"] == ids                                                     # deterministic


def _run(tmp_path, monkeypatch, backend, limit=2):
    cfg = yaml.safe_load((EXP / "permutation.yaml").read_text())
    cfg["results_root"] = str(tmp_path / "res")
    cfg["models"] = [m for m in cfg["models"] if m["name"] == "gemma-3-4b-it"]
    cfg["compare_dataset_order_with"] = {}
    cfg["bootstrap_samples"] = 300
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(cfg))
    monkeypatch.setattr(ablation_backends, "FACTORY_OVERRIDE", backend)
    monkeypatch.chdir(ROOT)
    assert pm.main(["run", "--config", str(path), "--dataset", str(DATA), "--limit", str(limit)]) == 0
    assert pm.main(["report", "--config", str(path), "--dataset", str(DATA), "--limit", str(limit)]) == 0
    return json.loads((tmp_path / "res" / "permutation_results.json").read_text()), (tmp_path / "res" / "PERMUTATION_RESULTS.md").read_text()


@needs_data
def test_a_model_that_always_takes_the_first_option_shows_the_full_position_effect(tmp_path, monkeypatch):
    res, md = _run(tmp_path, monkeypatch, FirstListed)
    m = res["models"]["gemma-3-4b-it"]
    for cls, g in m["by_class"].items():
        fr = g["first_option_rate"]
        assert fr["rate"] == 1.0 and fr["excess_points"] > 0 and fr["excess_ci95_points"][0] > 0
        assert g["same_position_in_every_order"]["rate"] == 1.0 and g["same_option_in_every_order"]["k"] == 0
    j = m["by_class"]["fixed_yes_no"]["replies_dataset_order_then_reversed"]
    assert set(j) <= {"yes -> no"}
    assert "prefers the first-listed option" in md


@needs_data
def test_a_model_that_ignores_position_scores_exactly_one_over_k(tmp_path, monkeypatch):
    res, md = _run(tmp_path, monkeypatch, SameContent)
    m = res["models"]["gemma-3-4b-it"]
    for cls, g in m["by_class"].items():
        fr = g["first_option_rate"]
        assert abs(fr["excess_points"]) < 1e-9 and abs(fr["rate"] - fr["expected_if_position_blind"]) < 1e-9
        assert g["same_option_in_every_order"]["rate"] == 1.0
        gap = g["accuracy_reference_first_minus_elsewhere"]
        assert gap["points"] is None or abs(gap["points"]) < 1e-9                # accuracy cannot depend on position
    assert "no detectable first-option effect" in md


@needs_data
def test_failed_requests_are_counted_and_incomplete_tasks_leave_the_primary_measure(tmp_path, monkeypatch):
    FailsOnRotations.seen = set()
    res, md = _run(tmp_path, monkeypatch, FailsOnRotations)
    o = res["models"]["gemma-3-4b-it"]["overall"]
    assert o["failed_requests"] > 0 and o["answered_requests"] + o["failed_requests"] == o["requests"]
    assert o["tasks_answered_in_every_order"] == 0
    assert all(not g["first_option_rate"]["n"] for g in res["models"]["gemma-3-4b-it"]["by_class"].values())
    rows = [json.loads(l) for l in (tmp_path / "res/predictions/gemma-3-4b-it.jsonl").read_text().splitlines() if l.strip()]
    assert Counter(r["status"] for r in rows)["error"] == o["failed_requests"]
    assert "not estimable" in md


def test_report_with_no_replies_says_not_run(tmp_path, monkeypatch, capsys):
    cfg = yaml.safe_load((EXP / "permutation.yaml").read_text())
    cfg["results_root"] = str(tmp_path / "empty")
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(cfg))
    monkeypatch.chdir(ROOT)
    if not (DATA / "questions" / "tasks.jsonl").exists():
        pytest.skip("v3 dataset not present")
    assert pm.main(["report", "--config", str(path), "--dataset", str(DATA)]) == 0
    assert "has not been run" in capsys.readouterr().out
