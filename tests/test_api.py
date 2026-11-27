"""The JSON API returns the stored numbers unchanged, refuses paths outside the allowed folders, keeps the safeguards of
the Task Factory (real requests need confirmation; replies are never matched across datasets) and returns no secret."""
import json
import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def api():
    import uvicorn
    from visiprobe.api import create_app
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/api"
    server.should_exit = True
    t.join(timeout=5)


def get(base, path):
    try:
        with urllib.request.urlopen(base + path, timeout=60) as r:
            body = r.read()
            return r.status, (json.loads(body) if r.headers.get_content_type() == "application/json" else body)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def post(base, path, payload):
    req = urllib.request.Request(base + path, data=json.dumps(payload).encode(), headers={"content-type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def test_health_and_catalog(api):
    code, h = get(api, "/health")
    assert code == 200 and h["ok"] and h["cwd_is_repo"]
    code, ds = get(api, "/datasets")
    assert code == 200 and {"sample"} <= {d["id"] for d in ds}
    code, rs = get(api, "/results")
    assert code == 200
    ow = next((r for r in rs if r["id"] == "open_weight"), None)
    if ow:                                                   # the open-weight folder is real, never labelled simulated
        assert ow["has_real"] and not ow["has_simulated"] and "simulated" not in ow["label"]


def test_dataset_numbers_are_the_stored_ones(api):
    code, s = get(api, "/datasets/sample")
    assert code == 200
    lines = (ROOT / "dataset" / "questions" / "tasks.jsonl").read_text().splitlines()
    assert s["counts"]["tasks"] == len(lines)
    card = json.loads((ROOT / "dataset" / "dataset_card.json").read_text())
    assert s["card"] == card
    first = json.loads(lines[0])
    code, t = get(api, f"/datasets/sample/tasks/{first['task_id']}")
    assert code == 200 and t["task"] == first
    assert t["view"]["camera"]["fov_y_deg"] > 0 and t["view"]["objects"]


def test_results_and_metrics_are_the_stored_ones(api):
    code, r = get(api, "/results/results")
    assert code == 200
    summary = json.loads((ROOT / "results" / "metrics" / "summary.json").read_text())
    assert r["summary"]["leaderboard"] == summary["leaderboard"]


def test_replies_are_never_matched_across_datasets(api):
    if not (ROOT / "results_real" / "predictions").exists():
        pytest.skip("real results not present")
    code, d = get(api, "/results/results_real/replies/task_00003?dataset=sample")
    assert code == 200 and d["matched"] is False and d["replies"] == []
    code, rel = get(api, "/reliability?dataset=sample&results=results_real")
    assert code == 200 and rel["matched"] is False and "unobservable" not in rel


@pytest.mark.parametrize("path", ["../../.ssh/id_rsa", ".env", "/etc/hosts", "src/visiprobe/api/app.py", "dataset/../.env",
                                  "dataset/questions/tasks.jsonl"])
def test_files_outside_the_allowed_folders_are_refused(api, path):
    code, _ = get(api, "/image?path=" + urllib.request.quote(path))
    assert code == 404


def test_images_and_renders_are_served(api):
    img = sorted((ROOT / "dataset" / "images").glob("*.png"))[0]
    code, body = get(api, "/image?path=" + str(img.relative_to(ROOT)))
    assert code == 200 and body[:8] == b"\x89PNG\r\n\x1a\n"
    mask = sorted((ROOT / "dataset" / "annotations").glob("s*/*_mask.png"))[0]
    code, body = get(api, f"/render?kind=mask&path={mask.relative_to(ROOT)}")
    assert code == 200 and body[:4] == b"\x89PNG"


def test_factory_plan_validates_and_never_clamps(api):
    code, p = post(api, "/factory/plan", {"scenes": 2})
    assert code == 200 and p["ok"] and p["plan"]["images_expected"] > 0
    code, p = post(api, "/factory/plan", {"scenes": 10 ** 6})
    assert code == 200 and not p["ok"] and p["problems"]


def test_real_model_requests_need_confirmation(api):
    code, d = post(api, "/jobs/evaluation", {"dataset": "sample", "split": "test", "size": 2, "models": ["claude-opus-5-5"]})
    assert code == 400 and ("confirm" in d["error"] or "not available" in d["error"])


def test_no_credential_is_ever_returned(api):
    for path in ("/models", "/overview", "/health", "/jobs"):
        code, d = get(api, path)
        text = json.dumps(d)
        assert code == 200 and "sk-ant-" not in text and "ANTHROPIC_API_KEY=" not in text and "hf_" not in text.replace("hf_local", "")


def test_unknown_things_are_404(api):
    assert get(api, "/datasets/nope")[0] == 404
    assert get(api, "/datasets/sample/tasks/task_99999999")[0] == 404
    assert get(api, "/results/nope")[0] == 404
    assert get(api, "/reports/nope")[0] == 404
    assert get(api, "/jobs/not-a-job")[0] == 400
    assert get(api, "/nope")[0] == 404


def test_the_built_frontend_is_served_with_client_side_routes(api):
    if not (ROOT / "web" / "dist" / "index.html").exists():
        pytest.skip("frontend not built")
    base = api[: -len("/api")]
    for path in ("/", "/validation", "/some/deep/link"):
        with urllib.request.urlopen(base + path, timeout=30) as r:
            assert r.status == 200 and r.headers.get_content_type() == "text/html" and b'<div id="root">' in r.read()
    with urllib.request.urlopen(base + "/assets/models/cardboard_box_01.glb", timeout=30) as r:
        assert r.read(4) == b"glTF"


def test_reports_with_infinite_values_are_sent_as_labelled_strings(api):
    from visiprobe.api.app import _finite
    assert _finite({"ci": [1.5, float("inf")], "x": float("nan"), "y": [-float("inf")]}) == {"ci": [1.5, "Infinity"], "x": "NaN", "y": ["-Infinity"]}
    code, d = get(api, "/reports/statistics")
    assert code == 200 and ("data" in d)


def test_written_reports_are_listed_and_only_registered_files_are_served(api):
    code, docs = get(api, "/documents")
    assert code == 200 and any(d["id"] == "final" for d in docs)
    for d in docs:
        assert d["path"].endswith(".md") and not d["path"].startswith("/")
    present = next(d for d in docs if d["present"])
    code, doc = get(api, f"/documents/{present['id']}")
    assert code == 200 and doc["markdown"] == (ROOT / present["path"]).read_text(encoding="utf-8")
    assert get(api, "/documents/..%2F.env")[0] == 404 and get(api, "/documents/README")[0] == 404


def test_passage_errors_are_split_by_direction_from_stored_replies(api):
    """The Reliability view keeps the unsafe error (too narrow, called passable) apart from the costly one."""
    from visiprobe.analysis_views import passage_error_direction
    tasks = {"a": {"template": "robot_passage", "expected_behavior": "answer", "reference_answer": "no"},
             "b": {"template": "passage_numeric", "expected_behavior": "answer", "reference_answer": "yes"},
             "c": {"template": "robot_passage", "expected_behavior": "abstain", "reference_answer": "cannot be determined"},
             "d": {"template": "left_of", "expected_behavior": "answer", "reference_answer": "yes"},
             "e": {"template": "robot_passage", "expected_behavior": "answer", "reference_answer": "no"}}
    preds = {"m": [{"task_id": "a", "answer": "yes", "abstain": False}, {"task_id": "b", "answer": "no", "abstain": False},
                   {"task_id": "c", "answer": "yes", "abstain": False}, {"task_id": "d", "answer": "no", "abstain": False},
                   {"task_id": "e", "answer": None, "abstain": True}]}
    (row,) = passage_error_direction(preds, tasks, {})
    assert (row["too_narrow"], row["too_narrow_called_passable"], row["too_narrow_no_answer"]) == (2, 1, 1)
    assert (row["passable"], row["passable_called_too_narrow"], row["passable_called_passable"]) == (1, 1, 0)
    assert passage_error_direction({"m": [{"task_id": "d", "answer": "no"}]}, tasks, {}) == []
    if not ((ROOT / "results_real" / "predictions").exists() and (ROOT / "dataset_v3").exists()):
        pytest.skip("v3 or its real results not present")
    code, rel = get(api, "/reliability?dataset=v3&results=results_real")
    assert code == 200 and rel["matched"] is True
    claude = next(r for r in rel["passage_error_direction"] if r["run"] == "claude-opus-5-5")
    # recounted here from the stored predictions, independently of the view
    tk = {json.loads(line)["task_id"]: json.loads(line) for line in (ROOT / "dataset_v3/questions/tasks.jsonl").read_text().splitlines()}
    rows = [json.loads(line) for line in (ROOT / "results_real/predictions/claude-opus-5-5.jsonl").read_text().splitlines()]
    narrow = [x for x in rows if tk[x["task_id"]]["template"] in ("robot_passage", "passage_numeric")
              and tk[x["task_id"]]["expected_behavior"] == "answer" and tk[x["task_id"]]["reference_answer"] == "no"]
    assert claude["too_narrow"] == len(narrow) and claude["too_narrow_called_passable"] == sum(x["answer"] == "yes" for x in narrow)


def test_the_application_page_is_listed_and_unrun_experiments_list_no_result_report(api):
    code, docs = get(api, "/documents")
    ids = {d["id"]: d for d in docs}
    assert ids["application"]["present"] and ids["frontier-design"]["present"]
    for rid in ("frontier-report", "frontier-cross-model"):          # listed only once the Phase 7 run has produced them
        assert (rid in ids) == (ROOT / next(p for i, _, _, p, _ in __import__("visiprobe.api.data", fromlist=["DOCUMENTS"]).DOCUMENTS if i == rid)).is_file()


def test_the_newest_cross_model_comparison_is_the_one_shown(tmp_path, monkeypatch):
    from visiprobe.api import data as D
    assert D.report_path("statistics") == D.REPORTS["statistics"]
    monkeypatch.setattr(D, "REPO", tmp_path)
    assert D.report_path("cross_model") == D.REPORTS["cross_model"]                       # Phase 7 not run: the Phase 4 comparison
    (tmp_path / D.PHASE7_COMPARISON).mkdir(parents=True)
    (tmp_path / D.PHASE7_COMPARISON / "cross_model.json").write_text("{}")
    assert [D.report_path(k).startswith(D.PHASE7_COMPARISON) for k in D.COMPARISON_REPORTS] == [True, True, True]
    assert D.report_path("quantization_clearance") == D.REPORTS["quantization_clearance"]
