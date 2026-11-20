"""Small end-to-end test: generate -> finalize -> re-validate -> evaluate -> metrics -> figures -> report."""
import hashlib
import json
from pathlib import Path

import pytest

from visiprobe.config import config_hash, load_config
from visiprobe.dataset import finalize_dataset, load_tasks, revalidate
from visiprobe.evaluation.figures import make_figures
from visiprobe.evaluation.metrics import summarize
from visiprobe.evaluation.providers import ModelSpec
from visiprobe.evaluation.report import write_report
from visiprobe.evaluation.runner import EVAL_DEFAULTS, run_model
from visiprobe.pipeline import generate_dataset, load_view

from conftest import LOW_RES

pytestmark = pytest.mark.slow


def _cfg(root):
    return load_config(None, {**LOW_RES, "dataset": {"root": str(root), "num_base_scenes": 2}})


def _digest(root: Path):
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix in (".png", ".jsonl") and "by_scene" not in p.parts:
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    root = tmp_path_factory.mktemp("e2e") / "dataset"
    cfg = _cfg(root)
    mans = generate_dataset(cfg, 0, 2, 1, progress=lambda *_: None)
    report = finalize_dataset(cfg)
    return cfg, root, mans, report


def test_dataset_layout_and_records(dataset):
    cfg, root, mans, report = dataset
    assert [m["status"] for m in mans] == ["ok", "ok"]
    for name in ("questions/tasks.jsonl", "questions/rejected.jsonl", "splits/dev.json", "splits/test.json",
                 "validation_report.json", "VALIDATION_REPORT.md", "dataset_card.json"):
        assert (root / name).exists(), name
    tasks = load_tasks(root, "all")
    assert len(tasks) >= 30
    raw = [json.loads(line) for line in (root / "questions" / "tasks.jsonl").read_text().splitlines() if line.strip()]
    assert len({t["source_id"] for t in raw}) == len(raw) == len(tasks)          # no duplicate tasks on disk
    assert len({(t["image_path"], t["question"]) for t in raw}) == len(raw)
    required = {"task_id", "scene_id", "image_path", "category", "difficulty", "question", "reference_answer",
                "acceptable_answers", "verification_method", "evidence", "validation_status"}
    for t in tasks:
        assert required <= set(t) and t["validation_status"] == "passed"
        assert not Path(t["image_path"]).is_absolute() and (root / t["image_path"]).exists()     # portable paths
    assert report["questions"]["final_benchmark_tasks"] == len(tasks)
    assert report["questions"]["rejected"] > 0 and report["questions"]["rejection_reasons"]
    assert report["scenes"]["rendered_views"] == sum(len(m["scene_ids"]) for m in mans)
    assert report["config_hash"] == config_hash(cfg)


def test_scene_level_split_never_separates_variants(dataset):
    cfg, root, _, _ = dataset
    tasks = load_tasks(root, "all")
    by_scene = {}
    for t in tasks:
        by_scene.setdefault(t["base_scene_id"], set()).add(t["split"])
    assert all(len(s) == 1 for s in by_scene.values())
    listed = set(json.loads((root / "splits" / "test.json").read_text())["task_ids"]) | \
        set(json.loads((root / "splits" / "dev.json").read_text())["task_ids"])
    assert listed == {t["task_id"] for t in tasks}


def test_stored_views_reload(dataset):
    cfg, root, mans, _ = dataset
    scene, ann, mask, depth = load_view(root, "s0000", mans[0]["scene_ids"][0])
    assert mask.shape == depth.shape == (cfg["render"]["height"], cfg["render"]["width"])
    assert {o.uid for o in scene.objects} == {o["uid"] for o in ann["objects"]}
    for o in ann["objects"]:
        assert int((mask == o["instance_id"]).sum()) == o["pixels_visible"]


def test_revalidation_from_disk_reproduces_every_verdict(dataset):
    cfg, _, _, _ = dataset
    res = revalidate(cfg)
    assert res["tasks_rechecked"] >= 30 and res["not_reproduced"] == 0, res["differences"]


def test_generation_resumes_instead_of_regenerating(dataset):
    cfg, root, _, _ = dataset
    before = (root / "images" / "s0000_v0.png").stat().st_mtime_ns
    again = generate_dataset(cfg, 0, 2, 1, progress=lambda *_: None)
    assert all(m.get("resumed") for m in again)
    assert (root / "images" / "s0000_v0.png").stat().st_mtime_ns == before


def test_independent_runs_are_bit_identical(dataset, tmp_path):
    cfg, root, _, _ = dataset
    cfg2 = _cfg(tmp_path / "dataset")
    generate_dataset(cfg2, 0, 2, 1, progress=lambda *_: None)
    finalize_dataset(cfg2)
    a, b = _digest(root), _digest(tmp_path / "dataset")
    assert a and a == b                     # same images, masks, depth maps and task files, byte for byte


def test_evaluation_metrics_figures_report(dataset, tmp_path):
    cfg, root, _, _ = dataset
    tasks = load_tasks(root, "all")
    ecfg = json.loads(json.dumps(EVAL_DEFAULTS))
    ecfg.update({"results_root": str(tmp_path / "results"), "bootstrap_samples": 100})
    for name, profile in (("SIMULATED-oracle", "oracle"), ("SIMULATED-first", "first_option")):
        run_model(ModelSpec(name, "mock", f"simulated/{profile}", {"profile": profile}), tasks, root, ecfg, progress=lambda *_: None)
    out = summarize(Path(ecfg["results_root"]), ecfg)
    board = {r["run_id"]: r for r in out["summary"]["leaderboard"]}
    assert board["SIMULATED-oracle"]["overall"] == 1.0
    assert board["SIMULATED-first"]["overall"] < 0.75                 # a position prior must not solve the benchmark
    assert board["SIMULATED-first"]["hallucination_rate"] in (1.0, None)
    assert out["summary"]["all_simulated"] and out["summary"]["warning"]
    figs = make_figures(root, Path(ecfg["results_root"]))
    assert Path(figs["capability"]).exists() and Path(figs["calibration"]).exists()
    report = Path(write_report(cfg, ecfg, figs)).read_text()
    assert "SIMULATED OUTPUTS ONLY" in report and "There are no findings to report" in report
    for heading in ("1. Problem motivation", "5. Ground-truth establishment", "6. Independent validation", "11. Limitations"):
        assert heading in report
