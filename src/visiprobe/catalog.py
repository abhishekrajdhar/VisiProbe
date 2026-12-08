"""Which datasets and result folders exist, what they are, and which results were made on which dataset.

One source of truth for the Streamlit dashboard and the JSON API, so both label everything the same way. Paths are
resolved against the repository; callers run from the repository folder (as both front ends do).
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

def _find_repo() -> Path:
    """Resolve the repository root even when visiprobe is installed non-editably (e.g. site-packages)."""
    env = os.environ.get("VISIPROBE_REPO")
    if env:
        return Path(env).resolve()
    src_parent = Path(__file__).resolve().parents[2]
    if (src_parent / "src").is_dir():
        return src_parent
    cwd = Path.cwd().resolve()
    if (cwd / "src").is_dir() or (cwd / "web").is_dir():
        return cwd
    return src_parent


REPO = _find_repo()

RESULT_KINDS = {"results_real": "Claude Opus 5.5 · v3 held-out (frozen, real)", "results": "Sample dataset · simulated runs",
                "results_simulated_pilot": "v3 pilot · simulated dry run",
                "results_real_dev": "Claude Opus 5.5 · v3 development split, debugging (real)"}
OPEN_WEIGHT_RESULTS = "experiments/phase4_open_weight/results"
OPEN_WEIGHT_LABEL = "Open-weight models · v3 held-out (frozen, real)"
FRONTIER_RESULTS = "experiments/phase7_frontier_family/results"
FRONTIER_LABEL = "Claude Fable 5.2, Sonnet 5.5, Haiku 5.5 · v3 held-out (frozen, real)"


def _abs(p) -> Path:
    p = Path(p)
    return p if p.is_absolute() else REPO / p


def same_path(a, b) -> bool:
    return _abs(a).resolve() == _abs(b).resolve()


# ------------------------------------------------------------------------------------------------ datasets
def dataset_options() -> Dict[str, str]:
    """{key: label}: the frozen benchmark, the shipped sample, then every generated (or precomputed demo) dataset."""
    return {d["key"]: d["label"] for d in datasets()} or {"dataset": "dataset"}


def datasets() -> List[Dict[str, Any]]:
    """Every dataset with a stable `id` (usable in a URL), its folder `key`, a label and its kind."""
    from .factory import store
    out: List[Dict[str, Any]] = []
    env_path = os.environ.get("VISIPROBE_DATASET")
    if env_path and Path(env_path).exists():
        out.append({"id": "env", "key": str(Path(env_path)), "label": f"{Path(env_path).name} (from VISIPROBE_DATASET)", "kind": "external"})
    if (REPO / "dataset_v3").exists():
        out.append({"id": "v3", "key": "dataset_v3", "label": "VisiProbe v3 · frozen benchmark", "kind": "frozen"})
    if (REPO / "dataset").exists():
        out.append({"id": "sample", "key": "dataset", "label": "Sample dataset · ships with the repository", "kind": "sample"})
    for j in store.list_jobs("generation"):
        root = store.path(j, "dataset")
        if j["status"] in ("completed", "partial") and (root / "questions" / "tasks.jsonl").exists():
            pre = store.is_precomputed(j)
            out.append({"id": j["id"], "key": str(root), "label": f"{j['title']} · {'precomputed demo' if pre else 'generated'} · {j['id']}",
                        "kind": "demo" if pre else "generated", "job_id": j["id"], "status": j["status"]})
    return _dedupe(out)


def _dedupe(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """An environment-variable path equal to a known folder keeps its first position but takes the known entry's
    id and label (as the dashboard always showed it)."""
    by_path: Dict[str, Dict[str, Any]] = {}
    unique: List[Dict[str, Any]] = []
    for d in items:
        k = str(_abs(d["key"]).resolve())
        if k not in by_path:
            by_path[k] = d
            unique.append(d)
        elif by_path[k]["id"] == "env":
            by_path[k].update({x: v for x, v in d.items() if x != "key"})
    return unique


def dataset(dataset_id: str) -> Optional[Dict[str, Any]]:
    return next((d for d in datasets() if d["id"] == dataset_id), None)


def dataset_root(dataset_id: str) -> Optional[Path]:
    d = dataset(dataset_id)
    return _abs(d["key"]) if d else None


# ------------------------------------------------------------------------------------------------ results
def _result_id(key: str) -> str:
    if Path(key) == Path(OPEN_WEIGHT_RESULTS):
        return "open_weight"
    if Path(key) == Path(FRONTIER_RESULTS):
        return "frontier_family"
    return re.sub(r"[^A-Za-z0-9_-]+", "_", Path(key).name if not Path(key).is_absolute() else Path(key).name)


def results_folders() -> List[Dict[str, Any]]:
    """Every results folder holding a metrics summary: `id`, folder `key`, label, the dataset root it was made on."""
    from .factory import store
    out: List[Dict[str, Any]] = []
    env_path = os.environ.get("VISIPROBE_RESULTS")
    if env_path and Path(env_path).exists():
        out.append({"id": "env", "key": str(Path(env_path)), "label": f"{Path(env_path).name} (from VISIPROBE_RESULTS)", "source": "external"})
    names = ["results_real", FRONTIER_RESULTS, OPEN_WEIGHT_RESULTS] + sorted(str(d.relative_to(REPO)) for d in REPO.glob("results*")
                                                           if d.is_dir() and d.name != "results_real")
    for d in names:
        if (REPO / d).exists():
            # matched on the full path first: the open-weight folder's own name is "results", like the sample's simulated runs
            label = (OPEN_WEIGHT_LABEL if Path(d) == Path(OPEN_WEIGHT_RESULTS) else FRONTIER_LABEL if Path(d) == Path(FRONTIER_RESULTS)
                     else RESULT_KINDS.get(d, d))
            out.append({"id": _result_id(d), "key": d, "label": label, "source": "stored"})
    for j in store.list_jobs("evaluation"):
        rp = store.path(j, "results")
        if j["status"] in ("completed", "partial") and (rp / "metrics" / "summary.json").exists():
            pre = store.is_precomputed(j)
            out.append({"id": j["id"], "key": str(rp), "label": f"{j['title']} · {'precomputed demo' if pre else 'evaluation job'} · {j['id']}",
                        "source": "demo" if pre else "job", "job_id": j["id"]})
    unique = _dedupe(out)
    for r in unique:
        r["dataset_root"] = made_on_root(r["key"])
        r.update(_kind(r["key"]))
    return unique


def results_folder(results_id: str) -> Optional[Dict[str, Any]]:
    return next((r for r in results_folders() if r["id"] == results_id), None)


def made_on_root(folder) -> Optional[str]:
    """The dataset root (absolute) that the folder's runs were made on, from its run manifests."""
    for f in sorted(_abs(folder).joinpath("runs").glob("*.json"))[:3]:
        try:
            root = Path(json.loads(f.read_text())["dataset"]["root"])
        except (KeyError, ValueError, OSError, TypeError):
            continue
        return str(_abs(root).resolve())
    return None


def _kind(folder) -> Dict[str, Any]:
    """Whether the folder holds real model runs, simulated ones, or both (from its summary, never guessed)."""
    try:
        s = json.loads(_abs(folder).joinpath("metrics", "summary.json").read_text())
    except (OSError, ValueError):
        return {"has_real": False, "has_simulated": False}
    board = s.get("leaderboard", [])
    return {"has_real": any(not r.get("simulated") for r in board), "has_simulated": any(r.get("simulated") for r in board)}


def results_options(dataset_key) -> Tuple[Dict[str, str], Dict[str, str]]:
    """({key: label} made on this dataset, {key: label + '(other dataset)'} for the rest)."""
    target = str(_abs(dataset_key).resolve())
    match, rest = {}, {}
    for r in results_folders():
        if r["dataset_root"] == target:
            match[r["key"]] = r["label"]
        else:
            rest[r["key"]] = f"{r['label']}  (other dataset)"
    return match, rest


def results_for_dataset(dataset_id: str) -> List[Dict[str, Any]]:
    """Results folders made on the dataset with this id."""
    root = dataset_root(dataset_id)
    if root is None:
        return []
    target = str(root.resolve())
    return [r for r in results_folders() if r["dataset_root"] == target]
