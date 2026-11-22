"""Downloadable archives of a dataset or an evaluation, each with a SHA256SUMS file and a short README.

A dataset archive holds what is needed to use and audit the benchmark: tasks.jsonl (accepted), rejected.jsonl and the
per-scene candidate files, images, annotations (masks, depth, scene metadata), splits, the validation report, the
fault-injection report and the dataset card; plus tasks.csv for a quick look. An evaluation archive holds the sample,
the frozen protocol, the evaluation configuration, every raw reply, predictions and metrics.

Secrets never enter an archive: `.env`, key files and anything outside the source folder are excluded, and a test
scans the archive for key-like strings.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from . import store

EXCLUDE_NAMES = {".env", ".DS_Store", "lock", "cancel"}
EXCLUDE_SUFFIXES = {".pem", ".key", ".tmp"}


def _files(root: Path, parts: Iterable[str]) -> List[Path]:
    out = []
    for part in parts:
        p = root / part
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            out += sorted(q for q in p.rglob("*") if q.is_file())
    return [p for p in out if p.name not in EXCLUDE_NAMES and p.suffix not in EXCLUDE_SUFFIXES and not p.name.startswith(".")]


def _tasks_csv(root: Path) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["task_id", "split", "category", "template", "difficulty", "evidence_condition", "expected_behavior", "image_path", "question", "options", "reference_answer"])
    for line in (root / "questions" / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            t = json.loads(line)
            w.writerow([t["task_id"], t["split"], t["category"], t["template"], t["difficulty"], t["evidence_condition"], t["expected_behavior"],
                        t["image_path"], t["question"], " | ".join(t["options"]), t["reference_answer"]])
    return buf.getvalue().encode("utf-8")


DATASET_README = """VisiProbe dataset export
========================
questions/tasks.jsonl            accepted tasks (one JSON object per line): question, options, reference answer,
                                 expected behaviour (answer or abstain), evidence, validation checks, split
questions/rejected.jsonl         rejected candidates with the stage, reasons and failed checks
questions/by_scene/*.jsonl       every generated candidate, accepted or not
images/<scene_id>.png            the image a model is shown (labelled render)
annotations/<scene>/...          scene metadata, instance masks and depth maps (simulator data: never shown to a model)
splits/{dev,test}.json           scene-level split
validation_report.json, .md      validation statistics; validator_selftest.* fault injection
dataset_card.json                versions, configuration and its hash
factory_summary.json             the Task Factory's checks for this build (if built by it)
tasks.csv                        the accepted tasks in a spreadsheet-friendly form
SHA256SUMS                       checksum of every file in this archive
A model is sent only the image and the question with its options; everything else is ground truth or metadata.
"""

EVAL_README = """VisiProbe evaluation export
===========================
subset.json         the tasks evaluated (same for every model in the job)
protocol.json       frozen before any request: dataset hash, prompt, model settings, sample, code hashes
eval.yaml           the evaluation configuration (no credentials)
raw_responses/      every request and reply, as stored
predictions/        parsed answers and outcomes per task
metrics/            metrics per run and the leaderboard (summary.json)
runs/               run records: counts of calls, cached replies, failures; token use
SHA256SUMS          checksum of every file in this archive
Runs marked simulated were produced by the mock provider: they are pipeline checks, not model results.
"""


def build_zip(files: Dict[str, bytes | Path], out_path: Path) -> Dict[str, object]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sums = []
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for arc, src in sorted(files.items()):
            data = src if isinstance(src, (bytes, bytearray)) else Path(src).read_bytes()
            z.writestr(arc, data)
            sums.append(f"{hashlib.sha256(data).hexdigest()}  {arc}")
        z.writestr("SHA256SUMS", "\n".join(sums) + "\n")
    return {"path": str(out_path), "files": len(files) + 1, "bytes": out_path.stat().st_size}


def export_dataset(root: Path, name: str, out_dir: Optional[Path] = None) -> Dict[str, object]:
    root = Path(root).resolve()
    if not (root / "questions" / "tasks.jsonl").exists():
        raise FileNotFoundError(f"no dataset at {root}")
    parts = ["questions", "images", "annotations", "splits", "validation_report.json", "VALIDATION_REPORT.md", "validator_selftest.json",
             "VALIDATOR_SELFTEST.md", "dataset_card.json", "factory_summary.json"]
    files: Dict[str, bytes | Path] = {str(p.relative_to(root)): p for p in _files(root, parts)}
    files["tasks.csv"] = _tasks_csv(root)
    files["README.txt"] = DATASET_README.encode()
    out = (out_dir or store.workspace() / "exports") / f"{name}_dataset.zip"
    return build_zip(files, out)


def export_evaluation(results: Path, name: str, out_dir: Optional[Path] = None) -> Dict[str, object]:
    results = Path(results).resolve()
    parts = ["subset.json", "protocol.json", "eval.yaml", "raw_responses", "predictions", "metrics", "runs", "failures"]
    files: Dict[str, bytes | Path] = {str(p.relative_to(results)): p for p in _files(results, parts)}
    files["README.txt"] = EVAL_README.encode()
    out = (out_dir or store.workspace() / "exports") / f"{name}_evaluation.zip"
    return build_zip(files, out)


def verify_zip(path: Path) -> Dict[str, object]:
    """Re-read an archive: every checksum matches, tasks parse, every task's image is inside."""
    problems = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        sums = dict(reversed(line.split("  ", 1)) for line in z.read("SHA256SUMS").decode().splitlines() if line.strip())
        for arc, digest in sums.items():
            if arc not in names:
                problems.append(f"listed but missing: {arc}")
            elif hashlib.sha256(z.read(arc)).hexdigest() != digest:
                problems.append(f"checksum differs: {arc}")
        n_tasks = 0
        if "questions/tasks.jsonl" in names:
            for line in z.read("questions/tasks.jsonl").decode().splitlines():
                if line.strip():
                    t = json.loads(line)
                    n_tasks += 1
                    if t["image_path"] not in names:
                        problems.append(f"image missing for {t['task_id']}: {t['image_path']}")
        secret_like = [n for n in names if n.endswith(".env") or "secret" in n.lower()]
        problems += [f"secret-like file: {n}" for n in secret_like]
    return {"ok": not problems, "files": len(names), "tasks": n_tasks, "problems": problems[:20]}
