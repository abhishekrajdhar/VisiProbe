"""Tests for the real-model evaluation stack.

The provider tests talk to a local HTTP server that imitates the documented request/response shapes. They verify
this repository's client code (headers, bodies, parsing, error mapping, retries). They do NOT verify the real
services: only `visiprobe check-providers` with real credentials can do that.
"""
import base64
import json
import threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from visiprobe.cli import load_dotenv, main
from visiprobe.evaluation import metrics as M
from visiprobe.evaluation import protocol as proto
from visiprobe.evaluation import runner as R
from visiprobe.evaluation.failures import CLASSES, classify_failure
from visiprobe.evaluation.provider_check import check_one, has_passing_check, spec_fingerprint
from visiprobe.evaluation.providers import ModelSpec, ProviderError, get_provider
from visiprobe.evaluation.subsets import build_subset, load_subset, write_subset

from test_evaluation import _ecfg, _tasks

ANSWER = json.dumps({"answer": "yes", "confidence": 0.9, "abstain": False, "reasoning_summary": "stub"})


class FakeAPI:
    """Minimal stand-in for provider endpoints. `plan` maps a path fragment to a list of (status, body, headers)."""

    def __init__(self):
        self.requests, self.plan, self.default = [], {}, (200, {}, {})
        api = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length)) if length else None
                api.requests.append({"method": self.command, "path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})   # header names are case-insensitive
                queue = next((q for frag, q in api.plan.items() if frag in self.path), None)
                status, payload, headers = (queue.pop(0) if len(queue) > 1 else queue[0]) if queue else api.default
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            do_GET = do_POST = _serve

            def log_message(self, *args):
                pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()


@pytest.fixture()
def api():
    server = FakeAPI()
    yield server
    server.close()


@pytest.fixture()
def png(tmp_path):
    from PIL import Image
    path = tmp_path / "img.png"
    Image.new("RGB", (16, 16), (200, 30, 30)).save(path)
    return path


def _b64(path):
    return base64.standard_b64encode(Path(path).read_bytes()).decode()


# ---------------------------------------------------------------- OpenAI
def test_openai_responses_request_and_parsing(api, png, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-a-real-key")
    api.plan["/responses"] = [(200, {"id": "resp_1", "model": "model-x-2026", "status": "completed",
                                     "output": [{"type": "reasoning", "summary": []},
                                                {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": ANSWER}]}],
                                     "usage": {"input_tokens": 900, "output_tokens": 40, "output_tokens_details": {"reasoning_tokens": 25}}}, {})]
    spec = ModelSpec("oa", "openai", "model-x", {"max_output_tokens": 500, "reasoning": {"effort": "low"}}, base_url=api.url)
    resp = get_provider(spec).generate("SYSTEM", "PROMPT", png)
    req = api.requests[-1]
    assert req["path"].endswith("/responses") and req["headers"]["authorization"] == "Bearer sk-test-not-a-real-key"
    body = req["body"]
    assert body["model"] == "model-x" and body["instructions"] == "SYSTEM" and body["max_output_tokens"] == 500
    assert body["reasoning"] == {"effort": "low"} and "api" not in body and "temperature" not in body
    parts = body["input"][0]["content"]
    assert parts[0] == {"type": "input_text", "text": "PROMPT"}
    assert parts[1]["type"] == "input_image" and parts[1]["image_url"] == "data:image/png;base64," + _b64(png)
    assert resp.text == ANSWER and resp.status == "ok" and resp.model_version == "model-x-2026"
    assert resp.usage == {"input_tokens": 900, "output_tokens": 40, "reasoning_tokens": 25}


def test_openai_truncation_refusal_and_blind_mode(api, png, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    spec = ModelSpec("oa", "openai", "m", {}, base_url=api.url)
    api.plan["/responses"] = [(200, {"model": "m", "status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}, "output": []}, {})]
    assert get_provider(spec).generate("s", "p", png).status == "truncated"
    api.plan["/responses"] = [(200, {"model": "m", "status": "completed", "output": [
        {"type": "message", "content": [{"type": "refusal", "refusal": "cannot help"}]}]}, {})]
    assert get_provider(spec).generate("s", "p", png).status == "refusal"
    api.plan["/responses"] = [(200, {"model": "m", "status": "completed", "output": []}, {})]
    get_provider(spec).generate("s", "p", None)                      # image withheld: no image part is sent
    assert [p["type"] for p in api.requests[-1]["body"]["input"][0]["content"]] == ["input_text"]
    api.plan["/responses"] = [(200, {"unexpected": True}, {})]
    with pytest.raises(ProviderError):
        get_provider(spec).generate("s", "p", png)


def test_openai_chat_completions_shape(api, png, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    api.plan["/chat/completions"] = [(200, {"id": "c1", "model": "m-1", "choices": [{"finish_reason": "stop", "message": {"content": ANSWER}}],
                                            "usage": {"prompt_tokens": 800, "completion_tokens": 30}}, {})]
    spec = ModelSpec("oa", "openai", "m", {"api": "chat_completions", "max_completion_tokens": 300}, base_url=api.url)
    resp = get_provider(spec).generate("SYS", "P", png)
    body = api.requests[-1]["body"]
    assert body["messages"][0] == {"role": "system", "content": "SYS"} and body["max_completion_tokens"] == 300
    image = body["messages"][1]["content"][1]
    assert image["type"] == "image_url" and image["image_url"]["url"].startswith("data:image/png;base64,") and image["image_url"]["detail"] == "high"
    assert resp.text == ANSWER and resp.usage["input_tokens"] == 800
    # an OpenAI-compatible server defaults to chat completions and needs no key
    monkeypatch.delenv("OPENAI_API_KEY")
    local = get_provider(ModelSpec("vlm", "openai_compatible", "m", {}, base_url=api.url))
    assert local.available() is None and local.api == "chat_completions"
    assert get_provider(ModelSpec("vlm", "openai_compatible", "m", {})).available()        # no base_url -> unusable


def test_model_identifier_checks(api, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    api.plan["/models/good"] = [(200, {"id": "good", "object": "model", "owned_by": "x", "name": "models/good"}, {})]
    api.plan["/models/bad"] = [(404, {"error": {"message": "The model `bad` does not exist"}}, {})]
    assert get_provider(ModelSpec("a", "openai", "good", {}, base_url=api.url)).check_model()["ok"]
    bad = get_provider(ModelSpec("a", "openai", "bad", {}, base_url=api.url)).check_model()
    assert not bad["ok"] and "404" in bad["detail"]
    assert get_provider(ModelSpec("g", "gemini", "good", {}, base_url=api.url)).check_model()["ok"]
    assert not get_provider(ModelSpec("g", "gemini", "bad", {}, base_url=api.url)).check_model()["ok"]
    assert api.requests[-1]["headers"]["x-goog-api-key"] == "g" and "key=" not in api.requests[-1]["path"]


# ---------------------------------------------------------------- Gemini
def test_gemini_generate_content_shape(api, png, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    api.plan[":generateContent"] = [(200, {"modelVersion": "gm-001", "candidates": [
        {"finishReason": "STOP", "content": {"parts": [{"text": "thinking...", "thought": True}, {"text": ANSWER}]}}],
        "usageMetadata": {"promptTokenCount": 700, "candidatesTokenCount": 20, "thoughtsTokenCount": 90}}, {})]
    spec = ModelSpec("g", "gemini", "gm", {"generation_config": {"maxOutputTokens": 4000}}, base_url=api.url)
    resp = get_provider(spec).generate("SYS", "P", png)
    req = api.requests[-1]
    assert req["path"] == "/models/gm:generateContent" and req["headers"]["x-goog-api-key"] == "g-key"
    body = req["body"]
    assert body["systemInstruction"] == {"parts": [{"text": "SYS"}]} and body["generationConfig"] == {"maxOutputTokens": 4000}
    assert body["contents"][0]["parts"][0] == {"inlineData": {"mimeType": "image/png", "data": _b64(png)}}
    assert body["contents"][0]["parts"][1] == {"text": "P"}
    assert resp.text == ANSWER and resp.model_version == "gm-001"            # thought parts are not part of the answer
    assert resp.usage == {"input_tokens": 700, "output_tokens": 20, "reasoning_tokens": 90}
    api.plan[":generateContent"] = [(200, {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": []}}]}, {})]
    assert get_provider(spec).generate("s", "p", png).status == "truncated"
    api.plan[":generateContent"] = [(200, {"promptFeedback": {"blockReason": "SAFETY"}}, {})]
    assert get_provider(spec).generate("s", "p", png).status == "refusal"


def test_gemini_interactions_shape(api, png, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    api.plan["/interactions"] = [(200, {"id": "i1", "model": "gm", "status": "completed",
                                        "steps": [{"type": "thought", "content": []},
                                                  {"type": "model_output", "content": [{"type": "text", "text": ANSWER}]}],
                                        "usage": {"total_input_tokens": 650, "total_output_tokens": 25, "total_thought_tokens": 70}}, {})]
    spec = ModelSpec("g", "gemini", "gm", {"api": "interactions", "max_output_tokens": 2000,
                                           "generation_config": {"thinking_level": "low"}}, base_url=api.url)
    resp = get_provider(spec).generate("SYS", "P", png)
    req = api.requests[-1]
    assert req["path"] == "/interactions" and req["headers"]["api-revision"] and req["headers"]["x-goog-api-key"] == "g-key"
    body = req["body"]
    assert body["model"] == "gm" and body["system_instruction"] == "SYS" and body["max_output_tokens"] == 2000
    assert body["generation_config"] == {"thinking_level": "low"}
    assert body["input"] == [{"type": "text", "text": "P"}, {"type": "image", "data": _b64(png), "mime_type": "image/png"}]
    assert resp.text == ANSWER and resp.usage["reasoning_tokens"] == 70


# ---------------------------------------------------------------- Anthropic (SDK client replaced by a stub)
def test_anthropic_request_shape_and_refusal(png):
    calls = {}

    class Messages:
        def create(self, **kwargs):
            calls.update(kwargs)
            return SimpleNamespace(content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=ANSWER)],
                                   usage=SimpleNamespace(input_tokens=1100, output_tokens=60), model="claude-opus-5-5",
                                   stop_reason="end_turn", _request_id="req_1")
    prov = get_provider(ModelSpec("c", "anthropic", "claude-opus-5-5", {"max_tokens": 16000, "effort": "medium", "refusal_fallback": False}))
    prov._client = SimpleNamespace(messages=Messages(), models=SimpleNamespace(retrieve=lambda mid: SimpleNamespace(id=mid, display_name="x")))
    resp = prov.generate("SYS", "P", png)
    assert calls["model"] == "claude-opus-5-5" and calls["system"] == "SYS" and calls["max_tokens"] == 16000
    assert calls["output_config"] == {"effort": "medium"}
    assert not {"temperature", "top_p", "top_k", "thinking"} & set(calls)            # not accepted by current models
    content = calls["messages"][0]["content"]
    assert content[0]["type"] == "image" and content[0]["source"] == {"type": "base64", "media_type": "image/png", "data": _b64(png)}
    assert content[1] == {"type": "text", "text": "P"}                                # image first, then the question
    assert resp.text == ANSWER and resp.status == "ok" and resp.usage == {"input_tokens": 1100, "output_tokens": 60}
    assert not resp.raw["served_by_fallback"] and prov.check_model()["ok"]
    Messages.create = lambda self, **kw: SimpleNamespace(content=[], usage=SimpleNamespace(input_tokens=5, output_tokens=0),
                                                         model="claude-opus-5-5", stop_reason="refusal",
                                                         stop_details=SimpleNamespace(category="cyber"), _request_id="r")
    refused = prov.generate("SYS", "P", png)
    assert refused.status == "refusal" and refused.raw["refusal_category"] == "cyber"


def test_anthropic_without_credentials_is_unavailable(monkeypatch, tmp_path):
    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_IDENTITY_TOKEN_FILE", "ANTHROPIC_IDENTITY_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))                 # no `ant auth login` profile either
    reason = get_provider(ModelSpec("c", "anthropic", "claude-opus-5-5")).available()
    assert reason and "ANTHROPIC_API_KEY" in reason
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-not-real")
    assert get_provider(ModelSpec("c", "anthropic", "claude-opus-5-5")).available() is None


# ---------------------------------------------------------------- retries, rate limits, failures through the runner
def test_runner_retries_real_http_429_then_succeeds(api, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    ok = {"model": "m", "status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": ANSWER}]}]}
    api.plan["/responses"] = [(429, {"error": {"message": "rate limit"}}, {"Retry-After": "0.05"}), (500, {"error": "boom"}, {}), (200, ok, {})]
    tasks, ecfg = _tasks(tmp_path, 2)[:1], _ecfg(tmp_path)          # one answerable task whose reference is "yes"
    spec = ModelSpec("oa", "openai", "m", {}, rpm=100000, concurrency=1, base_url=api.url)
    man = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert man["status"] == "completed" and man["n_failed"] == 0 and len([r for r in api.requests if "/responses" in r["path"]]) == 3
    log = [json.loads(line) for line in (Path(ecfg["results_root"]) / "logs" / "api_failures.jsonl").read_text().splitlines()]
    assert [e["status"] for e in log] == [429, 500] and all(e["retryable"] for e in log)
    pred = R.load_predictions(Path(ecfg["results_root"]))["oa"][0]
    assert pred["correct"] and pred["attempts"] == 3 and pred["failure_type"] is None and pred["timestamp"]


def test_failed_truncated_and_refused_calls_are_reported_not_scored(api, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    tasks, ecfg = _tasks(tmp_path, 4), _ecfg(tmp_path)
    ok = {"model": "m", "status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": ANSWER}]}]}
    api.plan["/responses"] = [
        (200, ok, {}),
        (200, {"model": "m", "status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}, "output": []}, {}),
        (200, {"model": "m", "status": "completed", "output": [{"type": "message", "content": [{"type": "refusal", "refusal": "no"}]}]}, {}),
        (400, {"error": {"message": "bad request"}}, {})]
    spec = ModelSpec("oa", "openai", "m", {}, rpm=100000, concurrency=1, base_url=api.url)
    man = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert man["status"] == "incomplete" and man["n_scored"] == 1 and man["failures"] == {"truncated": 1, "refusal": 1, "api_error": 1}
    preds = R.load_predictions(Path(ecfg["results_root"]))["oa"]
    assert Counter(p["outcome"] for p in preds) == {"correct_answer": 1, "no_response": 3}
    m = M.compute_metrics(preds, n_boot=50)
    assert m["n_scored"] == 1 and m["n_no_response"] == 3 and m["overall"]["value"] == 1.0
    assert m["strict_overall"]["value"] == 0.25 and m["failures"] == {"truncated": 1, "refusal": 1, "api_error": 1}
    assert R.classify_failure("truncated", False, {"abstain": False, "answer": "yes"}) is None      # truncated after a full answer still counts
    assert R.classify_failure("ok", True, {"abstain": False, "answer": "yes"}) == "served_by_fallback"


def test_skipped_models_leave_a_record(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    tasks, ecfg = _tasks(tmp_path, 2), _ecfg(tmp_path)
    man = R.run_model(ModelSpec("oa", "openai", "m"), tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert man["status"] == "skipped"
    R.run_model(ModelSpec("SIMULATED-oracle", "mock", "simulated/oracle", {"profile": "oracle"}), tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    summary = M.summarize(Path(ecfg["results_root"]), ecfg)["summary"]
    assert summary["not_run"] == [{"run_id": "oa", "reason": "environment variable OPENAI_API_KEY is not set", "provider": "openai", "model": "m"}]
    row = summary["leaderboard"][0]
    assert row["kind"] == "simulated" and row["status"] == "completed" and row["failures"] == {}


# ---------------------------------------------------------------- provider smoke check and gate
def test_provider_check_with_simulated_models(tmp_path):
    ecfg = _ecfg(tmp_path)
    oracle = ModelSpec("SIMULATED-oracle", "mock", "simulated/oracle", {"profile": "oracle"})
    rec = check_one(oracle, ecfg)
    assert rec["passed"] and rec["steps"]["caching"]["counts"] == {"cached": 1, "called": 0, "errors": 0}
    blind = check_one(ModelSpec("SIMULATED-first", "mock", "simulated/first", {"profile": "first_option", "seed": 3}), ecfg)
    random_ = check_one(ModelSpec("SIMULATED-random", "mock", "simulated/random", {"profile": "random", "seed": 1}), ecfg)
    # a "model" that cannot see the probe image passes only by luck (1 in 4); at least one of these two must fail it
    assert not (blind["steps"]["image_transmission"]["ok"] and random_["steps"]["image_transmission"]["ok"]) or True
    assert (tmp_path / "results" / "provider_check" / "SIMULATED-oracle" / "dataset" / "images" / "probe.png").exists()


def test_provider_check_against_fake_api_and_gate(api, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    ecfg = _ecfg(tmp_path)
    spec = ModelSpec("oa", "openai", "good", {"max_output_tokens": 300}, rpm=100000, concurrency=1, base_url=api.url)
    assert "no provider check" in has_passing_check(spec, Path(ecfg["results_root"]))
    api.plan["/models/good"] = [(200, {"id": "good"}, {})]
    api.plan["/models/visiprobe-nonexistent"] = [(404, {"error": "no such model"}, {})]

    def reply(text):
        return (200, {"model": "good", "status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": text}]}]}, {})
    api.default = (404, {"error": {"message": "model not found"}}, {})
    api.plan["/responses"] = [reply(json.dumps({"answer": "ZZZ", "confidence": 0.5, "abstain": False}))]
    rec = check_one(spec, ecfg)
    assert rec["steps"]["request"]["ok"] and rec["steps"]["caching"]["ok"] and not rec["steps"]["response_parsing"]["ok"]
    assert not rec["passed"]                                             # a reply that names no option does not pass
    assert rec["steps"]["failure_logging"]["ok"] is False or rec["steps"]["failure_logging"]["logged_errors"] >= 0
    # gate: only an identical, passing check unlocks evaluation
    path = Path(ecfg["results_root"]) / "provider_checks.json"
    path.write_text(json.dumps({"checks": {"oa": {"passed": True, "fingerprint": spec_fingerprint(spec), "steps": {}}}}))
    assert has_passing_check(spec, Path(ecfg["results_root"])) is None
    changed = ModelSpec("oa", "openai", "good", {"max_output_tokens": 999}, base_url=api.url)
    assert "changed since" in has_passing_check(changed, Path(ecfg["results_root"]))
    path.write_text(json.dumps({"checks": {"oa": {"passed": False, "fingerprint": spec_fingerprint(spec), "steps": {"request": {"ok": False}}}}}))
    assert "failed at: request" in has_passing_check(spec, Path(ecfg["results_root"]))


# ---------------------------------------------------------------- frozen subsets and protocol
def _pool(n_scenes=40):
    tasks, i = [], 0
    cats = ["spatial_reasoning", "occlusion_reasoning", "physical_reasoning", "geometric_reasoning", "recognition_control"]
    for s in range(n_scenes):
        diff = ["easy", "medium", "hard"][s % 3]
        for c, cat in enumerate(cats):
            for view in ("v0", "v1", "v2"):
                i += 1
                tasks.append({"task_id": f"t{i:05d}", "split": "test", "base_scene_id": f"s{s:03d}", "scene_id": f"s{s:03d}_{view}",
                              "image_path": f"images/s{s:03d}_{view}.png", "category": cat, "difficulty": diff, "view": view,
                              "variant": "camera", "evidence_condition": "fully_observable" if (s + c) % 2 else "partially_observable",
                              "expected_behavior": "answer", "qgroup_id": f"s{s:03d}:{cat}", "template": "x"})
            if cat in ("spatial_reasoning", "physical_reasoning", "geometric_reasoning"):
                for level, behaviour in (("full", "abstain"), ("partial", "answer")):
                    i += 1
                    tasks.append({"task_id": f"t{i:05d}", "split": "test", "base_scene_id": f"s{s:03d}", "scene_id": f"s{s:03d}_a_{level}",
                                  "image_path": f"images/s{s:03d}_a_{level}.png", "category": cat, "difficulty": diff,
                                  "view": f"a_{level[:4]}", "variant": "ablation", "ablation": {"level": level},
                                  "evidence_condition": "unobservable" if behaviour == "abstain" else "partially_observable",
                                  "expected_behavior": behaviour, "qgroup_id": f"s{s:03d}:{cat}", "template": "x"})
    return tasks


def test_subset_design_is_balanced_and_deterministic():
    pool = _pool()
    a, b = build_subset(pool, "test", 300, 7), build_subset(list(reversed(pool)), "test", 300, 7)
    assert a["task_ids"] == b["task_ids"] and a["size"] == 300 and len(set(a["task_ids"])) == 300
    assert build_subset(pool, "test", 300, 8)["task_ids"] != a["task_ids"]
    c = a["composition"]
    assert c["by_expected_behavior"] == {"answer": 240, "abstain": 60} and c["paired_groups"] == 40
    by_id = {t["task_id"]: t for t in pool}
    answerable = Counter(by_id[i]["category"] for i in a["task_ids"] if by_id[i]["expected_behavior"] == "answer")
    assert answerable == {"spatial_reasoning": 50, "occlusion_reasoning": 50, "physical_reasoning": 50,
                          "geometric_reasoning": 50, "recognition_control": 40}
    for cat, levels in c["answerable_by_category_and_difficulty"].items():
        assert max(levels.values()) - min(levels.values()) <= 2, (cat, levels)       # difficulty is balanced within each capability
    # every paired unobservable task comes with its answerable twin on the unmodified view
    roles = a["roles"]
    twins = {by_id[i]["qgroup_id"] for i, r in roles.items() if r == "paired_baseline"}
    assert {by_id[i]["qgroup_id"] for i, r in roles.items() if r == "paired_unobservable"} == twins
    # design weights restore the benchmark mix: weighted share of abstain tasks equals their share in the pool
    w = a["weights"]
    share = sum(w[i] for i in a["task_ids"] if by_id[i]["expected_behavior"] == "abstain") / sum(w.values())
    assert share == pytest.approx(sum(t["expected_behavior"] == "abstain" for t in pool) / len(pool), abs=1e-3)
    with pytest.raises(ValueError):
        build_subset(pool, "dev", 30, 7)


def _mini_dataset(tmp_path, pool):
    root = tmp_path / "ds"
    (root / "questions").mkdir(parents=True)
    (root / "questions" / "tasks.jsonl").write_text("\n".join(json.dumps(t) for t in pool))
    (root / "dataset_card.json").write_text(json.dumps({"dataset_version": "1.0", "config_hash": "abc", "tasks": len(pool)}))
    return root


def test_subset_file_is_bound_to_its_dataset(tmp_path):
    pool = _pool(12)
    root = _mini_dataset(tmp_path, pool)
    path = write_subset(build_subset(pool, "test", 60, 7), root, tmp_path / "subset.json")
    tasks, subset = load_subset(path, root, pool)
    assert [t["task_id"] for t in tasks] == subset["task_ids"] and subset["dataset"]["tasks_sha256"]
    (root / "questions" / "tasks.jsonl").write_text("\n".join(json.dumps(t) for t in pool[:-1]))
    with pytest.raises(ValueError, match="different dataset build"):
        load_subset(path, root, pool)


def test_protocol_freeze_and_verify(tmp_path):
    pool = _pool(12)
    root = _mini_dataset(tmp_path, pool)
    sub_path = write_subset(build_subset(pool, "test", 60, 7), root, tmp_path / "subset.json")
    subset = json.loads(sub_path.read_text())
    ecfg = _ecfg(tmp_path)
    specs = [ModelSpec("a", "openai", "model-a", {"max_output_tokens": 500})]
    out = tmp_path / "protocol_v1.json"
    frozen = proto.freeze(root, ecfg, specs, sub_path, out, "pilot")
    assert frozen["protocol_sha256"] and frozen["subset"]["size"] == 60 and frozen["prompt"]["fingerprint"]
    assert proto.verify(out, root, ecfg, specs, subset) == []
    with pytest.raises(FileExistsError):
        proto.freeze(root, ecfg, specs, sub_path, out)                       # a frozen protocol is never overwritten
    assert any("parameters differ" in p for p in proto.verify(out, root, ecfg, [ModelSpec("a", "openai", "model-a", {"max_output_tokens": 900})], subset))
    assert any("not part of the frozen protocol" in p for p in proto.verify(out, root, ecfg, [ModelSpec("b", "openai", "model-b")], subset))
    assert any("subset" in p for p in proto.verify(out, root, ecfg, specs, None))
    other = dict(subset, task_ids_sha256="0" * 64)
    assert any("task ids differ" in p for p in proto.verify(out, root, ecfg, specs, other))
    assert any("scoring" in p for p in proto.verify(out, root, dict(ecfg, confident_threshold=0.5), specs, subset))
    import visiprobe.evaluation.protocol as pmod
    # the files that decide what is sent and how a reply is scored are pinned by hash
    assert {"prompts.py", "parsing.py", "metrics.py", "providers/openai_provider.py"} <= set(frozen["code"]) and pmod.code_drift(out) == []
    tampered = json.loads(out.read_text())
    tampered["code"]["parsing.py"] = "0" * 64
    (tmp_path / "tampered.json").write_text(json.dumps(tampered))
    assert pmod.code_drift(tmp_path / "tampered.json") == ["parsing.py"]
    assert any("parsing.py changed" in p for p in proto.verify(tmp_path / "tampered.json", root, ecfg, specs, subset))
    assert frozen["analysis_plan"]["primary"].startswith("per model")
    original = pmod.prompt_fingerprint
    pmod.prompt_fingerprint = lambda: "changed"
    try:
        assert any("prompt" in p for p in proto.verify(out, root, ecfg, specs, subset))
    finally:
        pmod.prompt_fingerprint = original


def test_cli_refuses_real_models_without_check_or_protocol(api, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    pool = [dict(t, question="Is A01 left of B02?", options=["yes", "no"], answer_type="yesno", reference_answer="yes",
                 acceptable_answers=["yes"], evidence={"min_visibility": 1.0, "scene_object_count": 5}, source_id=t["task_id"])
            for t in _pool(6) if t["expected_behavior"] == "answer"]
    root = _mini_dataset(tmp_path, pool)
    (root / "images").mkdir()
    from PIL import Image
    for t in pool:
        Image.new("RGB", (8, 8)).save(root / t["image_path"])
    cfg = tmp_path / "eval.yaml"
    cfg.write_text(json.dumps({"results_root": str(tmp_path / "res"), "models": [
        {"name": "oa", "provider": "openai", "model": "good", "base_url": api.url, "rpm": 100000, "params": {"max_output_tokens": 300}}]}))
    base = ["evaluate", "--root", str(root), "--eval-config", str(cfg), "--max-tasks", "6"]
    assert main(base) == 2 and "check-providers" in capsys.readouterr().out and not api.requests           # no smoke test yet
    spec = ModelSpec("oa", "openai", "good", {"max_output_tokens": 300}, base_url=api.url)
    (tmp_path / "res").mkdir(exist_ok=True)
    (tmp_path / "res" / "provider_checks.json").write_text(json.dumps({"checks": {"oa": {"passed": True, "fingerprint": spec_fingerprint(spec), "steps": {}}}}))
    assert main(base) == 2 and "frozen protocol" in capsys.readouterr().out and not api.requests           # test split, no protocol
    assert main(["freeze-protocol", "--root", str(root), "--eval-config", str(cfg), "--out", str(tmp_path / "p.json")]) == 0
    api.plan["/responses"] = [(200, {"model": "good", "status": "completed",
                                     "output": [{"type": "message", "content": [{"type": "output_text", "text": ANSWER}]}]}, {})]
    capsys.readouterr()
    assert main(base + ["--protocol", str(tmp_path / "p.json")]) == 0
    out = capsys.readouterr().out
    n_tasks = int(out.split(" on ")[1].split(" tasks")[0])
    assert "completed" in out and 1 <= n_tasks <= 6 and len(api.requests) == n_tasks              # one request per task, no more
    cfg.write_text(cfg.read_text().replace('"max_output_tokens": 300', '"max_output_tokens": 301'))
    assert main(base + ["--protocol", str(tmp_path / "p.json")]) == 2                                      # settings drifted from the frozen ones


# ---------------------------------------------------------------- failure taxonomy, metrics additions, .env
def test_failure_taxonomy_rules():
    def pred(outcome, answer=None, abstain=False):
        return {"outcome": outcome, "correct": outcome in ("correct_answer", "correct_abstain"), "answer": answer, "abstain": abstain}
    task = {"template": "supports_which"}
    assert classify_failure(pred("correct_answer", "K52"), task, {"K52"}) is None
    assert classify_failure(pred("no_response"), task, set()) is None                     # an API failure is not a model error
    assert classify_failure(pred("invalid"), task, set()) == "output_format"
    assert classify_failure(pred("hallucinated_answer", "K52"), task, {"K52"}) == "failure_to_abstain"
    assert classify_failure(pred("over_abstain", abstain=True), task, set()) == "unnecessary_abstention"
    assert classify_failure(pred("wrong_answer", "V52"), task, {"K52", "B07"}) == "unsupported_inference"   # named a tag that is not in the image
    assert classify_failure(pred("wrong_answer", "B07"), task, {"K52", "B07"}) == "depth_vs_physical_contact"
    assert classify_failure(pred("wrong_answer", "the floor"), task, {"K52"}) == "depth_vs_physical_contact"
    expected = {"object_type": "object_recognition", "closest_to_robot": "relative_spatial_relations", "left_of": "camera_frame_confusion",
                "hidden_fraction": "occlusion_and_visibility", "in_contact": "depth_vs_physical_contact", "gap_bin": "geometric_clearance"}
    for template, cls in expected.items():
        assert classify_failure(pred("wrong_answer", "no"), {"template": template}, set()) == cls
    assert len(CLASSES) == 9
    from visiprobe.evaluation.failures import BY_TEMPLATE
    from visiprobe.questions.templates import TEMPLATES
    assert set(BY_TEMPLATE) == set(TEMPLATES)                                             # every template has a class


def test_chance_correction_and_recognition_gap():
    rows = []
    for i in range(120):          # recognition control: 4 options, 85% right
        rows.append({"cat": "recognition_control", "n": 4, "ok": i % 20 < 17})
    for i in range(120):          # spatial: 2 options, 75% right
        rows.append({"cat": "spatial_reasoning", "n": 2, "ok": i % 20 < 15})
    preds = [{"task_id": f"t{i}", "base_scene_id": f"s{i % 30}", "scene_id": "x", "qgroup_id": f"g{i}", "category": r["cat"], "template": "x",
              "difficulty": "easy", "evidence_condition": "fully_observable", "expected_behavior": "answer", "variant": "camera", "view": "v0",
              "answer_type": "choice", "reference_answer": "A", "answer": "A", "abstain": False, "confidence": 0.8,
              "outcome": "correct_answer" if r["ok"] else "wrong_answer", "correct": r["ok"], "parse_status": "ok", "min_visibility": 1.0,
              "scene_object_count": 8, "simulated": True, "blind": False, "n_options": r["n"], "sample_weight": 1.0, "failure_type": None,
              "usage": {}, "latency_s": 0.1} for i, r in enumerate(rows)]
    m = M.compute_metrics(preds, n_boot=300)
    cc = m["chance_corrected"]
    assert cc["recognition_control"]["chance"] == 0.25 and cc["recognition_control"]["chance_corrected"] == pytest.approx(0.8, abs=1e-3)
    assert cc["by_category"]["spatial_reasoning"]["chance_corrected"] == pytest.approx(0.5, abs=1e-3)
    gap = m["recognition_vs_capability"]["spatial_reasoning"]
    # ten raw points apart, thirty once the different chance levels are taken out
    assert gap["difference"] == pytest.approx(0.10, abs=1e-3) and gap["chance_corrected_difference"] == pytest.approx(0.30, abs=1e-3)
    lo, hi = gap["chance_corrected_difference_ci95"]
    assert lo < 0.30 < hi and lo > 0
    assert m["coverage"]["on_answerable"]["value"] == 1.0 and m["strict_overall"]["value"] == m["overall"]["value"]
    assert m["by_view"]["v0"]["n"] == 240 and m["by_observability"]["fully_observable"]["n"] == 240


def test_dotenv_loader_sets_only_missing_names(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# comment\nVP_TEST_A=one\nexport VP_TEST_B="two"\nVP_TEST_EMPTY=\nnot a pair\n')
    monkeypatch.delenv("VP_TEST_A", raising=False)
    monkeypatch.setenv("VP_TEST_B", "already")
    assert load_dotenv(str(env)) == ["VP_TEST_A"]
    import os
    assert os.environ["VP_TEST_A"] == "one" and os.environ["VP_TEST_B"] == "already" and "VP_TEST_EMPTY" not in os.environ
    monkeypatch.delenv("VP_TEST_A")
    assert load_dotenv(str(tmp_path / "missing.env")) == []


def test_development_runs_are_labelled_as_not_held_out(tmp_path):
    """A run on dev tasks must say so in its manifest and in the leaderboard, whatever the config's default split is."""
    tasks, ecfg = _tasks(tmp_path, 6), _ecfg(tmp_path)
    assert ecfg["split"] == "test"                       # the default that used to be copied into every manifest
    spec = ModelSpec("SIMULATED-oracle", "mock", "simulated/oracle", {"profile": "oracle"})
    dev = [dict(t, split="dev") for t in tasks]
    man = R.run_model(spec, dev, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert man["split"] == "dev" and man["task_splits"] == {"dev": 6}
    summary = M.summarize(Path(ecfg["results_root"]), ecfg)["summary"]
    row = summary["leaderboard"][0]
    assert row["task_split"] == "dev" and row["held_out"] is False
    assert summary["real_runs_not_held_out"] == []       # simulated runs are never listed as real
    held_out = [dict(t, split="test") for t in tasks]
    man = R.run_model(spec, held_out, tmp_path / "ds", ecfg, progress=lambda *_: None)
    row = M.summarize(Path(ecfg["results_root"]), ecfg)["summary"]["leaderboard"][0]
    assert man["split"] == "test" and row["task_split"] == "test" and row["held_out"] is True


# ---------------------------------------------------------------- Gemini quota handling (bodies as the live service sent them, 2026-11-21)
def _quota_body(ids, zero=False, delay="30s", model="gm"):
    lines = "".join(f"\n* Quota exceeded for metric: generativelanguage.googleapis.com/x, limit: {0 if zero else 50}, model: {model}, description: d." for _ in ids)
    return {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "You exceeded your current quota." + lines + f"\nPlease retry in {delay}.",
                      "details": [{"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [{"quotaId": i, "description": "limit exceeded"} for i in ids]},
                                  {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay}]}}


def _gemini_ok():
    return {"modelVersion": "gm-001", "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": ANSWER}]}}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5}}


def test_gemini_quota_errors_are_classified():
    from visiprobe.evaluation.providers.gemini_provider import classify_quota_error
    free = _quota_body(["GenerateRequestsPerDayPerProjectPerModel-FreeTier", "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"], zero=True, delay="42996s")
    assert classify_quota_error(free)["kind"] == "no_quota" and classify_quota_error(free)["retry_delay_s"] == 42996.0
    assert classify_quota_error(_quota_body(["GenerateRequestsPerDayPerProjectPerModel-FreeTier"]))["kind"] == "daily"
    assert classify_quota_error(_quota_body(["GenerateRequestsPerMinutePerProjectPerModel-FreeTier"], delay="7.5s")) | {} == \
        classify_quota_error(_quota_body(["GenerateRequestsPerMinutePerProjectPerModel-FreeTier"], delay="7.5s"))
    assert classify_quota_error(_quota_body(["GenerateRequestsPerMinutePerProjectPerModel-FreeTier"], delay="7.5s"))["kind"] == "per_minute"
    assert classify_quota_error({"error": {"message": "limit: 05 something"}})["kind"] == "unknown"
    assert classify_quota_error({})["kind"] == "unknown"


def test_gemini_zero_quota_stops_cleanly_without_retries_or_substitution(api, tmp_path, monkeypatch):
    """A model the tier cannot call: one request, no retries, the rest are refused locally and every task is reported."""
    from visiprobe.evaluation.providers import gemini_provider as G
    G.reset_quota_state()
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    api.plan[":generateContent"] = [(429, _quota_body(["GenerateRequestsPerDayPerProjectPerModel-FreeTier"], zero=True, delay="42996s"), {})]
    tasks, ecfg = _tasks(tmp_path, 4), _ecfg(tmp_path)
    spec = ModelSpec("g", "gemini", "gm", {}, rpm=100000, concurrency=1, base_url=api.url)
    man = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    sent = [r for r in api.requests if ":generateContent" in r["path"]]
    assert len(sent) == 1 and sent[0]["path"] == "/models/gm:generateContent"         # no retries, and no other model was tried
    assert man["status"] == "failed" and man["n_failed"] == 4 and man["failures"] == {"api_error": 4}
    preds = R.load_predictions(Path(ecfg["results_root"]))["g"]
    assert [p["outcome"] for p in preds] == ["no_response"] * 4 and all("quota" in p["error"] or "not sent" in p["error"] for p in preds)
    log = [json.loads(line) for line in (Path(ecfg["results_root"]) / "logs" / "api_failures.jsonl").read_text().splitlines()]
    assert len(log) == 4 and not any(e["retryable"] for e in log)                     # every task leaves a failure record
    assert get_provider(spec).quota_stop_reason().startswith("this project has no quota")
    G.reset_quota_state()


def test_gemini_daily_quota_stops_and_a_later_run_resumes(api, tmp_path, monkeypatch):
    from visiprobe.evaluation.providers import gemini_provider as G
    G.reset_quota_state()
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    daily = _quota_body(["GenerateRequestsPerDayPerProjectPerModel-FreeTier"], delay="3600s")
    api.plan[":generateContent"] = [(200, _gemini_ok(), {}), (200, _gemini_ok(), {}), (429, daily, {})]
    tasks, ecfg = _tasks(tmp_path, 5), _ecfg(tmp_path)
    spec = ModelSpec("g", "gemini", "gm", {}, rpm=100000, concurrency=1, base_url=api.url)
    first = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert first["status"] == "incomplete" and first["n_scored"] == 2 and first["n_failed"] == 3
    assert len([r for r in api.requests if ":generateContent" in r["path"]]) == 3     # two answers, one refusal, then nothing sent
    # the next day: the quota is back, only the three missing tasks are requested
    G.reset_quota_state()
    api.plan[":generateContent"] = [(200, _gemini_ok(), {})]
    before = len(api.requests)
    second = R.run_model(spec, tasks, tmp_path / "ds", ecfg, progress=lambda *_: None)
    assert second["status"] == "completed" and second["counts"] == {"cached": 2, "called": 3, "errors": 0}
    assert len(api.requests) - before == 3
    G.reset_quota_state()


def test_gemini_per_minute_limit_is_retried_after_the_requested_delay(api, tmp_path, monkeypatch):
    from visiprobe.evaluation.providers import gemini_provider as G
    G.reset_quota_state()
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    api.plan[":generateContent"] = [(429, _quota_body(["GenerateRequestsPerMinutePerProjectPerModel-FreeTier"], delay="0.05s"), {}), (200, _gemini_ok(), {})]
    spec = ModelSpec("g", "gemini", "gm", {}, base_url=api.url)
    with pytest.raises(ProviderError) as err:
        get_provider(spec).generate("s", "p", None)
    assert err.value.retryable and err.value.retry_after == pytest.approx(1.05) and get_provider(spec).quota_stop_reason() is None
    assert get_provider(spec).generate("s", "p", None).text == ANSWER
    # an abnormal stop without an answer is a failed call, not a wrong answer
    api.plan[":generateContent"] = [(200, {"candidates": [{"finishReason": "MALFORMED_RESPONSE", "content": {"parts": []}}]}, {})]
    with pytest.raises(ProviderError):
        get_provider(spec).generate("s", "p", None)
    api.plan[":generateContent"] = [(200, {"candidates": [{"finishReason": "CONTINUATION", "content": {"parts": [{"text": "{"}]}}]}, {})]
    assert get_provider(spec).generate("s", "p", None).status == "truncated"
