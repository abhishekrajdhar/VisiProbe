"""Build notebooks/visiprobe_kaggle.ipynb from the cells below (keeps the notebook reviewable as plain Python).

    python scripts/make_notebook.py
"""
from pathlib import Path

import nbformat as nbf

CELLS = [
    ("md", """# VisiProbe on Kaggle

A synthetic visual reasoning benchmark for frontier multimodal models (warehouse robotics).

This notebook runs the whole pipeline: environment check, tests, **full dataset generation** (150 base scenes, about 750 images),
validator fault-injection, re-validation from disk, model evaluation, metrics, figures and the research report.

**Compute.** Everything except model inference is CPU-only and deterministic. The GPU is not required; it is only used if you
switch the renderer to Blender or serve an open-weight vision-language model locally. Generation takes roughly 20 minutes on
Kaggle's 4 CPU cores and is resumable: re-running the generation cell skips finished scenes.

**Before running:** add the project source as a Kaggle dataset named `visiprobe-src` (`scripts/package_for_kaggle.sh` builds
the zip), or set `SOURCE_GIT_URL` below. To evaluate real models, add `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` and/or
`GEMINI_API_KEY` under *Add-ons > Secrets*. Keys are read from Secrets into environment variables and never written to disk."""),
    ("code", """import os, shutil, subprocess, sys, glob
from pathlib import Path

SOURCE_GIT_URL = ""                 # optional: a git URL to clone instead of using the attached dataset
WORK = Path("/kaggle/working/VisiProbe") if Path("/kaggle/working").exists() else Path.cwd() / "VisiProbe_run"

if not (WORK / "pyproject.toml").exists():
    if SOURCE_GIT_URL:
        subprocess.run(["git", "clone", "--depth", "1", SOURCE_GIT_URL, str(WORK)], check=True)
    else:
        candidates = glob.glob("/kaggle/input/**/pyproject.toml", recursive=True) + glob.glob("/kaggle/input/**/visiprobe-src.zip", recursive=True)
        assert candidates, "Attach the 'visiprobe-src' dataset or set SOURCE_GIT_URL"
        src = Path(candidates[0])
        if src.suffix == ".zip":
            shutil.unpack_archive(str(src), str(WORK))
        else:
            shutil.copytree(src.parent, WORK, dirs_exist_ok=True)
os.chdir(WORK)
print("project root:", WORK)"""),
    ("code", """# Install. PyBullet compiles from source on some images (a few minutes); if it fails the pipeline still runs
# with the geometric sampling fallback and says so in the validation report.
!pip install -q -e . "streamlit>=1.50" "plotly>=5.20" "anthropic>=1.0" pytest nbformat
!pip install -q pybullet || echo "pybullet not installed: geometric sampling fallback will be used" """),
    ("code", """import multiprocessing, platform
print("python", platform.python_version(), "| cpus", multiprocessing.cpu_count())
!nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || echo "no GPU visible (not needed)"
try:
    import pybullet; print("pybullet: available")
except Exception as e:
    print("pybullet: NOT available ->", e)
print("blender binary:", shutil.which("blender") or "not installed (reference NumPy renderer will be used)")"""),
    ("md", """## 1. Self-check

Unit tests and a tiny end-to-end run in a temporary directory. Both must pass before the full build."""),
    ("code", """!python -m pytest -q 2>&1 | tail -5
!python -m visiprobe.cli smoke --scenes 2 2>&1 | tail -3"""),
    ("md", """## 2. Optional: Blender renderer

Leave `USE_BLENDER = False` for the deterministic NumPy reference renderer (recommended: identical on every machine).
With `True`, a Blender release is downloaded and used for the RGB image; ground-truth masks still come from the reference
rasteriser and each Blender image is accepted only if its silhouettes agree with those masks. If Eevee cannot get a GPU
context the script falls back to Cycles, and if Blender fails altogether the pipeline falls back to NumPy."""),
    ("code", """USE_BLENDER = False
BLENDER_URL = "https://download.blender.org/release/Blender4.2/blender-4.2.3-linux-x64.tar.xz"
RENDER_BACKEND = "numpy"
if USE_BLENDER:
    if not shutil.which("blender") and not Path("/kaggle/working/blender").exists():
        !wget -q {BLENDER_URL} -O /kaggle/working/blender.tar.xz && mkdir -p /kaggle/working/blender && tar -xf /kaggle/working/blender.tar.xz -C /kaggle/working/blender --strip-components=1
    os.environ["BLENDER_BIN"] = shutil.which("blender") or "/kaggle/working/blender/blender"
    RENDER_BACKEND = "auto"
print("render backend:", RENDER_BACKEND)"""),
    ("md", """## 3. Generate the benchmark

150 base scenes x (3 cameras + 2 evidence-ablation variants). Resumable and batchable:
`--start` / `--count` select a range of base scenes, and finished scenes are skipped."""),
    ("code", """CONFIG = "configs/kaggle_full.yaml"
WORKERS = max(1, multiprocessing.cpu_count())
!python -m visiprobe.cli generate --config {CONFIG} --workers {WORKERS} --backend {RENDER_BACKEND} 2>&1 | tail -8"""),
    ("code", """# Validity evidence: (a) inject deliberate faults and count detections, (b) re-run every check on the stored files.
!python -m visiprobe.cli selftest --config {CONFIG} --scenes 3 2>&1 | grep -v "pybullet build"
!python -m visiprobe.cli validate --config {CONFIG} 2>&1 | tail -1"""),
    ("code", """from IPython.display import Markdown, Image as IPImage, display
import json, yaml
root = Path(yaml.safe_load(open(CONFIG))["dataset"]["root"])
display(Markdown((root / "VALIDATION_REPORT.md").read_text()))"""),
    ("code", """tasks = [json.loads(l) for l in open(root / "questions" / "tasks.jsonl")]
print(len(tasks), "validated tasks")
shown = set()
for t in tasks:
    if t["category"] in shown or t["view"] != "v0":
        continue
    shown.add(t["category"])
    display(IPImage(filename=str(root / t["image_path"]), width=720))
    print(f"[{t['category']} / {t['difficulty']}] {t['question']}\\n  options: {t['options']}\\n  reference: {t['reference_answer']}  (method: {t['verification_method']})\\n")
    if len(shown) == 4:
        break"""),
    ("md", """## 4. Evaluate models

API keys come from Kaggle Secrets. A model whose key is missing is skipped. If no key is present at all, the notebook runs
the **simulated** provider instead so that the rest of the pipeline can be exercised; those results are labelled SIMULATED
everywhere and are not findings.

**Cost.** One request per task per model, about 1,100 input tokens (image + prompt) and under 150 visible output tokens.
Set `MAX_TASKS` to evaluate a stratified subset first. Edit `configs/eval.yaml` to choose model identifiers."""),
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
MAX_TASKS = 600          # None = the whole test split
print("keys present:", have or "none -> SIMULATED provider (software test only)")"""),
    ("code", """extra = f"--max-tasks {MAX_TASKS}" if MAX_TASKS else ""
!python -m visiprobe.cli evaluate --config {CONFIG} --eval-config {EVAL} {extra} 2>&1 | grep -v "pybullet build" | tail -12
!python -m visiprobe.cli metrics --eval-config {EVAL} 2>&1 | grep -v "pybullet build" """),
    ("code", """# Optional language-prior control: the same questions with the image withheld (real models only).
if have:
    !python -m visiprobe.cli evaluate --config {CONFIG} --eval-config {EVAL} --blind --max-tasks 300 2>&1 | tail -4"""),
    ("md", """## 5. Report and figures"""),
    ("code", """!python -m visiprobe.cli report --config {CONFIG} --eval-config {EVAL} 2>&1 | tail -1
display(Markdown(Path("results/report/VISIPROBE_REPORT.md").read_text().replace("](../figures/", "](results/figures/")))
for name in ("capability_comparison", "occlusion_curve", "abstention", "calibration", "confusion_matrices"):
    p = Path("results/figures") / f"{name}.png"
    if p.exists():
        display(IPImage(filename=str(p), width=820))"""),
    ("md", """## 6. End-to-end demonstration on one new scene

Generate a scene, generate a question, compute its reference answer, validate it independently, ask a model, score the reply."""),
    ("code", """model_flag = "--model claude-opus-5-5" if os.environ.get("ANTHROPIC_API_KEY") else ""
!python -m visiprobe.cli demo --config {CONFIG} --eval-config {EVAL} --index 7 {model_flag} 2>&1 | grep -v "pybullet build"
for p in sorted(Path("results/demo").glob("s0007_v0_*.png"))[:2]:
    display(IPImage(filename=str(p), width=820))"""),
    ("md", """## 7. Package outputs

The dataset and results are zipped into `/kaggle/working` so they appear as notebook outputs. To browse them, download the
zip, unpack it next to the source tree and run `visiprobe dashboard --root <dataset folder> --results results`."""),
    ("code", """out = Path("/kaggle/working") if Path("/kaggle/working").exists() else Path.cwd()
shutil.make_archive(str(out / "visiprobe_dataset"), "zip", root_dir=str(root))
shutil.rmtree("results/raw_responses", ignore_errors=False) if False else None      # keep raw responses: they are the evidence
shutil.make_archive(str(out / "visiprobe_results"), "zip", root_dir="results")
for p in sorted(out.glob("visiprobe_*.zip")):
    print(p.name, f"{p.stat().st_size / 1e6:.0f} MB")"""),
]


def main() -> None:
    nb = nbf.v4.new_notebook()
    nb.metadata = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                   "language_info": {"name": "python"}}
    nb.cells = [nbf.v4.new_markdown_cell(src) if kind == "md" else nbf.v4.new_code_cell(src) for kind, src in CELLS]
    out = Path(__file__).resolve().parent.parent / "notebooks" / "visiprobe_kaggle.ipynb"
    out.parent.mkdir(exist_ok=True)
    nbf.write(nb, str(out))
    nbf.validate(nbf.read(str(out), as_version=4))
    print(f"wrote {out} ({len(nb.cells)} cells)")


if __name__ == "__main__":
    main()
