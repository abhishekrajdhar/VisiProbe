"""Write notebooks/visiprobe_ablation_kaggle.ipynb (Phase 5 image ablation, development tasks only).

    python scripts/make_ablation_notebook.py            # write the notebook
    python scripts/make_ablation_notebook.py --dry-run  # also execute its cells here, without Jupyter

Set VISIPROBE_ABLATION_MODELS=name1,name2 to restrict the notebook to some models of the config.
Set VISIPROBE_ABLATION_CONFIG=ablation_hires.yaml to write the follow-up run's notebook (visiprobe_ablation_hires_kaggle.ipynb).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import make_notebook  # noqa: E402
import notebook_ablation  # noqa: E402
from visiprobe import __version__  # noqa: E402

if __name__ == "__main__":
    models = [m for m in os.environ.get("VISIPROBE_ABLATION_MODELS", "").split(",") if m] or None
    config = os.environ.get("VISIPROBE_ABLATION_CONFIG", "ablation.yaml")          # ablation_hires.yaml for the follow-up run
    name = "visiprobe_ablation_kaggle.ipynb" if config == "ablation.yaml" else f"visiprobe_{Path(config).stem}_kaggle.ipynb"
    cells = notebook_ablation.cells(__version__, make_notebook.V3_TASKS_SHA256, models, config)
    make_notebook._write(cells, name)
    if "--dry-run" in sys.argv:
        make_notebook.dry_run(cells)
