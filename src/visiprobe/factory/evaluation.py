"""An evaluation job: sample -> frozen protocol -> requests -> metrics.

The job reuses the existing machinery unchanged: `subsets.build_subset` draws a stratified sample, `protocol.freeze`
records dataset hash, prompt, model settings and the sample before any request, and `visiprobe evaluate` sends the
requests (cached per reply, so an interrupted job resumes without re-sending a stored reply; failures kept apart from
wrong answers). Every model of one job answers the same tasks under the same protocol; a later job can reuse an
earlier job's sample to add a model on the same tasks.

Models are offered only as they are available here:
  * simulated checks (mock provider): always; they read the answer key and are labelled SIMULATED everywhere;
  * Claude Opus 5.5 (Anthropic API): when a credential is configured (environment variable or .env), with a cost
    estimate shown before anything is sent;
  * the three open-weight configurations of the held-out runs: only where a CUDA GPU is present (on Kaggle).

Nothing runs when the dashboard opens; a job starts only when the user starts it.
"""
from __future__ import annotations

import json
import os
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from . import store

ROOT = Path(__file__).resolve().parents[3]
# tokens per request measured in the held-out Claude Opus 5.5 run (README, "Resources and cost"); other models may use
# more or fewer output tokens (reasoning is billed as output), so every figure derived from these is an estimate
CLAUDE_TOKENS = {"image": (1370, 250), "image_withheld": (490, 140)}
# list prices in dollars per million input / output tokens (Anthropic model table, cached 2026-11-03)
PRICES_PER_M = {"claude-fable-5-2": (8.0, 40.0), "claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0),
                "claude-haiku-5-5": (0.10, 0.50)}
PRICE_PER_M = PRICES_PER_M["claude-opus-5-5"]
FRONTIER_CONFIG = ROOT / "experiments" / "phase7_frontier_family" / "eval_frontier.yaml"
CLAUDE_LABELS = {"claude-fable-5-2": "Claude Fable 5.2", "claude-opus-5-5": "Claude Opus 5.5", "claude-sonnet-5-5": "Claude Sonnet 5.5",
                 "claude-haiku-5-5": "Claude Haiku 5.5"}


def _mock_models() -> List[Dict[str, Any]]:
    cfg = yaml.safe_load((ROOT / "configs" / "eval_mock.yaml").read_text())
    return [dict(m) for m in cfg["models"]]


def registry() -> List[Dict[str, Any]]:
    """Every model configuration the product knows, with how it is run."""
    ev = yaml.safe_load((ROOT / "configs" / "eval.yaml").read_text())
    claude = next(dict(m) for m in ev["models"] if m["name"] == "claude-opus-5-5")
    out = []
    for m in _mock_models():
        out.append({**m, "label": m["name"].replace("SIMULATED-", "Simulated ") + " (pipeline check)", "simulated": True, "cost_per_request": 0.0,
                    "note": "not a model: answers from the answer key (oracle) or at a set accuracy; tests the pipeline and is labelled SIMULATED"})
    out.append({**claude, "label": "Claude Opus 5.5 (Anthropic API)", "simulated": False, "note": "hosted; settings as in frozen protocol v1"})
    if FRONTIER_CONFIG.exists():                       # the other current Claude models, with the same request settings
        for m in yaml.safe_load(FRONTIER_CONFIG.read_text())["models"]:
            if m.get("provider") == "anthropic" and m["name"] != claude["name"]:
                out.append({**m, "label": f"{CLAUDE_LABELS.get(m['name'], m['name'])} (Anthropic API)", "simulated": False,
                            "note": "hosted; same settings as protocol v1 (medium effort)"})
    for proto, label in (("eval_protocol_v3_open_weight.json", "Qwen2.5-VL-7B, 4-bit"), ("eval_protocol_v4_gemma-3-4b-it.json", "Gemma 3 4B, 4-bit"),
                         ("eval_protocol_v5_gemma-3-4b-it-unquantized.json", "Gemma 3 4B, bfloat16")):
        p = json.loads((ROOT / "protocol" / proto).read_text())
        name, m = next(iter(p["models"].items()))
        out.append({"name": name, "provider": m["provider"], "model": m["model"], "params": m["params"], "rpm": 600, "concurrency": 1,
                    "label": f"{label} (local GPU)", "simulated": False, "note": f"settings as in frozen protocol {proto.split('_')[2]}; needs a CUDA GPU"})
    return out


def load_credentials() -> None:
    """Read a git-ignored .env into the environment (names only are ever reported; values never leave the process)."""
    from ..cli import load_dotenv
    load_dotenv(str(ROOT / ".env"))


def proportional_sample(tasks: List[Dict[str, Any]], split: str, size: int, seed: int, name: str) -> Dict[str, Any]:
    """Used when the frozen stratified design cannot fill the requested size (small datasets, or a dataset built with
    only some task families): a sample stratified by family and expected behaviour in proportion to what the split
    holds, spread over scenes. Same file format as `subsets.build_subset`, every weight 1."""
    import hashlib
    from collections import Counter, defaultdict
    from ..evaluation.subsets import _order
    pool = sorted((t for t in tasks if t["split"] == split), key=_order(seed))
    if not pool:
        raise ValueError(f"no tasks in split '{split}'")
    size = min(size, len(pool))
    cells = defaultdict(list)
    for t in pool:
        cells[(t["category"], t["expected_behavior"])].append(t)
    quota = {c: int(size * len(v) / len(pool)) for c, v in cells.items()}
    for c in sorted(cells, key=lambda c: -(size * len(cells[c]) / len(pool) - quota[c]))[: size - sum(quota.values())]:
        quota[c] += 1
    chosen = []
    for c, ts in sorted(cells.items()):
        seen, first, second = set(), [], []
        for t in ts:                                   # one task per scene first, then the rest
            (first if t["base_scene_id"] not in seen else second).append(t)
            seen.add(t["base_scene_id"])
        chosen += (first + second)[: quota[c]]
    chosen.sort(key=lambda t: t["task_id"])
    ids = [t["task_id"] for t in chosen]
    return {"name": name, "split": split, "seed": seed, "requested_size": size, "size": len(ids),
            "design": {"method": "proportional to family x expected behaviour in the split", "note": "every weight is 1"},
            "task_ids": ids, "roles": {i: "proportional" for i in ids}, "weights": {i: 1.0 for i in ids},
            "composition": {"base_scenes": len({t["base_scene_id"] for t in chosen}), "images": len({t["image_path"] for t in chosen}),
                            "by_category": dict(Counter(t["category"] for t in chosen)), "by_difficulty": dict(Counter(t["difficulty"] for t in chosen)),
                            "by_expected_behavior": dict(Counter(t["expected_behavior"] for t in chosen))},
            "task_ids_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest()}


def availability(entry: Dict[str, Any]) -> Optional[str]:
    """None if the model can run here, else the reason it cannot."""
    from ..evaluation.providers import get_provider
    load_credentials()
    from ..evaluation.providers.base import ModelSpec
    if entry["provider"] == "hf_local":
        try:
            import torch
            if not torch.cuda.is_available():
                return "needs a CUDA GPU; none on this machine (run it on Kaggle with the open-weight notebook)"
        except ImportError:
            return "needs PyTorch with a CUDA GPU; not installed here (run it on Kaggle with the open-weight notebook)"
    spec = ModelSpec(name=entry["name"], provider=entry["provider"], model=entry["model"], params=dict(entry.get("params") or {}))
    try:
        return get_provider(spec).available()
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"


def cost_estimate(entry: Dict[str, Any], n_tasks: int, image_withheld: bool) -> Optional[float]:
    if entry["provider"] != "anthropic":
        return 0.0 if entry.get("simulated") else None
    price = PRICES_PER_M.get(entry.get("model") or entry.get("name"))
    if price is None:
        return None                                  # no list price known for this model: say so instead of guessing

    def one(cond):
        i, o = CLAUDE_TOKENS[cond]
        return (i * price[0] + o * price[1]) / 1e6
    return round(n_tasks * (one("image") + (one("image_withheld") if image_withheld else 0.0)) + one("image"), 2)   # + the one-request check


def known_datasets() -> List[Dict[str, Any]]:
    """Datasets an evaluation may use: generated ones, the shipped sample, and frozen v3 (development split only)."""
    out = []
    for job in store.list_jobs("generation"):
        root = store.path(job, "dataset")
        if job["status"] in ("completed", "partial") and (root / "questions" / "tasks.jsonl").exists():
            pre = store.is_precomputed(job)
            out.append({"key": job["id"], "label": f"{job['title']} ({'precomputed demo' if pre else 'generated'}, {job['id']})", "root": str(root),
                        "config": str(store.path(job, "config")), "splits": ["test", "dev"], "frozen": False, "precomputed": pre})
    if (ROOT / "dataset" / "questions" / "tasks.jsonl").exists():
        out.append({"key": "sample", "label": "Sample dataset (ships with the repository)", "root": str(ROOT / "dataset"), "config": str(ROOT / "configs" / "sample.yaml"),
                    "splits": ["test", "dev"], "frozen": False})
    if (ROOT / "dataset_v3" / "questions" / "tasks.jsonl").exists():
        out.append({"key": "v3", "label": "VisiProbe v3 (frozen benchmark; development split only)", "root": str(ROOT / "dataset_v3"), "config": str(ROOT / "configs" / "v3.yaml"),
                    "splits": ["dev"], "frozen": True,
                    "note": "the held-out test split is reserved for frozen protocols; new evaluations here use development tasks only"})
    return out


def dataset_by_key(key: str) -> Optional[Dict[str, Any]]:
    return next((d for d in known_datasets() if d["key"] == key), None)


def create_job(form: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and write an evaluation job. Does not start anything."""
    ds = dataset_by_key(form.get("dataset"))
    problems = []
    if ds is None:
        problems.append("choose a dataset")
    split = form.get("split")
    if ds and split not in ds["splits"]:
        problems.append(f"split must be one of {ds['splits']} for this dataset")
    reg = {m["name"]: m for m in registry()}
    models = [m for m in form.get("models", []) if m in reg]
    if not models:
        problems.append("choose at least one model")
    unavailable = {m: availability(reg[m]) for m in models}
    unavailable = {m: why for m, why in unavailable.items() if why}
    if unavailable:
        problems.append("not available here: " + "; ".join(f"{m}: {why}" for m, why in unavailable.items()))
    try:
        size = int(form.get("size", 20))
        if not 1 <= size <= 2000:
            problems.append("sample size must be between 1 and 2000")
    except (TypeError, ValueError):
        problems.append("sample size must be a whole number")
        size = 0
    withheld = bool(form.get("image_withheld", False))
    real = [m for m in models if not reg[m].get("simulated")]
    cost = sum((cost_estimate(reg[m], size, withheld) or 0.0) for m in real)
    if real and not form.get("confirm_requests"):
        problems.append(f"confirm that real requests will be sent ({len(real)} model(s), about ${cost:.2f} estimated for hosted models)")
    reuse = form.get("reuse_sample_of")
    if reuse:
        try:
            prev = store.load(reuse)
            if prev["kind"] != "evaluation" or prev["config"]["dataset"] != form.get("dataset"):
                problems.append("the sample to reuse must come from an evaluation of the same dataset")
        except (ValueError, FileNotFoundError):
            problems.append("unknown evaluation to reuse the sample of")
    if problems:
        raise ValueError("; ".join(problems))
    jid = store.new_job_id("eval")
    rel = f"evaluations/{jid}"
    cfg = {"dataset": ds["key"], "dataset_label": ds["label"], "split": split, "size": size,
           "seed": int(form.get("seed", 7)), "models": models, "image_withheld": withheld, "reuse_sample_of": reuse or None,
           "real_models": real, "estimated_cost_usd": round(cost, 2)}
    job = {"id": jid, "kind": "evaluation", "title": form.get("title") or f"{', '.join(models)} on {ds['label']}", "created_at": store._now(), "status": "created",
           "config": cfg, "paths": {"results": rel, "subset": f"{rel}/subset.json", "protocol": f"{rel}/protocol.json", "eval_config": f"{rel}/eval.yaml"},
           "progress": {"stage": None, "done": 0, "total": size * len(models) * (2 if withheld else 1), "message": "not started"}, "sessions": [], "result": None, "error": None}
    store.job_dir(jid).mkdir(parents=True, exist_ok=False)
    return store.save(job)


def _count_replies(results: Path, subset_ids: set) -> int:
    """Stored requests (replies or recorded failures) so far: file names only, so it stays cheap for large runs."""
    raw = results / "raw_responses"
    return sum(1 for d in raw.glob("*") for f in d.glob("*.json") if f.stem in subset_ids) if raw.exists() else 0


def _failed_checks(results: Path) -> str:
    """The provider-check step that stopped each model, with the provider's own error (never a credential)."""
    f = results / "provider_checks.json"
    try:
        checks = json.loads(f.read_text())["checks"]
    except (OSError, ValueError, KeyError):
        return ""
    out = []
    for name, c in checks.items():
        bad = next(((k, v) for k, v in (c.get("steps") or {}).items() if isinstance(v, dict) and v.get("ok") is False), None)
        if bad:
            detail = bad[1].get("error") or bad[1].get("detail") or ""
            out.append(f"{name}: provider check failed at {bad[0]} ({str(detail)[:200]})")
    return "; ".join(out)


def run(job: Dict[str, Any], log) -> Dict[str, Any]:
    from .. import cli
    from ..evaluation import protocol as proto
    from ..evaluation.runner import model_specs
    from ..evaluation.subsets import build_subset, write_subset
    from ..pipeline import read_jsonl
    from .generation import Cancelled
    cfg = job["config"]
    ds = dataset_by_key(cfg["dataset"])
    if ds is None:
        raise RuntimeError(f"the dataset {cfg['dataset']} is not available any more")
    paths = {k: store.portable(store.path(job, k)) for k in job["paths"]}
    root, results = Path(store.portable(ds["root"])), Path(paths["results"])
    ds_config = store.portable(ds["config"])
    if not store.inside_workspace(results):
        raise RuntimeError(f"refusing to write results outside the workspace: {results}")
    results.mkdir(parents=True, exist_ok=True)
    load_credentials()
    # 1. the sample
    subset_path = Path(paths["subset"])
    if not subset_path.exists():
        if cfg.get("reuse_sample_of"):
            prev = store.load(cfg["reuse_sample_of"])
            shutil.copyfile(store.path(prev, "subset"), subset_path)
            log(f"sample reused from {cfg['reuse_sample_of']}")
        else:
            tasks = read_jsonl(root / "questions" / "tasks.jsonl")
            name = f"{job['id']}_{cfg['split']}_{cfg['size']}"
            sub = build_subset(tasks, cfg["split"], size=cfg["size"], seed=cfg["seed"], name=name)
            sub["design"]["method"] = "stratified design of the frozen protocols (subsets.build_subset)"
            want = min(cfg["size"], sum(1 for t in tasks if t["split"] == cfg["split"]))
            if sub["size"] != want:        # fewer: the dataset lacks some of its cells; more: its per-cell minimums round up
                log(f"the stratified design gave {sub['size']} tasks for {want} requested; using a proportional sample of exactly {want}, "
                    "so the requests sent (and their cost) match what was confirmed")
                sub = proportional_sample(tasks, cfg["split"], cfg["size"], cfg["seed"], name)
            write_subset(sub, root, subset_path)
            log(f"sample: {sub['size']} tasks from the {cfg['split']} split (requested {cfg['size']}; {sub['design']['method']})")
    subset = json.loads(subset_path.read_text())
    ids = set(subset["task_ids"])
    # 2. the evaluation configuration and the frozen protocol, before any request
    reg = {m["name"]: m for m in registry()}
    ecfg = {"results_root": str(results), "split": cfg["split"], "confident_threshold": 0.8, "bootstrap_samples": 1000,
            "retry": {"max_attempts": 5, "base_delay": 2.0, "max_delay": 60.0},
            "models": [{k: v for k, v in reg[m].items() if k in ("name", "provider", "model", "params", "rpm", "concurrency")} for m in cfg["models"]]}
    Path(paths["eval_config"]).write_text(yaml.safe_dump(ecfg, sort_keys=False), encoding="utf-8")
    specs = model_specs(ecfg, cfg["models"])
    if not Path(paths["protocol"]).exists():
        p = proto.freeze(root, ecfg, specs, subset_path, Path(paths["protocol"]), f"Task Factory evaluation job {job['id']}")
        log(f"protocol frozen: sha256 {p['protocol_sha256'][:16]}")
    # 3. the requests, with progress read from the stored replies
    total = len(ids) * len(cfg["models"]) * (2 if cfg["image_withheld"] else 1)
    stop = threading.Event()

    def watch():
        while not stop.is_set():
            j = store.load(job["id"])
            done = _count_replies(results, ids)
            j["progress"] = {"stage": "evaluate", "done": done, "total": total, "message": f"{done} of {total} requests answered or recorded as failed"}
            store.save(j)
            stop.wait(2.0)
    t = threading.Thread(target=watch, daemon=True)
    t.start()
    args = ["evaluate", "--config", ds_config, "--root", str(root), "--eval-config", paths["eval_config"], "--models", ",".join(cfg["models"]),
            "--subset", str(subset_path), "--protocol", paths["protocol"]]
    if cfg["real_models"]:
        args.append("--check-first")
    if cfg["image_withheld"]:
        args.append("--also-blind")
    problems: List[str] = []
    try:
        code = cli.main(args)
    except Cancelled:
        stop.set()
        raise
    finally:
        stop.set()
        t.join(timeout=5)
    if code != 0:
        why = _failed_checks(results)
        raise RuntimeError(f"evaluation refused or failed (exit {code})" + (f": {why}" if why else "; see the log"))
    # 4. failure taxonomy (best effort, reported if it fails)
    try:
        cli.main(["failures", "--config", ds_config, "--root", str(root), "--eval-config", paths["eval_config"]])
    except Exception as exc:
        problems.append(f"failure gallery not built: {type(exc).__name__}: {exc}")
    summary = json.loads((results / "metrics" / "summary.json").read_text())
    runs = {}
    for f in sorted((results / "runs").glob("*.json")):
        r = json.loads(f.read_text())
        runs[r["run_id"]] = {"status": r["status"], "simulated": r["simulated"], "blind": r["blind"], "counts": r["counts"], "n_tasks": r["n_tasks"],
                             "task_ids_sha256": r["task_ids_sha256"], "tokens": r.get("tokens")}
        if r["counts"].get("errors"):
            problems.append(f"{r['run_id']}: {r['counts']['errors']} failed request(s) (stored, not scored as wrong)")
        if r["status"] != "completed":
            problems.append(f"{r['run_id']}: {r['status']}")
    p = json.loads(Path(paths["protocol"]).read_text())
    return {"results_root": job["paths"]["results"], "dataset_root": str(root), "sample": {"name": subset["name"], "size": subset["size"], "split": subset["split"], "requested": cfg["size"],
                                                     "method": (subset.get("design") or {}).get("method"), "task_ids_sha256": subset["task_ids_sha256"]},
            "protocol_sha256": p["protocol_sha256"], "leaderboard": summary["leaderboard"], "runs": runs,
            "all_simulated": summary.get("all_simulated"), "problems": problems}
