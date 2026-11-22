"""The process that runs one job: ``python -m visiprobe.factory.worker <job_id>``.

Takes the job's lock (a second worker for the same job exits at once), runs the stages, and records the outcome. It
never reports success for an operation that failed: any exception ends the job `failed` with the error, a stop request
ends it `cancelled`, problems found by the checks end it `partial`.
"""
from __future__ import annotations

import fcntl
import signal
import sys
import time
import traceback

from . import store


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    job_id = store.check_id(argv[0])
    lock = open(store.job_dir(job_id) / "lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print(f"job {job_id} is already being run by another worker; this one exits", flush=True)
        return 3
    from .generation import Cancelled

    def on_term(signum, frame):
        raise Cancelled()
    signal.signal(signal.SIGTERM, on_term)
    job = store.load(job_id)
    job["status"] = "running"
    if job["sessions"]:
        job["sessions"][-1]["pid"] = __import__("os").getpid()
    store.save(job)
    t0 = time.time()

    def log(msg: str) -> None:
        print(msg, flush=True)
    exit_code = 0
    try:
        if job["kind"] == "generation":
            from . import generation
            result = generation.run(job, log)
        else:
            from . import evaluation
            result = evaluation.run(job, log)
        job = store.load(job_id)
        job["result"] = result
        job["status"] = "partial" if result.get("problems") else "completed"
        job["progress"] = {**job["progress"], "message": "finished" if job["status"] == "completed" else
                           f"finished with {len(result['problems'])} problem(s): " + "; ".join(result["problems"][:3])}
    except Cancelled:
        job = store.load(job_id)
        job["status"] = "cancelled"
        job["progress"]["message"] = "stopped on request; completed work is kept and the job can be resumed"
        log("cancelled")
        exit_code = 1
    except Exception as exc:                                    # recorded, never swallowed
        job = store.load(job_id)
        job["status"] = "failed"
        job["error"] = f"{type(exc).__name__}: {exc}"
        job["progress"]["message"] = job["error"][:300]
        log(traceback.format_exc())
        exit_code = 2
    finally:
        if job.get("sessions"):
            job["sessions"][-1].update({"ended_at": store._now(), "exit": exit_code, "seconds": round(time.time() - t0, 1)})
        store.save(job)
        (store.job_dir(job_id) / "cancel").unlink(missing_ok=True)
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
