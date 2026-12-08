"""Persistent job records for the Task Factory.

Everything the product creates lives under one workspace folder (``VISIPROBE_WORKSPACE``, default ``./workspace``):

    workspace/jobs/<job_id>/job.json      status, progress, configuration, result summary (never secrets)
    workspace/jobs/<job_id>/log.txt       the worker's output
    workspace/jobs/<job_id>/lock          held by the worker while it runs: one worker per job
    workspace/datasets/<job_id>/          a generated dataset
    workspace/evaluations/<job_id>/       an evaluation: subset, frozen protocol, raw replies, predictions, metrics
    workspace/exports/                    downloadable archives

Frozen research assets (dataset_v3/, protocol/, results_real/, experiments/) are never written by this package.

A job runs in its own process (``python -m visiprobe.factory.worker <job_id>``), so the dashboard can be closed and
reopened without stopping it. Status changes are written atomically, so a reader never sees half a file.
"""
from __future__ import annotations

import datetime as _dt
import errno
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

JOB_ID = re.compile(r"^(gen|eval)-\d{8}-\d{6}-[0-9a-f]{4}$")
STATUSES = ("created", "queued", "running", "cancelling", "cancelled", "interrupted", "failed", "partial", "completed")
FINAL = ("cancelled", "interrupted", "failed", "partial", "completed")
RESUMABLE = ("created", "cancelled", "interrupted", "failed", "partial")


from .. import catalog

REPO = catalog.REPO


def workspace() -> Path:
    """The user's workspace, where new jobs are written."""
    return Path(os.environ.get("VISIPROBE_WORKSPACE") or "workspace").resolve()


def demo_workspace() -> Path:
    """A precomputed workspace shipped with the repository (read-only in the product): the demonstration."""
    return Path(os.environ.get("VISIPROBE_DEMO_WORKSPACE") or REPO / "demo" / "workspace").resolve()


def ws_of(job: Dict[str, Any]) -> Path:
    return Path(job.get("_ws") or workspace())


def path(job: Dict[str, Any], key: str) -> Path:
    """Absolute path of one of the job's files; job records store paths relative to their workspace, so a workspace
    (the demonstration, for example) can be moved or shipped."""
    return ws_of(job) / job["paths"][key]


def portable(p) -> str:
    """A path as written into configs, manifests and logs: relative to the repository when this process runs from the
    repository and the path lies inside it (so the records move with a clone, and hold no home directory), absolute
    otherwise."""
    p = Path(p).resolve()
    if Path.cwd().resolve() == REPO:
        try:
            return str(p.relative_to(REPO))
        except ValueError:
            pass
    return str(p)


def is_precomputed(job: Dict[str, Any]) -> bool:
    return ws_of(job).resolve() == demo_workspace()


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def new_job_id(kind: str) -> str:
    if kind not in ("gen", "eval"):
        raise ValueError(f"unknown job kind {kind!r}")
    return f"{kind}-{_dt.datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"


def check_id(job_id: str) -> str:
    """Job ids name folders: accept only the generated form, so no id can point outside the workspace."""
    if not isinstance(job_id, str) or not JOB_ID.match(job_id):
        raise ValueError(f"not a job id: {job_id!r}")
    return job_id


def job_dir(job_id: str) -> Path:
    return workspace() / "jobs" / check_id(job_id)


def dataset_dir(job_id: str) -> Path:
    return workspace() / "datasets" / check_id(job_id)


def evaluation_dir(job_id: str) -> Path:
    return workspace() / "evaluations" / check_id(job_id)


def inside_workspace(path: Path) -> bool:
    try:
        Path(path).resolve().relative_to(workspace())
        return True
    except ValueError:
        return False


def write_json_atomic(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, path)


def save(job: Dict[str, Any]) -> Dict[str, Any]:
    if is_precomputed(job) and os.environ.get("VISIPROBE_WRITE_DEMO") != "1":
        raise PermissionError("the demonstration workspace is read-only")
    job["updated_at"] = _now()
    ws = ws_of(job)
    write_json_atomic(ws / "jobs" / check_id(job["id"]) / "job.json", {k: v for k, v in job.items() if not k.startswith("_")})
    return job


def load(job_id: str) -> Dict[str, Any]:
    """A job from the user's workspace, else from the demonstration workspace."""
    for ws in (workspace(), demo_workspace()):
        f = ws / "jobs" / check_id(job_id) / "job.json"
        if f.exists():
            job = json.loads(f.read_text(encoding="utf-8"))
            job["_ws"] = str(ws)
            return job
    raise FileNotFoundError(f"no job {job_id}")


def _pid_alive(pid: Optional[int]) -> bool:
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
    except OSError as exc:
        return exc.errno == errno.EPERM
    return True


def is_locked(job_id: str) -> bool:
    """True while a worker holds the job's lock (checked by trying to take it, so a crashed worker never blocks)."""
    import fcntl
    lock = job_dir(job_id) / "lock"
    if not lock.exists():
        return False
    with open(lock, "a+") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
        fcntl.flock(fh, fcntl.LOCK_UN)
    return False


def refresh(job: Dict[str, Any]) -> Dict[str, Any]:
    """A job recorded as running whose worker is gone was interrupted (machine restart, kill): say so, never 'running'."""
    if job["status"] in ("queued", "running", "cancelling") and not is_precomputed(job) and not is_locked(job["id"]):
        started = job["sessions"][-1]["started_at"] if job["sessions"] else job["created_at"]
        age = (_dt.datetime.now() - _dt.datetime.fromisoformat(started)).total_seconds()
        if job["status"] != "queued" or age > 120:               # a queued worker has two minutes to take the lock
            job["status"] = "cancelled" if job["status"] == "cancelling" else "interrupted"
            job["progress"]["message"] = "the worker stopped without finishing; the job can be resumed"
            save(job)
    return job


def list_jobs(kind: Optional[str] = None, include_demo: bool = True) -> List[Dict[str, Any]]:
    out, seen = [], set()
    for ws in [workspace()] + ([demo_workspace()] if include_demo else []):
        root = ws / "jobs"
        for d in sorted(root.glob("*"), reverse=True) if root.exists() else []:
            if d.name in seen or not JOB_ID.match(d.name) or not (d / "job.json").exists():
                continue
            try:
                job = json.loads((d / "job.json").read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            job["_ws"] = str(ws)
            job = refresh(job)
            seen.add(d.name)
            if kind is None or job["kind"] == kind:
                out.append(job)
    return out


def start(job_id: str) -> Dict[str, Any]:
    """Start (or resume) the job's worker in a separate process. Refuses if a worker already holds the lock."""
    job = refresh(load(job_id))
    if is_precomputed(job) and os.environ.get("VISIPROBE_WRITE_DEMO") != "1":         # only scripts/build_demo.py sets this
        raise PermissionError("a precomputed demonstration job cannot be re-run; create a new job instead")
    if is_locked(job_id):
        raise RuntimeError(f"job {job_id} is already running")
    if job["status"] not in RESUMABLE:
        raise RuntimeError(f"job {job_id} is {job['status']} and cannot be started")
    limit = int(os.environ.get("VISIPROBE_MAX_JOBS") or 2)
    busy = [j["id"] for j in list_jobs(include_demo=False) if j["status"] in ("queued", "running", "cancelling") and j["id"] != job_id]
    if len(busy) >= limit:
        raise RuntimeError(f"{len(busy)} jobs are already running ({', '.join(busy)}); the limit is {limit} (VISIPROBE_MAX_JOBS). "
                           "Wait for one to finish or stop it.")
    (job_dir(job_id) / "cancel").unlink(missing_ok=True)
    job["status"] = "queued"
    job["error"] = None
    job["sessions"].append({"started_at": _now(), "ended_at": None, "exit": None, "pid": None})
    save(job)
    log = open(job_dir(job_id) / "log.txt", "a", encoding="utf-8")
    log.write(f"\n===== session {len(job['sessions'])} started {_now()} =====\n")
    log.flush()
    env = dict(os.environ)
    env["VISIPROBE_WORKSPACE"] = str(workspace())
    env["PYTHONUNBUFFERED"] = "1"
    proc = subprocess.Popen([sys.executable, "-m", "visiprobe.factory.worker", job_id], stdout=log, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, env=env, start_new_session=True, cwd=os.getcwd())
    job = load(job_id)
    job["sessions"][-1]["pid"] = proc.pid
    return save(job)


def cancel(job_id: str) -> Dict[str, Any]:
    """Ask the worker to stop. Generation stops at the next scene boundary; an evaluation stops after the current
    request. Completed scenes and stored replies are kept, so the job can be resumed."""
    job = refresh(load(job_id))
    if job["status"] not in ("queued", "running"):
        return job
    (job_dir(job_id) / "cancel").write_text(_now())
    job["status"] = "cancelling"
    save(job)
    pid = job["sessions"][-1].get("pid") if job["sessions"] else None
    if pid and _pid_alive(pid):
        try:
            os.kill(int(pid), signal.SIGTERM)
        except OSError:
            pass
    return job


def cancel_requested(job_id: str) -> bool:
    return (job_dir(job_id) / "cancel").exists()


def tail_log(job_id: str, lines: int = 60) -> str:
    p = job_dir(job_id) / "log.txt"
    if not p.exists():
        return ""
    text = p.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(l for l in text[-lines:] if "pybullet build time" not in l)


def wait(job_id: str, timeout: float = 600.0, poll: float = 0.5) -> Dict[str, Any]:
    """Block until the job reaches a final status (for tests and scripts)."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        job = refresh(load(job_id))
        if job["status"] in FINAL:
            return job
        time.sleep(poll)
    raise TimeoutError(f"job {job_id} did not finish in {timeout:.0f} s")
