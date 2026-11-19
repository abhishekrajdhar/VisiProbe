"""Batch evaluation runner: identical inputs for every model, cached raw responses,
retries with backoff, rate limiting, failure logging and reproducible run manifests.
"""
from __future__ import annotations

import hashlib
import json
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from ..pipeline import read_jsonl, write_json, write_jsonl
from .parsing import parse_response, score
from .prompts import PROMPT_VERSION, build_user_prompt, prompt_fingerprint, system_prompt
from .providers import ModelSpec, ProviderError, get_provider
from .providers.base import file_sha256

EVAL_DEFAULTS: Dict[str, Any] = {
    "results_root": "results",
    "split": "test",
    "max_tasks": None,              # None = every task of the split
    "sample_seed": 7,
    "retry": {"max_attempts": 5, "base_delay": 2.0, "max_delay": 60.0},
    "confident_threshold": 0.8,
    "bootstrap_samples": 1000,
    "models": [],
}


def load_eval_config(path: Optional[str]) -> Dict[str, Any]:
    cfg = json.loads(json.dumps(EVAL_DEFAULTS))
    if path:
        with open(path, "r", encoding="utf-8") as fh:
            user = yaml.safe_load(fh) or {}
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    return cfg


def model_specs(cfg: Dict[str, Any], only: Optional[List[str]] = None) -> List[ModelSpec]:
    specs = []
    for m in cfg["models"]:
        spec = ModelSpec(name=m["name"], provider=m["provider"], model=m.get("model", m["name"]),
                         params=dict(m.get("params", {})), rpm=int(m.get("rpm", 60)),
                         concurrency=int(m.get("concurrency", 4)), enabled=bool(m.get("enabled", True)),
                         api_key_env=m.get("api_key_env"), base_url=m.get("base_url"))
        if only:
            if spec.name in only:
                specs.append(spec)
        elif spec.enabled:
            specs.append(spec)
    return specs


def stratified_sample(tasks: List[Dict[str, Any]], n: Optional[int], seed: int) -> List[Dict[str, Any]]:
    """Deterministic subset that keeps the category x expected-behaviour mix."""
    if not n or n >= len(tasks):
        return tasks
    strata: Dict[tuple, List[Dict[str, Any]]] = {}
    for t in sorted(tasks, key=lambda t: t["task_id"]):
        strata.setdefault((t["category"], t["expected_behavior"]), []).append(t)
    rng = random.Random(seed)
    out: List[Dict[str, Any]] = []
    for key in sorted(strata):
        rows = strata[key]
        rng.shuffle(rows)
        out += rows[:max(1, round(n * len(rows) / len(tasks)))]
    return sorted(out[:n] if len(out) > n else out, key=lambda t: t["task_id"])


class RateLimiter:
    def __init__(self, rpm: int):
        self.interval = 60.0 / max(1, rpm)
        self.lock = threading.Lock()
        self.next_time = 0.0

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            start = max(now, self.next_time)
            self.next_time = start + self.interval
        if start > now:
            time.sleep(start - now)


def run_id_for(spec: ModelSpec, blind: bool) -> str:
    safe = "".join(c if c.isalnum() or c in "-._" else "_" for c in spec.name)
    return safe + ("__blind" if blind else "")


def _cache_key(spec: ModelSpec, system: str, prompt: str, image_sha: Optional[str]) -> str:
    blob = json.dumps([spec.provider, spec.model, spec.params, PROMPT_VERSION, system, prompt, image_sha],
                      sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:20]


def _call(provider, spec, limiter, retry, system, prompt, image_path, task, log_path, lock) -> Dict[str, Any]:
    attempts = 0
    while True:
        attempts += 1
        limiter.wait()
        t0 = time.time()
        try:
            resp = provider.generate(system, prompt, image_path, task)
            return {"status": resp.status, "response_text": resp.text, "model_version": resp.model_version,
                    "usage": resp.usage, "finish_reason": resp.finish_reason, "provider_meta": resp.raw,
                    "latency_s": round(time.time() - t0, 3), "attempts": attempts, "error": None}
        except ProviderError as exc:
            entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "run": run_id_for(spec, False), "task_id": task["task_id"],
                     "attempt": attempts, "retryable": exc.retryable, "status": exc.status, "error": str(exc)[:500]}
            with lock:
                log_path.parent.mkdir(parents=True, exist_ok=True)
                with log_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(entry) + "\n")
            if not exc.retryable or attempts >= int(retry["max_attempts"]):
                return {"status": "error", "response_text": None, "model_version": None, "usage": {},
                        "finish_reason": None, "provider_meta": {}, "latency_s": round(time.time() - t0, 3),
                        "attempts": attempts, "error": str(exc)[:500]}
            delay = exc.retry_after or min(float(retry["max_delay"]), float(retry["base_delay"]) * 2 ** (attempts - 1))
            time.sleep(delay + random.uniform(0, 0.25 * delay))


def run_model(spec: ModelSpec, tasks: List[Dict[str, Any]], dataset_root: Path, eval_cfg: Dict[str, Any],
              blind: bool = False, dataset_info: Optional[Dict[str, Any]] = None, progress=print) -> Dict[str, Any]:
    """Evaluate one model on `tasks`. Returns the run manifest."""
    results_root = Path(eval_cfg["results_root"])
    provider = get_provider(spec)
    reason = provider.available()
    rid = run_id_for(spec, blind)
    if reason:
        return {"run_id": rid, "status": "skipped", "reason": reason, "model": spec.model, "provider": spec.provider}
    raw_dir = results_root / "raw_responses" / rid
    raw_dir.mkdir(parents=True, exist_ok=True)
    log_path = results_root / "logs" / "api_failures.jsonl"
    limiter = RateLimiter(10 ** 9 if provider.simulated else spec.rpm)   # nothing to throttle for local fakes
    lock = threading.Lock()
    system = system_prompt(blind)
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    counts = {"cached": 0, "called": 0, "errors": 0}
    sha_cache: Dict[str, str] = {}

    def work(task: Dict[str, Any]) -> Dict[str, Any]:
        image_path = None if blind else dataset_root / task["image_path"]
        image_sha = None
        if image_path is not None:
            with lock:
                image_sha = sha_cache.get(task["image_path"])
            if image_sha is None:
                image_sha = file_sha256(image_path)
                with lock:
                    sha_cache[task["image_path"]] = image_sha
        prompt = build_user_prompt(task)
        key = _cache_key(spec, system, prompt, image_sha)
        path = raw_dir / f"{task['task_id']}.json"
        if path.exists():
            try:
                rec = json.loads(path.read_text(encoding="utf-8"))
                if rec.get("cache_key") == key and rec.get("status") != "error":
                    with lock:
                        counts["cached"] += 1
                    return rec
            except Exception:
                pass
        res = _call(provider, spec, limiter, eval_cfg["retry"], system, prompt, image_path, task, log_path, lock)
        rec = {"task_id": task["task_id"], "run_id": rid, "cache_key": key, "provider": spec.provider,
               "model": spec.model, "simulated": provider.simulated, "blind": blind, "prompt_version": PROMPT_VERSION,
               "request": {"user_prompt": prompt, "image_path": None if blind else task["image_path"],
                           "image_sha256": image_sha, "params": spec.params},
               "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), **res}
        write_json(path, rec)
        with lock:
            counts["called"] += 1
            counts["errors"] += res["status"] == "error"
        return rec

    records: Dict[str, Dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=max(1, spec.concurrency)) as pool:
        futures = {pool.submit(work, t): t for t in tasks}
        for k, fut in enumerate(as_completed(futures), 1):
            rec = fut.result()
            records[rec["task_id"]] = rec
            if k % 100 == 0 or k == len(tasks):
                progress(f"  [{rid}] {k}/{len(tasks)} (cached {counts['cached']}, errors {counts['errors']})")

    predictions = []
    for task in tasks:
        rec = records[task["task_id"]]
        row = {"task_id": task["task_id"], "run_id": rid, "simulated": provider.simulated, "blind": blind,
               "status": rec["status"], "category": task["category"], "template": task["template"],
               "difficulty": task["difficulty"], "evidence_condition": task["evidence_condition"],
               "expected_behavior": task["expected_behavior"], "variant": task["variant"], "view": task["view"],
               "base_scene_id": task["base_scene_id"], "scene_id": task["scene_id"], "qgroup_id": task["qgroup_id"],
               "split": task["split"], "answer_type": task["answer_type"], "reference_answer": task["reference_answer"],
               "min_visibility": task["evidence"].get("min_visibility"),
               "scene_object_count": task["evidence"].get("scene_object_count"),
               "ablation_level": (task.get("ablation") or {}).get("level"),
               "ablation_involves_target": (task.get("ablation") or {}).get("involves_target"),
               "latency_s": rec.get("latency_s"), "usage": rec.get("usage"),
               "served_by_fallback": bool((rec.get("provider_meta") or {}).get("served_by_fallback"))}
        if rec["status"] == "error" or row["served_by_fallback"]:
            row.update({"answer": None, "abstain": False, "confidence": None, "parse_status": "no_response",
                        "outcome": "no_response", "correct": False, "answer_raw": None, "reasoning_summary": None})
        else:
            parsed = parse_response(rec.get("response_text"), task)
            if rec["status"] == "refusal" and parsed["answer"] is None and not parsed["abstain"]:
                parsed["parse_status"] = "refusal"
            row.update(parsed)
            row.update(score(task, parsed))
        predictions.append(row)
    write_jsonl(results_root / "predictions" / f"{rid}.jsonl", predictions)

    versions = sorted({str(r.get("model_version")) for r in records.values() if r.get("model_version")})
    manifest = {
        "run_id": rid, "status": "completed", "provider": spec.provider, "model": spec.model,
        "model_versions_reported": versions, "params": spec.params, "simulated": provider.simulated, "blind": blind,
        "prompt_version": PROMPT_VERSION, "prompt_fingerprint": prompt_fingerprint(),
        "image_policy": "images are sent exactly as stored in the dataset (PNG, no resizing or re-encoding)",
        "dataset": dataset_info or {}, "split": eval_cfg.get("split"), "n_tasks": len(tasks),
        "task_ids_sha256": hashlib.sha256("\n".join(t["task_id"] for t in tasks).encode()).hexdigest()[:16],
        "counts": counts, "started": started, "finished": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "tokens": {"input": sum((r.get("usage") or {}).get("input_tokens") or 0 for r in records.values()),
                   "output": sum((r.get("usage") or {}).get("output_tokens") or 0 for r in records.values())},
        "rate_limit_rpm": spec.rpm, "concurrency": spec.concurrency,
    }
    write_json(results_root / "runs" / f"{rid}.json", manifest)
    return manifest


def load_predictions(results_root: Path) -> Dict[str, List[Dict[str, Any]]]:
    out = {}
    for p in sorted((Path(results_root) / "predictions").glob("*.jsonl")):
        out[p.stem] = read_jsonl(p)
    return out


def load_runs(results_root: Path) -> Dict[str, Dict[str, Any]]:
    out = {}
    for p in sorted((Path(results_root) / "runs").glob("*.json")):
        out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return out
