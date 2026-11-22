"""Render every dashboard page headless for each dataset and report exceptions.

    .venv/bin/python scripts/check_dashboard_pages.py [dataset ...]

With no arguments it checks the frozen v3 build (with its real results), the sample dataset and the demo
workspace's generated dataset, and then every results folder (simulated, real, open-weight, demo evaluation) on the
pages that show results, each with the dataset it was made on. Nothing is written; no model is called. Exit code 1 if
any page raised.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_factory import ALL_PAGES  # noqa: E402  the single list of pages, checked against the navigation

RESULT_PAGES = ["Overview", "Leaderboard", "Model Comparison", "Task Explorer", "Reliability", "Failure Analysis",
                "Export", "Reproducibility"]


def default_datasets() -> list[Path]:
    out = [ROOT / "dataset_v3", ROOT / "dataset"]
    out += sorted((ROOT / "demo" / "workspace" / "datasets").glob("gen-*"))
    return [p for p in out if (p / "questions" / "tasks.jsonl").exists() or (p / "tasks.jsonl").exists()]


def results_folders() -> list[tuple[Path, Path]]:
    """(results folder, dataset it was made on) for every folder holding a metrics summary."""
    import json
    cands = [p for p in ROOT.glob("results*") if p.is_dir()] + [ROOT / "experiments/phase4_open_weight/results"]
    cands += sorted((ROOT / "demo" / "workspace" / "evaluations").glob("eval-*"))
    out = []
    for folder in cands:
        if not (folder / "metrics" / "summary.json").exists():
            continue
        for f in sorted((folder / "runs").glob("*.json"))[:1]:
            root = Path(json.loads(f.read_text())["dataset"]["root"])
            out.append((folder, root if root.is_absolute() else ROOT / root))
    return out


def render(page: str) -> list[str]:
    from streamlit.testing.v1 import AppTest
    os.environ["VISIPROBE_PAGE"] = page
    at = AppTest.from_file(str(ROOT / "src/visiprobe/dashboard/app.py"), default_timeout=300)
    at.run()
    errs = [str(e.value).splitlines()[0][:160] for e in at.exception]
    want = os.environ.get("VISIPROBE_RESULTS")
    if want and not errs and Path(at.session_state["results_choice"]) != Path(want):
        errs = [f"selected results {at.session_state['results_choice']}, not {want}"]
    return errs


def main(argv: list[str]) -> int:
    datasets = [Path(a).resolve() for a in argv] or default_datasets()
    if not datasets:
        print("no dataset found to check")
        return 1
    os.chdir(ROOT)
    failures = 0
    renders = 0
    for ds in datasets:
        os.environ["VISIPROBE_DATASET"] = str(ds)
        for page in ALL_PAGES:
            t0 = time.time()
            errs = render(page)
            renders += 1
            failures += bool(errs)
            print(f"{ds.relative_to(ROOT)!s:50} {'(default results)':45} {page:26} {'OK' if not errs else 'EXCEPTION'} "
                  f"{time.time() - t0:5.1f}s" + (f"  {errs}" if errs else ""), flush=True)
    if not argv:
        for folder, ds in results_folders():
            os.environ["VISIPROBE_DATASET"], os.environ["VISIPROBE_RESULTS"] = str(ds), str(folder.relative_to(ROOT))
            for page in RESULT_PAGES:
                t0 = time.time()
                errs = render(page)
                renders += 1
                failures += bool(errs)
                print(f"{ds.resolve().relative_to(ROOT)!s:50} {str(folder.relative_to(ROOT)):45} {page:26} "
                      f"{'OK' if not errs else 'EXCEPTION'} {time.time() - t0:5.1f}s" + (f"  {errs}" if errs else ""), flush=True)
        os.environ.pop("VISIPROBE_RESULTS", None)
    print(f"\n{renders} renders, {failures} with an exception")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
