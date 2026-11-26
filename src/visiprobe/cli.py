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


def load_dotenv(path: str = ".env") -> List[str]:
    """Read KEY=VALUE lines from a local .env file into the environment (existing variables win).

    Returns the names that were set. Values are never printed or written anywhere.
    """
    names: List[str] = []
    p = Path(path)
    if not p.exists():
        return names
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip().removeprefix("export ").strip(), value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value
            names.append(key)
    return names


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
    from .evaluation import protocol as proto
    from .evaluation.metrics import summarize
    from .evaluation.provider_check import has_passing_check
    from .evaluation.providers import get_provider
    from .evaluation.runner import model_specs, run_model, stratified_sample
    from .evaluation.subsets import load_subset
    cfg, ecfg = _cfg(args), _load_eval(args)
    root = dataset_root(cfg)
    only = args.models.split(",") if args.models else None
    specs = model_specs(ecfg, only)
    if not specs:
        print("No models selected. Enable some in the eval config or pass --models name1,name2.")
        return 1
    subset = None
    if args.subset:
        tasks, subset = load_subset(Path(args.subset), root, load_tasks(root, "all"))
        subset["file"] = args.subset
        split = subset["split"]
    else:
        split = args.split or ecfg.get("split", "test")
        tasks = load_tasks(root, split)
        if not tasks:
            print(f"No tasks found for split '{split}' in {root}. Run `visiprobe generate` first.")
            return 1
        max_tasks = args.max_tasks if args.max_tasks is not None else ecfg.get("max_tasks")
        tasks = stratified_sample(tasks, max_tasks, int(ecfg.get("sample_seed", 7)))

    real = [s for s in specs if not get_provider(s).simulated]
    touches_test = any(t["split"] == "test" for t in tasks)
    if real and getattr(args, "check_first", False):
        # the same check `check-providers` runs, in this process: a locally loaded model is then loaded only once
        from .evaluation.provider_check import check_providers
        checked = check_providers([s for s in real if get_provider(s).available() is None], ecfg)
        for name in [s.name for s in real]:
            rec = checked["checks"].get(name)
            if rec is None:
                continue
            failed = [k for k, v in rec["steps"].items() if not v.get("ok")]
            print(f"provider check {name}: {'PASSED' if rec['passed'] else 'NOT PASSED at ' + ', '.join(failed)}")
            took = (rec["steps"].get("request") or {}).get("latency_s")
            limit = getattr(args, "max_check_seconds", None)
            if rec["passed"] and limit and took and took > limit:
                print(f"REFUSED {name}: the one-request check took {took:.0f} s, over the {limit:.0f} s limit. A run at this speed is "
                      f"impractical; check for CPU fallback or an unsupported precision.")
                return 3
    # ---- guards for real providers: smoke test first, and held-out tasks only under a frozen protocol
    if real and not args.allow_unchecked:
        blocked = [(s.name, why) for s in real if get_provider(s).available() is None
                   for why in [has_passing_check(s, Path(ecfg["results_root"]))] if why]
        if blocked:
            for name, why in blocked:
                print(f"REFUSED {name}: {why}")
            print("Run `visiprobe check-providers` with the same eval config first (one small request per model).")
            return 2
    if real and touches_test:
        if not args.protocol:
            print("REFUSED: held-out (test split) tasks can only be sent to a real model under a frozen protocol.\n"
                  "Freeze one with `visiprobe freeze-protocol` and pass it with --protocol. Use the dev split for debugging.")
            return 2
        problems = proto.verify(Path(args.protocol), root, ecfg, specs, subset)
        if problems:
            print("REFUSED: the configuration differs from the frozen protocol:")
            for line in problems:
                print("  - " + line)
            return 2
    card = json.loads((root / "dataset_card.json").read_text()) if (root / "dataset_card.json").exists() else {}
    info = {"root": str(root), "config_hash": card.get("config_hash"), "dataset_version": card.get("dataset_version"),
            "protocol": args.protocol}
    label = f"subset '{subset['name']}'" if subset else f"split {split}"
    conditions = [args.blind] + ([True] if getattr(args, "also_blind", False) and not args.blind else [])
    print(f"Evaluating {len(specs)} model(s) on {len(tasks)} tasks ({label})"
          + (" [BLIND control]" if args.blind else " [with image, then BLIND control]" if len(conditions) == 2 else ""))
    for spec in specs:
        for blind in conditions:                       # both conditions of one model before the next model is loaded
            man = run_model(spec, tasks, root, ecfg, blind=blind, dataset_info=info, subset=subset)
            tag = " (image withheld)" if blind else ""
            if man["status"] == "skipped":
                print(f"  - {spec.name}{tag}: NOT RUN ({man['reason']})")
            else:
                flag = " [SIMULATED]" if man["simulated"] else ""
                print(f"  - {spec.name}{tag}{flag}: {man['status']}, {man['counts']['called']} calls, {man['counts']['cached']} cached, "
                      f"{man['n_failed']} failed {man['failures'] or ''}")
    summarize(Path(ecfg["results_root"]), ecfg)
    return 0


def cmd_check_providers(args) -> int:
    from .evaluation.provider_check import check_providers
    from .evaluation.runner import model_specs
    ecfg = _load_eval(args)
    specs = model_specs(ecfg, args.models.split(",") if args.models else None)
    if not specs:
        print("No models selected.")
        return 1
    res = check_providers(specs, ecfg)
    ok_all = True
    for spec in specs:
        rec = res["checks"][spec.name]
        tag = " [SIMULATED]" if rec["simulated"] else ""
        print(f"\n{spec.name}{tag}  provider={rec['provider']}  model={rec['model']}  ->  {'PASSED' if rec['passed'] else 'NOT PASSED'}")
        for step, v in rec["steps"].items():
            extra = {k: v[k] for k in ("detail", "api_status", "error", "model_version_reported", "usage", "latency_s", "expected", "got",
                                       "parse_status", "counts", "run_status", "last_error") if v.get(k) not in (None, "")}
            print(f"   {'ok  ' if v.get('ok') else 'FAIL'} {step:<20} {json.dumps(extra, default=str)[:230]}")
        if rec["steps"].get("response_parsing", {}).get("raw_response"):
            print("        raw reply: " + rec["steps"]["response_parsing"]["raw_response"][:200].replace("\n", " "))
        ok_all &= rec["passed"]
    print(f"\nWritten to {Path(ecfg['results_root']) / 'provider_checks.json'}")
    return 0 if ok_all else 2


def cmd_subset(args) -> int:
    from .dataset import load_tasks
    from .evaluation.subsets import build_subset, write_subset
    cfg = _cfg(args)
    root = dataset_root(cfg)
    out = Path(args.out)
    if out.exists():
        print(f"{out} already exists; frozen subsets are never overwritten. Choose a new name.")
        return 1
    subset = build_subset(load_tasks(root, "all"), args.split, args.size, args.seed, out.stem)
    write_subset(subset, root, out)
    c = subset["composition"]
    print(f"{out}: {subset['size']} tasks from split '{args.split}', {c['base_scenes']} scenes, seed {args.seed}")
    for key in ("by_category", "by_difficulty", "by_evidence_condition", "by_view", "by_role"):
        print(f"  {key}: {c[key]}")
    print(f"  task ids sha256: {subset['task_ids_sha256'][:16]}")
    return 0


def cmd_freeze_protocol(args) -> int:
    from .evaluation import protocol as proto
    from .evaluation.runner import model_specs
    cfg, ecfg = _cfg(args), _load_eval(args)
    specs = model_specs(ecfg, args.models.split(",") if args.models else None)
    try:
        p = proto.freeze(dataset_root(cfg), ecfg, specs, Path(args.subset) if args.subset else None, Path(args.out), args.notes or "")
    except FileExistsError as exc:
        print(str(exc))
        return 1
    print(f"Frozen protocol written to {args.out}  (sha256 {p['protocol_sha256'][:16]})")
    print(f"  dataset tasks sha256 {p['dataset']['tasks_sha256'][:16]}, prompt {p['prompt']['version']} ({p['prompt']['fingerprint']})")
    for name, m in p["models"].items():
        print(f"  model {name}: {m['provider']} / {m['model']} / {json.dumps(m['params'])}")
    if p["subset"]:
        print(f"  subset {p['subset']['name']}: {p['subset']['size']} tasks, split {p['subset']['split']}")
    return 0


def cmd_compare(args) -> int:
    """Paired comparison of two runs on the same tasks, plus the geometric clearance investigation and its gallery."""
    from .dataset import load_tasks
    from .evaluation.clearance import analyse_clearance, build_gallery
    from .evaluation.compare import compare_runs
    from .evaluation.compare_report import write_comparison_report
    from .evaluation.runner import load_predictions
    cfg = _cfg(args)
    root = dataset_root(cfg)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    label_a, label_b = args.label_a or args.run_a, args.label_b or args.run_b
    comp = compare_runs(Path(args.a), args.run_a, Path(args.b), args.run_b, args.bootstrap, label_a, label_b)
    context = {"commands": ["visiprobe " + " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "visiprobe compare ..."]}
    for cand in ([Path(args.b_check)] if args.b_check else []) + [Path(args.b) / "provider_checks.json"]:
        if cand.exists():
            rec = json.loads(cand.read_text()).get("checks", {}).get(args.run_b)
            if rec:
                context["b_check"], context["b_check_file"] = rec, str(cand)
                if not rec.get("passed"):
                    failed = next((d for d in rec.get("steps", {}).values() if not d.get("ok")), {})
                    why = str(failed.get("error") or failed.get("detail") or "see " + str(cand))
                    why = why.split(". Quota ids")[0] if ". Quota ids" in why else why[:300]
                    context["b_not_run_reason"] = (f"The provider check for `{args.run_b}` did not pass ({rec.get('checked_at')}): {why}. "
                                                   f"Full record: `{cand}`.")
                break
    runs = {}
    for label, folder, run in ((label_a, args.a, args.run_a), (label_b, args.b, args.run_b)):
        preds = load_predictions(Path(folder)).get(run)
        if preds:
            runs[label] = preds
    clearance = analyse_clearance(root, load_tasks(root, "all"), runs, args.bootstrap) if runs else None
    gallery = build_gallery(root, clearance, out / "geometric_gallery") if clearance else []
    (out / "comparison.json").write_text(json.dumps({**comp, "context": {k: v for k, v in context.items() if k != "b_check"},
                                                      "generated": time.strftime("%Y-%m-%dT%H:%M:%S")}, indent=1, default=str))
    if clearance:
        (out / "clearance.json").write_text(json.dumps(clearance, indent=1, default=str))
        (out / "geometric_gallery" / "index.json").write_text(json.dumps(gallery, indent=1))
    path = write_comparison_report(out, comp, clearance, gallery, context)
    print(f"status: {comp['status']}" + (f" ({comp.get('reason')})" if comp.get("reason") else ""))
    if comp.get("verdict"):
        v = comp["verdict"]
        print(f"primary: {label_a} minus {label_b} = {100 * v['primary_difference_a_minus_b']:+.1f} points, 95% CI {v['ci95']}, "
              f"permutation p {v['cluster_permutation_p']}, McNemar p {v['mcnemar_exact_p']} -> {v['statement']}")
    if clearance:
        for m in clearance["models"]:
            ps = clearance["per_model"][m]["passability"]
            print(f"clearance {m}: passability {ps['accuracy']['k']}/{ps['accuracy']['n']}, false fail {ps['false_fail']['k']}/{ps['false_fail']['n']}, "
                  f"false pass {ps['false_pass']['k']}/{ps['false_pass']['n']}")
    print(f"written: {path}, comparison.json" + (f", clearance.json, {len(gallery)} gallery panels" if clearance else ""))
    return 0


def cmd_cross_model(args) -> int:
    """Several models against one reference on the same task ids: summary, paired comparisons, clearance, gallery, report."""
    from .dataset import load_tasks
    from .evaluation.clearance import analyse_clearance, build_gallery
    from .evaluation.compare_report import write_cross_model_report
    from .evaluation.cross_model import cross_model
    from .evaluation.runner import load_predictions

    def parse(text: str) -> Dict[str, str]:
        label, rest = text.split("=", 1)
        root, run = rest.rsplit(":", 1)
        return {"label": label, "root": root, "run": run}
    cfg = _cfg(args)
    root = dataset_root(cfg)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    reference, others = parse(args.reference), [parse(m) for m in args.model]
    cm = cross_model(reference, others, args.bootstrap, args.threshold)
    context: Dict[str, Any] = {"commands": ["visiprobe " + " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "visiprobe cross-model ..."], "not_run": {}}
    for m in others:
        if load_predictions(Path(m["root"])).get(m["run"]):
            continue
        why = "no results folder"
        for cand in [Path(m["root"]) / "provider_checks.json"] + [Path(c) for c in (args.check or [])]:
            if cand.exists():
                rec = json.loads(cand.read_text()).get("checks", {}).get(m["run"])
                if rec and not rec.get("passed"):
                    failed = next((d for d in rec.get("steps", {}).values() if not d.get("ok")), {})
                    why = "provider check not passed: " + str(failed.get("error") or failed.get("detail") or "")[:260]
                    break
        context["not_run"][m["label"]] = why
    for item in args.not_run or []:
        label, why = item.split("=", 1)
        context["not_run"][label] = why
    runs = {m["label"]: preds for m in [reference] + others for preds in [load_predictions(Path(m["root"])).get(m["run"])] if preds}
    clearance = analyse_clearance(root, load_tasks(root, "all"), runs, args.bootstrap, reference=reference["label"]) if runs else None
    gallery = build_gallery(root, clearance, out / "geometric_gallery") if clearance else []
    (out / "cross_model.json").write_text(json.dumps({**cm, "context": context, "generated": time.strftime("%Y-%m-%dT%H:%M:%S")}, indent=1, default=str))
    if clearance:
        (out / "clearance.json").write_text(json.dumps(clearance, indent=1, default=str))
        (out / "geometric_gallery" / "index.json").write_text(json.dumps(gallery, indent=1))
    path = write_cross_model_report(out, cm, clearance, gallery, context)
    for r in cm["summary"]:
        if r["n_tasks"]:
            print(f"{r['label']}: {r['n_scored']}/{r['n_tasks']} scored, overall {r['overall']['k']}/{r['overall']['n']}, geometric "
                  f"{r['geometric_reasoning']['k']}/{r['geometric_reasoning']['n']}, correct abstention {r['correct_abstention']['k']}/{r['correct_abstention']['n']}")
        else:
            print(f"{r['label']}: NOT RUN ({context['not_run'].get(r['label'])})")
    for label, comp in cm["pairs"].items():
        v = comp["verdict"]
        print(f"{reference['label']} vs {label}: {100 * v['primary_difference_a_minus_b']:+.1f} points, 95% CI {v['ci95']}, permutation p {v['cluster_permutation_p']} -> {v['statement']}")
    print(f"written: {path}, cross_model.json" + (f", clearance.json, {len(gallery)} gallery panels" if clearance else ""))
    return 0


def cmd_failures(args) -> int:
    from .evaluation.failures import LABELS, analyse_failures
    from .evaluation.runner import load_predictions
    cfg, ecfg = _cfg(args), _load_eval(args)
    runs = [r for r in load_predictions(Path(ecfg["results_root"])) if not r.endswith("__blind")]
    for run in runs:
        res = analyse_failures(dataset_root(cfg), Path(ecfg["results_root"]), run, args.per_class)
        tag = " [SIMULATED]" if res["simulated"] else ""
        print(f"{run}{tag}: {res['incorrect']} incorrect of {res['scored']} scored")
        for cls, n in res["counts"].items():
            if n:
                print(f"   {LABELS[cls]:<32} {n}")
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
    from .evaluation.failures import analyse_failures
    from .evaluation.runner import load_predictions
    for run in load_predictions(Path(ecfg["results_root"])):
        if not run.endswith("__blind"):
            analyse_failures(dataset_root(cfg), Path(ecfg["results_root"]), run)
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


def cmd_web(args) -> int:
    from .api.app import main as serve
    serve(args.host, args.port)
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

    def eval_args(p):
        p.add_argument("--models", help="comma-separated model names from the eval config (default: all enabled)")
        p.add_argument("--split", choices=["test", "dev", "all"], default=None)
        p.add_argument("--max-tasks", type=int, default=None, help="quick stratified sample (use --subset for a frozen one)")
        p.add_argument("--subset", default=None, help="frozen subset file written by `visiprobe subset`")
        p.add_argument("--protocol", default=None, help="frozen protocol file; required to send test-split tasks to a real model")
        p.add_argument("--allow-unchecked", action="store_true", help="skip the provider smoke-test requirement (not recommended)")
        p.add_argument("--blind", action="store_true", help="language-prior control: withhold the image")
        p.add_argument("--also-blind", action="store_true", help="after the run with the image, run the image-withheld control in the same process")
        p.add_argument("--check-first", action="store_true", help="run the provider check in this process before evaluating (one model load for local models)")
        p.add_argument("--max-check-seconds", type=float, default=None, help="with --check-first: refuse to evaluate if the one-request check was slower than this")

    p = sub.add_parser("evaluate", help="run the models of an eval config on the benchmark")
    common(p, True); eval_args(p)
    p.set_defaults(fn=cmd_evaluate)

    p = sub.add_parser("check-providers", help="one small real request per model: credentials, model id, image, parsing, cache, failure log")
    common(p, True); p.add_argument("--models"); p.set_defaults(fn=cmd_check_providers)

    p = sub.add_parser("subset", help="build a frozen, stratified evaluation subset")
    common(p)
    p.add_argument("--split", choices=["test", "dev"], required=True); p.add_argument("--size", type=int, default=300)
    p.add_argument("--seed", type=int, default=7); p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_subset)

    p = sub.add_parser("freeze-protocol", help="record dataset, prompt, models, parameters and subset before held-out evaluation")
    common(p, True)
    p.add_argument("--models"); p.add_argument("--subset", default=None); p.add_argument("--out", required=True)
    p.add_argument("--notes", default=""); p.set_defaults(fn=cmd_freeze_protocol)

    p = sub.add_parser("compare", help="paired comparison of two runs on the same tasks, with the clearance investigation")
    common(p)
    p.add_argument("--a", required=True, help="results folder of model A"); p.add_argument("--run-a", required=True)
    p.add_argument("--b", required=True, help="results folder of model B"); p.add_argument("--run-b", required=True)
    p.add_argument("--label-a"); p.add_argument("--label-b")
    p.add_argument("--b-check", help="provider_checks.json to quote when model B has no results")
    p.add_argument("--out", required=True); p.add_argument("--bootstrap", type=int, default=2000)
    p.set_defaults(fn=cmd_compare)

    p = sub.add_parser("cross-model", help="several models against one reference on the same task ids")
    common(p)
    p.add_argument("--reference", required=True, help="label=results_folder:run_id of the reference model")
    p.add_argument("--model", action="append", default=[], required=True, help="label=results_folder:run_id; repeat for each model")
    p.add_argument("--check", action="append", help="extra provider_checks.json files to quote for models without results")
    p.add_argument("--not-run", action="append", help="label=reason, stated in the report for a model that has no results")
    p.add_argument("--note", default=None, help=argparse.SUPPRESS)
    p.add_argument("--out", required=True); p.add_argument("--bootstrap", type=int, default=2000); p.add_argument("--threshold", type=float, default=0.8)
    p.set_defaults(fn=cmd_cross_model)

    p = sub.add_parser("failures", help="classify incorrect predictions and build the failure gallery")
    common(p, True); p.add_argument("--per-class", type=int, default=3); p.set_defaults(fn=cmd_failures)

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

    p = sub.add_parser("web", help="launch the web application (JSON API + 3D frontend) on http://127.0.0.1:8787")
    p.add_argument("--host", default="127.0.0.1"); p.add_argument("--port", type=int, default=8787)
    p.set_defaults(fn=cmd_web)

    p = sub.add_parser("all", help="generate + evaluate + report in one go")
    common(p, True)
    p.add_argument("--start", type=int, default=0); p.add_argument("--count", type=int, default=None)
    p.add_argument("--workers", type=int, default=1); p.add_argument("--backend", default=None)
    p.add_argument("--no-finalize", action="store_true"); eval_args(p)
    p.set_defaults(fn=cmd_all)

    args = ap.parse_args(argv)
    load_dotenv()
    return int(args.fn(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
