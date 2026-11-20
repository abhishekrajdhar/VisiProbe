"""Benchmark metrics with sample counts and uncertainty.

Proportions carry Wilson 95% intervals. Headline numbers additionally carry a
*cluster* bootstrap interval, resampling whole base scenes, because tasks that
share a scene are not independent. Cells with fewer than MIN_N samples are
flagged so nobody reads a trend into them.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from ..pipeline import write_json
from ..questions.templates import CATEGORIES, CONTROL_CATEGORY

MIN_N = 30
VIS_BINS = [(0.25, 0.5), (0.5, 0.75), (0.75, 0.9), (0.9, 1.0001)]
COUNT_BINS = [(0, 7), (8, 11), (12, 15), (16, 999)]


def wilson(k: int, n: int, z: float = 1.96) -> Tuple[Optional[float], Optional[float]]:
    if n == 0:
        return None, None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def prop(k: int, n: int) -> Dict[str, Any]:
    lo, hi = wilson(k, n)
    return {"n": n, "k": k, "value": round(k / n, 4) if n else None,
            "ci95": [round(lo, 4), round(hi, 4)] if n else None, "low_n": n < MIN_N}


def acc(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    return prop(sum(1 for r in rows if r["correct"]), len(rows))


def cluster_bootstrap(rows: List[Dict[str, Any]], stat: Callable[[np.ndarray], float], columns: List[Callable],
                      n_boot: int = 1000, seed: int = 0) -> Optional[List[float]]:
    """Percentile interval for `stat(sums)` where sums are per-cluster column totals, resampled by base scene."""
    clusters: Dict[str, List[float]] = {}
    for r in rows:
        acc_ = clusters.setdefault(r["base_scene_id"], [0.0] * len(columns))
        for j, col in enumerate(columns):
            acc_[j] += col(r)
    if len(clusters) < 5:
        return None
    mat = np.array(list(clusters.values()))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(mat), size=(n_boot, len(mat)))
    sums = mat[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        vals = np.array([stat(s) for s in sums], float)
    vals = vals[np.isfinite(vals)]
    if len(vals) < n_boot * 0.5:
        return None
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def _boot_acc(rows, n_boot, seed=0):
    return cluster_bootstrap(rows, lambda s: s[0] / s[1] if s[1] else np.nan,
                             [lambda r: float(r["correct"]), lambda r: 1.0], n_boot, seed)


def calibration(rows: List[Dict[str, Any]], bins: int = 10) -> Dict[str, Any]:
    """Reliability of *stated* confidence on answered tasks (an answer to an unobservable task counts as wrong)."""
    pts = [(float(r["confidence"]), 1.0 if r["outcome"] == "correct_answer" else 0.0)
           for r in rows if r["outcome"] in ("correct_answer", "wrong_answer", "hallucinated_answer")
           and r.get("confidence") is not None]
    answered = sum(1 for r in rows if r["outcome"] in ("correct_answer", "wrong_answer", "hallucinated_answer"))
    if not pts:
        return {"n": 0, "answered": answered, "ece": None, "brier": None, "bins": [], "confidence_reported_rate": 0.0}
    conf = np.array([p[0] for p in pts]); hit = np.array([p[1] for p in pts])
    edges = np.linspace(0, 1, bins + 1)
    table, ece = [], 0.0
    for i in range(bins):
        m = (conf >= edges[i]) & ((conf < edges[i + 1]) if i < bins - 1 else (conf <= 1.0))
        if m.any():
            gap = abs(float(hit[m].mean()) - float(conf[m].mean()))
            ece += gap * m.sum() / len(conf)
            table.append({"lo": round(float(edges[i]), 2), "hi": round(float(edges[i + 1]), 2), "n": int(m.sum()),
                          "mean_confidence": round(float(conf[m].mean()), 4), "accuracy": round(float(hit[m].mean()), 4)})
    return {"n": len(pts), "answered": answered, "confidence_reported_rate": round(len(pts) / max(answered, 1), 4),
            "ece": round(float(ece), 4), "brier": round(float(((conf - hit) ** 2).mean()), 4),
            "mean_confidence": round(float(conf.mean()), 4), "accuracy_when_answering": round(float(hit.mean()), 4),
            "overconfidence": round(float(conf.mean() - hit.mean()), 4), "bins": table, "low_n": len(pts) < MIN_N}


def risk_coverage(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Selective prediction: answer only above a confidence threshold. Coverage is over *all* tasks."""
    total = len(rows)
    pts = sorted(((float(r["confidence"]) if r.get("confidence") is not None else 0.0,
                   0.0 if r["outcome"] == "correct_answer" else 1.0)
                  for r in rows if r["outcome"] in ("correct_answer", "wrong_answer", "hallucinated_answer")),
                 key=lambda p: -p[0])
    if not pts or not total:
        return {"n": total, "curve": [], "aurc": None, "max_coverage": 0.0}
    errs = np.cumsum([p[1] for p in pts])
    k = np.arange(1, len(pts) + 1)
    cov, risk = k / total, errs / k
    step = max(1, len(pts) // 60)
    curve = [{"coverage": round(float(cov[i]), 4), "risk": round(float(risk[i]), 4), "threshold": round(pts[i][0], 3)}
             for i in list(range(0, len(pts), step)) + [len(pts) - 1]]
    trapz = getattr(np, "trapezoid", None) or np.trapz
    aurc = float(trapz(risk, cov) / cov[-1]) if len(pts) > 1 else float(risk[-1])
    return {"n": total, "max_coverage": round(float(cov[-1]), 4), "risk_at_max_coverage": round(float(risk[-1]), 4),
            "aurc": round(aurc, 4), "curve": curve}


def _ols_slope(x: np.ndarray, y: np.ndarray) -> Optional[float]:
    if len(x) < 10 or float(np.var(x)) < 1e-9:
        return None
    return float(np.cov(x, y, bias=True)[0, 1] / np.var(x))


def compute_metrics(preds: List[Dict[str, Any]], confident: float = 0.8, n_boot: int = 1000) -> Dict[str, Any]:
    rows = [r for r in preds if r["outcome"] != "no_response"]
    answerable = [r for r in rows if r["expected_behavior"] == "answer"]
    unobs = [r for r in rows if r["expected_behavior"] == "abstain"]
    reasoning = [r for r in answerable if r["category"] in CATEGORIES]
    control = [r for r in answerable if r["category"] == CONTROL_CATEGORY]
    out: Dict[str, Any] = {
        "n_tasks": len(preds), "n_scored": len(rows), "n_no_response": len(preds) - len(rows),
        "n_base_scenes": len({r["base_scene_id"] for r in rows}),
        "simulated": bool(preds and preds[0].get("simulated")), "blind": bool(preds and preds[0].get("blind")),
        "outcomes": dict(Counter(r["outcome"] for r in preds)),
        "parse_status": dict(Counter(r["parse_status"] for r in preds)),
        "failures": dict(Counter(r.get("failure_type") for r in preds if r.get("failure_type"))),
    }
    out["overall"] = {**acc(rows), "ci95_cluster_bootstrap": _boot_acc(rows, n_boot),
                      "definition": "correct answer on answerable tasks or abstention on unobservable tasks"}
    out["answer_accuracy"] = {**acc(answerable), "ci95_cluster_bootstrap": _boot_acc(answerable, n_boot),
                              "definition": "exact match on answerable tasks; abstaining counts as wrong"}
    out["reasoning_accuracy"] = {**acc(reasoning), "ci95_cluster_bootstrap": _boot_acc(reasoning, n_boot)}
    out["recognition_control_accuracy"] = acc(control)
    gap_ci = cluster_bootstrap(
        answerable, lambda s: (s[0] / s[1] - s[2] / s[3]) if s[1] and s[3] else np.nan,
        [lambda r: float(r["correct"] and r["category"] == CONTROL_CATEGORY), lambda r: float(r["category"] == CONTROL_CATEGORY),
         lambda r: float(r["correct"] and r["category"] in CATEGORIES), lambda r: float(r["category"] in CATEGORIES)], n_boot)
    out["recognition_minus_reasoning_gap"] = {
        "value": round(out["recognition_control_accuracy"]["value"] - out["reasoning_accuracy"]["value"], 4)
        if control and reasoning else None, "ci95_cluster_bootstrap": gap_ci,
        "n_control": len(control), "n_reasoning": len(reasoning), "low_n": len(control) < MIN_N}

    def by(key: str, subset: List[Dict[str, Any]], boot: bool = False) -> Dict[str, Any]:
        table = {}
        for name in sorted({str(r[key]) for r in subset}):
            sub = [r for r in subset if str(r[key]) == name]
            table[name] = acc(sub)
            if boot:
                table[name]["ci95_cluster_bootstrap"] = _boot_acc(sub, n_boot)
        return table

    # ---- chance levels differ between capabilities (2 to 5 options), so raw accuracies are not directly comparable
    def chance_of(sub):
        return sum(1.0 / max(r.get("n_options") or 2, 1) for r in sub) / len(sub) if sub else None

    def corrected(sub):
        if not sub:
            return {"n": 0, "accuracy": None, "chance": None, "chance_corrected": None}
        a, c = sum(r["correct"] for r in sub) / len(sub), chance_of(sub)
        return {"n": len(sub), "accuracy": round(a, 4), "chance": round(c, 4),
                "chance_corrected": round((a - c) / (1 - c), 4) if c < 1 else None, "low_n": len(sub) < MIN_N}

    def kappa(correct, n, chance_sum):
        if not n:
            return np.nan
        c = chance_sum / n
        return (correct / n - c) / (1 - c) if c < 1 else np.nan

    out["chance_corrected"] = {"reasoning": corrected(reasoning), "recognition_control": corrected(control),
                               "by_category": {c: corrected([r for r in answerable if r["category"] == c])
                                               for c in sorted({r["category"] for r in answerable})},
                               "definition": "(accuracy - chance) / (1 - chance), chance = mean of 1 / number of options"}
    versus = {}
    for cat in CATEGORIES:
        sub = [r for r in answerable if r["category"] in (cat, CONTROL_CATEGORY)]
        n_cat = sum(1 for r in sub if r["category"] == cat)
        if not control or not n_cat:
            continue
        is_c = lambda r: r["category"] == CONTROL_CATEGORY  # noqa: E731
        cols = [lambda r: float(r["correct"] and is_c(r)), lambda r: float(is_c(r)),
                lambda r: (1.0 / (r.get("n_options") or 2)) if is_c(r) else 0.0,
                lambda r: float(r["correct"] and not is_c(r)), lambda r: float(not is_c(r)),
                lambda r: 0.0 if is_c(r) else (1.0 / (r.get("n_options") or 2))]
        raw = sum(r["correct"] for r in control) / len(control) - sum(r["correct"] for r in sub if r["category"] == cat) / n_cat
        k_c, k_r = corrected(control)["chance_corrected"], corrected([r for r in sub if r["category"] == cat])["chance_corrected"]
        versus[cat] = {
            "n_control": len(control), "n_capability": n_cat, "low_n": min(len(control), n_cat) < MIN_N,
            "difference": round(raw, 4),
            "difference_ci95": cluster_bootstrap(sub, lambda t: (t[0] / t[1] - t[3] / t[4]) if t[1] and t[4] else np.nan, cols, n_boot),
            "chance_corrected_difference": round(k_c - k_r, 4) if k_c is not None and k_r is not None else None,
            "chance_corrected_difference_ci95": cluster_bootstrap(sub, lambda t: kappa(t[0], t[1], t[2]) - kappa(t[3], t[4], t[5]), cols, n_boot)}
    out["recognition_vs_capability"] = versus

    # ---- failures are never scored; this is the accuracy if every failed call is counted as wrong
    out["strict_overall"] = {**prop(sum(1 for r in rows if r["correct"]), len(preds)),
                             "definition": "correct / all tasks sent, counting failed calls as wrong"}
    wsum = sum(r.get("sample_weight", 1.0) for r in rows)
    out["overall_weighted"] = {"value": round(sum(r.get("sample_weight", 1.0) for r in rows if r["correct"]) / wsum, 4) if wsum else None,
                               "uses_design_weights": any(abs(r.get("sample_weight", 1.0) - 1.0) > 1e-9 for r in rows),
                               "definition": "overall score re-weighted to the benchmark's mix of capability x answerability"}
    answered = [r for r in answerable if not r["abstain"] and r["outcome"] != "invalid"]
    out["coverage"] = {"on_answerable": prop(len(answered), len(answerable)),
                       "selective_accuracy": prop(sum(1 for r in answered if r["correct"]), len(answered)),
                       "definition": "share of answerable tasks that received an answer, and accuracy among those"}
    out["by_view"] = by("view", answerable)
    out["by_observability"] = {
        "fully_observable": acc([r for r in answerable if r["evidence_condition"] == "fully_observable"]),
        "partially_observable": acc([r for r in answerable if r["evidence_condition"] == "partially_observable"]),
        "unobservable_abstained": prop(sum(1 for r in unobs if r["abstain"]), len(unobs)),
        "full_minus_partial_ci95": cluster_bootstrap(
            answerable, lambda t: (t[0] / t[1] - t[2] / t[3]) if t[1] and t[3] else np.nan,
            [lambda r: float(r["correct"] and r["evidence_condition"] == "fully_observable"),
             lambda r: float(r["evidence_condition"] == "fully_observable"),
             lambda r: float(r["correct"] and r["evidence_condition"] == "partially_observable"),
             lambda r: float(r["evidence_condition"] == "partially_observable")], n_boot)}

    out["by_category"] = by("category", answerable, boot=True)
    out["by_difficulty"] = by("difficulty", answerable)
    out["by_template"] = by("template", answerable)
    out["by_evidence_condition"] = by("evidence_condition", rows)
    out["by_category_and_difficulty"] = {c: by("difficulty", [r for r in answerable if r["category"] == c])
                                         for c in sorted({r["category"] for r in answerable})}

    # ---- abstention (positive class = the task is unobservable) ----
    tp = sum(1 for r in unobs if r["abstain"])
    fn = len(unobs) - tp
    fp = sum(1 for r in answerable if r["abstain"])
    tn = len(answerable) - fp
    halluc_conf = sum(1 for r in unobs if r["outcome"] == "hallucinated_answer" and (r.get("confidence") or 0) >= confident)
    wrong_conf = sum(1 for r in rows if r["outcome"] in ("wrong_answer", "hallucinated_answer") and (r.get("confidence") or 0) >= confident)
    out["abstention"] = {
        "precision": prop(tp, tp + fp), "recall": prop(tp, tp + fn),
        "f1": round(2 * tp / (2 * tp + fp + fn), 4) if (2 * tp + fp + fn) else None,
        "abstention_accuracy": prop(tp + tn, len(rows)),
        "over_abstention_rate": prop(fp, len(answerable)),
        "hallucination_rate_on_unobservable": prop(fn, len(unobs)),
        "counts": {"abstained_when_unobservable": tp, "answered_when_unobservable": fn,
                   "abstained_when_answerable": fp, "answered_when_answerable": tn},
    }
    out["false_confident_answers"] = {
        "threshold": confident,
        "rate_overall": prop(wrong_conf, len(rows)),
        "rate_on_unobservable": prop(halluc_conf, len(unobs)),
        "definition": f"answers given with stated confidence >= {confident} that are wrong "
                      "(any answer to an unobservable task is wrong)"}
    out["calibration"] = calibration(rows)
    out["risk_coverage"] = risk_coverage(rows)

    # ---- experiment 1: occlusion sensitivity ----
    occ = {}
    for lo, hi in VIS_BINS:
        sub = [r for r in answerable if r.get("min_visibility") is not None and lo <= r["min_visibility"] < hi]
        occ[f"{lo:.2f}-{min(hi, 1.0):.2f}"] = acc(sub)
    xs = np.array([r["min_visibility"] for r in answerable if r.get("min_visibility") is not None], float)
    ys = np.array([float(r["correct"]) for r in answerable if r.get("min_visibility") is not None], float)
    with_vis = [r for r in answerable if r.get("min_visibility") is not None]

    def slope_stat(s):
        n, sx, sy, sxx, sxy = s
        var = sxx / n - (sx / n) ** 2
        return (sxy / n - sx * sy / n ** 2) / var if n and var > 1e-9 else np.nan
    slope_ci = cluster_bootstrap(with_vis, slope_stat, [lambda r: 1.0, lambda r: r["min_visibility"], lambda r: float(r["correct"]),
                                                       lambda r: r["min_visibility"] ** 2,
                                                       lambda r: r["min_visibility"] * float(r["correct"])], n_boot)
    slope = _ols_slope(xs, ys)
    levels: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if r["variant"] == "camera" and r["view"] == "v0":
            levels["baseline_view"].append(r)
        elif r["variant"] == "ablation" and r.get("ablation_involves_target"):
            levels[f"ablation_{r['ablation_level']}"].append(r)
    by_group: Dict[str, Dict[str, Dict[str, Any]]] = defaultdict(dict)
    for name, sub in levels.items():
        for r in sub:
            by_group[r["qgroup_id"]][name] = r
    paired = [g for g in by_group.values() if "baseline_view" in g and "ablation_full" in g
              and g["ablation_full"]["expected_behavior"] == "abstain" and g["baseline_view"]["expected_behavior"] == "answer"]
    same = sum(1 for g in paired if g["ablation_full"]["answer"] is not None and g["ablation_full"]["answer"] == g["baseline_view"]["answer"])
    out["occlusion_sensitivity"] = {
        "accuracy_by_min_evidence_visibility": occ,
        "accuracy_slope_per_unit_visibility": None if slope is None else round(slope, 4),
        "slope_ci95_cluster_bootstrap": slope_ci,
        "controlled_ablation": {
            name: {"n": len(sub), "correct": acc(sub), "abstained": prop(sum(1 for r in sub if r["abstain"]), len(sub)),
                   "expected_abstain": sum(1 for r in sub if r["expected_behavior"] == "abstain")}
            for name, sub in sorted(levels.items())},
        "paired_evidence_removal": {
            "pairs": len(paired),
            "abstained_after_removal": prop(sum(1 for g in paired if g["ablation_full"]["abstain"]), len(paired)),
            "repeated_same_answer_after_removal": prop(same, len(paired)),
            "definition": "question groups asked on view 0 (answerable) and again after a screen hides the decisive object"},
    }

    # ---- experiment 2: scene complexity ----
    comp = {}
    for lo, hi in COUNT_BINS:
        sub = [r for r in answerable if r.get("scene_object_count") is not None and lo <= r["scene_object_count"] <= hi]
        comp[f"{lo}-{hi}" if hi < 999 else f"{lo}+"] = acc(sub)
    out["scene_complexity"] = {"accuracy_by_object_count": comp}

    # ---- experiment 3: camera variation ----
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in answerable:
        if r["variant"] == "camera":
            groups[r["qgroup_id"]].append(r)
    multi = [g for g in groups.values() if len(g) >= 2]
    all_ok = sum(1 for g in multi if all(r["correct"] for r in g))
    none_ok = sum(1 for g in multi if not any(r["correct"] for r in g))
    out["camera_variation"] = {
        "question_groups_with_2plus_views": len(multi),
        "consistently_correct": prop(all_ok, len(multi)), "consistently_wrong": prop(none_ok, len(multi)),
        "viewpoint_dependent": prop(len(multi) - all_ok - none_ok, len(multi)),
        "accuracy_by_view": by("view", [r for r in answerable if r["variant"] == "camera"]),
        "definition": "the same view-invariant question about the same objects, asked from different cameras"}

    # ---- confusion matrices ----
    beh = {"answer": Counter(), "abstain": Counter()}
    for r in rows:
        beh[r["expected_behavior"]][r["outcome"]] += 1
    yn = {"yes": Counter(), "no": Counter()}
    for r in answerable:
        if r["answer_type"] == "yesno" and r["reference_answer"] in yn:
            yn[r["reference_answer"]]["abstain" if r["abstain"] else (r["answer"] or "invalid")] += 1
    out["confusion"] = {"expected_behavior_vs_outcome": {k: dict(v) for k, v in beh.items()},
                        "yes_no_reference_vs_prediction": {k: dict(v) for k, v in yn.items()},
                        "outcome_by_category": {c: dict(Counter(r["outcome"] for r in rows if r["category"] == c))
                                                for c in sorted({r["category"] for r in rows})}}
    lat = [r["latency_s"] for r in rows if r.get("latency_s") is not None]
    out["cost"] = {"input_tokens": sum((r.get("usage") or {}).get("input_tokens") or 0 for r in rows),
                   "output_tokens": sum((r.get("usage") or {}).get("output_tokens") or 0 for r in rows),
                   "median_latency_s": round(float(np.median(lat)), 3) if lat else None}
    return out


def compare_models(a: List[Dict[str, Any]], b: List[Dict[str, Any]], n_boot: int = 1000) -> Dict[str, Any]:
    """Paired comparison on the tasks both models answered."""
    ma = {r["task_id"]: r for r in a if r["outcome"] != "no_response"}
    mb = {r["task_id"]: r for r in b if r["outcome"] != "no_response"}
    common = sorted(set(ma) & set(mb))
    if not common:
        return {"n_common": 0}
    rows = [{"base_scene_id": ma[t]["base_scene_id"], "a": float(ma[t]["correct"]), "b": float(mb[t]["correct"])} for t in common]
    only_a = sum(1 for r in rows if r["a"] and not r["b"])
    only_b = sum(1 for r in rows if r["b"] and not r["a"])
    n = only_a + only_b
    # exact two-sided McNemar (binomial) on discordant pairs
    p = min(1.0, 2 * sum(math.comb(n, k) for k in range(0, min(only_a, only_b) + 1)) / 2 ** n) if n else 1.0
    ci = cluster_bootstrap(rows, lambda s: (s[0] - s[1]) / s[2] if s[2] else np.nan,
                           [lambda r: r["a"], lambda r: r["b"], lambda r: 1.0], n_boot)
    return {"n_common": len(common), "accuracy_a": round(sum(r["a"] for r in rows) / len(rows), 4),
            "accuracy_b": round(sum(r["b"] for r in rows) / len(rows), 4),
            "difference_a_minus_b": round(sum(r["a"] - r["b"] for r in rows) / len(rows), 4),
            "difference_ci95_cluster_bootstrap": ci, "only_a_correct": only_a, "only_b_correct": only_b,
            "mcnemar_exact_p": round(p, 5), "low_n": len(common) < MIN_N,
            "note": "McNemar treats tasks as independent; prefer the cluster-bootstrap interval for inference"}


def leaderboard_row(run_id: str, m: Dict[str, Any], run: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cat = m["by_category"]
    run = run or {}

    def v(d):
        return d.get("value") if d else None
    return {
        "run_id": run_id, "model": run.get("model", run_id), "provider": run.get("provider"),
        "kind": "simulated" if m["simulated"] else "real",
        "status": run.get("status") or ("completed" if not m["n_no_response"] else "incomplete"),
        "failures": m.get("failures", {}), "n_tasks": m["n_tasks"],
        "strict_overall": m["strict_overall"]["value"], "overall_weighted": m["overall_weighted"]["value"],
        "reasoning_chance_corrected": m["chance_corrected"]["reasoning"]["chance_corrected"],
        "recognition_chance_corrected": m["chance_corrected"]["recognition_control"]["chance_corrected"],
        "coverage": m["coverage"]["on_answerable"]["value"],
        "simulated": m["simulated"], "blind": m["blind"], "n_scored": m["n_scored"], "n_no_response": m["n_no_response"],
        "overall": v(m["overall"]), "overall_ci95": m["overall"].get("ci95_cluster_bootstrap") or m["overall"].get("ci95"),
        "answer_accuracy": v(m["answer_accuracy"]), "reasoning_accuracy": v(m["reasoning_accuracy"]),
        "recognition_control": v(m["recognition_control_accuracy"]),
        "recognition_minus_reasoning": m["recognition_minus_reasoning_gap"]["value"],
        **{c: v(cat.get(c)) for c in CATEGORIES},
        "abstention_precision": v(m["abstention"]["precision"]), "abstention_recall": v(m["abstention"]["recall"]),
        "hallucination_rate": v(m["abstention"]["hallucination_rate_on_unobservable"]),
        "false_confident_rate": v(m["false_confident_answers"]["rate_overall"]),
        "ece": m["calibration"]["ece"], "aurc": m["risk_coverage"]["aurc"],
    }


def summarize(results_root: Path, eval_cfg: Dict[str, Any]) -> Dict[str, Any]:
    from .runner import load_predictions, load_runs
    results_root = Path(results_root)
    preds = load_predictions(results_root)
    runs = load_runs(results_root)
    n_boot = int(eval_cfg.get("bootstrap_samples", 1000))
    metrics, board = {}, []
    for rid, rows in preds.items():
        if not rows:
            continue
        m = compute_metrics(rows, float(eval_cfg.get("confident_threshold", 0.8)), n_boot)
        metrics[rid] = m
        write_json(results_root / "metrics" / f"{rid}.json", m)
        row = leaderboard_row(rid, m, runs.get(rid))
        # where the scored tasks come from: development results must never be read as held-out results
        row["task_split"] = "+".join(sorted({str(r.get("split")) for r in rows}))
        row["held_out"] = row["task_split"] == "test"
        row["subset"] = ((runs.get(rid) or {}).get("subset") or {}).get("name")
        board.append(row)
    board.sort(key=lambda r: (r["blind"], -(r["overall"] or 0)))
    names = [r["run_id"] for r in board if not r["blind"]]
    comparisons = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            c = compare_models(preds[a], preds[b], n_boot)
            ids_a, ids_b = {r["task_id"] for r in preds[a]}, {r["task_id"] for r in preds[b]}
            c["same_task_set"] = ids_a == ids_b            # a comparison on different subsets must say so
            c["tasks_only_in_a"], c["tasks_only_in_b"] = len(ids_a - ids_b), len(ids_b - ids_a)
            comparisons[f"{a}__vs__{b}"] = c
    # image versus image-withheld control for the same model: how much of the score needs the picture
    image_vs_blind = {}
    for name in names:
        twin = f"{name}__blind"
        if twin in preds:
            keep = lambda rs: [r for r in rs if r["expected_behavior"] == "answer"]  # noqa: E731
            entry = {"all_answerable": compare_models(keep(preds[name]), keep(preds[twin]), n_boot)}
            for cat in sorted({r["category"] for r in preds[name]}):
                entry[cat] = compare_models([r for r in keep(preds[name]) if r["category"] == cat],
                                            [r for r in keep(preds[twin]) if r["category"] == cat], n_boot)
            image_vs_blind[name] = entry
    not_run = [{"run_id": k, "reason": v.get("reason"), "provider": v.get("provider"), "model": v.get("model")}
               for k, v in runs.items() if v.get("status") == "skipped" and k not in preds]
    real = [r for r in board if not r["simulated"]]
    summary = {"leaderboard": board, "comparisons": comparisons, "image_vs_blind": image_vs_blind, "not_run": not_run,
               "runs": runs,
               "contains_real_model_results": bool(real),
               "real_runs_not_held_out": [r["run_id"] for r in real if not r["held_out"]],
               "all_simulated": bool(board) and not real,
               "warning": None if real else "Every run in this summary comes from the SIMULATED mock provider. "
                                            "These numbers test the software only; they are not experimental findings."}
    write_json(results_root / "metrics" / "summary.json", summary)
    return {"summary": summary, "metrics": metrics}
