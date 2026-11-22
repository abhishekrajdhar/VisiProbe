"""Phase 6: the option-permutation experiment, exercised with stand-in backends of known behaviour (no model, no GPU,
no network). Each stand-in must be reported as what it is; that is the check that the analysis can tell a position
preference from answer instability, and either from variation with nothing changed."""
import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path

import pytest
import yaml

from visiprobe.evaluation import ablation_backends, prompts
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


def _reply(ans):
    return {"text": json.dumps({"answer": ans, "confidence": 0.9, "abstain": False, "reasoning_summary": "stand-in"}),
            "finish_reason": "stop", "input_tokens": 10, "output_tokens": 5, "model_version": "stand-in", "meta": {}}


class Stand:
    calls = []

    def __init__(self, spec):
        self.spec = spec

    def generate_images(self, system, prompt, image_paths, processor_call=None):
        Stand.calls.append((system, prompt, [str(p) for p in image_paths]))
        return _reply(self.choose(_options(prompt), prompt, image_paths))


class SameContent(Stand):            # position-blind and stable
    def choose(self, o, prompt, images): return sorted(o)[0]


class FirstListed(Stand):
    def choose(self, o, prompt, images): return o[0]


class LastListed(Stand):
    def choose(self, o, prompt, images): return o[-1]


class Unstable(Stand):               # position-blind, but a different choice for each order
    def choose(self, o, prompt, images): return max(o, key=lambda x: hashlib.sha256((prompt + "|" + x).encode()).hexdigest())


class Noisy(Stand):                  # a fresh random choice on every call, even for an identical prompt
    rng = random.Random(7)

    def choose(self, o, prompt, images): return Noisy.rng.choice(o)


class FirstWithoutImage(Stand):      # stable with the image, the first-listed option without it
    def choose(self, o, prompt, images): return sorted(o)[0] if images else o[0]


class FailsOnRotations(SameContent):
    """Fails every request that is not in the dataset order."""
    def generate_images(self, system, prompt, image_paths, processor_call=None):
        o = _options(prompt)
        if o != sorted(o) and o[0] != sorted(o)[0] and len(o) and FailsOnRotations.first.get(prompt.split("\nOptions:")[0]) not in (None, prompt):
            raise ProviderError("CUDA out of memory during generation (fake)", retryable=False)
        FailsOnRotations.first.setdefault(prompt.split("\nOptions:")[0], prompt)
        if FailsOnRotations.first[prompt.split("\nOptions:")[0]] != prompt:
            raise ProviderError("CUDA out of memory during generation (fake)", retryable=False)
        return super().generate_images(system, prompt, image_paths, processor_call)
    first = {}


def test_cyclic_orders_put_every_option_at_every_position_once():
    for k in (2, 3, 4, 5):
        opts = [f"o{i}" for i in range(k)]
        orders = pm.cyclic_orders(opts)
        assert orders[0] == opts and len(orders) == k
        for pos in range(k):
            assert sorted(o[pos] for o in orders) == sorted(opts)


def test_permutation_refuses_non_development_tasks_and_unknown_conditions(tmp_path):
    t = {"task_id": "t1", "split": "test", "options": ["yes", "no"], "template": "left_of"}
    with pytest.raises(ValueError, match="development tasks only"):
        pm.run_permutation(ModelSpec(name="m", provider="hf_local", model="x"), object(), [t], tmp_path, tmp_path / "out")
    with pytest.raises(ValueError, match="unknown condition"):
        pm.run_permutation(ModelSpec(name="m", provider="hf_local", model="x"), object(), [{**t, "split": "dev"}], tmp_path, tmp_path / "out", ["crop"])


def test_permutation_code_is_outside_every_frozen_protocol():
    pinned = {Path(f).name for f in CODE_FILES}
    assert "permutation.py" not in pinned
    for proto in sorted((ROOT / "protocol").glob("eval_protocol_v*.json")):
        assert not any("permutation" in f for f in json.loads(proto.read_text())["code"])


def test_model_settings_are_read_from_the_frozen_protocols():
    cfg = yaml.safe_load((EXP / "permutation.yaml").read_text())
    specs = {s.name: s for s in pm.model_specs({**cfg, "models": [{**m, "enabled": True} for m in cfg["models"]]})}
    for m in cfg["models"]:
        proto = json.loads((ROOT / m["protocol"]).read_text())["models"][m["name"]]
        assert specs[m["name"]].params == proto["params"] and specs[m["name"]].model == proto["model"]
    assert [m["name"] for m in cfg["models"] if not m.get("enabled", True)] == ["claude-opus-5-5"]     # off unless the user says so
    assert cfg["conditions"] == ["image", "image_withheld"] and cfg["repeat_dataset_order"] is True


def test_answer_forms():
    assert pm.answer_form("yes", ["yes", "no"], "yesno") == "option_text"
    assert pm.answer_form("2", ["yes", "no"], "yesno") == "option_number"
    assert pm.answer_form("3", ["0", "1", "2 or more"], "integer") == "count_not_listed"
    assert pm.answer_form("1) barrel", ["barrel", "box"], "choice") == "numbered_line"
    assert pm.answer_form(None, ["a"], "choice") == "none"


def _tasks():
    tasks = {t["task_id"]: t for t in pm._load_tasks(DATA)}
    sub = json.loads((EXP / "dev_permutation_subset.json").read_text())
    return tasks, sub, [tasks[i] for i in sub["task_ids"]]


@needs_data
def test_subset_and_request_plan():
    tasks, sub, chosen = _tasks()
    held = set(json.loads((ROOT / "protocol/subsets/test_pilot_300_seed7.json").read_text())["task_ids"])
    debug = set(json.loads((ROOT / "protocol/subsets/dev_debug_60_seed7.json").read_text())["task_ids"])
    ids = sub["task_ids"]
    assert all(tasks[i]["split"] == "dev" for i in ids) and not (set(ids) & held) and not (set(ids) & debug)
    assert sub["task_ids_sha256"] == pm._ids_sha(ids)
    assert pm.select_tasks(list(tasks.values()), sub["design"], seed=sub["seed"], exclude=debug)["task_ids"] == ids   # deterministic
    plan = pm.plan_requests(chosen, ["image", "image_withheld"], True)
    k_sum = sum(len(t["options"]) for t in chosen)
    assert k_sum == 555 and len(plan) == 2 * k_sum + 2 * len(chosen) == 1486
    c = Counter((p["condition"], p["repeat"]) for p in plan)
    assert c == {("image", 0): 555, ("image_withheld", 0): 555, ("image", 1): 188, ("image_withheld", 1): 188}
    assert [p["repeat"] for p in plan] == sorted(p["repeat"] for p in plan)          # repeats last: a cut-short run loses them first


@needs_data
def test_requests_carry_the_frozen_prompts_and_the_image_only_with_the_image(tmp_path):
    _, _, chosen = _tasks()
    Stand.calls = []
    spec = ModelSpec(name="m", provider="hf_local", model="stand-in")
    pm.run_permutation(spec, SameContent(spec), chosen[:3], DATA, tmp_path, log=lambda *a: None)
    with_img = [c for c in Stand.calls if c[2]]
    without = [c for c in Stand.calls if not c[2]]
    assert with_img and without and len(with_img) == len(without)
    assert all(c[0] == prompts.system_prompt(False) for c in with_img) and all(c[0] == prompts.system_prompt(True) for c in without)
    first = chosen[0]
    assert Stand.calls[0][1] == prompts.build_user_prompt(first)                    # the dataset order is the frozen request
    rec = json.loads((tmp_path / "raw_responses/m/image_withheld" / f"{first['task_id']}__s0.json").read_text())
    assert rec["request"]["image"] is None and rec["request"]["image_sha256"] is None


def _analyse(tmp_path, backend):
    _, _, chosen = _tasks()
    spec = ModelSpec(name="m", provider="hf_local", model="stand-in")
    pm.run_permutation(spec, backend(spec), chosen, DATA, tmp_path, log=lambda *a: None)
    rows = [json.loads(l) for l in (tmp_path / "predictions/m.jsonl").read_text().splitlines() if l.strip()]
    return pm.summarise(rows, 300)["models"]["m"]


def _directions(g):
    return {(k, p): x["direction"] for k, e in g["position_profile"].items() for p, x in e["positions"].items() if e["tasks"] >= pm.MIN_TASKS}


@needs_data
def test_stable_and_unstable_position_blind_models_show_no_position_effect(tmp_path):
    for backend in (SameContent, Unstable):
        m = _analyse(tmp_path / backend.__name__, backend)
        for cond in ("image", "image_withheld"):
            for cls, g in m[cond]["by_class"].items():
                assert pm._reading(g["first_option_rate"]) in ("no detectable first-option effect",) or not g["first_option_rate"]["estimable"], (backend, cond, cls)
                assert set(_directions(g).values()) <= {0}, (backend, cond, cls)
            assert m[cond]["overall"]["repeat_of_dataset_order"]["identical_reply_text"] == 188
        changed = m["image"]["by_class"]["shuffled"]["answer_changed_across_orders"]["k"]
        assert (changed == 0) if backend is SameContent else (changed > 40)               # instability is measured separately


@needs_data
def test_position_preferences_are_named_by_position(tmp_path):
    first, last = _analyse(tmp_path / "f", FirstListed), _analyse(tmp_path / "l", LastListed)
    for cls in ("fixed_yes_no", "shuffled"):
        gf, gl = first["image"]["by_class"][cls], last["image"]["by_class"][cls]
        assert pm._reading(gf["first_option_rate"]) == "prefers the first-listed option"
        assert all(v == (1 if p == "1" else -1) for (k, p), v in _directions(gf).items())
        assert all(v == (1 if p == k else -1) for (k, p), v in _directions(gl).items())   # the last position, whatever k is
    j = first["image"]["by_class"]["fixed_yes_no"]["replies_dataset_order_then_reversed"]
    assert set(j) == {"yes -> no"}


@needs_data
def test_nondeterminism_shows_in_the_repeat_and_image_dependence_in_the_paired_difference(tmp_path):
    noisy = _analyse(tmp_path / "n", Noisy)
    r = noisy["image"]["overall"]["repeat_of_dataset_order"]
    assert r["identical_reply_text"] < r["tasks"]
    fwi = _analyse(tmp_path / "w", FirstWithoutImage)
    assert pm._reading(fwi["image"]["by_class"]["shuffled"]["first_option_rate"]) == "no detectable first-option effect"
    assert pm._reading(fwi["image_withheld"]["by_class"]["shuffled"]["first_option_rate"]) == "prefers the first-listed option"
    d = fwi["image_withheld_minus_image"]["shuffled"]
    assert d["ci95_points"][0] > 50


@needs_data
def test_failed_requests_are_counted_and_incomplete_tasks_leave_the_primary_measure(tmp_path):
    FailsOnRotations.first = {}
    m = _analyse(tmp_path, FailsOnRotations)
    o = m["image"]["overall"]
    assert o["failed_requests"] > 0 and o["answered_requests"] + o["failed_requests"] == o["requests"]
    assert o["tasks_answered_in_every_order"] == 0
    assert all(not g["first_option_rate"]["n"] for g in m["image"]["by_class"].values())


@needs_data
def test_report_end_to_end_through_the_command_line(tmp_path, monkeypatch):
    cfg = yaml.safe_load((EXP / "permutation.yaml").read_text())
    cfg.update({"results_root": str(tmp_path / "res"), "compare_dataset_order_with": {}, "bootstrap_samples": 200,
                "models": [m for m in cfg["models"] if m["name"] == "gemma-3-4b-it"]})
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(cfg))
    monkeypatch.setattr(ablation_backends, "FACTORY_OVERRIDE", FirstListed)
    monkeypatch.chdir(ROOT)
    assert pm.main(["run", "--config", str(path), "--dataset", str(DATA), "--limit", "2"]) == 0
    assert pm.main(["report", "--config", str(path), "--dataset", str(DATA), "--limit", "2"]) == 0
    md = (tmp_path / "res" / "PERMUTATION_RESULTS.md").read_text()
    for heading in ("Position preference or answer instability?", "Repeat control", "Image withheld against image", "Position profile"):
        assert heading in md
    res = json.loads((tmp_path / "res" / "permutation_results.json").read_text())
    assert set(res["models"]["gemma-3-4b-it"]) >= {"image", "image_withheld", "image_withheld_minus_image"}


def test_report_with_no_replies_says_not_run(tmp_path, monkeypatch, capsys):
    if not (DATA / "questions" / "tasks.jsonl").exists():
        pytest.skip("v3 dataset not present")
    cfg = yaml.safe_load((EXP / "permutation.yaml").read_text())
    cfg["results_root"] = str(tmp_path / "empty")
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(cfg))
    monkeypatch.chdir(ROOT)
    assert pm.main(["report", "--config", str(path), "--dataset", str(DATA)]) == 0
    assert "has not been run" in capsys.readouterr().out


@needs_data
def test_a_retried_failure_keeps_its_earlier_attempt_and_every_record_names_its_session(tmp_path):
    _, _, chosen = _tasks()
    spec = ModelSpec(name="m", provider="hf_local", model="stand-in")

    class FailAll(Stand):
        def generate_images(self, system, prompt, image_paths, processor_call=None):
            raise ProviderError("CUDA out of memory during generation (fake)", retryable=False)
    pm.run_permutation(spec, FailAll(spec), chosen[:2], DATA, tmp_path, log=lambda *a: None)
    pm.run_permutation(spec, SameContent(spec), chosen[:2], DATA, tmp_path, log=lambda *a: None)
    recs = [json.loads(p.read_text()) for p in (tmp_path / "raw_responses/m").rglob("*.json")]
    assert recs and all(r["status"] == "ok" and len(r["previous_attempts"]) == 1 and r["previous_attempts"][0]["status"] == "error" for r in recs)
    assert len({r["session_id"] for r in recs}) == 1 and recs[0]["previous_attempts"][0]["session_id"] != recs[0]["session_id"]
    rows = [json.loads(l) for l in (tmp_path / "predictions/m.jsonl").read_text().splitlines() if l.strip()]
    assert all(r["attempts"] == 2 for r in rows)


@needs_data
def test_each_question_weighs_one_whatever_its_number_of_views(tmp_path):
    tasks, sub, chosen = _tasks()
    spec = ModelSpec(name="m", provider="hf_local", model="stand-in")
    multi = {q for q, n in Counter(t["qgroup_id"] for t in chosen).items() if n > 1}
    assert len(multi) == 10

    class FirstOnMultiView(Stand):     # first option on the questions that have several views, the same option otherwise
        def choose(self, o, prompt, images):
            return o[0] if any(t["question"] in prompt for t in chosen if t["qgroup_id"] in multi) else sorted(o)[0]
    pm.run_permutation(spec, FirstOnMultiView(spec), chosen, DATA, tmp_path, log=lambda *a: None)
    rows = [json.loads(l) for l in (tmp_path / "predictions/m.jsonl").read_text().splitlines() if l.strip()]
    assert all(r["question_id"] == tasks[r["task_id"]]["qgroup_id"] for r in rows)
    s = pm.summarise(rows, 300)["models"]["m"]
    for cond in ("image", "image_withheld"):
        g = s[cond]["overall"]
        assert g["raw"]["tasks"] == 188 and g["raw"]["questions"] == 173 and g["raw"]["requests"] == 555 and g["raw"]["repeats"] == 188
        assert g["raw"]["distinct_requests"] == (555 if cond == "image" else 525)
        assert g["analytical_sample"]["questions"] == 173 and g["analytical_sample"]["tasks"] == 188
        fr = g["first_option_rate"]
        # with one task per question the weighted rate is the per-question rate; it must not depend on how many views a question has
        one_per_q = {}
        for r in rows:
            if r["condition"] == cond and not r["repeat"]:
                one_per_q.setdefault(r["question_id"], r["task_id"])
        keep = set(one_per_q.values())
        ref = pm.summarise([r for r in rows if r["task_id"] in keep], 300)["models"]["m"][cond]["overall"]["first_option_rate"]
        assert abs(fr["rate"] - ref["rate"]) < 1e-12 and abs(fr["excess_points"] - ref["excess_points"]) < 1e-9
        assert fr["excess_points_every_view_counted"] > fr["excess_points"]          # counting views would give the multi-view questions extra weight
    d = s["image_withheld_minus_image"]["fixed_yes_no"]
    assert d["questions"] == len({t["qgroup_id"] for t in chosen if pm.ORDER_CLASS[t["template"]] == "fixed_yes_no"})
    g = s["image_withheld"]["overall"]["identical_requests_of_different_tasks"]
    assert g["groups"] > 0 and g["all_within_one_question"]
    sens = pm.sensitivity(rows, set(), 200)["m"]["every_view_counted_once_per_task"]["image"]["fixed_yes_no"]
    assert sens["questions"] == sens["tasks"]                                     # the old, per-task analysis is kept as a sensitivity


@needs_data
def test_request_accounting_audit_reproduces_its_stored_result(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import permutation_manifest as M
    a = M.build(tmp_path)
    assert a["derivation"]["requests_per_condition"] == 743 and a["derivation"]["requests_per_model"] == 1486 and a["derivation"]["requests_all_models"] == 4458
    assert {k for k, v in a["checks"].items() if not v["pass"]} == {"3_no_unintended_duplicates"}       # the known withheld-arm finding only
    stored = json.loads((EXP / "manifest" / "manifest_audit.json").read_text())
    assert {k: v["pass"] for k, v in stored["checks"].items()} == {k: v["pass"] for k, v in a["checks"].items()}
    for f in a["manifest_files"]:
        assert (tmp_path / f).read_text() == (EXP / "manifest" / f).read_text()                  # the committed manifests are current
