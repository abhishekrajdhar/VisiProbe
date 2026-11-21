"""Build notebooks/visiprobe_kaggle.ipynb from the cells below (keeps the notebook reviewable as plain Python).

    python scripts/make_notebook.py              # write the notebook
    python scripts/make_notebook.py --dry-run    # execute the code cells locally with environment overrides

The code cells contain no shell magics, so the notebook runs unattended (`kaggle kernels push`) and the same
cells can be executed outside Jupyter for a dry run.
"""
import os
import sys
from pathlib import Path

import nbformat as nbf

CELLS = [
    ("md", """# VisiProbe on Kaggle

A synthetic visual reasoning benchmark for frontier multimodal models (warehouse robotics).

This notebook runs the whole pipeline unattended: environment check, tests, **full dataset generation** (150 base scenes,
about 750 images), validator fault injection, re-validation from disk, model evaluation, metrics, figures, the research
report and a single-scene demo.

**Compute.** Everything except model inference is CPU-only and deterministic, so the notebook is meant to run with the
accelerator **off**. Generation is resumable within a session: re-running the generation cell skips finished scenes.

**Source.** Attach the project source as a Kaggle dataset named `visiprobe-src` (`scripts/package_for_kaggle.sh` builds
the zip), or set `SOURCE_GIT_URL` below.

**Models.** To evaluate real models, add `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` and/or `GEMINI_API_KEY` under
*Add-ons > Secrets* and set the model ids in `configs/eval.yaml`. Keys are read into environment variables and never
written to disk. With no key present the notebook runs the **simulated** provider, whose results are labelled SIMULATED
and are not findings.

**Outputs** (in `/kaggle/working`): `summary.json`, `logs/`, the validation reports, the research report with figures,
demo panels, and `visiprobe_dataset.zip` / `visiprobe_results.zip`."""),
    ("code", """import glob, json, multiprocessing, os, platform, shutil, subprocess, sys, time
from pathlib import Path

SOURCE_GIT_URL = ""                  # optional: clone this instead of using the attached dataset
ON_KAGGLE = Path("/kaggle/working").exists()
OUT = Path("/kaggle/working") if ON_KAGGLE else Path(os.environ.get("VISIPROBE_NB_OUT", "visiprobe_nb_out")).resolve()
WORK = (Path("/kaggle/temp") if ON_KAGGLE else OUT / "_work") / "VisiProbe"      # scratch: thousands of files stay out of the outputs
LOGS = OUT / "logs"
LOGS.mkdir(parents=True, exist_ok=True)
N_SCENES = int(os.environ.get("VISIPROBE_NB_SCENES", "0"))      # 0 = the full config; a small number gives a quick dry run
T_START = time.time()

if not (WORK / "pyproject.toml").exists():
    WORK.parent.mkdir(parents=True, exist_ok=True)
    local = os.environ.get("VISIPROBE_SRC")
    if SOURCE_GIT_URL:
        subprocess.run(["git", "clone", "--depth", "1", SOURCE_GIT_URL, str(WORK)], check=True)
    elif local:
        shutil.copytree(local, WORK, ignore=shutil.ignore_patterns(".venv*", ".git", "dataset*", "results", "dist", "__pycache__", "*.egg-info"))
    else:
        found = glob.glob("/kaggle/input/**/pyproject.toml", recursive=True) + glob.glob("/kaggle/input/**/visiprobe-src.zip", recursive=True)
        if not found:
            for p in sorted(glob.glob("/kaggle/input/**", recursive=True))[:60]:
                print(p)
            raise SystemExit("Source not found: attach the 'visiprobe-src' dataset or set SOURCE_GIT_URL")
        src = Path(found[0])
        if src.suffix == ".zip":
            shutil.unpack_archive(str(src), str(WORK))
        else:
            shutil.copytree(src.parent, WORK)
os.chdir(WORK)
print("project root:", WORK, "| outputs:", OUT)

STEPS = {}
def run(name, cmd, tail=12, env=None):
    \"\"\"Run a shell command in the project root, keep its full log, print the last lines, record time and exit code.\"\"\"
    t0 = time.time()
    log = LOGS / f"{name}.txt"
    with open(log, "w") as fh:
        proc = subprocess.run(cmd, shell=True, stdout=fh, stderr=subprocess.STDOUT, cwd=WORK, env={**os.environ, **(env or {})})
    STEPS[name] = {"seconds": round(time.time() - t0, 1), "exit_code": proc.returncode}
    lines = [l for l in log.read_text(errors="replace").splitlines() if "pybullet build time" not in l]
    print("\\n".join(lines[-tail:]))
    print(f"--- [{name}] exit {proc.returncode} in {STEPS[name]['seconds']} s")
    return proc.returncode

PY = sys.executable
VP = f"{PY} -m visiprobe.cli"
try:
    from IPython.display import Image as IPImage
except Exception:          # plain Python (dry run outside Jupyter)
    IPImage = lambda **kw: None
def show(*items):
    try:
        from IPython.display import display
        for it in items:
            display(it)
    except Exception:
        pass"""),
    ("code", """# Install. PyBullet may compile from source (a few minutes). If it cannot be installed the pipeline still runs with the
# geometric sampling fallback, and the validation report records which backend was used.
if os.environ.get("VISIPROBE_SKIP_INSTALL") != "1":
    run("00_install", f"{PY} -m pip install -q -e . 'anthropic>=1.0' pytest", tail=4)
    run("00_install_pybullet", f"{PY} -m pip install -q pybullet", tail=3)
ENV = {"python": platform.python_version(), "platform": platform.platform(), "cpus": multiprocessing.cpu_count()}
import importlib
importlib.invalidate_caches()
try:
    import pybullet  # noqa: F401
    ENV["pybullet"] = True
except Exception as exc:
    ENV["pybullet"] = False
    print("pybullet NOT available -> geometric sampling fallback:", str(exc)[:200])
gpu = subprocess.run("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader", shell=True, capture_output=True, text=True)
ENV["gpu"] = gpu.stdout.strip() or "none (not needed)"
ENV["blender"] = shutil.which("blender") or "not installed (reference NumPy renderer)"
print(json.dumps(ENV, indent=1))"""),
    ("md", """## 1. Self-check

Unit tests and a tiny end-to-end run in a temporary directory."""),
    ("code", """run("01_pytest", f"{PY} -m pytest -rs", tail=6)
run("02_smoke", f"{VP} smoke --scenes 2", tail=2)"""),
    ("md", """## 2. Optional: Blender renderer

Leave `USE_BLENDER = False` for the deterministic NumPy reference renderer (identical on every machine). With `True`, a
Blender release is downloaded and used for the RGB image; ground-truth masks still come from the reference rasteriser,
and a Blender image is accepted only if its silhouettes agree with those masks. If Eevee cannot get a GPU context the
script falls back to Cycles, and if Blender fails altogether the pipeline falls back to NumPy."""),
    ("code", """USE_BLENDER = False
BLENDER_URL = "https://download.blender.org/release/Blender4.2/blender-4.2.3-linux-x64.tar.xz"
RENDER_BACKEND = "numpy"
if USE_BLENDER and ON_KAGGLE:
    bdir = Path("/kaggle/temp/blender")
    if not shutil.which("blender") and not (bdir / "blender").exists():
        bdir.mkdir(parents=True, exist_ok=True)
        run("03_blender_download", f"wget -q {BLENDER_URL} -O /kaggle/temp/blender.tar.xz && tar -xf /kaggle/temp/blender.tar.xz -C {bdir} --strip-components=1", tail=3)
    os.environ["BLENDER_BIN"] = shutil.which("blender") or str(bdir / "blender")
    RENDER_BACKEND = "auto"
print("render backend:", RENDER_BACKEND)"""),
    ("md", """## 3. Generate the benchmark

150 base scenes x (3 cameras + 2 evidence-ablation variants). `--start` / `--count` select a range of base scenes, and
finished scenes are skipped on a re-run."""),
    ("code", """import yaml
CONFIG = "configs/kaggle_full.yaml"
WORKERS = max(1, multiprocessing.cpu_count())
count = f"--count {N_SCENES}" if N_SCENES else ""
run("04_generate", f"{VP} generate --config {CONFIG} --workers {WORKERS} --backend {RENDER_BACKEND} {count}", tail=8)
root = (WORK / yaml.safe_load(open(CONFIG))["dataset"]["root"]).resolve()
print("dataset root:", root)"""),
    ("code", """# Validity evidence: (a) inject deliberate faults and count detections, (b) re-run every check on the stored files.
run("05_validator_selftest", f"{VP} selftest --config {CONFIG} --scenes 3", tail=14)
run("06_revalidate_from_disk", f"{VP} validate --config {CONFIG}", tail=2)"""),
    ("code", """print((root / "VALIDATION_REPORT.md").read_text()[:6000])
tasks = [json.loads(l) for l in open(root / "questions" / "tasks.jsonl")]
print(len(tasks), "validated tasks")
shown = set()
for t in tasks:
    if t["category"] in shown or t["view"] != "v0":
        continue
    shown.add(t["category"])
    show(IPImage(filename=str(root / t["image_path"]), width=720))
    print(f"[{t['category']} / {t['difficulty']}] {t['question']}\\n  options: {t['options']}\\n  reference: {t['reference_answer']}  (method: {t['verification_method']})\\n")
    if len(shown) == 4:
        break"""),
    ("md", """## 4. Evaluate models

**Cost.** One request per task per model: about 1,100 input tokens (image + prompt) and under 150 visible output tokens.
`MAX_TASKS` evaluates a stratified subset first. Real models run only when a key is present in Kaggle Secrets."""),
    ("code", """try:
    from kaggle_secrets import UserSecretsClient
    secrets = UserSecretsClient()
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        try:
            os.environ[name] = secrets.get_secret(name)
        except Exception:
            pass
except Exception:
    pass
have = [k for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY") if os.environ.get(k)]
EVAL = "configs/eval.yaml" if have else "configs/eval_mock.yaml"
MAX_TASKS = 600 if have else None        # real models: a stratified subset first; simulated: everything (free)
print("keys present:", have or "none -> SIMULATED provider (software test only, not findings)")
extra = f"--max-tasks {MAX_TASKS}" if MAX_TASKS else ""
run("07_evaluate", f"{VP} evaluate --config {CONFIG} --eval-config {EVAL} --results {OUT / 'results'} {extra}", tail=10)
run("08_metrics", f"{VP} metrics --eval-config {EVAL} --results {OUT / 'results'}", tail=10)
if have:     # language-prior control: the same questions with the image withheld
    run("09_evaluate_blind", f"{VP} evaluate --config {CONFIG} --eval-config {EVAL} --results {OUT / 'results'} --blind --max-tasks 300", tail=6)"""),
    ("md", """## 5. Report, figures and a single-scene demo"""),
    ("code", """run("10_report", f"{VP} report --config {CONFIG} --eval-config {EVAL} --results {OUT / 'results'}", tail=2)
model_flag = "--model claude-opus-5-5" if os.environ.get("ANTHROPIC_API_KEY") else ""
run("11_demo", f"{VP} demo --config {CONFIG} --eval-config {EVAL} --index 7 --out {OUT / 'demo'} {model_flag}", tail=45)
for name in ("capability_comparison", "occlusion_curve", "abstention", "calibration", "confusion_matrices"):
    p = OUT / "results" / "figures" / f"{name}.png"
    if p.exists():
        show(IPImage(filename=str(p), width=820))
for p in sorted((OUT / "demo").glob("*_v0_*.png"))[:2]:
    show(IPImage(filename=str(p), width=820))"""),
    ("md", """## 6. Package outputs

Small, readable files are copied next to the zips so the run can be checked without downloading the whole dataset.
To browse everything: unzip `visiprobe_dataset.zip` next to the source tree and run
`visiprobe dashboard --root <dataset folder> --results <results folder>`."""),
    ("code", """for name in ("VALIDATION_REPORT.md", "VALIDATOR_SELFTEST.md", "validation_report.json", "validator_selftest.json", "dataset_card.json"):
    if (root / name).exists():
        shutil.copy(root / name, OUT / name)
samples = OUT / "sample_images"
samples.mkdir(exist_ok=True)
for p in sorted((root / "images").glob("*.png"))[:15]:
    shutil.copy(p, samples / p.name)
raw = OUT / "results" / "raw_responses"       # thousands of small files: they go into the zip, not the output listing
shutil.make_archive(str(OUT / "visiprobe_dataset"), "zip", root_dir=str(root))
shutil.make_archive(str(OUT / "visiprobe_results"), "zip", root_dir=str(OUT / "results"))
shutil.rmtree(raw, ignore_errors=True)

rep = json.loads((root / "validation_report.json").read_text())
st = json.loads((root / "validator_selftest.json").read_text()) if (root / "validator_selftest.json").exists() else None
board = OUT / "results" / "metrics" / "summary.json"
summary = {
    "environment": ENV, "render_backend": RENDER_BACKEND, "steps": STEPS, "total_minutes": round((time.time() - T_START) / 60, 1),
    "pytest_last_line": (LOGS / "01_pytest.txt").read_text(errors="replace").strip().splitlines()[-1],
    "smoke_last_line": (LOGS / "02_smoke.txt").read_text(errors="replace").strip().splitlines()[-1],
    "revalidate_last_line": (LOGS / "06_revalidate_from_disk.txt").read_text(errors="replace").strip().splitlines()[-1],
    "scenes": rep["scenes"], "questions": {k: v for k, v in rep["questions"].items() if not k.startswith("by_")},
    "benchmark": rep["benchmark"], "language_prior_audit": {k: v for k, v in rep["language_prior_audit"].items() if k != "templates"},
    "duplicate_tasks": len(tasks) - len({t["source_id"] for t in tasks}),
    "duplicate_image_question_pairs": len(tasks) - len({(t["image_path"], t["question"]) for t in tasks}),
    "validator_selftest": st, "evaluation_config": EVAL, "real_model_keys_present": have,
    "leaderboard": json.loads(board.read_text())["leaderboard"] if board.exists() else None,
    "archives_mb": {p.name: round(p.stat().st_size / 1e6, 1) for p in sorted(OUT.glob("visiprobe_*.zip"))},
}
(OUT / "summary.json").write_text(json.dumps(summary, indent=1))
print(json.dumps({k: summary[k] for k in ("total_minutes", "pytest_last_line", "smoke_last_line", "revalidate_last_line", "duplicate_tasks", "archives_mb")}, indent=1))
print("failed steps:", [k for k, v in STEPS.items() if v["exit_code"] != 0] or "none")"""),
]


V3_TASKS_SHA256 = "e047b38b333b42317c02d72f608d2d37fc203b6266b7867ea8a9de2bc320e51d"

CELLS_EVAL = [
    ("md", """# VisiProbe: real-model evaluation on Kaggle

Evaluates real multimodal models on the **verified v3 build** (150 scenes, 745 images, 4,065 tasks). Nothing is
generated or changed here; the dataset is read from the output of the `visiprobe-full-build` notebook and refused if
its task file does not match the frozen hash.

**Attach before running**
1. *Add input > Notebooks*: `visiprobe-full-build` (provides `visiprobe_dataset.zip`).
2. *Add input > Datasets*: `visiprobe-src` (the source tree, including `protocol/`).
3. *Add-ons > Secrets*: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` (any subset), each switched on for
   this notebook. Keys are read into environment variables and never written to disk or printed.

**What runs**
1. `check-providers`: one small real request per model (credentials, model id, image transmission, parsing, cache,
   failure log). Models that do not pass are not evaluated.
2. A 60-task **development** subset, for debugging the parser and settings. Costs 60 requests per model.
   Results go to `results_real_dev/`.
3. Only if `RUN_TEST_PILOT = True` **and** a frozen protocol file exists in the source: the 300-task held-out pilot,
   the same 300 tasks with the image withheld, the failure taxonomy and the report. Results go to `results_real/`.

Simulated models are never run here. Accelerator: off."""),
    ("code", """import glob, hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path

RUN_TEST_PILOT = False               # set True only after the dev run looks clean and the protocol is frozen
PROTOCOL = "protocol/eval_protocol_v1.json"
DEV_SUBSET = "protocol/subsets/dev_debug_60_seed7.json"
TEST_SUBSET = "protocol/subsets/test_pilot_300_seed7.json"
EXPECTED_TASKS_SHA256 = "%s"

ON_KAGGLE = Path("/kaggle/working").exists()
OUT = Path("/kaggle/working") if ON_KAGGLE else Path(os.environ.get("VISIPROBE_NB_OUT", "visiprobe_eval_out")).resolve()
WORK = (Path("/kaggle/temp") if ON_KAGGLE else OUT / "_work") / "VisiProbe"
LOGS = OUT / "logs"
LOGS.mkdir(parents=True, exist_ok=True)
T_START = time.time()

if not (WORK / "pyproject.toml").exists():
    WORK.parent.mkdir(parents=True, exist_ok=True)
    local = os.environ.get("VISIPROBE_SRC")
    if local:
        shutil.copytree(local, WORK, ignore=shutil.ignore_patterns(".venv*", ".git", "dataset*", "results*", "kaggle_run", "dist", "__pycache__", "*.egg-info"))
    else:
        found = glob.glob("/kaggle/input/**/pyproject.toml", recursive=True)
        if not found:
            raise SystemExit("Source not found: attach the 'visiprobe-src' dataset")
        shutil.copytree(Path(found[0]).parent, WORK)
os.chdir(WORK)

DATA = WORK / "dataset_v3"
if not (DATA / "questions" / "tasks.jsonl").exists():
    local_data = os.environ.get("VISIPROBE_DATASET_V3")
    if local_data:
        os.symlink(local_data, DATA)
    else:
        zips = glob.glob("/kaggle/input/**/visiprobe_dataset.zip", recursive=True)
        if not zips:
            raise SystemExit("v3 dataset not found: attach the 'visiprobe-full-build' notebook output")
        shutil.unpack_archive(zips[0], str(DATA))
sha = hashlib.sha256((DATA / "questions" / "tasks.jsonl").read_bytes()).hexdigest()
if sha != EXPECTED_TASKS_SHA256:
    raise SystemExit(f"Refusing to evaluate: tasks.jsonl sha256 {sha[:16]} is not the verified v3 build ({EXPECTED_TASKS_SHA256[:16]})")
print("verified v3 dataset:", DATA, "| outputs:", OUT)

STEPS = {}
PY = sys.executable
VP = f"{PY} -m visiprobe.cli"
RES = OUT / "results_real_dev"        # smoke checks and the development run
PILOT = OUT / "results_real"         # held-out pilot only
COMMON = f"--config configs/v3.yaml --eval-config configs/eval.yaml --results {RES}"
COMMON_PILOT = f"--config configs/v3.yaml --eval-config configs/eval.yaml --results {PILOT}"
def run(name, cmd, tail=20):
    t0 = time.time()
    log = LOGS / f"{name}.txt"
    with open(log, "w") as fh:
        proc = subprocess.run(cmd, shell=True, stdout=fh, stderr=subprocess.STDOUT, cwd=WORK)
    STEPS[name] = {"seconds": round(time.time() - t0, 1), "exit_code": proc.returncode}
    lines = [l for l in log.read_text(errors="replace").splitlines() if "pybullet build time" not in l]
    print("\\n".join(lines[-tail:]))
    print(f"--- [{name}] exit {proc.returncode} in {STEPS[name]['seconds']} s")
    return proc.returncode""" % V3_TASKS_SHA256),
    ("code", """if os.environ.get("VISIPROBE_SKIP_INSTALL") != "1":
    run("00_install", f"{PY} -m pip install -q -e . 'anthropic>=1.0'", tail=3)
try:
    from kaggle_secrets import UserSecretsClient
    secrets = UserSecretsClient()
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        try:
            os.environ[name] = secrets.get_secret(name)
        except Exception:
            pass
except Exception:
    pass
HAVE = [k for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY") if os.environ.get(k)]
print("credentials present for:", HAVE or "NONE - attach Kaggle Secrets to this notebook")"""),
    ("md", """## 1. Provider smoke checks (one real request per model)"""),
    ("code", """rc_check = run("01_check_providers", f"{VP} check-providers --eval-config configs/eval.yaml --results {RES}", tail=40)
checks = json.loads((RES / "provider_checks.json").read_text())["checks"] if (RES / "provider_checks.json").exists() else {}
PASSED = [k for k, v in checks.items() if v.get("passed")]
print("models that passed:", PASSED or "none")"""),
    ("md", """## 2. Development subset (60 tasks): debug the parser and settings here, never on the test split"""),
    ("code", """if PASSED:
    models = ",".join(PASSED)
    run("02_dev_run", f"{VP} evaluate {COMMON} --subset {DEV_SUBSET} --models {models}", tail=12)
    run("03_dev_metrics", f"{VP} metrics --eval-config configs/eval.yaml --results {RES}", tail=12)
    for name in PASSED:
        p = RES / "predictions" / f"{name}.jsonl"
        if p.exists():
            rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
            from collections import Counter
            print(name, "| outcomes:", dict(Counter(r["outcome"] for r in rows)), "| parse:", dict(Counter(r["parse_status"] for r in rows)),
                  "| failures:", dict(Counter(r["failure_type"] for r in rows if r["failure_type"])))
            for r in [r for r in rows if r["parse_status"] not in ("ok",)][:5]:
                print("   unparsed:", r["task_id"], "|", r["parse_status"], "|", str(r.get("answer_raw"))[:120])
else:
    print("No model passed the smoke check: nothing was evaluated.")"""),
    ("md", """## 3. Held-out pilot (300 tasks), only under a frozen protocol

Freeze the protocol locally after reviewing the dev run, commit it, and rebuild the `visiprobe-src` dataset:

```
visiprobe freeze-protocol --config configs/v3.yaml --eval-config configs/eval.yaml \\
    --subset protocol/subsets/test_pilot_300_seed7.json --out protocol/eval_protocol_v1.json
```"""),
    ("code", """if RUN_TEST_PILOT and PASSED and (WORK / PROTOCOL).exists():
    models = ",".join(PASSED)
    # The pilot gets its own results folder, so development predictions never appear in its tables. The gate
    # looks for a passing check in the folder being written to, so the one-request check is repeated there.
    P = COMMON_PILOT
    run("04_check_providers_pilot", f"{VP} check-providers --eval-config configs/eval.yaml --results {PILOT} --models {models}", tail=20)
    run("05_test_pilot", f"{VP} evaluate {P} --subset {TEST_SUBSET} --protocol {PROTOCOL} --models {models}", tail=12)
    run("06_test_pilot_blind", f"{VP} evaluate {P} --subset {TEST_SUBSET} --protocol {PROTOCOL} --models {models} --blind", tail=12)
    run("07_report", f"{VP} report {P}", tail=3)
    run("08_metrics", f"{VP} metrics --eval-config configs/eval.yaml --results {PILOT}", tail=14)
else:
    why = "RUN_TEST_PILOT is False" if not RUN_TEST_PILOT else "no model passed the smoke check" if not PASSED else f"{PROTOCOL} is missing"
    print("Held-out pilot NOT run:", why)"""),
    ("code", """summary = {"steps": STEPS, "credentials_present_for": HAVE, "provider_checks": {k: {"passed": v.get("passed"), "steps": {s: d.get("ok") for s, d in v.get("steps", {}).items()},
                                                                               "model_version_reported": (v.get("steps", {}).get("request") or {}).get("model_version_reported"),
                                                                               "usage": (v.get("steps", {}).get("request") or {}).get("usage")} for k, v in checks.items()},
           "ran_test_pilot": bool(RUN_TEST_PILOT and PASSED and (WORK / PROTOCOL).exists()), "total_minutes": round((time.time() - T_START) / 60, 1)}
for folder in ("results_real_dev", "results_real"):
    board = OUT / folder / "metrics" / "summary.json"
    if board.exists():
        data = json.loads(board.read_text())
        summary[folder] = {"leaderboard": data["leaderboard"], "not_run": data.get("not_run"),
                           "runs": {k: {x: v.get(x) for x in ("status", "model", "model_versions_reported", "n_tasks", "n_scored", "failures", "tokens", "subset")} for k, v in data["runs"].items()}}
        shutil.make_archive(str(OUT / folder), "zip", root_dir=str(OUT / folder))
        shutil.rmtree(OUT / folder / "raw_responses", ignore_errors=True)       # kept inside the zip
(OUT / "eval_summary.json").write_text(json.dumps(summary, indent=1, default=str))
print(json.dumps({k: summary[k] for k in ("credentials_present_for", "ran_test_pilot", "total_minutes")}, indent=1))
print("failed steps:", [k for k, v in STEPS.items() if v["exit_code"] != 0] or "none")"""),
]


def _write(cells, name: str) -> Path:
    nb = nbf.v4.new_notebook()
    nb.metadata = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                   "language_info": {"name": "python"}}
    nb.cells = [nbf.v4.new_markdown_cell(src) if kind == "md" else nbf.v4.new_code_cell(src) for kind, src in cells]
    out = Path(__file__).resolve().parent.parent / "notebooks" / name
    out.parent.mkdir(exist_ok=True)
    nbf.write(nb, str(out))
    nbf.validate(nbf.read(str(out), as_version=4))
    print(f"wrote {out} ({len(nb.cells)} cells)")
    return out


def open_weight_cells():
    """Cells of the open-weight notebook. VISIPROBE_OPEN_STAGE=eval writes the held-out stage; the default is the smoke stage."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    import notebook_openweight
    from visiprobe import __version__
    families = [f for f in os.environ.get("VISIPROBE_OPEN_FAMILIES", "").split(",") if f] or None
    return notebook_openweight.cells(os.environ.get("VISIPROBE_OPEN_STAGE", "smoke"), __version__, V3_TASKS_SHA256, families,
                                     os.environ.get("VISIPROBE_OPEN_PROTOCOL_TAG", "v4"),
                                     os.environ.get("VISIPROBE_OPEN_CANDIDATES", "smoke_candidates.yaml"))


def build() -> Path:
    _write(CELLS_EVAL, "visiprobe_eval_kaggle.ipynb")
    _write(open_weight_cells(), "visiprobe_openweight_kaggle.ipynb")
    return _write(CELLS, "visiprobe_kaggle.ipynb")


def dry_run(cells=None) -> None:
    """Execute the code cells in one namespace, exactly as Jupyter would, without Jupyter."""
    ns: dict = {"__name__": "__main__"}
    for i, (kind, src) in enumerate(cells or CELLS):
        if kind == "code":
            print(f"\n===== cell {i} =====")
            exec(compile(src, f"<cell {i}>", "exec"), ns)


if __name__ == "__main__":
    build()
    if "--dry-run" in sys.argv:
        dry_run()
    if "--dry-run-eval" in sys.argv:
        dry_run(CELLS_EVAL)
    if "--dry-run-open" in sys.argv:
        dry_run(open_weight_cells())
