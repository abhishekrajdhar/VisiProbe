"""Frozen evaluation protocol.

`freeze` writes one JSON file recording everything that may not change between the moment the protocol is fixed and
the moment results are reported: the dataset build, the prompt, each model's identifier and request parameters, the
task subset, the scoring thresholds, and a hash of every source file that decides what is sent to a model and how a
reply becomes a score. `verify` compares that file with the live configuration and lists every difference. `visiprobe evaluate` runs `verify` before it sends any held-out (test split) task to a real provider
and stops if anything differs, so the test set cannot be evaluated under settings that were not frozen first.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .. import __version__
from .prompts import PROMPT_VERSION, prompt_fingerprint
from .providers import ModelSpec
from .subsets import file_sha256

PROTOCOL_FORMAT = 2
SCORING_KEYS = ("confident_threshold", "bootstrap_samples")

_PKG = Path(__file__).resolve().parent
# What is sent, how a reply is parsed and scored, how runs are executed and how the numbers are computed.
CODE_FILES = ("prompts.py", "parsing.py", "runner.py", "metrics.py", "failures.py", "subsets.py", "providers/base.py",
              "providers/__init__.py")           # the registry is pinned from protocol v5 on: it initialises CUDA for local models
_PROVIDER_FILES = {"anthropic": "providers/anthropic_provider.py", "openai": "providers/openai_provider.py",
                   "openai_compatible": "providers/openai_provider.py", "gemini": "providers/gemini_provider.py",
                   "mock": "providers/mock.py", "hf_local": "providers/hf_local_provider.py"}
ANALYSIS_PLAN = {
    "primary": "per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, "
               "both corrected for chance, answerable tasks only, 95% bootstrap interval clustered by base scene",
    "controls": ["the same tasks with the image withheld (--blind), compared per capability"],
    "exploratory": ["accuracy by capability, difficulty, view, object count and evidence visibility",
                    "abstention on unobservable tasks, coverage, risk-coverage, calibration",
                    "paired evidence-removal and cross-view comparisons", "rule-based failure taxonomy"],
    "reporting": ["sample counts and intervals with every number", "cells under 30 samples flagged",
                  "failed calls reported separately; a strict score counts them as wrong",
                  "no causal claims; no claims beyond these tasks and this prompt"],
}


def code_hashes(specs: List[ModelSpec]) -> Dict[str, str]:
    files = list(CODE_FILES) + sorted({_PROVIDER_FILES[s.provider] for s in specs if s.provider in _PROVIDER_FILES})
    return {f: file_sha256(_PKG / f) for f in files}


def code_drift(protocol_path: Path) -> List[str]:
    """Source files recorded in the protocol whose content is no longer what was frozen (empty list = unchanged)."""
    proto = json.loads(Path(protocol_path).read_text(encoding="utf-8"))
    return [f for f, digest in (proto.get("code") or {}).items()
            if not (_PKG / f).exists() or file_sha256(_PKG / f) != digest]


def _source_state() -> Dict[str, Any]:
    """Informational: the commit the working tree is based on and whether it has uncommitted changes."""
    import subprocess
    try:
        run = lambda *a: subprocess.run(["git", *a], cwd=_PKG, capture_output=True, text=True, timeout=10).stdout.strip()  # noqa: E731
        dirty = run("status", "--porcelain", "--", str(_PKG.parent))          # the visiprobe package, wherever git is run from
        return {"git_commit": run("rev-parse", "HEAD") or None, "uncommitted_changes": bool(dirty),
                "note": "file hashes under 'code' identify the exact source; the commit alone does not when changes are uncommitted"}
    except Exception:
        return {"git_commit": None, "uncommitted_changes": None}


def _models(specs: List[ModelSpec]) -> Dict[str, Any]:
    return {s.name: {"provider": s.provider, "model": s.model, "params": s.params, "base_url": s.base_url} for s in specs}


def freeze(dataset_root: Path, eval_cfg: Dict[str, Any], specs: List[ModelSpec], subset_path: Optional[Path],
           out_path: Path, notes: str = "") -> Dict[str, Any]:
    dataset_root = Path(dataset_root)
    card = json.loads((dataset_root / "dataset_card.json").read_text(encoding="utf-8"))
    subset = json.loads(Path(subset_path).read_text(encoding="utf-8")) if subset_path else None
    proto = {
        "protocol_format": PROTOCOL_FORMAT, "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "visiprobe_version": __version__,
        "notes": notes,
        "dataset": {"dataset_version": card.get("dataset_version"), "config_hash": card.get("config_hash"),
                    "tasks": card.get("tasks"), "tasks_sha256": file_sha256(dataset_root / "questions" / "tasks.jsonl")},
        "prompt": {"version": PROMPT_VERSION, "fingerprint": prompt_fingerprint()},
        "models": _models(specs),
        "scoring": {k: eval_cfg.get(k) for k in SCORING_KEYS},
        "code": code_hashes(specs), "source": _source_state(), "analysis_plan": ANALYSIS_PLAN,
        "subset": None if subset is None else {"file": str(subset_path), "name": subset["name"], "split": subset["split"],
                                               "size": subset["size"], "seed": subset["seed"],
                                               "task_ids_sha256": subset["task_ids_sha256"]},
        "rules": ["prompts, model settings, parser and metrics are fixed before any held-out task is evaluated",
                  "every model is evaluated on the same task ids",
                  "failed calls are reported separately and never scored as wrong answers",
                  "changing anything recorded here requires a new protocol file with a new name"],
    }
    blob = json.dumps({k: proto[k] for k in ("dataset", "prompt", "models", "scoring", "subset", "code", "analysis_plan")},
                      sort_keys=True, default=str)
    proto["protocol_sha256"] = hashlib.sha256(blob.encode()).hexdigest()
    out_path = Path(out_path)
    if out_path.exists():
        raise FileExistsError(f"{out_path} already exists; a frozen protocol is never overwritten, choose a new name")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(proto, indent=1), encoding="utf-8")
    return proto


def verify(protocol_path: Path, dataset_root: Path, eval_cfg: Dict[str, Any], specs: List[ModelSpec],
           subset: Optional[Dict[str, Any]]) -> List[str]:
    """Differences between the frozen protocol and what is about to be run (empty list = identical)."""
    proto = json.loads(Path(protocol_path).read_text(encoding="utf-8"))
    problems: List[str] = []
    actual = file_sha256(Path(dataset_root) / "questions" / "tasks.jsonl")
    if proto["dataset"]["tasks_sha256"] != actual:
        problems.append("dataset: tasks.jsonl differs from the frozen build")
    if proto["prompt"]["fingerprint"] != prompt_fingerprint():
        problems.append("prompt: text changed since the protocol was frozen")
    live = _models(specs)
    for name, spec in live.items():
        frozen = proto["models"].get(name)
        if frozen is None:
            problems.append(f"model '{name}' is not part of the frozen protocol")
        elif json.dumps(frozen, sort_keys=True, default=str) != json.dumps(spec, sort_keys=True, default=str):
            problems.append(f"model '{name}': identifier or parameters differ from the frozen protocol")
    for f in code_drift(protocol_path):
        problems.append(f"code: {f} changed since the protocol was frozen")
    for key in SCORING_KEYS:
        if proto["scoring"].get(key) != eval_cfg.get(key):
            problems.append(f"scoring: {key} is {eval_cfg.get(key)}, frozen value is {proto['scoring'].get(key)}")
    if proto.get("subset"):
        if subset is None:
            problems.append("subset: the protocol fixes a task subset but none was supplied")
        elif subset.get("task_ids_sha256") != proto["subset"]["task_ids_sha256"]:
            problems.append("subset: task ids differ from the frozen subset")
    elif subset is not None:
        problems.append("subset: a subset was supplied but the protocol was frozen without one")
    return problems
