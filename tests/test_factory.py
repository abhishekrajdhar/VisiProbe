"""Task Factory: generation and evaluation jobs end to end, in a temporary workspace (simulated models only; no network,
no GPU). Covers the product acceptance criteria: generation, validation, evaluation, reporting, export."""
import json
import os
import time
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def ws(tmp_path_factory):
    w = tmp_path_factory.mktemp("workspace")
    old = {k: os.environ.get(k) for k in ("VISIPROBE_WORKSPACE", "VISIPROBE_DEMO_WORKSPACE")}
    os.environ["VISIPROBE_WORKSPACE"] = str(w)
    os.environ["VISIPROBE_DEMO_WORKSPACE"] = str(w / "no-demo")
    yield w
    for k, v in old.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


@pytest.fixture(scope="module")
def built(ws):
    """One generation job of three scenes with fault injection, run through the worker process."""
    from visiprobe import factory
    from visiprobe.factory import store
    job = factory.create_generation_job({"name": "test-build", "scenes": 3, "seed": 4321, "fault_injection": True})
    store.start(job["id"])
    return store.wait(job["id"], timeout=900)


# ------------------------------------------------------------------------------------------------ configuration
def test_form_validation_names_every_problem_and_never_clamps():
    from visiprobe.factory import genconfig as G
    ok, problems = G.validate_form({})
    assert not problems and ok["scenes"] == G.DEFAULT_FORM["scenes"]
    _, problems = G.validate_form({"scenes": 0, "families": [], "difficulties": [], "camera_views": 5, "name": "../../etc",
                                   "items": {"easy": [6, 4], "medium": [7, 10], "hard": [11, 15]}})
    text = " ".join(problems)
    for needle in ("scenes", "task family", "difficulty", "camera_views", "name", "objects per scene (easy)"):
        assert needle in text, needle


def test_built_config_maps_the_form_onto_existing_keys():
    from visiprobe.factory import genconfig as G
    cfg = G.build_config({**G.DEFAULT_FORM, "unobservable": False, "camera_views": 2, "difficulties": ["hard"], "seed": 11}, "datasets/x")
    assert cfg["dataset"]["ablation_levels"] == [] and cfg["dataset"]["camera_views"] == 2 and cfg["dataset"]["difficulty_cycle"] == ["hard"]
    assert cfg["dataset"]["base_seed"] == 11 and cfg["factory"]["include_unobservable"] is False
    assert G.describe(cfg)["images_expected"] == G.DEFAULT_FORM["scenes"] * 2


# ------------------------------------------------------------------------------------------------ job store
def test_job_ids_cannot_point_outside_the_workspace(ws):
    from visiprobe.factory import store
    for bad in ("../x", "gen-1/../../etc", "gen-20261122-111111-zzzz", "", None):
        with pytest.raises(ValueError):
            store.check_id(bad)
    assert store.inside_workspace(ws / "datasets" / "a") and not store.inside_workspace(ROOT / "dataset_v3")


# ------------------------------------------------------------------------------------------------ generation
def test_generation_job_completes_and_every_check_holds(built):
    from visiprobe.factory import store
    assert built["status"] == "completed", (built["error"], (built.get("result") or {}).get("problems"))
    r = built["result"]
    assert r["scenes"]["ok"] == 3 and r["images"] == 15 and r["accepted_tasks"] > 0 and r["rejected"] > 0
    assert r["candidates"] == r["passed_validation"] + r["rejected"]
    assert all(c["ok"] for c in r["integrity"].values()), r["integrity"]
    for name in ("task_ids_unique", "images_present_and_matching_their_scene", "model_input_is_question_options_and_image_only", "seed_reproduces_scene"):
        assert name in r["integrity"]
    assert r["revalidation"]["not_reproduced"] == 0 and r["revalidation"]["reproduced"] == r["accepted_tasks"]
    root = store.path(built, "dataset")
    assert (root / "questions" / "rejected.jsonl").exists() and (root / "questions" / "by_scene").is_dir()   # candidates, accepted, rejected kept apart


def test_injected_faults_are_detected(built):
    fi = built["result"]["fault_injection"]
    faults = {k: v for k, v in fi.items() if isinstance(v, dict)}
    assert faults and all(v["injected"] > 0 and v["detected"] == v["injected"] for v in faults.values()), faults
    assert fi["clean_controls_rejected"] == 0


def test_rejections_are_inspectable_with_reasons(built):
    from visiprobe.factory import store
    rej = [json.loads(l) for l in (store.path(built, "dataset") / "questions" / "rejected.jsonl").read_text().splitlines() if l.strip()]
    assert rej and all(r["rejection_reasons"] and r["rejection_stage"] for r in rej)
    from visiprobe.dashboard.product import REASONS
    seen = {x for r in rej for x in r["rejection_reasons"]}
    assert seen & set(REASONS)                                                      # plain-language explanations exist for what occurs


def test_model_inputs_carry_no_simulator_information(built):
    """A model receives one task-independent system prompt, the question with its options, and the labelled render.
    Nothing else of the task record (reference, evidence, masks, depth, measurements) is in the request."""
    from visiprobe.evaluation.prompts import build_user_prompt, system_prompt
    from visiprobe.factory import store
    tasks = [json.loads(l) for l in (store.path(built, "dataset") / "questions" / "tasks.jsonl").read_text().splitlines() if l.strip()]
    assert len({system_prompt(False)}) == 1
    for t in tasks:
        expect = f"Question: {t['question']}\nOptions:\n" + "\n".join(f"{i}) {o}" for i, o in enumerate(t["options"], 1))
        assert build_user_prompt(t) == expect
        assert t["image_path"].startswith("images/") and t["image_path"].endswith(f"{t['scene_id']}.png")
        assert "mask" not in t["image_path"] and "depth" not in t["image_path"]
        if t["expected_behavior"] == "abstain":
            assert t["reference_answer"] == "ABSTAIN" and "ABSTAIN" not in expect


def test_same_seed_rebuilds_the_same_scene():
    from visiprobe.config import load_config
    from visiprobe.pipeline import build_base_scene
    cfg = load_config(None, {"dataset": {"base_seed": 777, "root": "unused"}})
    a, b = build_base_scene(0, cfg, persist=False), build_base_scene(0, cfg, persist=False)
    dump = lambda m: json.dumps([c.ann["objects"] for c in m["contexts"]], sort_keys=True, default=str)  # noqa: E731
    assert dump(a) == dump(b)
    c = build_base_scene(0, load_config(None, {"dataset": {"base_seed": 778, "root": "unused"}}), persist=False)
    assert dump(c) != dump(a)


def test_cancel_resume_refuse_duplicate_and_select_families(ws):
    from visiprobe import factory
    from visiprobe.factory import store
    job = factory.create_generation_job({"name": "cancel", "scenes": 3, "seed": 5, "fault_injection": False, "unobservable": False,
                                         "families": ["spatial_reasoning", "geometric_reasoning"], "difficulties": ["medium"]})
    jid = job["id"]
    store.start(jid)
    t0 = time.time()
    while store.load(jid)["progress"].get("done", 0) < 1 and time.time() - t0 < 300:
        time.sleep(0.3)
    with pytest.raises(RuntimeError, match="already running"):
        store.start(jid)
    store.cancel(jid)
    j = store.wait(jid, 300)
    assert j["status"] == "cancelled" and 1 <= j["progress"]["done"] < 3
    store.start(jid)
    j = store.wait(jid, 600)
    r = j["result"]
    assert j["status"] == "completed" and r["scenes"]["resumed"] >= 1 and r["scenes"]["ok"] == 3
    assert set(r["by_family"]) <= {"spatial_reasoning", "geometric_reasoning"} and r["excluded_by_configuration"] > 0
    assert "unobservable" not in r["by_evidence"] and r["images"] == 3 * 3                 # no ablation renders
    assert [s["exit"] for s in j["sessions"]] == [1, 0]


def test_an_interrupted_worker_is_reported_interrupted_never_running(ws):
    from visiprobe import factory
    from visiprobe.factory import store
    job = factory.create_generation_job({"name": "ghost", "scenes": 1})
    job["status"] = "running"
    job["sessions"].append({"started_at": "2026-01-01T00:00:00", "pid": 999999})
    store.save(job)
    assert store.refresh(store.load(job["id"]))["status"] == "interrupted"


# ------------------------------------------------------------------------------------------------ evaluation
def test_evaluation_job_same_tasks_and_protocol_for_every_model_and_resumable(built):
    from visiprobe import cli
    from visiprobe.factory import evaluation as E
    from visiprobe.factory import store
    job = E.create_job({"dataset": built["id"], "split": "test", "size": 12, "models": ["SIMULATED-oracle", "SIMULATED-random"], "image_withheld": True})
    store.start(job["id"])
    j = store.wait(job["id"], 600)
    assert j["status"] == "completed", j["error"]
    r = j["result"]
    assert r["sample"]["size"] == 12                                            # exactly what was requested (and costed)
    assert {x["task_ids_sha256"] for x in r["runs"].values()} == {r["sample"]["task_ids_sha256"][:16]} and len(r["runs"]) == 4
    assert all(x["simulated"] for x in r["runs"].values()) and r["all_simulated"]
    assert store.path(j, "protocol").exists() and json.loads(store.path(j, "protocol").read_text())["subset"]["task_ids_sha256"] == r["sample"]["task_ids_sha256"]
    oracle = next(x for x in r["leaderboard"] if x["run_id"] == "SIMULATED-oracle")
    assert oracle["overall"] == 1.0                                             # scoring reproduces the answer key exactly
    # a second pass over the same job reuses every stored reply: nothing is requested twice
    ds = E.dataset_by_key(built["id"])
    code = cli.main(["evaluate", "--config", ds["config"], "--root", ds["root"], "--eval-config", str(store.path(j, "eval_config")),
                     "--models", "SIMULATED-oracle", "--subset", str(store.path(j, "subset")), "--protocol", str(store.path(j, "protocol"))])
    assert code == 0
    run = json.loads((store.path(j, "results") / "runs" / "SIMULATED-oracle.json").read_text())
    assert run["counts"]["called"] == 0 and run["counts"]["cached"] == r["sample"]["size"]


def test_evaluation_guards(built):
    from visiprobe.factory import evaluation as E
    with pytest.raises(ValueError, match="confirm|not available"):
        E.create_job({"dataset": built["id"], "split": "test", "size": 5, "models": ["claude-opus-5-5"]})
    with pytest.raises(ValueError, match="not available"):
        E.create_job({"dataset": built["id"], "split": "test", "size": 5, "models": ["gemma-3-4b-it"], "confirm_requests": True})
    if (ROOT / "dataset_v3" / "questions" / "tasks.jsonl").exists():
        with pytest.raises(ValueError, match="split"):
            E.create_job({"dataset": "v3", "split": "test", "size": 5, "models": ["SIMULATED-oracle"]})


def test_failed_requests_are_logged_not_scored(built, monkeypatch, tmp_path):
    from visiprobe.evaluation import providers
    from visiprobe.evaluation.providers.base import ProviderError
    from visiprobe.factory import evaluation as E
    from visiprobe.factory import store
    job = E.create_job({"dataset": built["id"], "split": "test", "size": 6, "models": ["SIMULATED-A"]})
    res = store.path(job, "results")
    real = providers.get_provider

    class Failing:
        simulated = True

        def __init__(self, spec):
            self.inner = real(spec)

        def available(self):
            return None

        def __getattr__(self, k):
            return getattr(self.inner, k)

        def generate(self, *a, **k):
            raise ProviderError("simulated outage", retryable=False)
    from visiprobe.evaluation import runner
    monkeypatch.setattr(runner, "get_provider", lambda spec: Failing(spec))
    from visiprobe.factory import worker
    worker.main([job["id"]])
    j = store.load(job["id"])
    assert j["status"] in ("partial", "failed")
    if j["status"] == "partial":
        assert any("failed request" in p for p in j["result"]["problems"])
        run = json.loads((res / "runs" / "SIMULATED-A.json").read_text())
        assert run["counts"]["errors"] > 0


# ------------------------------------------------------------------------------------------------ export
def test_dataset_and_evaluation_exports_verify_and_hold_no_secrets(built):
    from visiprobe.factory import export as X
    from visiprobe.factory import store
    root = store.path(built, "dataset")
    (root / ".env").write_text("ANTHROPIC_API_KEY=sk-ant-not-a-real-key")
    try:
        info = X.export_dataset(root, built["id"])
    finally:
        (root / ".env").unlink()
    ver = X.verify_zip(Path(info["path"]))
    assert ver["ok"] and ver["tasks"] == built["result"]["accepted_tasks"]
    with zipfile.ZipFile(info["path"]) as z:
        names = z.namelist()
        assert ".env" not in names and not any(n.endswith(".env") for n in names)
        assert b"sk-ant" not in b"".join(z.read(n) for n in names if n.endswith((".json", ".jsonl", ".txt", ".csv", ".md")))
        assert "tasks.csv" in names and "SHA256SUMS" in names


# ------------------------------------------------------------------------------------------------ dashboard
ALL_PAGES = ["Home", "Overview", "Task Factory", "Scene Lab", "Validation", "Evaluate", "Leaderboard", "Model Comparison",
             "Task Explorer", "Reliability", "Failure Analysis", "Answer Order & Integrity", "Independent Audit", "Export",
             "Reproducibility"]


def test_the_page_list_matches_the_navigation():
    import ast
    tree = ast.parse((ROOT / "src/visiprobe/dashboard/app.py").read_text())
    sections = next(n.value for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "SECTIONS")
    names = [t.elts[0].value for lst in sections.values for t in lst.elts]
    assert names == ALL_PAGES


@pytest.mark.parametrize("page", ALL_PAGES)
def test_product_pages_render_real_job_data(built, page, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from visiprobe.factory import store
    monkeypatch.setenv("VISIPROBE_PAGE", page)
    monkeypatch.setenv("VISIPROBE_DATASET", str(store.path(built, "dataset")))
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "src/visiprobe/dashboard/app.py"), default_timeout=240)
    at.run()
    assert not at.exception, [str(e.value)[:300] for e in at.exception]


def test_the_number_of_simultaneous_jobs_is_limited(ws, monkeypatch):
    from visiprobe import factory
    from visiprobe.factory import store
    monkeypatch.setenv("VISIPROBE_MAX_JOBS", "1")
    busy = factory.create_generation_job({"name": "busy", "scenes": 1})
    busy["status"] = "running"
    store.save(busy)
    monkeypatch.setattr(store, "is_locked", lambda jid: jid == busy["id"])       # as if its worker held the lock
    other = factory.create_generation_job({"name": "other", "scenes": 1})
    with pytest.raises(RuntimeError, match="limit is 1"):
        store.start(other["id"])


def test_results_folders_are_labelled_by_their_full_path(monkeypatch):
    """The open-weight results folder is named `results`, like the sample's simulated runs: it must still be labelled real."""
    from streamlit.testing.v1 import AppTest
    if not (ROOT / "experiments/phase4_open_weight/results/metrics/summary.json").exists():
        pytest.skip("open-weight results not present")
    monkeypatch.setenv("VISIPROBE_PAGE", "Home")
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "src/visiprobe/dashboard/app.py"), default_timeout=240)
    at.run()
    labels = at.sidebar.selectbox[1].options
    assert any(l.startswith("Open-weight models · v3 held-out (frozen, real)") for l in labels), labels
    assert sum(l.startswith("Sample dataset · simulated runs") for l in labels) == 1, labels


def test_job_buttons_switch_the_sidebar_dataset_and_results(monkeypatch):
    """`Explore this dataset` and `Open these results` leave a pending choice; the keyed sidebar widgets must follow it,
    whether the job record holds an absolute or a repository-relative path."""
    from streamlit.testing.v1 import AppTest
    demo = sorted((ROOT / "demo/workspace/datasets").glob("gen-*"))
    evals = sorted((ROOT / "demo/workspace/evaluations").glob("eval-*"))
    if not demo or not evals:
        pytest.skip("demo workspace not present")
    monkeypatch.setenv("VISIPROBE_PAGE", "Overview")
    monkeypatch.setenv("VISIPROBE_DEMO_WORKSPACE", str(ROOT / "demo" / "workspace"))   # the module fixture hides the demo
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "src/visiprobe/dashboard/app.py"), default_timeout=240)
    at.run()
    at.session_state["_select_dataset"] = str(demo[0].relative_to(ROOT))
    at.session_state["_select_results"] = str(evals[-1])
    at.run()
    assert not at.exception
    assert Path(at.session_state["dataset_choice"]).resolve() == demo[0].resolve()
    assert Path(at.session_state["results_choice"]).resolve() == evals[-1].resolve()


def test_replies_are_never_joined_to_another_datasets_tasks(built, monkeypatch):
    """Task ids repeat across datasets: with results made on another dataset, the task-level pages must refuse to join
    replies to this dataset's tasks instead of showing a reply to a different question with the same id."""
    from streamlit.testing.v1 import AppTest
    from visiprobe.factory import store
    if not (ROOT / "results_real" / "predictions").exists():
        pytest.skip("real results not present")
    monkeypatch.setenv("VISIPROBE_DATASET", str(store.path(built, "dataset")))
    monkeypatch.setenv("VISIPROBE_RESULTS", "results_real")
    monkeypatch.chdir(ROOT)
    for page in ("Task Explorer", "Reliability"):
        monkeypatch.setenv("VISIPROBE_PAGE", page)
        at = AppTest.from_file(str(ROOT / "src/visiprobe/dashboard/app.py"), default_timeout=240)
        at.session_state["_select_results"] = "results_real"     # the dataset may have its own results by now
        at.run()
        assert not at.exception
        assert Path(at.session_state["results_choice"]) == Path("results_real")
        assert any("made on another dataset" in i.value for i in at.info), page


def test_a_refused_evaluation_reports_the_providers_own_error(tmp_path):
    """A failed provider check (for example a rejected key) must reach the job's error, not just 'see the log'."""
    from visiprobe.factory.evaluation import _failed_checks
    (tmp_path / "provider_checks.json").write_text(json.dumps({"checks": {"claude-opus-5-5": {"steps": {
        "credentials": {"ok": True, "detail": "present"},
        "model_identifier": {"ok": False, "detail": "AuthenticationError: Error code: 401 - invalid x-api-key"}}}}}))
    why = _failed_checks(tmp_path)
    assert "model_identifier" in why and "401" in why and "present" not in why
    assert _failed_checks(tmp_path / "missing") == ""


def test_the_claude_family_is_offered_with_its_own_price_and_never_a_guessed_one():
    """Each hosted model's estimate uses its own list price; a model without a known price gets no estimate."""
    from visiprobe.factory import evaluation as E
    reg = {m["name"]: m for m in E.registry()}
    assert len(reg) == len(E.registry())                                           # no model listed twice
    for name in ("claude-opus-5-5", "claude-fable-5-2", "claude-sonnet-5-5", "claude-haiku-5-5"):
        assert reg[name]["provider"] == "anthropic" and reg[name]["simulated"] is False
        assert reg[name]["params"]["refusal_fallback"] is False and reg[name]["params"]["effort"] == "medium"
    opus, fable = E.cost_estimate(reg["claude-opus-5-5"], 300, True), E.cost_estimate(reg["claude-fable-5-2"], 300, True)
    assert fable == pytest.approx(2 * opus, rel=0.01)
    assert 0 < E.cost_estimate(reg["claude-haiku-5-5"], 300, True) < 1
    assert E.cost_estimate({"provider": "anthropic", "name": "some-unpriced-model"}, 300, True) is None
