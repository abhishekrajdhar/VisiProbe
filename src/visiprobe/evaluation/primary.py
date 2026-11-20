"""The pre-specified primary analysis, as worded in the frozen protocol.

    per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, both corrected
    for chance, answerable tasks only, 95% bootstrap interval clustered by base scene

`metrics.py` already reports the two chance-corrected accuracies and an interval for each capability taken alone, but
no interval for the pooled difference. This module computes exactly that interval, with the same resampling routine,
the same seed and the same definition of chance. It was written after protocol v1 was frozen and before any held-out
result had been read; `metrics.py` (pinned by the protocol) is unchanged.

A design-weighted version is reported next to it as a sensitivity check: the frozen subset samples strata at
different rates, and the weights restore the proportions of the full test split.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np

from .metrics import CATEGORIES, CONTROL_CATEGORY, MIN_N, cluster_bootstrap

DEFINITION = ("chance-corrected accuracy on the recognition control minus chance-corrected accuracy on the four reasoning "
              "capabilities pooled; answerable, scored tasks; chance-corrected = (accuracy - chance) / (1 - chance) with "
              "chance = mean of 1 / number of options; 95% percentile interval from resampling base scenes")


def _kappa(correct: float, n: float, chance_sum: float) -> float:
    if not n:
        return float("nan")
    c = chance_sum / n
    return (correct / n - c) / (1 - c) if c < 1 else float("nan")


def _estimate(rows: List[Dict[str, Any]], n_boot: int, weighted: bool) -> Dict[str, Any]:
    w = (lambda r: float(r.get("sample_weight") or 1.0)) if weighted else (lambda r: 1.0)
    is_c = lambda r: r["category"] == CONTROL_CATEGORY  # noqa: E731
    chance = lambda r: 1.0 / max(r.get("n_options") or 2, 1)  # noqa: E731
    cols = [lambda r: w(r) * float(bool(r["correct"]) and is_c(r)), lambda r: w(r) * float(is_c(r)),
            lambda r: w(r) * chance(r) if is_c(r) else 0.0,
            lambda r: w(r) * float(bool(r["correct"]) and not is_c(r)), lambda r: w(r) * float(not is_c(r)),
            lambda r: 0.0 if is_c(r) else w(r) * chance(r)]
    t = [sum(col(r) for r in rows) for col in cols]
    k_c, k_r = _kappa(t[0], t[1], t[2]), _kappa(t[3], t[4], t[5])
    ci = cluster_bootstrap(rows, lambda s: _kappa(s[0], s[1], s[2]) - _kappa(s[3], s[4], s[5]), cols, n_boot)
    rnd = lambda v: None if v is None or not np.isfinite(v) else round(float(v), 4)  # noqa: E731
    return {"recognition": {"accuracy": rnd(t[0] / t[1]), "chance": rnd(t[2] / t[1]), "chance_corrected": rnd(k_c)},
            "reasoning": {"accuracy": rnd(t[3] / t[4]), "chance": rnd(t[5] / t[4]), "chance_corrected": rnd(k_r)},
            "difference": rnd(k_c - k_r), "difference_ci95": ci}


def primary_analysis(preds: List[Dict[str, Any]], n_boot: int = 2000) -> Optional[Dict[str, Any]]:
    rows = [r for r in preds if r["outcome"] != "no_response" and r["expected_behavior"] == "answer"
            and (r["category"] == CONTROL_CATEGORY or r["category"] in CATEGORIES)]
    control = [r for r in rows if r["category"] == CONTROL_CATEGORY]
    reasoning = [r for r in rows if r["category"] in CATEGORIES]
    if not control or not reasoning:
        return None
    out = _estimate(rows, n_boot, weighted=False)
    ci = out["difference_ci95"]
    out.update({
        "definition": DEFINITION, "n_recognition": len(control), "n_reasoning": len(reasoning),
        "n_base_scenes": len({r["base_scene_id"] for r in rows}), "low_n": len(control) < MIN_N,
        "n_failed_calls_excluded": sum(1 for r in preds if r["outcome"] == "no_response"),
        # H1 is directional (recognition above reasoning): it is supported only if the whole interval is above zero
        "interval_above_zero": bool(ci and ci[0] > 0), "interval_excludes_zero": bool(ci and (ci[0] > 0 or ci[1] < 0)),
        "design_weighted_sensitivity": _estimate(rows, n_boot, weighted=True),
    })
    return out
