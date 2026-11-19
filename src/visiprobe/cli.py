"""Command line entry point: `visiprobe <command>` or `python -m visiprobe.cli <command>`."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import config_hash, dataset_root, load_config


def _cfg(args) -> Dict[str, Any]:
    over: Dict[str, Any] = {}
    if getattr(args, "root", None):
        over.setdefault("dataset", {})["root"] = args.root
    if getattr(args, "backend", None):
        over.setdefault("render", {})["backend"] = args.backend
    return load_config(getattr(args, "config", None), over)


def cmd_generate(args) -> int:
    from .dataset import finalize_dataset
    from .pipeline import generate_dataset
    cfg = _cfg(args)
    n = args.count if args.count is not None else cfg["dataset"]["num_base_scenes"]
    print(f"Generating base scenes {args.start}..{args.start + n - 1} into {dataset_root(cfg)}/ "
          f"(config {config_hash(cfg)}, workers {args.workers}, renderer {cfg['render']['backend']})")
    mans = generate_dataset(cfg, args.start, n, args.workers)
    bad = [m for m in mans if m.get("status") != "ok"]
    for m in bad:
        print(f"  ! {m['base_scene_id']}: {m.get('status')} {m.get('error') or m.get('rejected_attempts')}")
    if not args.no_finalize:
        rep = finalize_dataset(cfg)
        q = rep["questions"]
        print(f"Dataset: {rep['scenes']['base_scenes_generated']} base scenes, {rep['scenes']['rendered_views']} images, "
              f"{q['final_benchmark_tasks']} tasks ({q['candidates_generated']} candidates, "
              f"{q['validation_success_rate']:.1%} passed validation)")
        print(f"Validation report: {dataset_root(cfg) / 'VALIDATION_REPORT.md'}")
    return 1 if bad else 0


def cmd_finalize(args) -> int:
    from .dataset import finalize_dataset
    cfg = _cfg(args)
    rep = finalize_dataset(cfg)
    print(json.dumps({"scenes": rep["scenes"]["base_scenes_generated"], "images": rep["scenes"]["rendered_views"],
                      "tasks": rep["questions"]["final_benchmark_tasks"],
                      "rejection_reasons": rep["questions"]["rejection_reasons"]}, indent=1))
    return 0


def cmd_validate(args) -> int:
    from .dataset import revalidate
    cfg = _cfg(args)
    t0 = time.time()
    res = revalidate(cfg, args.limit)
    print(json.dumps(res, indent=1))
    print(f"Re-validated from disk in {time.time() - t0:.0f}s: {res['reproduced']}/{res['tasks_rechecked']} verdicts reproduced")
    return 0 if res["not_reproduced"] == 0 else 1


def cmd_selftest(args) -> int:
    from .pipeline import write_json
    from .validation.selftest import run_selftest, selftest_markdown
    cfg = _cfg(args)
    t0 = time.time()
    res = run_selftest(cfg, args.scenes)
    md = selftest_markdown(res)
    root = dataset_root(cfg)
    root.mkdir(parents=True, exist_ok=True)
    write_json(root / "validator_selftest.json", res)
    (root / "VALIDATOR_SELFTEST.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"({time.time() - t0:.0f}s) written to {root / 'VALIDATOR_SELFTEST.md'}")
    missed = [k for k, f in res["faults"].items() if f["injected"] and f["detected"] < f["injected"]]
    return 0 if not missed and not res["control"]["rejected"] else 2


def _load_eval(args):
    from .evaluation.runner import load_eval_config
    ecfg = load_eval_config(args.eval_config)
    if getattr(args, "results", None):
        ecfg["results_root"] = args.results
    return ecfg


def cmd_evaluate(args) -> int:
    from .dataset import load_tasks
    from .evaluation.metrics import summarize
    from .evaluation.runner import model_specs, run_model, stratified_sample
    cfg, ecfg = _cfg(args), _load_eval(args)
    root = dataset_root(cfg)
    split = args.split or ecfg.get("split", "test")
    tasks = load_tasks(root, split)
    if not tasks:
        print(f"No tasks found for split '{split}' in {root}. Run `visiprobe generate` first.")
        return 1
    max_tasks = args.max_tasks if args.max_tasks is not None else ecfg.get("max_tasks")
    tasks = stratified_sample(tasks, max_tasks, int(ecfg.get("sample_seed", 7)))
    only = args.models.split(",") if args.models else None
    specs = model_specs(ecfg, only)
    if not specs:
        print("No models selected. Enable some in the eval config or pass --models name1,name2.")
        return 1
    card = json.loads((root / "dataset_card.json").read_text()) if (root / "dataset_card.json").exists() else {}
    info = {"root": str(root), "config_hash": card.get("config_hash"), "dataset_version": card.get("dataset_version")}
    print(f"Evaluating {len(specs)} model(s) on {len(tasks)} tasks (split {split}){' [BLIND control]' if args.blind else ''}")
    for spec in specs:
        man = run_model(spec, tasks, root, ecfg, blind=args.blind, dataset_info=info)
        if man["status"] == "skipped":
            print(f"  - {spec.name}: SKIPPED ({man['reason']})")
        else:
            flag = " [SIMULATED]" if man["simulated"] else ""
            print(f"  - {spec.name}{flag}: done, {man['counts']['called']} calls, {man['counts']['cached']} cached, "
                  f"{man['counts']['errors']} errors")
    summarize(Path(ecfg["results_root"]), ecfg)
    return 0


def cmd_metrics(args) -> int:
    from .evaluation.metrics import summarize
    ecfg = _load_eval(args)
    res = summarize(Path(ecfg["results_root"]), ecfg)
    s = res["summary"]
    if s["warning"]:
        print("WARNING: " + s["warning"])
    cols = ["run_id", "overall", "answer_accuracy", "reasoning_accuracy", "recognition_control", "abstention_recall",
            "hallucination_rate", "ece"]
    print("  ".join(f"{c:<22}" if c == "run_id" else f"{c:>19}" for c in cols))
    for r in s["leaderboard"]:
        print("  ".join(f"{str(r[c]):<22}" if c == "run_id" else f"{('-' if r[c] is None else format(r[c], '.3f')):>19}" for c in cols))
    return 0


def cmd_report(args) -> int:
    from .evaluation.figures import make_figures
    from .evaluation.report import write_report
    cfg, ecfg = _cfg(args), _load_eval(args)
    figs = make_figures(dataset_root(cfg), Path(ecfg["results_root"]))
    path = write_report(cfg, ecfg, figs)
    print(f"Wrote {path} and {len(figs)} figures")
    return 0


def cmd_demo(args) -> int:
    from .demo import run_demo
    from .evaluation.runner import model_specs
    cfg = _cfg(args)
    model = None
    if args.model:
        ecfg = _load_eval(args)
        found = model_specs(ecfg, [args.model])
        if not found:
            print(f"Model '{args.model}' is not defined in the eval config.")
            return 1
        model = found[0]
    run_demo(args.index, cfg, model, args.out, args.view)
    return 0


def cmd_smoke(args) -> int:
    """Tiny end-to-end run in a temporary directory: generate, validate, evaluate (simulated), metrics, report."""
    from .dataset import finalize_dataset, load_tasks, revalidate
    from .evaluation.figures import make_figures
    from .evaluation.metrics import summarize
    from .evaluation.report import write_report
    from .evaluation.runner import EVAL_DEFAULTS, run_model
    from .evaluation.providers import ModelSpec
    from .pipeline import generate_dataset
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="visiprobe_smoke_") as tmp:
        cfg = load_config(None, {"dataset": {"root": os.path.join(tmp, "dataset"), "num_base_scenes": args.scenes},
                                 "render": {"width": 640, "height": 480, "supersample": 1, "shadow_res": 512,
                                            "label_font_size": 13, "min_label_pixels": 60},
                                 "validation": {"min_visible_pixels": 110}})
        mans = generate_dataset(cfg, 0, args.scenes, 1)
        assert all(m["status"] == "ok" for m in mans), [m for m in mans if m["status"] != "ok"]
        rep = finalize_dataset(cfg)
        tasks = load_tasks(cfg["dataset"]["root"], "all")
        assert tasks, "no tasks survived validation"
        rv = revalidate(cfg)
        assert rv["not_reproduced"] == 0, rv
        ecfg = json.loads(json.dumps(EVAL_DEFAULTS))
        ecfg["results_root"] = os.path.join(tmp, "results")
        ecfg["bootstrap_samples"] = 200
        for name, profile in (("SIMULATED-oracle", "oracle"), ("SIMULATED-random", "random")):
            run_model(ModelSpec(name=name, provider="mock", model=f"simulated/{profile}", params={"profile": profile}),
                      tasks, dataset_root(cfg), ecfg, progress=lambda *_: None)
        res = summarize(Path(ecfg["results_root"]), ecfg)
        board = {r["run_id"]: r for r in res["summary"]["leaderboard"]}
        assert board["SIMULATED-oracle"]["overall"] == 1.0, board["SIMULATED-oracle"]
        assert board["SIMULATED-random"]["overall"] < 0.9
        figs = make_figures(dataset_root(cfg), Path(ecfg["results_root"]))
        report = write_report(cfg, ecfg, figs)
        assert Path(report).exists()
        print(f"SMOKE TEST PASSED in {time.time() - t0:.0f}s: {rep['scenes']['base_scenes_generated']} scenes, "
              f"{rep['scenes']['rendered_views']} images, {len(tasks)} tasks, {rv['reproduced']} verdicts reproduced from disk, "
              f"simulated oracle 100%, simulated random {board['SIMULATED-random']['overall']:.0%}, "
              f"{len(figs)} figures, report written")
    return 0


def cmd_dashboard(args) -> int:
    app = Path(__file__).parent / "dashboard" / "app.py"
    env = dict(os.environ)
    cfg = _cfg(args)
    env["VISIPROBE_DATASET"] = str(Path(dataset_root(cfg)).resolve())
    env["VISIPROBE_RESULTS"] = str(Path(args.results or "results").resolve())
    if args.config:
        env["VISIPROBE_CONFIG"] = str(Path(args.config).resolve())
    cmd = [sys.executable, "-m", "streamlit", "run", str(app), "--server.port", str(args.port),
           "--server.headless", "true", "--browser.gatherUsageStats", "false"]
    print(" ".join(cmd))
    return subprocess.call(cmd, env=env)


def cmd_all(args) -> int:
    for fn in (cmd_generate, cmd_evaluate, cmd_report):
        rc = fn(args)
        if rc:
            return rc
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="visiprobe", description="VisiProbe synthetic visual reasoning benchmark")
    sub = ap.add_subparsers(dest="command", required=True)

    def common(p, eval_too=False):
        p.add_argument("--config", help="dataset YAML config (defaults are built in)")
        p.add_argument("--root", help="dataset directory (overrides the config)")
        if eval_too:
            p.add_argument("--eval-config", default=None, help="evaluation YAML config")
            p.add_argument("--results", default=None, help="results directory (overrides the eval config)")

    p = sub.add_parser("generate", help="generate scenes, images, ground truth, questions and the validation report")
    common(p)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--count", type=int, default=None, help="number of base scenes (default: config value)")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--backend", choices=["numpy", "blender", "auto"], default=None)
    p.add_argument("--no-finalize", action="store_true", help="skip merging (use when generating in several batches)")
    p.set_defaults(fn=cmd_generate)

    p = sub.add_parser("finalize", help="merge per-scene outputs into tasks.jsonl, splits and the validation report")
    common(p); p.set_defaults(fn=cmd_finalize)

    p = sub.add_parser("validate", help="re-run every validation check on the stored dataset")
    common(p); p.add_argument("--limit", type=int, default=None, help="number of views to re-check"); p.set_defaults(fn=cmd_validate)

    p = sub.add_parser("selftest", help="fault injection: check that the validator catches deliberately broken data")
    common(p); p.add_argument("--scenes", type=int, default=3); p.set_defaults(fn=cmd_selftest)

    p = sub.add_parser("evaluate", help="run the models of an eval config on the benchmark")
    common(p, True)
    p.add_argument("--models", help="comma-separated model names from the eval config (default: all enabled)")
    p.add_argument("--split", choices=["test", "dev", "all"], default=None)
    p.add_argument("--max-tasks", type=int, default=None, help="stratified subset size")
    p.add_argument("--blind", action="store_true", help="language-prior control: withhold the image")
    p.set_defaults(fn=cmd_evaluate)

    p = sub.add_parser("metrics", help="recompute metrics from stored predictions")
    common(p, True); p.set_defaults(fn=cmd_metrics)

    p = sub.add_parser("report", help="write figures and the research report")
    common(p, True); p.set_defaults(fn=cmd_report)

    p = sub.add_parser("demo", help="single-scene walk-through of the whole workflow")
    common(p, True)
    p.add_argument("--index", type=int, default=0, help="base scene index (seed = base_seed + index)")
    p.add_argument("--view", default="v0")
    p.add_argument("--model", default=None, help="model name from the eval config (default: simulated oracle)")
    p.add_argument("--out", default="results/demo")
    p.set_defaults(fn=cmd_demo)

    p = sub.add_parser("smoke", help="fast self-check of the whole pipeline in a temporary directory")
    p.add_argument("--scenes", type=int, default=2); p.set_defaults(fn=cmd_smoke)

    p = sub.add_parser("dashboard", help="launch the Streamlit dashboard")
    common(p); p.add_argument("--results", default=None); p.add_argument("--port", type=int, default=8501)
    p.set_defaults(fn=cmd_dashboard)

    p = sub.add_parser("all", help="generate + evaluate + report in one go")
    common(p, True)
    p.add_argument("--start", type=int, default=0); p.add_argument("--count", type=int, default=None)
    p.add_argument("--workers", type=int, default=1); p.add_argument("--backend", default=None)
    p.add_argument("--no-finalize", action="store_true"); p.add_argument("--models"); p.add_argument("--split", default=None)
    p.add_argument("--max-tasks", type=int, default=None); p.add_argument("--blind", action="store_true")
    p.set_defaults(fn=cmd_all)

    args = ap.parse_args(argv)
    return int(args.fn(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
