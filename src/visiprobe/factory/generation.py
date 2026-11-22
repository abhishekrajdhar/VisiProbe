"""A generation job: scenes -> images -> candidate questions -> validation -> assembled dataset -> checks.

Stages, each recorded in the job file as it runs:

  1. generate      one base scene at a time (or a pool of workers); a scene already built with the same configuration
                   is reused, so a cancelled or interrupted job resumes where it stopped
  2. assemble      merge per-scene candidates into tasks.jsonl, rejected.jsonl and the validation report
  3. revalidate    every check re-run from the files on disk, verdicts compared with the stored ones
  4. faults        fault injection: deliberately broken data must be caught by the validator (optional)
  5. integrity     unique task ids, every task's image present and the one its scene renders, references among the
                   options, what the model would be sent, and the first scene rebuilt from its seed

The job ends `completed` only if every stage succeeded and every check holds; `partial` if the dataset was assembled
but something failed (which, is recorded); `failed` if no dataset could be assembled.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List

import yaml

from ..config import config_hash, dataset_root, load_config
from . import store


class Cancelled(BaseException):
    """Raised at a safe point when the user asked the job to stop."""


def load_job_config(job: Dict[str, Any]) -> Dict[str, Any]:
    path = store.path(job, "config")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    cfg = load_config(str(path))
    cfg["factory"] = raw.get("factory") or {}
    cfg["dataset"]["root"] = store.portable(store.path(job, "dataset"))
    return cfg


def _progress(job, stage, done, total, message, extra=None):
    job["progress"] = {"stage": stage, "done": done, "total": total, "message": message, **(extra or {})}
    store.save(job)


def _hash_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def stage_generate(job, cfg, log: Callable[[str], None], cancelled: Callable[[], bool]) -> List[Dict[str, Any]]:
    from ..pipeline import _line, _worker
    n = int(cfg["dataset"]["num_base_scenes"])
    workers = int((cfg.get("factory") or {}).get("form", {}).get("workers", 1))
    results: List[Dict[str, Any]] = []
    counts = Counter()
    import time
    t0 = time.time()

    def record(man):
        results.append(man)
        counts["resumed" if man.get("resumed") else man.get("status", "error")] += 1
        line = _line(len(results), n, man, t0)
        log(line)
        _progress(job, "generate", len(results), n, line, {"scenes_ok": counts["ok"] + counts["resumed"], "scenes_failed": counts["error"] + counts["rejected"],
                                                            "scenes_resumed": counts["resumed"]})
    _progress(job, "generate", 0, n, f"generating {n} base scenes")
    if workers > 1:
        import multiprocessing as mp
        pool = mp.get_context("spawn").Pool(workers)
        try:
            for man in pool.imap_unordered(_worker, [(i, cfg) for i in range(n)]):
                record(man)
                if cancelled():
                    raise Cancelled()
            pool.close()
        finally:
            pool.terminate()
            pool.join()
    else:
        for i in range(n):
            if cancelled():
                raise Cancelled()
            record(_worker((i, cfg)))
    return sorted(results, key=lambda m: m["index"])


def stage_integrity(cfg, root: Path) -> Dict[str, Any]:
    from ..evaluation.prompts import build_user_prompt
    from ..pipeline import build_base_scene, read_jsonl
    tasks = read_jsonl(root / "questions" / "tasks.jsonl")
    checks: Dict[str, Any] = {}
    ids = [t["task_id"] for t in tasks]
    checks["task_ids_unique"] = {"ok": len(ids) == len(set(ids)), "tasks": len(ids)}
    src = [t["source_id"] for t in tasks]
    checks["source_ids_unique"] = {"ok": len(src) == len(set(src))}
    missing = [t["task_id"] for t in tasks if not (root / t["image_path"]).exists()]
    wrong_img = [t["task_id"] for t in tasks if Path(t["image_path"]).stem != t["scene_id"]]
    no_ann = [t["task_id"] for t in tasks if not (root / "annotations" / t["base_scene_id"] / f"{t['scene_id']}.json").exists()]
    checks["images_present_and_matching_their_scene"] = {"ok": not missing and not wrong_img and not no_ann, "missing_image": missing[:10],
                                                         "image_not_of_the_task_scene": wrong_img[:10], "missing_annotation": no_ann[:10]}
    bad_ref = [t["task_id"] for t in tasks if t["expected_behavior"] == "answer" and t["reference_answer"] not in t["options"]]
    checks["references_among_options"] = {"ok": not bad_ref, "problems": bad_ref[:10]}
    dup = Counter((t["image_path"], t["question"], tuple(t["options"])) for t in tasks)
    checks["no_duplicate_questions_on_one_image"] = {"ok": all(v == 1 for v in dup.values()), "duplicates": sum(v - 1 for v in dup.values() if v > 1)}
    # what a model receives: the image file and this text, nothing from the simulator
    leaks = []
    for t in tasks:
        prompt = build_user_prompt(t)
        expect = f"Question: {t['question']}\nOptions:\n" + "\n".join(f"{i}) {o}" for i, o in enumerate(t["options"], 1))
        if prompt != expect:
            leaks.append(t["task_id"])
    checks["model_input_is_question_options_and_image_only"] = {"ok": not leaks, "tasks_checked": len(tasks), "problems": leaks[:10]}
    # reproducibility: rebuild the first scene from its seed in memory and compare with what is stored
    man0 = root / "annotations" / "s0000" / "manifest.json"
    if man0.exists():
        stored = json.loads(man0.read_text())
        live = build_base_scene(0, cfg, persist=False)
        same = []
        for sid in stored.get("scene_ids", []):
            ann_stored = json.loads((root / "annotations" / "s0000" / f"{sid}.json").read_text())
            ctx = next((c for c in live.get("contexts", []) if c.scene.scene_id == sid), None)
            same.append(ctx is not None and json.dumps(ctx.ann["objects"], sort_keys=True, default=str) == json.dumps(ann_stored["objects"], sort_keys=True, default=str))
        checks["seed_reproduces_scene"] = {"ok": bool(same) and all(same), "scene": "s0000", "views_compared": len(same), "views_identical": sum(same)}
    return checks


def run(job: Dict[str, Any], log: Callable[[str], None]) -> Dict[str, Any]:
    from ..dataset import finalize_dataset, revalidate
    from ..pipeline import read_jsonl, write_json
    cfg = load_job_config(job)
    root = dataset_root(cfg).resolve()
    if not store.inside_workspace(root):
        raise RuntimeError(f"refusing to write outside the workspace: {root}")
    cancelled = lambda: store.cancel_requested(job["id"])  # noqa: E731
    log(f"dataset {store.portable(root)} | config {config_hash(cfg)} | seed {cfg['dataset']['base_seed']} | {cfg['dataset']['num_base_scenes']} scenes")
    problems: List[str] = []
    mans = stage_generate(job, cfg, log, cancelled)
    failed = [m for m in mans if m.get("status") != "ok"]
    for m in failed:
        problems.append(f"scene {m['base_scene_id']}: {m.get('status')} {str(m.get('error') or m.get('rejected_attempts'))[:200]}")
    if len(failed) == len(mans):
        raise RuntimeError("no base scene could be generated: " + "; ".join(problems[:3]))
    if cancelled():
        raise Cancelled()
    _progress(job, "assemble", 0, 1, "merging candidates, rejecting duplicates and rebalancing answers")
    rep = finalize_dataset(cfg)
    log(f"assembled: {rep['questions']['final_benchmark_tasks']} tasks from {rep['questions']['candidates_generated']} candidates")
    if cancelled():
        raise Cancelled()
    _progress(job, "revalidate", 0, 1, "re-running every validation check from the files on disk")
    rv = revalidate(cfg)
    log(f"revalidated: {rv['reproduced']}/{rv['tasks_rechecked']} verdicts reproduced")
    if rv["not_reproduced"]:
        problems.append(f"{rv['not_reproduced']} stored verdicts were not reproduced from disk")
    faults = None
    if (cfg.get("factory") or {}).get("form", {}).get("fault_injection", True):
        if cancelled():
            raise Cancelled()
        from ..validation.selftest import run_selftest, selftest_markdown
        _progress(job, "faults", 0, 1, "fault injection: breaking data on purpose and checking the validator catches it")
        faults = run_selftest(cfg, n_scenes=min(2, int(cfg["dataset"]["num_base_scenes"])))
        write_json(root / "validator_selftest.json", faults)
        (root / "VALIDATOR_SELFTEST.md").write_text(selftest_markdown(faults), encoding="utf-8")
        missed = [k for k, f in faults["faults"].items() if f["injected"] and f["detected"] < f["injected"]]
        if missed or faults["control"]["rejected"]:
            problems.append(f"fault injection: missed {missed}, clean controls rejected {faults['control']['rejected']}")
        log("fault injection: " + ", ".join(f"{k} {f['detected']}/{f['injected']}" for k, f in faults["faults"].items()))
    _progress(job, "integrity", 0, 1, "task ids, images, references, model inputs, seed reproducibility")
    integ = stage_integrity(cfg, root)
    for name, c in integ.items():
        if not c["ok"]:
            problems.append(f"integrity check failed: {name}")
    log("integrity: " + ", ".join(f"{k} {'ok' if v['ok'] else 'FAILED'}" for k, v in integ.items()))
    q = rep["questions"]
    tasks = read_jsonl(root / "questions" / "tasks.jsonl")
    by_scene = [t for m in mans if m.get("status") == "ok" for t in read_jsonl(root / "questions" / "by_scene" / f"{m['base_scene_id']}.jsonl")]
    selected_ids = [t["task_id"] for t in by_scene if t.get("selected")]
    summary = {
        "dataset_root": job["paths"]["dataset"], "config_hash": config_hash(cfg), "seed": cfg["dataset"]["base_seed"],
        "scenes": {"requested": len(mans), "ok": len(mans) - len(failed), "failed": len(failed), "resumed": sum(1 for m in mans if m.get("resumed"))},
        "images": rep["scenes"]["rendered_views"],
        "candidates": q["candidates_generated"], "passed_validation": q["passed_validation"], "rejected": q["rejected"],
        "acceptance_rate": q["validation_success_rate"], "accepted_tasks": q["final_benchmark_tasks"],
        "rejections_by_stage": q["rejections_by_stage"], "rejection_reasons": q["rejection_reasons"],
        "observability_failure_rate": (q["rejections_by_stage"].get("observability", 0) / q["candidates_generated"]) if q["candidates_generated"] else None,
        "duplicate_candidates_removed": len(selected_ids) - len(set(selected_ids)),
        "selected_for_dataset": q["selected_for_benchmark"], "removed_by_language_prior_rebalance": q["removed_by_language_prior_rebalance"],
        "excluded_by_configuration": (rep.get("factory_selection") or {}).get("candidates_of_other_families_or_unobservable", 0),
        "by_family": dict(Counter(t["category"] for t in tasks)), "by_difficulty": dict(Counter(t["difficulty"] for t in tasks)),
        "by_evidence": dict(Counter(t["evidence_condition"] for t in tasks)), "by_template": dict(Counter(t["template"] for t in tasks)),
        "by_split": dict(Counter(t["split"] for t in tasks)), "questions_with_several_views": sum(1 for v in Counter(t["qgroup_id"] for t in tasks).values() if v > 1),
        "revalidation": {"rechecked": rv["tasks_rechecked"], "reproduced": rv["reproduced"], "not_reproduced": rv["not_reproduced"]},
        "fault_injection": None if faults is None else {k: {"injected": f["injected"], "detected": f["detected"]} for k, f in faults["faults"].items()}
                                                       | {"clean_controls_rejected": faults["control"]["rejected"]},
        "integrity": integ, "problems": problems,
        "tasks_sha256": _hash_file(root / "questions" / "tasks.jsonl"),
    }
    write_json(root / "factory_summary.json", summary)
    return summary
