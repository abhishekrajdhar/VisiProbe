"""Paired comparison of two models that answered the same tasks.

Both models are scored on identical task ids, so every statistic here is paired: a task contributes the pair
(model A correct?, model B correct?). Three things are reported for each comparison and none of them alone decides it:

* the difference in accuracy with a 95% interval obtained by resampling whole base scenes (tasks that share a scene
  are not independent);
* a two-sided test that respects the same clustering: the net number of tasks won by A inside each scene keeps its
  size and gets a random sign (a sign-flip permutation test);
* the exact McNemar test on the discordant pairs, for reference; it treats tasks as independent.

Effect sizes: the difference in accuracy, the share of discordant pairs won by A with an exact (Clopper-Pearson)
interval, the matched-pairs odds ratio, and Cohen's g.

A model is called better only if the clustered interval excludes zero. Two point estimates that differ are not
evidence of a difference.

This module reads predictions; it never writes into a model's results folder.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from .metrics import CATEGORIES, CONTROL_CATEGORY, MIN_N, cluster_bootstrap, compare_models, prop
from .primary import primary_analysis
from .runner import load_predictions, load_runs

N_PERMUTATIONS = 20000

PLAN = {
    "primary": "paired difference in overall accuracy (correct answer, or abstention when the evidence is not in the "
               "image) on the tasks both models were scored on; 95% interval from resampling base scenes; two-sided "
               "sign-flip permutation test over base scenes",
    "decision_rule": "a model is called better only if the 95% clustered interval of the difference excludes zero; "
                     "otherwise the result is reported as 'no difference detected at this sample size'",
    "secondary": ["the same paired analysis for each capability, the recognition control, the pooled reasoning tasks and "
                  "abstention on unobservable tasks; permutation p-values adjusted with Holm's method across this family",
                  "difference between the two models' recognition-versus-reasoning gaps (chance-corrected)",
                  "image versus image-withheld, per model, and the difference between the two image benefits"],
    "exploratory": ["task-level agreement and the list of discordant tasks", "per-template and per-difficulty tables",
                    "geometric clearance analysis (evaluation/clearance.py)"],
    "failures": "a task enters a paired analysis only if both models returned a scorable reply; failed, refused and "
                "truncated calls are counted per model, and a strict analysis that counts them as wrong is reported next to it",
}


# ---------------------------------------------------------------------------------------------- small statistics
def mcnemar_exact(only_a: int, only_b: int) -> float:
    """Two-sided exact McNemar p-value (binomial test on the discordant pairs)."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(0, min(only_a, only_b) + 1)) / 2 ** n)


def _binom_cdf(k: int, n: int, p: float) -> float:
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, k + 1))


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> List[float]:
    """Exact two-sided interval for a binomial proportion."""
    if n == 0:
        return [0.0, 1.0]

    def solve(f, target, increasing):
        lo, hi = 0.0, 1.0
        for _ in range(70):
            mid = (lo + hi) / 2
            if (f(mid) < target) == increasing:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    # lower bound: P(X >= k | p) = alpha/2 (increasing in p); upper bound: P(X <= k | p) = alpha/2 (decreasing in p)
    lower = 0.0 if k == 0 else solve(lambda p: 1 - _binom_cdf(k - 1, n, p), alpha / 2, True)
    upper = 1.0 if k == n else solve(lambda p: _binom_cdf(k, n, p), alpha / 2, False)
    return [round(lower, 4), round(upper, 4)]


def cluster_permutation_p(rows: List[Dict[str, Any]], n_perm: int = N_PERMUTATIONS, seed: int = 0) -> float:
    """Two-sided sign-flip test: each base scene's net (A correct - B correct) keeps its size and gets a random sign."""
    net: Dict[str, float] = {}
    for r in rows:
        net[r["base_scene_id"]] = net.get(r["base_scene_id"], 0.0) + r["a"] - r["b"]
    d = np.array([v for v in net.values() if v != 0.0])
    if d.size == 0:
        return 1.0
    observed = abs(float(d.sum()))
    rng = np.random.default_rng(seed)
    signs = rng.integers(0, 2, size=(n_perm, d.size)) * 2 - 1
    stats = np.abs(signs @ d)
    return round(float((np.sum(stats >= observed - 1e-9) + 1) / (n_perm + 1)), 5)


def holm(pvalues: Dict[str, Optional[float]]) -> Dict[str, Optional[float]]:
    """Holm step-down adjustment; None values are passed through."""
    items = sorted(((k, p) for k, p in pvalues.items() if p is not None), key=lambda kv: kv[1])
    out: Dict[str, Optional[float]] = {k: None for k in pvalues}
    running = 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (len(items) - i) * p))
        out[k] = round(running, 5)
    return out


def paired(rows: List[Dict[str, Any]], n_boot: int = 2000) -> Dict[str, Any]:
    """Paired statistics for rows carrying `a`, `b` (0/1 correctness) and `base_scene_id`."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    ka, kb = int(sum(r["a"] for r in rows)), int(sum(r["b"] for r in rows))
    both = sum(1 for r in rows if r["a"] and r["b"])
    only_a = sum(1 for r in rows if r["a"] and not r["b"])
    only_b = sum(1 for r in rows if r["b"] and not r["a"])
    neither = n - both - only_a - only_b
    ci = cluster_bootstrap(rows, lambda s: (s[0] - s[1]) / s[2] if s[2] else np.nan,
                           [lambda r: r["a"], lambda r: r["b"], lambda r: 1.0], n_boot)
    disc = only_a + only_b
    share = clopper_pearson(only_a, disc) if disc else None
    return {
        "n": n, "n_base_scenes": len({r["base_scene_id"] for r in rows}), "a": prop(ka, n), "b": prop(kb, n),
        "difference_a_minus_b": round((ka - kb) / n, 4), "difference_ci95_cluster_bootstrap": ci,
        "ci_excludes_zero": bool(ci and (ci[0] > 0 or ci[1] < 0)),
        "table": {"both_correct": both, "only_a_correct": only_a, "only_b_correct": only_b, "both_wrong": neither},
        "discordant_pairs": disc,
        "cluster_permutation_p": cluster_permutation_p(rows),
        "mcnemar_exact_p": round(mcnemar_exact(only_a, only_b), 5),
        "effect_sizes": {
            "difference_in_accuracy": round((ka - kb) / n, 4),
            "share_of_discordant_pairs_won_by_a": None if not disc else {"value": round(only_a / disc, 4), "ci95_exact": share},
            "matched_odds_ratio_a_over_b": None if only_b == 0 else round(only_a / only_b, 3),
            "cohens_g": None if not disc else round(abs(only_a / disc - 0.5), 4),
        },
        "low_n": n < MIN_N,
    }


# ---------------------------------------------------------------------------------------------- loading and checks
def _load(results_root: Path, run_id: str):
    return load_predictions(Path(results_root)).get(run_id), load_runs(Path(results_root)).get(run_id)


def _protocol(manifest: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    path = ((manifest or {}).get("dataset") or {}).get("protocol")
    if path and Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return None


def comparability(pa, ma, pb, mb) -> Dict[str, Any]:
    """Everything that must be equal for the two runs to be compared, with the differences listed."""
    ids_a, ids_b = {r["task_id"] for r in pa}, {r["task_id"] for r in pb}
    problems: List[str] = []
    if ids_a != ids_b:
        problems.append(f"task ids differ: {len(ids_a - ids_b)} only in A, {len(ids_b - ids_a)} only in B")
    for key, label in (("prompt_fingerprint", "prompt"), ("task_ids_sha256", "task list hash"), ("blind", "image condition")):
        if (ma or {}).get(key) != (mb or {}).get(key):
            problems.append(f"{label} differs: {(ma or {}).get(key)} vs {(mb or {}).get(key)}")
    da, db = (ma or {}).get("dataset") or {}, (mb or {}).get("dataset") or {}
    if da.get("config_hash") != db.get("config_hash"):
        problems.append(f"dataset config hash differs: {da.get('config_hash')} vs {db.get('config_hash')}")
    proto_a, proto_b = _protocol(ma), _protocol(mb)
    shared_code = None
    if proto_a and proto_b:
        for key in ("dataset", "prompt", "scoring"):
            if proto_a.get(key) != proto_b.get(key):
                problems.append(f"frozen protocols disagree on {key}")
        if (proto_a.get("subset") or {}).get("task_ids_sha256") != (proto_b.get("subset") or {}).get("task_ids_sha256"):
            problems.append("frozen protocols fix different task subsets")
        ca, cb = proto_a.get("code") or {}, proto_b.get("code") or {}
        shared = sorted(set(ca) & set(cb))
        differing = [f for f in shared if ca[f] != cb[f]]
        shared_code = {"files_pinned_by_both": shared, "differing": differing}
        if differing:
            problems.append("request, parsing or scoring code differs between the two protocols: " + ", ".join(differing))
    return {
        "comparable": not problems, "problems": problems,
        "n_tasks_a": len(ids_a), "n_tasks_b": len(ids_b), "n_common": len(ids_a & ids_b),
        "same_task_ids": ids_a == ids_b, "task_ids_sha256": (ma or {}).get("task_ids_sha256"),
        "prompt_fingerprint": (ma or {}).get("prompt_fingerprint"),
        "protocol_a": da.get("protocol"), "protocol_b": db.get("protocol"), "shared_code": shared_code,
        "split_a": (ma or {}).get("split"), "split_b": (mb or {}).get("split"),
        "simulated": bool((ma or {}).get("simulated") or (mb or {}).get("simulated")),
    }


def _merge(pa: List[Dict[str, Any]], pb: List[Dict[str, Any]], strict: bool = False) -> List[Dict[str, Any]]:
    """One row per task both models were scored on (or, with `strict`, per common task with failures as wrong)."""
    ma, mb = {r["task_id"]: r for r in pa}, {r["task_id"]: r for r in pb}
    rows = []
    for tid in sorted(set(ma) & set(mb)):
        a, b = ma[tid], mb[tid]
        failed = a["outcome"] == "no_response" or b["outcome"] == "no_response"
        if failed and not strict:
            continue
        rows.append({
            "task_id": tid, "base_scene_id": a["base_scene_id"], "scene_id": a.get("scene_id"), "category": a["category"],
            "template": a["template"], "difficulty": a.get("difficulty"), "view": a.get("view"),
            "expected_behavior": a["expected_behavior"], "evidence_condition": a.get("evidence_condition"),
            "n_options": a.get("n_options"), "reference_answer": a.get("reference_answer"),
            "a": float(bool(a["correct"]) and a["outcome"] != "no_response"),
            "b": float(bool(b["correct"]) and b["outcome"] != "no_response"),
            "answer_a": "ABSTAIN" if a.get("abstain") else a.get("answer"), "answer_b": "ABSTAIN" if b.get("abstain") else b.get("answer"),
            "outcome_a": a["outcome"], "outcome_b": b["outcome"],
            "confidence_a": a.get("confidence"), "confidence_b": b.get("confidence"),
        })
    return rows


def _kappa(correct: float, n: float, chance_sum: float) -> float:
    if not n:
        return float("nan")
    c = chance_sum / n
    return (correct / n - c) / (1 - c) if c < 1 else float("nan")


def _gap_difference(rows: List[Dict[str, Any]], n_boot: int) -> Dict[str, Any]:
    """(A's recognition-minus-reasoning gap) minus (B's), both chance-corrected, on the same answerable tasks."""
    sub = [r for r in rows if r["expected_behavior"] == "answer" and (r["category"] == CONTROL_CATEGORY or r["category"] in CATEGORIES)]
    if not any(r["category"] == CONTROL_CATEGORY for r in sub) or not any(r["category"] in CATEGORIES for r in sub):
        return {"value": None, "ci95_cluster_bootstrap": None}
    is_c = lambda r: r["category"] == CONTROL_CATEGORY  # noqa: E731
    ch = lambda r: 1.0 / max(r.get("n_options") or 2, 1)  # noqa: E731
    cols = [lambda r: r["a"] * is_c(r), lambda r: r["b"] * is_c(r), lambda r: float(is_c(r)), lambda r: ch(r) * is_c(r),
            lambda r: r["a"] * (not is_c(r)), lambda r: r["b"] * (not is_c(r)), lambda r: float(not is_c(r)), lambda r: ch(r) * (not is_c(r))]

    def stat(s):
        gap_a = _kappa(s[0], s[2], s[3]) - _kappa(s[4], s[6], s[7])
        gap_b = _kappa(s[1], s[2], s[3]) - _kappa(s[5], s[6], s[7])
        return gap_a - gap_b
    totals = np.array([sum(col(r) for r in sub) for col in cols])
    ci = cluster_bootstrap(sub, stat, cols, n_boot)
    return {"value": round(float(stat(totals)), 4), "ci95_cluster_bootstrap": ci,
            "ci_excludes_zero": bool(ci and (ci[0] > 0 or ci[1] < 0)), "n": len(sub),
            "definition": "A's chance-corrected (recognition - reasoning) minus B's, same tasks, base scenes resampled"}


def _agreement(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(rows)
    if not n:
        return {}
    pa, pb = sum(r["a"] for r in rows) / n, sum(r["b"] for r in rows) / n
    observed = sum(1 for r in rows if r["a"] == r["b"]) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    both_wrong = [r for r in rows if not r["a"] and not r["b"]]
    norm = lambda v: str(v).strip().lower()  # noqa: E731
    errs_a, errs_b = {r["task_id"] for r in rows if not r["a"]}, {r["task_id"] for r in rows if not r["b"]}
    return {
        "n": n, "same_correctness": round(observed, 4),
        "cohens_kappa_of_correctness": None if expected >= 1 else round((observed - expected) / (1 - expected), 4),
        "same_answer": round(sum(1 for r in rows if norm(r["answer_a"]) == norm(r["answer_b"])) / n, 4),
        "errors_a": len(errs_a), "errors_b": len(errs_b), "errors_shared": len(errs_a & errs_b),
        "error_overlap_jaccard": None if not (errs_a | errs_b) else round(len(errs_a & errs_b) / len(errs_a | errs_b), 4),
        "both_wrong_with_the_same_answer": None if not both_wrong else
        {"n": len(both_wrong), "k": sum(1 for r in both_wrong if norm(r["answer_a"]) == norm(r["answer_b"]))},
    }


def _failures(preds: Optional[List[Dict[str, Any]]]) -> Dict[str, Any]:
    preds = preds or []
    kinds: Dict[str, int] = {}
    for r in preds:
        if r.get("failure_type"):
            kinds[r["failure_type"]] = kinds.get(r["failure_type"], 0) + 1
    return {"n_tasks": len(preds), "n_scored": sum(1 for r in preds if r["outcome"] != "no_response"),
            "n_failed": sum(kinds.values()), "failures": kinds,
            "unparsed_replies": sum(1 for r in preds if r["outcome"] != "no_response" and r.get("parse_status") not in ("ok", None))}


# ---------------------------------------------------------------------------------------------- the comparison
def compare_runs(root_a: Path, run_a: str, root_b: Path, run_b: str, n_boot: int = 2000,
                 label_a: Optional[str] = None, label_b: Optional[str] = None) -> Dict[str, Any]:
    pa, ma = _load(root_a, run_a)
    pb, mb = _load(root_b, run_b)
    out: Dict[str, Any] = {
        "a": {"label": label_a or run_a, "run_id": run_a, "results_root": str(root_a), "model": (ma or {}).get("model"),
              "provider": (ma or {}).get("provider"), "model_versions_reported": (ma or {}).get("model_versions_reported"),
              "params": (ma or {}).get("params"), "status": (ma or {}).get("status"), **_failures(pa)},
        "b": {"label": label_b or run_b, "run_id": run_b, "results_root": str(root_b), "model": (mb or {}).get("model"),
              "provider": (mb or {}).get("provider"), "model_versions_reported": (mb or {}).get("model_versions_reported"),
              "params": (mb or {}).get("params"), "status": (mb or {}).get("status"), **_failures(pb)},
        "plan": PLAN, "bootstrap_samples": n_boot, "permutations": N_PERMUTATIONS,
    }
    if not pa or not pb:
        missing = [side["label"] for side, p in ((out["a"], pa), (out["b"], pb)) if not p]
        out["status"] = "not_comparable"
        out["reason"] = "no predictions for: " + ", ".join(missing)
        return out
    out["comparability"] = comparability(pa, ma, pb, mb)
    rows = _merge(pa, pb)
    strict_rows = _merge(pa, pb, strict=True)
    answerable = [r for r in rows if r["expected_behavior"] == "answer"]
    unobservable = [r for r in rows if r["expected_behavior"] == "abstain"]
    out["status"] = "ok" if out["comparability"]["comparable"] else "compared_with_disclosed_differences"
    out["n_pairs_scored_by_both"] = len(rows)
    out["n_pairs_excluded_for_failed_calls"] = len(strict_rows) - len(rows)
    out["overall"] = paired(rows, n_boot)
    out["overall_strict_failures_as_wrong"] = paired(strict_rows, n_boot)
    out["answerable"] = paired(answerable, n_boot)
    out["reasoning"] = paired([r for r in answerable if r["category"] in CATEGORIES], n_boot)
    out["abstention_on_unobservable"] = paired(unobservable, n_boot)
    out["by_capability"] = {c: paired([r for r in answerable if r["category"] == c], n_boot) for c in CATEGORIES + [CONTROL_CATEGORY]}
    family = {**{c: v.get("cluster_permutation_p") for c, v in out["by_capability"].items()},
              "reasoning": out["reasoning"].get("cluster_permutation_p"),
              "abstention_on_unobservable": out["abstention_on_unobservable"].get("cluster_permutation_p")}
    out["secondary_family_holm_adjusted_p"] = holm(family)
    out["over_abstention_on_answerable"] = {
        "a": prop(sum(1 for r in answerable if r["answer_a"] == "ABSTAIN"), len(answerable)),
        "b": prop(sum(1 for r in answerable if r["answer_b"] == "ABSTAIN"), len(answerable))}
    out["recognition_vs_reasoning"] = {"a": primary_analysis(pa, n_boot), "b": primary_analysis(pb, n_boot),
                                       "difference_of_gaps_a_minus_b": _gap_difference(rows, n_boot)}
    out["agreement"] = _agreement(rows)
    out["by_template"] = {t: {"n": len(sub), "a_correct": int(sum(r["a"] for r in sub)), "b_correct": int(sum(r["b"] for r in sub)),
                              "only_a_correct": sum(1 for r in sub if r["a"] and not r["b"]),
                              "only_b_correct": sum(1 for r in sub if r["b"] and not r["a"])}
                          for t in sorted({r["template"] for r in rows}) for sub in [[r for r in rows if r["template"] == t]]}
    out["by_difficulty"] = {d: paired([r for r in answerable if r["difficulty"] == d], n_boot)
                            for d in sorted({str(r["difficulty"]) for r in answerable})}
    out["by_evidence_condition"] = {e: paired([r for r in rows if r["evidence_condition"] == e], n_boot)
                                    for e in sorted({str(r["evidence_condition"]) for r in rows})}
    out["discordant_tasks"] = {
        "only_a_correct": [{k: r[k] for k in ("task_id", "scene_id", "category", "template", "reference_answer", "answer_a", "answer_b")}
                           for r in rows if r["a"] and not r["b"]],
        "only_b_correct": [{k: r[k] for k in ("task_id", "scene_id", "category", "template", "reference_answer", "answer_a", "answer_b")}
                           for r in rows if r["b"] and not r["a"]]}

    # ---- image versus image withheld
    ba, mba = _load(root_a, run_a + "__blind")
    bb, mbb = _load(root_b, run_b + "__blind")
    keep = lambda rs: [r for r in rs if r["expected_behavior"] == "answer"]  # noqa: E731
    ivb: Dict[str, Any] = {"a": compare_models(keep(pa), keep(ba), n_boot) if ba else None,
                           "b": compare_models(keep(pb), keep(bb), n_boot) if bb else None}
    if ba and bb:
        ivb["blind_a_versus_blind_b"] = paired([r for r in _merge(ba, bb) if r["expected_behavior"] == "answer"], n_boot)
        blind = {r["task_id"]: r for r in _merge(ba, bb)}
        four = [dict(r, ba=blind[r["task_id"]]["a"], bb=blind[r["task_id"]]["b"]) for r in answerable if r["task_id"] in blind]
        ci = cluster_bootstrap(four, lambda s: ((s[0] - s[1]) - (s[2] - s[3])) / s[4] if s[4] else np.nan,
                               [lambda r: r["a"], lambda r: r["ba"], lambda r: r["b"], lambda r: r["bb"], lambda r: 1.0], n_boot)
        value = sum((r["a"] - r["ba"]) - (r["b"] - r["bb"]) for r in four) / len(four) if four else None
        ivb["difference_of_image_benefits_a_minus_b"] = {
            "n": len(four), "value": None if value is None else round(value, 4), "ci95_cluster_bootstrap": ci,
            "definition": "(A with image - A without) minus (B with image - B without), answerable tasks scored in all four runs"}
    out["image_vs_blind"] = ivb

    primary = out["overall"]
    ci = primary.get("difference_ci95_cluster_bootstrap")
    out["verdict"] = {
        "primary_difference_a_minus_b": primary.get("difference_a_minus_b"), "ci95": ci,
        "cluster_permutation_p": primary.get("cluster_permutation_p"), "mcnemar_exact_p": primary.get("mcnemar_exact_p"),
        "statement": ("no difference detected at this sample size" if not primary.get("ci_excludes_zero") else
                      f"{out['a']['label'] if primary['difference_a_minus_b'] > 0 else out['b']['label']} scored higher; "
                      f"the clustered 95% interval of the difference excludes zero"),
        "rule": PLAN["decision_rule"],
    }
    return out
