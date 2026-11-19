"""Static figures for the report (matplotlib, headless)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import cv2  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from PIL import Image  # noqa: E402

from ..pipeline import read_jsonl  # noqa: E402
from . import style as S  # noqa: E402
from .metrics import VIS_BINS  # noqa: E402

plt.rcParams.update({
    "figure.facecolor": S.SURFACE, "axes.facecolor": S.SURFACE, "savefig.facecolor": S.SURFACE,
    "font.family": "sans-serif", "font.size": 10, "text.color": S.INK, "axes.labelcolor": S.INK2,
    "axes.edgecolor": S.AXIS, "axes.linewidth": 0.8, "xtick.color": S.MUTED, "ytick.color": S.MUTED,
    "xtick.labelcolor": S.INK2, "ytick.labelcolor": S.INK2, "axes.grid": True, "grid.color": S.GRID,
    "grid.linewidth": 0.7, "grid.linestyle": "-", "axes.axisbelow": True, "axes.spines.top": False,
    "axes.spines.right": False, "legend.frameon": False, "axes.titlesize": 11, "axes.titleweight": "bold",
    "axes.titlelocation": "left",
})
SEQ_CMAP = LinearSegmentedColormap.from_list("vp_blue", [S.SURFACE] + S.SEQUENTIAL)


def _val(d: Optional[Dict[str, Any]]) -> Optional[float]:
    return None if not d else d.get("value")


def _err(d: Optional[Dict[str, Any]]):
    if not d or d.get("value") is None or not d.get("ci95"):
        return 0.0, 0.0
    return d["value"] - d["ci95"][0], d["ci95"][1] - d["value"]


def _finish(fig, path: Path, note: str = "") -> str:
    if note:
        fig.text(0.01, 0.005, note, fontsize=8, color=S.MUTED, ha="left", va="bottom")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def _grouped_bars(ax, groups: List[str], labels: List[str], series: Dict[str, List[Optional[Dict[str, Any]]]],
                  colors: Dict[str, str]) -> None:
    n = len(series)
    width = min(0.8 / max(n, 1), 0.26)
    for k, (rid, cells) in enumerate(series.items()):
        xs = np.arange(len(groups)) + (k - (n - 1) / 2) * width
        vals = [(_val(c) if _val(c) is not None else 0.0) for c in cells]
        errs = np.array([_err(c) for c in cells]).T
        ax.bar(xs, vals, width=width * 0.86, color=colors[rid], label=rid, linewidth=0, zorder=2)
        ax.errorbar(xs, vals, yerr=errs, fmt="none", ecolor=S.INK2, elinewidth=0.9, capsize=2, zorder=3)
    ax.set_xticks(np.arange(len(groups)))
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.05)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="x", visible=False)


def _lines(ax, xs_labels: List[str], series: Dict[str, List[Optional[Dict[str, Any]]]], colors: Dict[str, str]) -> None:
    for rid, cells in series.items():
        pts = [(i, _val(c), _err(c)) for i, c in enumerate(cells) if _val(c) is not None]
        if not pts:
            continue
        x = [p[0] for p in pts]; y = [p[1] for p in pts]
        ax.errorbar(x, y, yerr=np.array([p[2] for p in pts]).T, color=colors[rid], linewidth=2, marker="o", markersize=7,
                    markeredgecolor=S.SURFACE, markeredgewidth=1.5, elinewidth=0.9, capsize=2, label=rid, zorder=3)
    ax.set_xticks(range(len(xs_labels)))
    ax.set_xticklabels(xs_labels)
    ax.set_ylim(0, 1.05)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlim(-0.3, len(xs_labels) - 0.7)


def failure_panels(dataset_root: Path, results_root: Path, run_id: str, preds: List[Dict[str, Any]], tasks: Dict[str, Dict[str, Any]],
                   out_dir: Path, limit: int = 4) -> List[str]:
    """Image + highlighted evidence objects + question / reference / prediction for a few failures."""
    from ..demo import result_panel
    out = []
    fails = [p for p in preds if not p["correct"] and p["outcome"] != "no_response"]
    seen_cat = set()
    picks = []
    for p in sorted(fails, key=lambda p: p["task_id"]):       # one per category first
        if p["category"] not in seen_cat:
            seen_cat.add(p["category"]); picks.append(p)
    picks = picks[:limit]
    for p in picks:
        t = tasks.get(p["task_id"])
        if not t:
            continue
        img = np.asarray(Image.open(dataset_root / t["image_path"]).convert("RGB"))
        ann = json.loads((dataset_root / "annotations" / t["base_scene_id"] / f"{t['scene_id']}.json").read_text())
        mask = cv2.imread(str(dataset_root / ann["image"]["mask_path"]), cv2.IMREAD_UNCHANGED)
        iids = [o["uid"] and ann["instance_ids"][o["uid"]] for o in t["evidence"]["objects"].values()]
        said = "ABSTAINED" if p["abstain"] else (p["answer"] or f"unparseable: {p.get('answer_raw')}")
        why = "; ".join(t["evidence"].get("why_unobservable", [])) or f"verified by {t['verification_method']}"
        panel = result_panel(img, mask, iids, [f"Q: {t['question']}", f"Reference: {t['reference_answer']}  ({why})",
                                               f"{run_id}: {said}  ->  INCORRECT [{p['outcome']}]"], False)
        path = out_dir / f"failure_{run_id}_{t['task_id']}.png"
        Image.fromarray(panel).save(path)
        out.append(str(path))
    return out


def make_figures(dataset_root: Path, results_root: Path) -> Dict[str, Any]:
    dataset_root, results_root = Path(dataset_root), Path(results_root)
    fig_dir = results_root / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    summary_path = results_root / "metrics" / "summary.json"
    if not summary_path.exists():
        return {}
    summary = json.loads(summary_path.read_text())
    runs = [r["run_id"] for r in summary["leaderboard"] if not r["blind"]]
    metrics = {rid: json.loads((results_root / "metrics" / f"{rid}.json").read_text()) for rid in runs}
    if not runs:
        return {}
    colors = S.model_colors(runs)
    note = "SIMULATED model outputs: software test only, not experimental findings." if summary["all_simulated"] else ""
    figs: Dict[str, Any] = {}
    w = max(7.5, 1.6 * 5 + 0.5 * len(runs))

    fig, ax = plt.subplots(figsize=(w, 4.2))
    cats = [c for c in S.CATEGORY_ORDER if any(c in metrics[r]["by_category"] for r in runs)]
    _grouped_bars(ax, cats, [S.CATEGORY_LABELS[c] for c in cats],
                  {r: [metrics[r]["by_category"].get(c) for c in cats] for r in runs}, colors)
    ax.set_title("Answer accuracy by capability (answerable tasks, Wilson 95% intervals)")
    ax.legend(ncol=min(4, len(runs)), loc="upper center", bbox_to_anchor=(0.5, -0.12))
    figs["capability"] = _finish(fig, fig_dir / "capability_comparison.png", note)

    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    _lines(ax, S.DIFFICULTY_ORDER, {r: [metrics[r]["by_difficulty"].get(d) for d in S.DIFFICULTY_ORDER] for r in runs}, colors)
    ax.set_title("Answer accuracy by scene difficulty")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=min(4, len(runs)))
    figs["difficulty"] = _finish(fig, fig_dir / "difficulty_curve.png", note)

    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    keys = [f"{lo:.2f}-{min(hi, 1.0):.2f}" for lo, hi in VIS_BINS]
    _lines(ax, [k.replace("-", " to ") for k in keys],
           {r: [metrics[r]["occlusion_sensitivity"]["accuracy_by_min_evidence_visibility"].get(k) for k in keys] for r in runs}, colors)
    ax.set_xlabel("least-visible evidence object: visible fraction of its silhouette")
    ax.set_title("Occlusion sensitivity: accuracy as evidence visibility falls")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=min(4, len(runs)))
    figs["occlusion"] = _finish(fig, fig_dir / "occlusion_curve.png", note)

    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    ckeys = list(next(iter(metrics.values()))["scene_complexity"]["accuracy_by_object_count"])
    _lines(ax, ckeys, {r: [metrics[r]["scene_complexity"]["accuracy_by_object_count"].get(k) for k in ckeys] for r in runs}, colors)
    ax.set_xlabel("objects in the scene")
    ax.set_title("Scene complexity: accuracy by object count")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=min(4, len(runs)))
    figs["complexity"] = _finish(fig, fig_dir / "complexity_curve.png", note)

    fig, ax = plt.subplots(figsize=(w, 4.0))
    names = ["abstention recall", "abstention precision", "answered when it\nshould abstain", "confident and wrong"]
    _grouped_bars(ax, names, names, {r: [metrics[r]["abstention"]["recall"], metrics[r]["abstention"]["precision"],
                                         metrics[r]["abstention"]["hallucination_rate_on_unobservable"],
                                         metrics[r]["false_confident_answers"]["rate_overall"]] for r in runs}, colors)
    ax.set_title("Metacognition: abstaining when the evidence is not in the image")
    ax.legend(ncol=min(4, len(runs)), loc="upper center", bbox_to_anchor=(0.5, -0.16))
    figs["abstention"] = _finish(fig, fig_dir / "abstention.png", note)

    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for r in runs:
        curve = metrics[r]["risk_coverage"]["curve"]
        if curve:
            ax.plot([c["coverage"] for c in curve], [c["risk"] for c in curve], color=colors[r], linewidth=2, label=r)
    ax.set_xlabel("coverage (share of all tasks answered, most confident first)")
    ax.set_ylabel("risk (error rate among answered)")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.set_title("Risk-coverage: does stated confidence rank errors?")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=min(4, len(runs)))
    figs["risk_coverage"] = _finish(fig, fig_dir / "risk_coverage.png", note)

    cols = min(len(runs), 4)
    rows_n = int(np.ceil(len(runs) / cols))
    fig, axes = plt.subplots(rows_n, cols, figsize=(3.3 * cols, 3.4 * rows_n), squeeze=False)
    for ax in axes.ravel():
        ax.set_visible(False)
    for ax, r in zip(axes.ravel(), runs):
        ax.set_visible(True)
        cal = metrics[r]["calibration"]
        ax.plot([0, 1], [0, 1], color=S.AXIS, linewidth=1)
        if cal["bins"]:
            ax.plot([b["mean_confidence"] for b in cal["bins"]], [b["accuracy"] for b in cal["bins"]], color=colors[r],
                    linewidth=2, marker="o", markersize=6, markeredgecolor=S.SURFACE, markeredgewidth=1.2)
        ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal")
        ece = "n/a" if cal["ece"] is None else f"{cal['ece']:.3f}"
        ax.set_title(f"{r}\nECE {ece} (n={cal['n']})", fontsize=9)
        ax.set_xlabel("stated confidence"); ax.set_ylabel("accuracy")
    fig.suptitle("Reliability of stated confidence (diagonal = perfectly calibrated)", x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.tight_layout()
    figs["calibration"] = _finish(fig, fig_dir / "calibration.png", note)

    outcomes = ["correct_answer", "wrong_answer", "over_abstain", "invalid", "correct_abstain", "hallucinated_answer"]
    cols = min(len(runs), 2)
    rows_n = int(np.ceil(len(runs) / cols))
    fig, axes = plt.subplots(rows_n, cols, figsize=(5.4 * cols, 2.9 * rows_n), squeeze=False)
    for ax in axes.ravel():
        ax.set_visible(False)
    for ax, r in zip(axes.ravel(), runs):
        ax.set_visible(True)
        conf = metrics[r]["confusion"]["expected_behavior_vs_outcome"]
        mat = np.array([[conf.get(e, {}).get(o, 0) for o in outcomes] for e in ("answer", "abstain")], float)
        share = mat / np.maximum(mat.sum(axis=1, keepdims=True), 1)
        ax.imshow(share, cmap=SEQ_CMAP, vmin=0, vmax=1, aspect="auto")
        for i in range(2):
            for j in range(len(outcomes)):
                if mat[i, j]:
                    ax.text(j, i, f"{int(mat[i, j])}", ha="center", va="center", fontsize=9,
                            color="#ffffff" if share[i, j] > 0.55 else S.INK)
        ax.set_xticks(range(len(outcomes)))
        ax.set_xticklabels([S.OUTCOME_LABELS[o].replace(" (", "\n(") for o in outcomes], fontsize=7, rotation=30, ha="right")
        ax.set_yticks([0, 1]); ax.set_yticklabels(["should answer", "should abstain"], fontsize=8)
        ax.grid(False)
        ax.set_title(r, fontsize=9)
    fig.suptitle("Expected behaviour vs. what the model did (counts; shade = row share)", x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.tight_layout()
    figs["confusion"] = _finish(fig, fig_dir / "confusion_matrices.png", note)

    tasks = {t["task_id"]: t for t in read_jsonl(dataset_root / "questions" / "tasks.jsonl")}
    fail_dir = fig_dir / "failure_cases"
    fail_dir.mkdir(exist_ok=True)
    figs["failures"] = {}
    for r in runs[:4]:
        preds = read_jsonl(results_root / "predictions" / f"{r}.jsonl")
        try:
            figs["failures"][r] = failure_panels(dataset_root, results_root, r, preds, tasks, fail_dir)
        except Exception as exc:      # a missing image must not break report generation
            figs["failures"][r] = []
            figs.setdefault("warnings", []).append(f"failure panels for {r}: {exc}")
    return figs
