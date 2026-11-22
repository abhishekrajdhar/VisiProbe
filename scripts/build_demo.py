"""Rebuild the precomputed demonstration workspace (demo/workspace) with the Task Factory itself.

    python scripts/build_demo.py

What it contains, all produced by ordinary jobs (no hand-edited result):
  * a generation job: 4 base scenes (easy, medium, hard, easy), every task family, unobservable-evidence tasks,
    fault injection; seed 20261122;
  * an evaluation job on 40 test tasks of it, with and without the image: SIMULATED models only (mock provider). These
    are pipeline checks, labelled SIMULATED everywhere; they are not model results.
The dashboard lists these jobs as "precomputed demo" and cannot re-run or change them.

The demo also holds one live Claude Opus 5.5 evaluation (20 test tasks of the generated dataset, with and without the
image, real API requests), run once through the Evaluate page's code path on 2026-11-22. This script does not make
paid requests, so it refuses to rebuild while such a job exists (it would delete it); --discard-real-results overrides.
"""
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo" / "workspace"


def real_model_jobs() -> list:
    """Evaluation jobs in the demo that sent requests to a real model (they cost money and cannot be re-created
    identically, since a hosted model's replies vary)."""
    import json
    out = []
    for f in sorted((DEMO / "jobs").glob("eval-*/job.json")):
        job = json.loads(f.read_text())
        if (job.get("config") or {}).get("real_models"):
            out.append(f"{job['id']} ({', '.join(job['config']['real_models'])})")
    return out


def main() -> int:
    os.chdir(ROOT)                      # job records then hold repository-relative paths, never a home directory
    real = real_model_jobs() if DEMO.exists() else []
    if real and "--discard-real-results" not in sys.argv[1:]:
        print("refusing to rebuild: the demo holds real-model evaluations, which depend on the current generated dataset "
              "and would be deleted: " + "; ".join(real) + ". Pass --discard-real-results to rebuild anyway.")
        return 2
    if DEMO.exists():
        shutil.rmtree(DEMO)
    DEMO.mkdir(parents=True)
    os.environ.update({"VISIPROBE_WORKSPACE": str(DEMO), "VISIPROBE_DEMO_WORKSPACE": str(DEMO), "VISIPROBE_WRITE_DEMO": "1"})
    sys.path.insert(0, str(ROOT / "src"))
    from visiprobe import factory
    from visiprobe.factory import evaluation as E
    from visiprobe.factory import store
    g = factory.create_generation_job({"name": "demo-warehouse", "scenes": 4, "seed": 20261122, "fault_injection": True})
    store.start(g["id"])
    g = store.wait(g["id"], 1800)
    print("generation", g["id"], g["status"], (g.get("result") or {}).get("problems"), g.get("error"))
    if g["status"] != "completed":
        return 1
    e = E.create_job({"dataset": g["id"], "split": "test", "size": 40, "models": ["SIMULATED-oracle", "SIMULATED-A", "SIMULATED-B"], "image_withheld": True,
                      "title": "Pipeline check: simulated models (not model results)"})
    store.start(e["id"])
    e = store.wait(e["id"], 1800)
    print("evaluation", e["id"], e["status"], (e.get("result") or {}).get("problems"), e.get("error"))
    for p in DEMO.rglob("*"):                      # nothing transient in the shipped copy
        if p.name in ("lock", "cancel") or p.name.endswith(".tmp"):
            p.unlink()
    return 0 if e["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
