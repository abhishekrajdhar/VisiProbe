"""Frozen evaluation subsets.

A subset is a fixed, ordered list of task ids drawn from one split of one dataset build, stored with the hash of that
build. Every model is evaluated on exactly these ids, so comparisons are paired by construction and the subset can
be regenerated from (dataset, split, size, seed) alone.

Design (the same for any size; counts scale with `size`):

* Answerable tasks: an equal quota for each of the four reasoning capabilities, a smaller one for the recognition
  control, spread evenly over the three difficulty levels and over fully / partially observable evidence, and over
  as many different base scenes as possible.
* Unobservable tasks are over-sampled relative to the benchmark (20% of the subset against about 10% of the
  benchmark) so that abstention can be measured at all with a few hundred tasks. Two thirds of them come as
  *pairs*: the same question on the unmodified view (answerable) and after a screen hides the decisive object
  (unobservable). Rates within a stratum are unaffected by the over-sampling; pooled numbers must use the stored
  design weights.

The builder never looks at model outputs.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..questions.templates import CATEGORIES, CONTROL_CATEGORY

DIFFICULTIES = ["easy", "medium", "hard"]
DEFAULT_SHARES = {"control": 40 / 300, "capability": 50 / 300, "unobservable": 60 / 300, "paired_share_of_unobservable": 2 / 3}


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _order(seed: int):
    return lambda t: hashlib.sha1(f"{seed}:{t['task_id']}".encode()).hexdigest()


def _round_robin(pools: Dict[Any, List[Dict[str, Any]]], n: int, taken: set, per_scene: Optional[set] = None) -> List[Dict[str, Any]]:
    """Take `n` tasks cycling over the cells of `pools`, preferring scenes not used yet for this quota."""
    out: List[Dict[str, Any]] = []
    cells = sorted(pools)
    used_scenes = per_scene if per_scene is not None else set()
    for relax in (False, True):                     # second pass allows a scene to be reused
        progressed = True
        while len(out) < n and progressed:
            progressed = False
            for cell in cells:
                if len(out) >= n:
                    break
                for t in pools[cell]:
                    if t["task_id"] in taken or (not relax and t["base_scene_id"] in used_scenes):
                        continue
                    out.append(t); taken.add(t["task_id"]); used_scenes.add(t["base_scene_id"])
                    progressed = True
                    break
    return out


def build_subset(tasks: List[Dict[str, Any]], split: str, size: int = 300, seed: int = 7, name: Optional[str] = None,
                 shares: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    shares = {**DEFAULT_SHARES, **(shares or {})}
    pool = sorted((t for t in tasks if t["split"] == split), key=_order(seed))
    if not pool:
        raise ValueError(f"no tasks in split '{split}'")
    q_control = round(size * shares["control"])
    q_cap = round(size * shares["capability"])
    q_unobs = size - q_control - q_cap * len(CATEGORIES)
    n_pairs = round(q_unobs * shares["paired_share_of_unobservable"])
    taken: set = set()
    chosen: List[Tuple[Dict[str, Any], str]] = []

    # 1. paired evidence removal: same question, answerable on view 0 and unobservable behind the full screen
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for t in pool:
        groups[t["qgroup_id"]].append(t)
    pair_pools: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
    pair_of: Dict[str, List[Dict[str, Any]]] = {}
    for gid, ts in groups.items():
        base = next((t for t in ts if t["variant"] == "camera" and t["view"] == "v0" and t["expected_behavior"] == "answer"), None)
        hidden = next((t for t in ts if t["variant"] == "ablation" and t["expected_behavior"] == "abstain"
                       and (t.get("ablation") or {}).get("level") == "full"), None)
        if base is None or hidden is None or base["category"] == CONTROL_CATEGORY:
            continue
        partial = next((t for t in ts if t["variant"] == "ablation" and t["expected_behavior"] == "answer"
                        and (t.get("ablation") or {}).get("level") == "partial"), None)
        pair_pools[(base["category"], base["difficulty"])].append(hidden)
        pair_of[hidden["task_id"]] = [base] + ([partial] if partial else [])
    answerable_count: Counter = Counter()
    for hidden in _round_robin(pair_pools, n_pairs, taken):
        chosen.append((hidden, "paired_unobservable"))
        for t in pair_of[hidden["task_id"]]:
            if answerable_count[t["category"]] < q_cap and t["task_id"] not in taken:
                taken.add(t["task_id"])
                chosen.append((t, "paired_baseline" if t["variant"] == "camera" else "paired_partial"))
                answerable_count[t["category"]] += 1

    # 2. remaining unobservable tasks: prefer ones that occur without any inserted screen
    rest_pools: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
    for t in sorted((t for t in pool if t["expected_behavior"] == "abstain"), key=lambda t: (t["variant"] != "camera", _order(seed)(t))):
        rest_pools[(t["category"], t["difficulty"])].append(t)
    n_have = sum(1 for _, role in chosen if role == "paired_unobservable")
    for t in _round_robin(rest_pools, q_unobs - n_have, taken):
        chosen.append((t, "unobservable"))

    # 3. answerable quotas per capability: an explicit share per difficulty level, then cycling over
    #    evidence condition x view inside each level, on as many different scenes as possible
    for k, (cat, quota) in enumerate([(c, q_cap) for c in CATEGORIES] + [(CONTROL_CATEGORY, q_control)]):
        have = Counter(t["difficulty"] for t, _ in chosen if t["category"] == cat and t["expected_behavior"] == "answer")
        target = {d: quota // 3 for d in DIFFICULTIES}
        for j in range(quota % 3):                      # hand out the remainder, rotating so no level is always favoured
            target[DIFFICULTIES[(k + j) % 3]] += 1
        scenes_used = {t["base_scene_id"] for t, _ in chosen if t["category"] == cat}
        short = 0
        for d in DIFFICULTIES:
            cells: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
            for t in pool:
                if t["category"] == cat and t["expected_behavior"] == "answer" and t["difficulty"] == d:
                    cells[(t["evidence_condition"], t["view"] if t["variant"] == "camera" else "ablation")].append(t)
            need = max(0, target[d] - have[d])
            got = _round_robin(cells, need, taken, scenes_used)
            short += need - len(got)
            chosen.extend((t, "answerable") for t in got)
        if short:                                       # a level ran dry: top up from whatever is left
            cells = defaultdict(list)
            for t in pool:
                if t["category"] == cat and t["expected_behavior"] == "answer":
                    cells[(t["difficulty"], t["evidence_condition"])].append(t)
            chosen.extend((t, "answerable") for t in _round_robin(cells, short, taken, scenes_used))

    chosen.sort(key=lambda pair: pair[0]["task_id"])
    ids = [t["task_id"] for t, _ in chosen]
    # design weights: benchmark share / subset share of each (capability, expected behaviour) stratum
    pop = Counter((t["category"], t["expected_behavior"]) for t in pool)
    sam = Counter((t["category"], t["expected_behavior"]) for t, _ in chosen)
    weights = {t["task_id"]: round((pop[(t["category"], t["expected_behavior"])] / len(pool))
                                   / (sam[(t["category"], t["expected_behavior"])] / len(chosen)), 5) for t, _ in chosen}
    picked = [t for t, _ in chosen]
    cells = Counter((t["category"], t["difficulty"], t["evidence_condition"]) for t in picked)
    return {
        "name": name or f"{split}_{len(ids)}_seed{seed}", "split": split, "seed": seed, "requested_size": size, "size": len(ids),
        "design": {"control_answerable": q_control, "per_capability_answerable": q_cap, "unobservable": q_unobs,
                   "paired_evidence_removal": n_pairs,
                   "note": "unobservable tasks are over-sampled; use `weights` for any number pooled across strata"},
        "task_ids": ids,
        "roles": {t["task_id"]: role for t, role in chosen},
        "weights": weights,
        "composition": {
            "base_scenes": len({t["base_scene_id"] for t in picked}), "images": len({t["image_path"] for t in picked}),
            "by_category": dict(Counter(t["category"] for t in picked)),
            "by_difficulty": dict(Counter(t["difficulty"] for t in picked)),
            "by_evidence_condition": dict(Counter(t["evidence_condition"] for t in picked)),
            "by_expected_behavior": dict(Counter(t["expected_behavior"] for t in picked)),
            "by_view": dict(Counter(t["view"] for t in picked)),
            "by_role": dict(Counter(role for _, role in chosen)),
            "answerable_by_category_and_difficulty": {c: dict(Counter(t["difficulty"] for t in picked if t["category"] == c and t["expected_behavior"] == "answer"))
                                                      for c in CATEGORIES + [CONTROL_CATEGORY]},
            "smallest_cells": sorted(({"category": k[0], "difficulty": k[1], "condition": k[2], "n": v} for k, v in cells.items()),
                                     key=lambda c: c["n"])[:6],
            "paired_groups": sum(1 for _, role in chosen if role == "paired_baseline"),
        },
        "task_ids_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
    }


def write_subset(subset: Dict[str, Any], dataset_root: Path, out_path: Path) -> Path:
    card = json.loads((Path(dataset_root) / "dataset_card.json").read_text(encoding="utf-8"))
    subset = dict(subset)
    subset["dataset"] = {"tasks_sha256": file_sha256(Path(dataset_root) / "questions" / "tasks.jsonl"),
                         "config_hash": card.get("config_hash"), "dataset_version": card.get("dataset_version"),
                         "tasks": card.get("tasks")}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(subset, indent=1), encoding="utf-8")
    return out_path


def load_subset(path: Path, dataset_root: Path, tasks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Resolve a frozen subset against a dataset. Refuses a dataset whose task file differs from the frozen one."""
    subset = json.loads(Path(path).read_text(encoding="utf-8"))
    actual = file_sha256(Path(dataset_root) / "questions" / "tasks.jsonl")
    frozen = (subset.get("dataset") or {}).get("tasks_sha256")
    if frozen and frozen != actual:
        raise ValueError(f"subset {path} was frozen for a different dataset build (tasks.jsonl sha256 {frozen[:12]}..., "
                         f"found {actual[:12]}...)")
    by_id = {t["task_id"]: t for t in tasks}
    missing = [i for i in subset["task_ids"] if i not in by_id]
    if missing:
        raise ValueError(f"{len(missing)} subset task ids are not in the dataset, e.g. {missing[:3]}")
    return [by_id[i] for i in subset["task_ids"]], subset
