"""Write notebooks/visiprobe_permutation_kaggle.ipynb (Phase 6 option-permutation experiment, development tasks only).

    python scripts/make_permutation_notebook.py            # write the notebook
    python scripts/make_permutation_notebook.py --dry-run  # also execute its cells here, without Jupyter
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import make_notebook  # noqa: E402
import notebook_permutation  # noqa: E402
from visiprobe import __version__  # noqa: E402

if __name__ == "__main__":
    cells = notebook_permutation.cells(__version__, make_notebook.V3_TASKS_SHA256)
    make_notebook._write(cells, "visiprobe_permutation_kaggle.ipynb")
    if "--dry-run" in sys.argv:
        make_notebook.dry_run(cells)
