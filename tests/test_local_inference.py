"""Local open-weight inference provider: everything around the transformers call, with a stand-in backend."""
import json
from pathlib import Path

import pytest

from visiprobe.evaluation import protocol as proto
from visiprobe.evaluation import runner as R
from visiprobe.evaluation.provider_check import check_one
from visiprobe.evaluation.providers import ModelSpec, ProviderError, get_provider
from visiprobe.evaluation.providers import hf_local_provider as H

from test_evaluation import _ecfg, _tasks

SHA = "c" * 40


class FakeBackend:
    """Behaves like a loaded model: answers the probe from the request, reports hardware facts."""
    calls = []
    on_gpu = True
    reply = None
    probe_answer = None
    delay = 0.0

    def __init__(self, spec):
        self.spec, self.info, self.model, self.processor = spec, {}, None, None

    def load(self):
        if self.spec.model.startswith("visiprobe-nonexistent"):
            raise ProviderError(f"repository '{self.spec.model}' was not found on the Hugging Face Hub (or is private)", retryable=False, status=404)
        if self.spec.model == "org/gated":
            raise ProviderError("'org/gated' is licence-gated (gated=manual) and its files are not accessible", retryable=False, status=403)
        self.info = {"repo_id": self.spec.model, "commit_sha": SHA, "model_version": f"{self.spec.model}@{SHA}", "gated": False,
                     "license": "apache-2.0", "all_parameters_on_gpu": type(self).on_gpu, "parameter_devices": {"cuda:0" if type(self).on_gpu else "cpu": 10},
                     "gpu_name": "Tesla T4", "quantization": self.spec.params.get("quantization"), "dtype_requested": self.spec.params.get("dtype", "bfloat16"),
                     "vram_after_load_mb": 5800, "load_seconds": 1.0, "versions": {"torch": "x", "transformers": "y"}}
        return self.info

    def generate(self, system, prompt, image_path):
        self.load()
        if type(self).delay:
            import time
            time.sleep(type(self).delay)
        type(self).calls.append({"system": system, "prompt": prompt, "image": None if image_path is None else Path(image_path).name})
        text = type(self).reply
        if text is None:
            first = prompt.split("Options:")[1].strip().splitlines()[0].split(") ", 1)[1]
            # the probe question can only be answered by reading the image; the test tells the stand-in what it shows
            answer = type(self).probe_answer if "red rectangle" in prompt and image_path is not None else first
            text = json.dumps({"answer": answer, "confidence": 0.7, "abstain": False, "reasoning_summary": "stub"})
        finish = "length" if text.endswith("...") else "stop"
        return {"text": text, "input_tokens": 900, "output_tokens": 40, "finish_reason": finish,
                "meta": {"generation_seconds": 2.5, "tokens_per_second": 16.0, "peak_vram_mb": 6100, "device": "cuda:0", "image_size": [960, 720]}}


@pytest.fixture()
def fake(monkeypatch):
    monkeypatch.setattr(H, "BACKEND_FACTORY", FakeBackend)
    H.reset_backends()
    FakeBackend.calls, FakeBackend.on_gpu, FakeBackend.reply, FakeBackend.delay = [], True, None, 0.0
    yield FakeBackend
    H.reset_backends()


def _spec(model="Qwen/Qwen2.5-VL-7B-Instruct", **params):
    return ModelSpec("open-model", "hf_local", model, {"revision": SHA, "max_new_tokens": 256, **params}, rpm=10 ** 6, concurrency=1)


def test_response_carries_checkpoint_commit_and_hardware_facts(fake, tmp_path):
    spec = _spec(quantization={"load_in_4bit": True})
    resp = get_provider(spec).generate("SYS", "Question: q\nOptions:\n1) yes\n2) no", None)
    assert resp.model_version == f"Qwen/Qwen2.5-VL-7B-Instruct@{SHA}" and resp.status == "ok" and resp.finish_reason == "stop"
    assert resp.usage == {"input_tokens": 900, "output_tokens": 40}
    assert resp.raw["peak_vram_mb"] == 6100 and resp.raw["gpu_name"] == "Tesla T4" and resp.raw["quantized"] is True
    assert fake.calls[0] == {"system": "SYS", "prompt": "Question: q\nOptions:\n1) yes\n2) no", "image": None}
    fake.reply = '{"answer": "yes", "confidence": 0.9, ...'
    assert get_provider(spec).generate("s", "p\nOptions:\n1) a", None).status == "truncated"       # ran out of new tokens


def test_model_check_refuses_cpu_placement_and_wrong_commit(fake):
    ok = get_provider(_spec()).check_model()
    assert ok["ok"] and ok["detail"]["commit_sha"] == SHA and ok["detail"]["gpu_name"] == "Tesla T4"
    H.reset_backends()
    fake.on_gpu = False
    bad = get_provider(_spec()).check_model()
    assert not bad["ok"] and "not all on the GPU" in bad["detail"]["problems"][0]
    H.reset_backends()
    fake.on_gpu = True
    other = get_provider(_spec(revision="d" * 40)).check_model()
    assert not other["ok"] and "differs from the pinned revision" in other["detail"]["problems"][0]
    gated = get_provider(_spec("org/gated")).check_model()
    assert not gated["ok"] and "licence-gated" in gated["detail"]


def test_one_model_at_a_time_shares_the_gpu_with_nothing(fake):
    a, b = _spec(), _spec("google/gemma-3-4b-it")
    first = H.get_backend(a)
    assert H.get_backend(a) is first and len(H._BACKENDS) == 1
    H.get_backend(b)
    assert len(H._BACKENDS) == 1 and first.model is None            # the first model was released before the second


def test_without_a_gpu_the_real_backend_is_unavailable(tmp_path):
    """Where there is no CUDA GPU the provider must say so, and the runner must record the model as not run."""
    if H.gpu_report()["cuda_available"]:
        pytest.skip("this machine has a CUDA GPU")
    H.reset_backends()
    reason = get_provider(_spec()).available()
    assert reason and ("torch" in reason or "CUDA" in reason)
    man = R.run_model(_spec(), _tasks(tmp_path)[:2], tmp_path / "ds", _ecfg(tmp_path), progress=lambda *_: None)
    assert man["status"] == "skipped" and man["reason"] == reason            # no CPU run, no fabricated output


def test_provider_check_and_runner_with_a_local_model(fake, tmp_path):
    import time

    from visiprobe.evaluation.provider_check import make_probe
    ecfg = _ecfg(tmp_path)
    spec = _spec(quantization={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4"})
    blind_guess = check_one(spec, ecfg)                    # a model that does not read the image fails the check
    fake.probe_answer = make_probe(tmp_path / "p", f"{spec.name}:{time.strftime('%Y-%m-%d')}")["reference_answer"]
    if blind_guess["steps"]["image_transmission"]["got"] != fake.probe_answer:
        assert not blind_guess["passed"] and not blind_guess["steps"]["image_transmission"]["ok"]
    H.reset_backends()
    import shutil
    shutil.rmtree(Path(ecfg["results_root"]) / "provider_check", ignore_errors=True)
    rec = check_one(spec, ecfg)
    assert rec["passed"], rec["steps"]
    assert rec["steps"]["model_identifier"]["detail"]["model_version"].endswith("@" + SHA)
    assert rec["steps"]["image_transmission"]["ok"] and rec["steps"]["request"]["model_version_reported"].endswith("@" + SHA)
    assert rec["steps"]["failure_logging"]["prediction_outcome"] == "no_response"       # an unknown repository is a logged failure
    assert any(c["image"] == "probe.png" for c in fake.calls)                           # the probe image reached the backend
    tasks = _tasks(tmp_path)
    man = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert man["status"] == "completed" and man["simulated"] is False and man["model_versions_reported"] == [f"Qwen/Qwen2.5-VL-7B-Instruct@{SHA}"]
    blind = R.run_model(spec, tasks, tmp_path / "ds", ecfg, blind=True, progress=lambda *_: None)
    assert blind["status"] == "completed" and all(c["image"] is None for c in fake.calls[-len(tasks):])
    raw = json.loads(next((Path(ecfg["results_root"]) / "raw_responses" / "open-model").glob("*.json")).read_text())
    assert raw["provider_meta"]["peak_vram_mb"] == 6100 and raw["request"]["params"]["quantization"]["load_in_4bit"] is True


def test_gated_or_missing_model_is_recorded_not_skipped_silently(fake, tmp_path):
    ecfg = _ecfg(tmp_path)
    rec = check_one(_spec("org/gated"), ecfg)
    assert not rec["passed"] and not rec["steps"]["model_identifier"]["ok"]
    man = R.run_model(_spec("org/gated"), _tasks(tmp_path)[:2], tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert man["status"] == "failed" and man["failures"] == {"api_error": 2}


def test_protocol_pins_the_local_inference_code(tmp_path):
    assert proto.code_hashes([_spec()])["providers/hf_local_provider.py"]
    assert "providers/hf_local_provider.py" not in json.loads(Path("protocol/eval_protocol_v1.json").read_text())["code"]


def test_time_budget_stops_cleanly_and_a_later_run_resumes(fake, tmp_path, monkeypatch):
    import time
    tasks, ecfg = _tasks(tmp_path), _ecfg(tmp_path)
    spec = _spec()
    monkeypatch.setenv("VISIPROBE_LOCAL_DEADLINE", str(time.time() - 1))
    first = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert first["status"] == "failed" and first["n_scored"] == 0 and first["n_failed"] == len(tasks) and fake.calls == []
    monkeypatch.delenv("VISIPROBE_LOCAL_DEADLINE")
    second = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert second["status"] == "completed" and second["counts"]["called"] == len(tasks)


def test_evaluate_checks_then_runs_both_conditions_in_one_process(fake, tmp_path, monkeypatch, capsys):
    import time

    from visiprobe.cli import main
    from visiprobe.evaluation.provider_check import make_probe
    tasks = [dict(t, split="dev") for t in _tasks(tmp_path)]
    ds = tmp_path / "ds"
    (ds / "questions").mkdir(parents=True, exist_ok=True)
    (ds / "questions" / "tasks.jsonl").write_text("\n".join(json.dumps(t) for t in tasks))
    cfg = tmp_path / "eval.yaml"
    cfg.write_text(json.dumps({"results_root": str(tmp_path / "res"), "bootstrap_samples": 50, "retry": {"max_attempts": 1, "base_delay": 0.01, "max_delay": 0.01},
                               "models": [{"name": "open-model", "provider": "hf_local", "model": "Qwen/Qwen2.5-VL-7B-Instruct", "rpm": 1000000,
                                           "concurrency": 1, "params": {"revision": SHA}}]}))
    fake.probe_answer = make_probe(tmp_path / "p", f"open-model:{time.strftime('%Y-%m-%d')}")["reference_answer"]
    args = ["evaluate", "--root", str(ds), "--eval-config", str(cfg), "--split", "dev", "--check-first", "--also-blind"]
    fake.delay = 0.06
    assert main(args + ["--max-check-seconds", "0.02"]) == 3              # a check slower than the limit: refused before any task
    assert "impractical" in capsys.readouterr().out and not (tmp_path / "res" / "predictions").exists()
    fake.delay = 0.0
    H.reset_backends()
    assert main(args + ["--max-check-seconds", "60"]) == 0
    out = capsys.readouterr().out
    assert "provider check open-model: PASSED" in out and "open-model (image withheld)" in out
    preds = R.load_predictions(tmp_path / "res")
    assert set(preds) == {"open-model", "open-model__blind"} and len(preds["open-model"]) == len(tasks)
    assert len(H._BACKENDS) == 1                                          # one loaded model served the check and both runs


def test_cuda_is_initialised_before_a_local_model_is_touched(monkeypatch):
    """Regression for the defect that stopped the unquantized Gemma settings: the registry initialises CUDA first."""
    import sys
    import types

    from visiprobe.evaluation import providers as P
    calls = []
    fake = types.ModuleType("torch")
    fake.cuda = types.SimpleNamespace(is_available=lambda: True, init=lambda: calls.append("init"))
    monkeypatch.setitem(sys.modules, "torch", fake)
    P.get_provider(_spec())                                  # unquantized: nothing else would have initialised CUDA
    assert calls == ["init"]
    P.get_provider(ModelSpec("m", "mock", "simulated/oracle", {"profile": "oracle"}))
    assert calls == ["init"]                                 # only for local inference
    fake.cuda = types.SimpleNamespace(is_available=lambda: False, init=lambda: calls.append("init"))
    assert P.initialise_cuda() is False and calls == ["init"]            # no GPU: nothing to initialise, no error
    monkeypatch.delitem(sys.modules, "torch")
    assert P.initialise_cuda() is False                                  # torch absent: no error either


def test_older_protocols_do_not_pin_the_registry_and_new_ones_do(tmp_path):
    for name in ("eval_protocol_v1.json", "eval_protocol_v3_open_weight.json", "eval_protocol_v4_gemma-3-4b-it.json"):
        path = Path("protocol") / name
        if path.exists():
            assert "providers/__init__.py" not in json.loads(path.read_text())["code"]
            assert proto.code_drift(path) == []              # and none of the files they do pin has changed
    assert "providers/__init__.py" in proto.code_hashes([_spec()])
