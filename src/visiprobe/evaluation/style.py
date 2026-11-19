"""Shared chart styling for the static figures (matplotlib) and the dashboard (Plotly).

Categorical colours are assigned to *models* in a fixed order and never by rank,
so a model keeps its colour in every chart. The palette order was checked with a
colour-vision-deficiency validator (adjacent CVD delta-E >= 9, normal-vision >= 19);
three slots sit below 3:1 contrast on the light surface, so every chart is
accompanied by a table of the same numbers.
"""
from __future__ import annotations

from typing import Dict, List

SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SEQUENTIAL = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
SURFACE, PAGE = "#fcfcfb", "#f9f9f7"
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS = "#e1e0d9", "#c3c2b7"
GOOD, WARNING, SERIOUS, CRITICAL = "#0ca30c", "#fab219", "#ec835a", "#d03b3b"
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"

CATEGORY_LABELS = {"spatial_reasoning": "Spatial", "occlusion_reasoning": "Occlusion",
                   "physical_reasoning": "Physical", "geometric_reasoning": "Geometric",
                   "recognition_control": "Recognition (control)"}
CATEGORY_ORDER = list(CATEGORY_LABELS)
DIFFICULTY_ORDER = ["easy", "medium", "hard"]
CONDITION_ORDER = ["fully_observable", "partially_observable", "unobservable"]
OUTCOME_LABELS = {"correct_answer": "correct answer", "wrong_answer": "wrong answer", "over_abstain": "abstained (should answer)",
                  "correct_abstain": "abstained (correct)", "hallucinated_answer": "answered (should abstain)",
                  "invalid": "unparseable"}


def model_colors(run_ids: List[str]) -> Dict[str, str]:
    """Stable colour per model: sorted by name, at most eight distinct hues (the rest share neutral grey)."""
    return {rid: (SERIES[i] if i < len(SERIES) else MUTED) for i, rid in enumerate(sorted(run_ids))}
