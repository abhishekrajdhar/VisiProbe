"""VisiProbe dashboard (Streamlit + Plotly).

    visiprobe dashboard --config configs/sample.yaml
    # or:  VISIPROBE_DATASET=dataset VISIPROBE_RESULTS=results streamlit run src/visiprobe/dashboard/app.py

Nine pages: Overview, Scene Generator, Question Explorer, Model Leaderboard, Model Comparison, Independent Audit,
Failure Analysis, Validation Report, Reproducibility. Every chart has a table of the same numbers.
"""
from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from PIL import Image

from visiprobe.config import load_config
from visiprobe.evaluation import style as S
from visiprobe.evaluation.explain import explain
from visiprobe.evaluation.metrics import MIN_N, VIS_BINS
from visiprobe.pipeline import read_jsonl
from visiprobe.questions.templates import CATEGORIES, CONTROL_CATEGORY, TEMPLATES
from visiprobe.render import overlay

CONFIG = os.environ.get("VISIPROBE_CONFIG")

st.set_page_config(page_title="VisiProbe", page_icon="📦", layout="wide")


def _folders(env: str, names: List[str]) -> List[str]:
    out: List[str] = []
    for cand in [os.environ.get(env)] + names:
        if cand and Path(cand).exists() and str(Path(cand)) not in out:
            out.append(str(Path(cand)))
    return out or [names[-1]]


from visiprobe import catalog as _catalog          # dataset and results discovery, shared with the JSON API

RESULT_KINDS, OPEN_WEIGHT_RESULTS, REPO_ROOT = _catalog.RESULT_KINDS, _catalog.OPEN_WEIGHT_RESULTS, _catalog.REPO


def _dataset_options():
    """Frozen benchmark, shipped sample, then every generated (or precomputed demo) dataset of the Task Factory."""
    return _catalog.dataset_options()


def _results_options(dataset: Path):
    """Result folders whose runs were made on the selected dataset (others are listed after them, marked)."""
    return _catalog.results_options(dataset)


st.sidebar.markdown("## 📦 VisiProbe")
_ds = _dataset_options()
_ds_keys = list(_ds)


def _same_path(a, b) -> bool:
    return Path(a).resolve() == Path(b).resolve()


# "Explore this dataset" / "Open these results" buttons leave a pending choice; it must be written to the widgets' own
# keys before they are drawn (a keyed selectbox ignores `index` once it has state)
_pending_ds = st.session_state.pop("_select_dataset", None)
if _pending_ds is not None:
    _k = next((k for k in _ds_keys if _same_path(k, _pending_ds)), None)
    if _k is not None:
        st.session_state["dataset_select"] = _k
_ds_default = st.session_state.get("dataset_choice")
DATASET = Path(st.sidebar.selectbox("Dataset", _ds_keys, index=_ds_keys.index(_ds_default) if _ds_default in _ds_keys else 0,
                                    format_func=lambda k: _ds[k], key="dataset_select"))
st.session_state["dataset_choice"] = str(DATASET)
_match, _rest = _results_options(DATASET)
_rs = {**_match, **_rest} or {"results": "results"}
_rs_keys = list(_rs)
if st.session_state.get("_results_for") != str(DATASET):       # a new dataset: default to its own results
    if st.session_state.get("results_choice") not in _match:
        st.session_state.pop("results_choice", None)
    st.session_state["_results_for"] = str(DATASET)
_pending_rs = st.session_state.pop("_select_results", None)
if _pending_rs is not None:
    _k = next((k for k in _rs_keys if _same_path(k, _pending_rs)), None)
    if _k is not None:
        st.session_state[f"results_select::{DATASET}"] = _k
        st.session_state["results_choice"] = _k
_rs_default = st.session_state.get("results_choice")
RESULTS = Path(st.sidebar.selectbox("Results", _rs_keys, index=_rs_keys.index(_rs_default) if _rs_default in _rs_keys else 0,
                                    format_func=lambda k: _rs[k], key=f"results_select::{DATASET}"))   # one widget per dataset
st.session_state["results_choice"] = str(RESULTS)
RESULTS_ON_DATASET = str(RESULTS) in _match      # pages that join replies to this dataset's tasks require it
if not _match:
    st.sidebar.caption("No evaluation of this dataset yet: run one on the Evaluate page.")
st.markdown(f"""
<style>
  .block-container {{padding-top: 2.2rem; max-width: 1380px;}}
  .vp-tile {{background:{S.SURFACE}; border:1px solid rgba(11,11,11,.10); border-radius:10px; padding:14px 16px;}}
  .vp-tile .v {{font-size:1.9rem; font-weight:650; color:{S.INK}; line-height:1.1;}}
  .vp-tile .l {{font-size:.82rem; color:{S.INK2}; margin-top:4px;}}
  .vp-tile .s {{font-size:.74rem; color:{S.MUTED}; margin-top:2px;}}
  .vp-badge {{display:inline-block; padding:2px 9px; border-radius:999px; font-size:.75rem; font-weight:600;}}
  .vp-sim {{background:#fde9c4; color:#5b3d00; border:1px solid #f0c060;}}
  .vp-ok {{background:#dff3df; color:#0b4d0b; border:1px solid #9fd49f;}}
  .vp-bad {{background:#f9dcdc; color:#7a1414; border:1px solid #e3a3a3;}}
  .vp-q {{background:{S.SURFACE}; border-left:3px solid {S.SERIES[0]}; padding:10px 14px; border-radius:4px; font-size:1.02rem;}}
</style>""", unsafe_allow_html=True)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def stretch(fn, *args, **kwargs):
    """Call a Streamlit element full-width on both new (width='stretch') and older (use_container_width) versions."""
    try:
        return fn(*args, width="stretch", **kwargs)
    except TypeError:
        return fn(*args, use_container_width=True, **kwargs)


def tile(col, value, label, sub=""):
    col.markdown(f'<div class="vp-tile"><div class="v">{value}</div><div class="l">{label}</div>'
                 f'<div class="s">{sub}</div></div>', unsafe_allow_html=True)


def pct(v, digits=1):
    return "n/a" if v is None else f"{100 * v:.{digits}f}%"


def cell(d: Optional[Dict[str, Any]]) -> str:
    if not d or d.get("value") is None:
        return "n/a"
    ci = f" [{100 * d['ci95'][0]:.0f}–{100 * d['ci95'][1]:.0f}]" if d.get("ci95") else ""
    return f"{100 * d['value']:.1f}%{ci} · n={d['n']}" + (" ⚠" if d.get("low_n") else "")


def layout(fig: go.Figure, title: str = "", height: int = 360, percent_y: bool = True) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color=S.INK), x=0, xanchor="left"), height=height,
        paper_bgcolor=S.SURFACE, plot_bgcolor=S.SURFACE, font=dict(family=S.FONT, color=S.INK2, size=12),
        margin=dict(l=10, r=10, t=46 if title else 16, b=10), bargap=0.28, bargroupgap=0.08,
        legend=dict(orientation="h", yanchor="bottom", y=-0.32, x=0, font=dict(color=S.INK2)),
        hoverlabel=dict(bgcolor="#ffffff", font=dict(family=S.FONT, color=S.INK)))
    fig.update_xaxes(showgrid=False, linecolor=S.AXIS, tickfont=dict(color=S.INK2), zeroline=False)
    fig.update_yaxes(gridcolor=S.GRID, gridwidth=1, linecolor=S.AXIS, tickfont=dict(color=S.INK2), zeroline=False)
    if percent_y:
        fig.update_yaxes(range=[0, 1.05], tickformat=".0%")
    return fig


def err_arrays(cells: List[Optional[Dict[str, Any]]]):
    vals, plus, minus = [], [], []
    for c in cells:
        if not c or c.get("value") is None:
            vals.append(None); plus.append(0); minus.append(0)
        else:
            vals.append(c["value"]); plus.append(c["ci95"][1] - c["value"]); minus.append(c["value"] - c["ci95"][0])
    return vals, plus, minus


def grouped_bars(xlabels: List[str], series: Dict[str, List[Optional[Dict[str, Any]]]], colors: Dict[str, str], title: str) -> go.Figure:
    fig = go.Figure()
    for name, cells in series.items():
        vals, plus, minus = err_arrays(cells)
        fig.add_bar(name=name, x=xlabels, y=vals, marker=dict(color=colors[name], line=dict(width=0), cornerradius=3),
                    error_y=dict(type="data", array=plus, arrayminus=minus, color=S.INK2, thickness=1, width=3),
                    customdata=[(c or {}).get("n") for c in cells],
                    hovertemplate="%{x}<br>" + name + ": %{y:.1%} (n=%{customdata})<extra></extra>")
    fig = layout(fig, title)
    fig.update_xaxes(tickangle=0)
    if any("<br>" in x for x in xlabels):       # two-line category labels need room above the legend
        fig.update_layout(height=400, legend=dict(y=-0.42))
    return fig


def line_chart(xlabels: List[str], series: Dict[str, List[Optional[Dict[str, Any]]]], colors: Dict[str, str], title: str,
               xtitle: str = "") -> go.Figure:
    fig = go.Figure()
    for name, cells in series.items():
        vals, plus, minus = err_arrays(cells)
        fig.add_scatter(name=name, x=xlabels, y=vals, mode="lines+markers", connectgaps=True,
                        line=dict(color=colors[name], width=2), marker=dict(size=9, color=colors[name], line=dict(color=S.SURFACE, width=2)),
                        error_y=dict(type="data", array=plus, arrayminus=minus, color=colors[name], thickness=1, width=3),
                        customdata=[(c or {}).get("n") for c in cells],
                        hovertemplate="%{x}<br>" + name + ": %{y:.1%} (n=%{customdata})<extra></extra>")
    fig = layout(fig, title, height=400 if xtitle else 360)
    fig.update_xaxes(title=dict(text=xtitle, font=dict(color=S.INK2, size=12)), type="category")
    if xtitle:      # keep the legend clear of the axis title
        fig.update_layout(legend=dict(y=-0.48))
    return fig


def simple_bars(labels: List[str], values: List[float], title: str, height: int = 300, color: str = S.SERIES[0]) -> go.Figure:
    fig = go.Figure(go.Bar(x=labels, y=values, marker=dict(color=color, line=dict(width=0), cornerradius=3),
                           text=values, textposition="outside", textfont=dict(color=S.INK2),
                           hovertemplate="%{x}: %{y}<extra></extra>"))
    fig = layout(fig, title, height, percent_y=False)
    fig.update_yaxes(range=[0, max(values + [1]) * 1.18])
    return fig


def table_view(df: pd.DataFrame, label: str = "Table view"):
    with st.expander(label):
        stretch(st.dataframe, df, hide_index=True)


# --------------------------------------------------------------------------
# data
# --------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def load_json(path: str, mtime: float):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def jload(path: Path):
    return load_json(str(path), path.stat().st_mtime) if path.exists() else None


@st.cache_data(show_spinner=False)
def load_rows(path: str, mtime: float):
    return read_jsonl(Path(path))


def rows(path: Path):
    return load_rows(str(path), path.stat().st_mtime) if path.exists() else []


@st.cache_data(show_spinner=False)
def load_image(path: str, mtime: float) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"))


def image_of(task_or_path) -> Optional[np.ndarray]:
    rel = task_or_path if isinstance(task_or_path, str) else task_or_path["image_path"]
    p = DATASET / rel
    return load_image(str(p), p.stat().st_mtime) if p.exists() else None


def annotation_of(task: Dict[str, Any]):
    return jload(DATASET / "annotations" / task["base_scene_id"] / f"{task['scene_id']}.json")


def mask_of(ann) -> Optional[np.ndarray]:
    p = DATASET / ann["image"]["mask_path"]
    return cv2.imread(str(p), cv2.IMREAD_UNCHANGED) if p.exists() else None


def depth_of(ann) -> Optional[np.ndarray]:
    p = DATASET / ann["image"]["depth_path"]
    return cv2.imread(str(p), cv2.IMREAD_UNCHANGED).astype(np.float32) / 1000.0 if p.exists() else None


def highlighted(task: Dict[str, Any]) -> Optional[np.ndarray]:
    img, ann = image_of(task), annotation_of(task)
    if img is None or ann is None:
        return img
    mask = mask_of(ann)
    iids = [ann["instance_ids"][v["uid"]] for v in task["evidence"].get("objects", {}).values() if v["uid"] in ann["instance_ids"]]
    return overlay.highlight_objects(img, mask, iids) if mask is not None else img


card = jload(DATASET / "dataset_card.json")
vrep = jload(DATASET / "validation_report.json")
tasks: List[Dict[str, Any]] = rows(DATASET / "questions" / "tasks.jsonl")
task_by_id = {t["task_id"]: t for t in tasks}
summary = jload(RESULTS / "metrics" / "summary.json") or {"leaderboard": [], "comparisons": {}, "runs": {}, "all_simulated": False}
board = [r for r in summary["leaderboard"] if not r["blind"]]
run_ids = [r["run_id"] for r in board]
metrics = {r: jload(RESULTS / "metrics" / f"{r}.json") for r in [x["run_id"] for x in summary["leaderboard"]]}
colors = S.model_colors(run_ids)
real_runs = [r for r in board if not r["simulated"]]
not_run = summary.get("not_run", [])
provider_checks = (jload(RESULTS / "provider_checks.json") or {}).get("checks", {})


def sim_banner():
    """States plainly what kind of results are on screen: real, simulated, incomplete, or not run."""
    if board and not real_runs:
        st.warning("**SIMULATED outputs only.** No real multimodal model has been evaluated in this results folder. The runs "
                   "below come from the built-in mock provider, which never looks at an image. They demonstrate that the "
                   "evaluation software works; they are **not** experimental findings.", icon="⚠️")
    elif any(r["simulated"] for r in board):
        st.info("Runs whose name starts with SIMULATED come from the mock provider and are shown for reference only.")
    dev_only = [r for r in real_runs if not r.get("held_out", r.get("task_split", "test") == "test")]
    if dev_only:
        st.warning("**Development-split results, not held-out:** " + ", ".join(
            f"{r['run_id']} ({r['n_tasks']} tasks" + (f", subset {r['subset']}" if r.get("subset") else "") + ")" for r in dev_only)
            + ". These runs debug requests, parsing and settings before the protocol is frozen. They show that the "
            "pipeline works with a real model; they are **not** benchmark findings.", icon="🧪")
    broken = [r for r in real_runs if r.get("status") != "completed" or r.get("n_no_response")]
    if broken:
        st.error("**Incomplete real runs:** " + "; ".join(
            f"{r['run_id']}: {r['n_no_response']} of {r['n_tasks']} tasks have no scored reply {r.get('failures') or ''}" for r in broken)
            + ". Failed calls are excluded from accuracy and are never counted as wrong answers; the strict score counts them as wrong.", icon="🚫")
    if not_run:
        st.info("**Configured but not run:** " + "; ".join(f"{r['run_id']} ({r['reason']})" for r in not_run))
    failed_checks = {k: v for k, v in provider_checks.items() if not v.get("passed")}
    if failed_checks and not board:
        st.info("**Provider smoke checks not passed:** " + "; ".join(
            f"{k}: {', '.join(n for n, d in v.get('steps', {}).items() if not d.get('ok'))}" for k, v in failed_checks.items()))


def kind_badge(row) -> str:
    kind = "SIMULATED" if row["simulated"] else "REAL"
    if not row["simulated"] and row.get("task_split") and row.get("task_split") != "test":
        kind += f" · {row['task_split']} split"
    return kind + (" · image withheld" if row.get("blind") else "")


# --------------------------------------------------------------------------
# pages
# --------------------------------------------------------------------------
def page_overview():
    st.title("VisiProbe")
    st.markdown("##### A synthetic visual reasoning benchmark for frontier multimodal models, built for warehouse robotics")
    st.markdown(
        "A warehouse robot must know which object is nearer, what is hidden behind what, which box carries the weight of "
        "another and whether a gap is wide enough to drive through. VisiProbe generates warehouse scenes procedurally, "
        "derives every reference answer from exact scene geometry and pixel evidence, validates each question with an "
        "independent method, and then asks models the same questions about the same images.  \n"
        "**Hypothesis under test:** high object-recognition performance does not imply reliable spatial and physical reasoning.")
    sim_banner()
    if not card:
        st.error(f"No dataset found in `{DATASET}`. Run `visiprobe generate --config configs/sample.yaml` first.")
        return
    c = st.columns(5)
    tile(c[0], card["base_scenes"], "base scenes", f"seed {card['base_seed']}")
    tile(c[1], card["images"], "rendered images", f"{card['image_size'][0]}×{card['image_size'][1]} px")
    tile(c[2], card["tasks"], "validated questions", f"{pct(vrep['questions']['validation_success_rate'])} of candidates passed" if vrep else "")
    tile(c[3], len(real_runs), "models evaluated", f"+ {len(board) - len(real_runs)} simulated runs" if len(board) > len(real_runs) else "real API runs")
    tile(c[4], len(TEMPLATES), "question templates", "4 capabilities + recognition control")
    st.write("")

    a, b, c3 = st.columns(3)
    cats = Counter(t["category"] for t in tasks)
    a.plotly_chart(simple_bars([S.CATEGORY_LABELS[k] for k in S.CATEGORY_ORDER if k in cats], [cats[k] for k in S.CATEGORY_ORDER if k in cats],
                               "Questions by capability"), width="stretch", key="ov1")
    diff = Counter(t["difficulty"] for t in tasks)
    b.plotly_chart(simple_bars(S.DIFFICULTY_ORDER, [diff.get(k, 0) for k in S.DIFFICULTY_ORDER], "Questions by difficulty"),
                   width="stretch", key="ov2")
    cond = Counter(t["evidence_condition"] for t in tasks)
    c3.plotly_chart(simple_bars([k.replace("_", " ") for k in S.CONDITION_ORDER], [cond.get(k, 0) for k in S.CONDITION_ORDER],
                                "Questions by evidence condition"), width="stretch", key="ov3")
    table_view(pd.DataFrame({"capability": [S.CATEGORY_LABELS[k] for k in cats], "questions": list(cats.values())}), "Table view: composition")

    if board:
        st.subheader("Recognition versus reasoning")
        st.caption("Accuracy on the recognition control (object type) against accuracy on the four reasoning capabilities, "
                   "answerable tasks only. Error bars are Wilson 95% intervals.")
        fig = grouped_bars(["Recognition control", "Reasoning (4 capabilities)"],
                           {r: [metrics[r]["recognition_control_accuracy"], metrics[r]["reasoning_accuracy"]] for r in run_ids}, colors, "")
        stretch(st.plotly_chart, fig, key="ov4")
        table_view(pd.DataFrame([{"run": r, "recognition control": cell(metrics[r]["recognition_control_accuracy"]),
                                  "reasoning": cell(metrics[r]["reasoning_accuracy"]),
                                  "gap (points)": None if metrics[r]["recognition_minus_reasoning_gap"]["value"] is None
                                  else round(100 * metrics[r]["recognition_minus_reasoning_gap"]["value"], 1),
                                  "gap 95% CI (scene bootstrap)": str(metrics[r]["recognition_minus_reasoning_gap"]["ci95_cluster_bootstrap"])}
                                 for r in run_ids]))
    st.subheader("Example scenes")
    ex = st.columns(3)
    shown_d: List = []
    for d in S.DIFFICULTY_ORDER:
        t = next((t for t in tasks if t["difficulty"] == d and t["view"] == "v0"), None)
        if t:
            shown_d.append((t, d))
    for col, (t, d) in zip(ex, shown_d):
        img = image_of(t)
        if img is not None:
            stretch(col.image, img, caption=f"{t['scene_id']} · {d}")
    if vrep:
        st.subheader("Benchmark statistics")
        b_ = vrep["benchmark"]
        st.dataframe(pd.DataFrame([
            {"statistic": "Tasks expecting an answer / an abstention", "value": f"{b_['by_expected_behavior'].get('answer', 0)} / {b_['by_expected_behavior'].get('abstain', 0)}"},
            {"statistic": "Camera-view tasks / evidence-ablation tasks", "value": f"{b_['by_variant'].get('camera', 0)} / {b_['by_variant'].get('ablation', 0)}"},
            {"statistic": "Question groups asked from 2+ viewpoints", "value": b_["cross_view_question_groups"]},
            {"statistic": "Scene-level split (test / dev)", "value": f"{b_['by_split'].get('test', 0)} / {b_['by_split'].get('dev', 0)}"},
            {"statistic": "Image-blind prior accuracy (held out) vs. chance", "value": f"{pct(vrep['language_prior_audit']['held_out_prior_accuracy_overall'])} vs. {pct(vrep['language_prior_audit']['chance_accuracy_overall'])}"},
            {"statistic": "Dataset version · config hash", "value": f"{card['dataset_version']} · {card['config_hash']}"},
        ]).astype(str), hide_index=True, width="stretch")


@st.cache_resource(show_spinner=False)
def generate_live(seed: int, difficulty: str, config_path: Optional[str]):
    from visiprobe.pipeline import build_base_scene
    cfg = load_config(config_path)
    return build_base_scene(seed % 10000, cfg, persist=False, seed=seed, difficulty=difficulty)


def page_generator():
    st.title("Scene Generator")
    st.caption("Generate a brand-new scene from a seed. Everything on this page is computed live: scene, physics check, render, "
               "ground truth, questions and validation. The same seed always gives the same scene.")
    c = st.columns([1, 1, 1.4, 1])
    seed = c[0].number_input("Random seed", min_value=0, max_value=10 ** 9, value=4242, step=1)
    difficulty = c[1].selectbox("Difficulty", S.DIFFICULTY_ORDER, index=1)
    category = c[2].selectbox("Reasoning category", CATEGORIES + [CONTROL_CATEGORY], format_func=lambda k: S.CATEGORY_LABELS[k])
    c[3].write("")
    c[3].write("")
    go_btn = c[3].button("Generate scene", type="primary", width="stretch")
    if go_btn:
        st.session_state["gen"] = (int(seed), difficulty)
    if "gen" not in st.session_state:
        st.info("Choose a seed, a difficulty and a category, then press **Generate scene** (about 8 seconds).")
        return
    seed, difficulty = st.session_state["gen"]
    with st.spinner("Generating scene, checking physics, rendering 5 views, deriving ground truth, validating questions…"):
        man = generate_live(seed, difficulty, CONFIG)
    if man["status"] != "ok":
        st.error(f"The generator could not produce a valid scene for this seed: {man.get('rejected_attempts')}")
        return
    ctxs = {c_.scene.scene_id: c_ for c_ in man["contexts"]}
    names = list(ctxs)
    labels = {sid: ("camera " + sid.split("_v")[-1] if "_v" in sid else "evidence ablation: " + ("fully hidden" if sid.endswith("full") else "partly hidden")) for sid in names}
    sid = st.radio("View", names, format_func=lambda s: labels[s], horizontal=True)
    ctx, rend = ctxs[sid], man["renders"][sid]
    k = st.columns(5)
    tile(k[0], len(ctx.scene.objects), "objects", f"seed {seed} · {difficulty}")
    tile(k[1], man["physics_backend"], "physics check", "stable, no penetration")
    mine = [t for t in man["tasks"] if t["scene_id"] == sid]
    tile(k[2], len(mine), "candidate questions", "for this view")
    tile(k[3], sum(t["validation_status"] == "passed" for t in mine), "passed validation", "")
    tile(k[4], sum(t["validation_status"] == "rejected" for t in mine), "rejected", "")
    st.write("")
    left, right = st.columns([1.55, 1])
    with left:
        tabs = st.tabs(["Image shown to models", "Instance segmentation", "Depth map", "Without tags"])
        stretch(tabs[0].image, rend.labelled)
        stretch(tabs[1].image, overlay.colorize_mask(rend.mask), caption="one colour per object instance (floor and walls grey)")
        stretch(tabs[2].image, overlay.colorize_depth(rend.depth), caption="camera-space depth: near = warm, far = cool")
        stretch(tabs[3].image, rend.rgb)
    with right:
        st.markdown("**Ground-truth metadata**")
        objs = pd.DataFrame([{"tag": o["label"], "class": o["cls"], "x": o["center"][0], "y": o["center"][1], "z": o["center"][2],
                              "size (m)": "×".join(f"{v:.2f}" for v in o["size"]), "visible": f"{o['visibility']:.0%}",
                              "pixels": o["pixels_visible"]} for o in ctx.ann["objects"]])
        stretch(st.dataframe, objs, hide_index=True, height=300)
        rel = ctx.ann["relations"]
        lab = {o["uid"]: o["label"] for o in ctx.ann["objects"]}
        sup = [f"{lab[s['child']]} on {lab.get(s['parent'], 'floor')}" for s in rel["support"] if s["parent"] != "floor"]
        st.markdown(f"**Support:** {', '.join(sup) or 'everything stands on the floor'}")
        touching = [lab[c_["a"]] + "–" + lab[c_["b"]] + " (" + c_["kind"] + ")" for c_ in rel["contacts"]]
        st.markdown("**Touching pairs:** " + (", ".join(touching) or "none"))
        occ = [f"{lab[r['occluder']]} hides {r['fraction_of_occluded']:.0%} of {lab[r['occluded']]}" for r in rel["occlusion"] if r["fraction_of_occluded"] >= 0.1]
        st.markdown(f"**Occlusion (≥10%):** {'; '.join(occ[:8]) or 'none'}")
        with st.expander("Camera parameters and raw annotation"):
            st.json({k_: ctx.ann["camera"][k_] for k_ in ("position", "target", "fov_y_deg", "fx", "fy", "cx", "cy")})
            st.json({"scene_id": ctx.ann["scene_id"], "seed": ctx.ann["seed"], "instance_ids": ctx.ann["instance_ids"]}, expanded=False)
    st.subheader(f"Questions generated for this view: {S.CATEGORY_LABELS[category]}")
    chosen = [t for t in mine if t["category"] == category]
    if not chosen:
        st.info("No question of this category could be generated for this view. Try another view, category or seed.")
    for t in chosen[:8]:
        ok = t["validation_status"] == "passed"
        badge = '<span class="vp-badge vp-ok">validated</span>' if ok else '<span class="vp-badge vp-bad">rejected</span>'
        with st.container(border=True):
            st.markdown(f"{badge} &nbsp; `{t['template']}`", unsafe_allow_html=True)
            if t.get("question"):
                st.markdown(f"**{t['question']}**")
                st.caption("Options: " + " · ".join(t["options"]))
                st.markdown(f"Reference answer: **{t.get('reference_answer')}** &nbsp;·&nbsp; method: `{t['verification_method']}` "
                            f"&nbsp;·&nbsp; evidence: {t['evidence_condition'].replace('_', ' ')}")
            if ok:
                ic = t["evidence"].get("independent_check")
                st.caption(f"{t['validation']['n_checks']} checks passed" + (f" · independently re-derived by {ic['method']}" if ic else ""))
            else:
                st.caption(f"Rejected at {t.get('rejection_stage')}: {', '.join(t.get('rejection_reasons', []))} {t.get('rejection_detail', '')}")


def page_explorer():
    st.title("Task Explorer")
    if not tasks:
        st.error("No tasks found. Generate a dataset first.")
        return
    f = st.columns(5)
    cat = f[0].selectbox("Capability", ["all"] + CATEGORIES + [CONTROL_CATEGORY], format_func=lambda k: "All" if k == "all" else S.CATEGORY_LABELS[k])
    dif = f[1].selectbox("Difficulty", ["all"] + S.DIFFICULTY_ORDER)
    con = f[2].selectbox("Evidence condition", ["all"] + S.CONDITION_ORDER, format_func=lambda k: k.replace("_", " "))
    tpls = sorted({t["template"] for t in tasks if cat in ("all", t["category"])})
    tpl = f[3].selectbox("Template", ["all"] + tpls)
    var = f[4].selectbox("Image variant", ["all", "camera", "ablation"])
    sel = [t for t in tasks if cat in ("all", t["category"]) and dif in ("all", t["difficulty"]) and con in ("all", t["evidence_condition"])
           and tpl in ("all", t["template"]) and var in ("all", t["variant"])]
    st.caption(f"{len(sel)} of {len(tasks)} questions match.")
    if not sel:
        return
    idx = st.selectbox("Question", range(len(sel)), format_func=lambda i: f"{sel[i]['task_id']} · {sel[i]['scene_id']} · {sel[i]['template']}")
    t = sel[idx]
    left, right = st.columns([1.5, 1])
    with left:
        hl = st.toggle("Outline the objects the answer depends on", value=False)
        img = highlighted(t) if hl else image_of(t)
        if img is not None:
            stretch(st.image, img, caption=f"{t['scene_id']} · {t['difficulty']} · {t['variant']}")
    with right:
        st.markdown(f'<div class="vp-q">{t["question"]}</div>', unsafe_allow_html=True)
        st.caption("Options: " + " · ".join(t["options"]))
        st.markdown(f"**Capability:** {S.CATEGORY_LABELS[t['category']]} &nbsp;·&nbsp; **Template:** `{t['template']}`")
        st.markdown(f"**Evidence condition:** {t['evidence_condition'].replace('_', ' ')} → expected behaviour: **{t['expected_behavior']}**")
        with st.expander("Reveal reference answer", expanded=False):
            st.markdown(f"### {t['reference_answer']}")
            st.markdown(f"**Verification method:** `{t['verification_method']}`")
            st.write(explain(t))
            ic = t["evidence"].get("independent_check")
            if ic:
                st.markdown(f"**Independent re-derivation:** `{ic['method']}` → **{ic['answer']}**")
                st.json(ic["detail"], expanded=False)
        with st.expander("Validation evidence"):
            checks = pd.DataFrame([{"check": c_["name"], "group": c_["group"], "passed": "✓ pass" if c_["passed"] else "✗ fail",
                                    "detail": c_["detail"][:160]} for c_ in t["validation"]["checks"]])
            stretch(st.dataframe, checks, hide_index=True)
            st.caption("Visibility of the evidence objects (share of each silhouette that is visible):")
            st.json({k_: v["visibility"] for k_, v in t["evidence"].get("objects", {}).items()})
        with st.expander("Full task record"):
            st.json({k_: v for k_, v in t.items() if k_ != "validation"}, expanded=False)
    st.subheader("Model responses to this task")
    st.caption(f"From the selected results (`{RESULTS}`). A model was sent only the image and the question with its options.")
    shown = 0
    if not RESULTS_ON_DATASET:
        st.info("The selected results were made on another dataset. Task ids repeat across datasets, so replies are matched to tasks "
                "only for results of this dataset: choose them in the sidebar, or evaluate this dataset on the Evaluate page.")
        shown = -1
    for f_ in sorted((RESULTS / "predictions").glob("*.jsonl")) if RESULTS_ON_DATASET and (RESULTS / "predictions").exists() else []:
        p_ = next((x for x in rows(f_) if x["task_id"] == t["task_id"]), None)
        if p_ is None:
            continue
        shown += 1
        raw_ = jload(RESULTS / "raw_responses" / f_.stem / f"{t['task_id']}.json") or {}
        lb = next((r for r in summary["leaderboard"] if r["run_id"] == f_.stem), {})
        ok_ = p_.get("correct")
        verdict = ("abstained" if p_.get("abstain") else f"answered **{p_.get('answer')}**") + (f" (confidence {p_['confidence']:.2f})" if p_.get("confidence") is not None else "")
        kind_ = "SIMULATED" if lb.get("simulated") or raw_.get("simulated") else "REAL"
        with st.container(border=True):
            st.markdown(f'<span class="vp-badge {"vp-ok" if ok_ else "vp-bad"}">{"correct" if ok_ else p_.get("outcome", "incorrect").replace("_", " ")}</span> '
                        f'&nbsp; **{f_.stem}** <span class="vp-badge vp-sim">{kind_}</span> &nbsp; {verdict}', unsafe_allow_html=True)
            if raw_.get("response_text"):
                with st.expander("Raw reply"):
                    st.code(str(raw_["response_text"])[:3000], language="json")
            elif raw_.get("error"):
                st.caption(f"Request failed: {raw_['error'][:200]} (stored, not scored as wrong)")
    if not shown:
        st.info("No run in the selected results answered this task.")


def page_leaderboard():
    st.title("Model Leaderboard")
    sim_banner()
    if not board:
        st.info("No evaluation results in this folder yet. Real models: `visiprobe check-providers`, then `visiprobe evaluate "
                "--eval-config configs/eval.yaml`. Simulated (software test): `--eval-config configs/eval_mock.yaml`.")
        return
    df = pd.DataFrame([{
        "run": r["run_id"], "kind": kind_badge(r), "status": r.get("status", "completed"),
        "scored / sent": f"{r['n_scored']} / {r.get('n_tasks', r['n_scored'])}",
        "failed calls": ", ".join(f"{k}: {v}" for k, v in (r.get("failures") or {}).items()) or "none",
        "overall": cell(metrics[r["run_id"]]["overall"]), "answer accuracy": cell(metrics[r["run_id"]]["answer_accuracy"]),
        "reasoning": cell(metrics[r["run_id"]]["reasoning_accuracy"]),
        "recognition control": cell(metrics[r["run_id"]]["recognition_control_accuracy"]),
        "abstention recall": cell(metrics[r["run_id"]]["abstention"]["recall"]),
        "answers when it should abstain": cell(metrics[r["run_id"]]["abstention"]["hallucination_rate_on_unobservable"]),
        "ECE": r["ece"]} for r in board])
    stretch(st.dataframe, df, hide_index=True)
    st.caption(f"Brackets: Wilson 95% interval. ⚠ marks cells with fewer than {MIN_N} samples; do not interpret those. "
               "Overall = correct answer on answerable tasks or abstention on unobservable tasks, over scored replies only.")
    primary_path = RESULTS / "metrics" / "primary_analysis.json"
    if primary_path.exists():
        primary = {k: v for k, v in json.loads(primary_path.read_text()).items() if v}
        if primary:
            st.subheader("Primary analysis (pre-specified)")
            st.caption("Chance-corrected accuracy on the recognition control minus chance-corrected accuracy on the four reasoning "
                       "capabilities pooled; answerable, scored tasks; 95% interval from resampling base scenes. H1 is supported "
                       "for a run only if the whole interval lies above zero. The recognition control is easy by construction, so "
                       "a positive difference does not by itself locate a deficit in a model.")
            fmt = lambda ci: "n/a" if not ci else f"[{ci[0]:+.2f}, {ci[1]:+.2f}]"  # noqa: E731
            st.dataframe(pd.DataFrame([{
                "run": k, "recognition (corrected)": v["recognition"]["chance_corrected"], "n recognition": v["n_recognition"],
                "reasoning (corrected)": v["reasoning"]["chance_corrected"], "n reasoning": v["n_reasoning"],
                "difference": v["difference"], "95% CI": fmt(v["difference_ci95"]),
                "interval above zero": "yes" if v["interval_above_zero"] else "no",
                "design-weighted difference": v["design_weighted_sensitivity"]["difference"],
                "weighted 95% CI": fmt(v["design_weighted_sensitivity"]["difference_ci95"])} for k, v in primary.items()]),
                hide_index=True)
    st.subheader("Recognition versus reasoning")
    no_cc = [r for r in run_ids if "chance_corrected" not in metrics[r]]   # summaries written by an earlier metrics version
    corrected = st.toggle("Correct for chance (capabilities offer 2 to 5 options, so raw accuracies are not on one scale)",
                          value=not no_cc, disabled=bool(no_cc))
    if no_cc:
        st.caption("Chance-corrected accuracy is not stored for " + ", ".join(no_cc) + " (these metrics were written by an "
                   "earlier version of the metrics module), so raw accuracy is shown.")
    labels = ["Recognition control", "Reasoning (4 capabilities)"] + [S.CATEGORY_LABELS[c_] for c_ in S.CATEGORY_ORDER[:4]]
    if corrected:
        def kcell(d):
            return None if not d or d.get("chance_corrected") is None else {"value": d["chance_corrected"], "n": d["n"], "ci95": [d["chance_corrected"]] * 2}
        series = {r: [kcell(metrics[r]["chance_corrected"]["recognition_control"]), kcell(metrics[r]["chance_corrected"]["reasoning"])]
                  + [kcell(metrics[r]["chance_corrected"]["by_category"].get(c_)) for c_ in S.CATEGORY_ORDER[:4]] for r in run_ids}
        fig = grouped_bars(labels, series, colors, "Chance-corrected accuracy: 0 = guessing, 1 = perfect")
        fig.update_yaxes(range=[-0.25, 1.05], tickformat=".1f")
    else:
        series = {r: [metrics[r]["recognition_control_accuracy"], metrics[r]["reasoning_accuracy"]]
                  + [metrics[r]["by_category"].get(c_) for c_ in S.CATEGORY_ORDER[:4]] for r in run_ids}
        fig = grouped_bars(labels, series, colors, "Raw accuracy on answerable tasks")
    stretch(st.plotly_chart, fig, key="lb0")
    gaps = [{"run": r, "capability": S.CATEGORY_LABELS[c_], "recognition − capability (points)": round(100 * v["difference"], 1),
             "95% CI (points)": str([round(100 * x, 1) for x in v["difference_ci95"]]) if v["difference_ci95"] else "n/a",
             "chance-corrected difference": v["chance_corrected_difference"],
             "95% CI": str([round(x, 2) for x in v["chance_corrected_difference_ci95"]]) if v["chance_corrected_difference_ci95"] else "n/a",
             "n control / capability": f"{v['n_control']} / {v['n_capability']}", "fewer than 30": "⚠" if v["low_n"] else ""}
            for r in run_ids for c_, v in metrics[r].get("recognition_vs_capability", {}).items()]
    if gaps:
        table_view(pd.DataFrame(gaps), "Table view: recognition minus each capability, with scene-clustered intervals")
    missing = [r for r in run_ids if "recognition_vs_capability" not in metrics[r]]
    if missing:
        st.caption("Recognition minus each capability is not stored for " + ", ".join(missing) + " (earlier metrics version).")

    cats = [c_ for c_ in S.CATEGORY_ORDER if any(c_ in metrics[r]["by_category"] for r in run_ids)]
    stretch(st.plotly_chart, grouped_bars([S.CATEGORY_LABELS[c_] for c_ in cats], {r: [metrics[r]["by_category"].get(c_) for c_ in cats] for r in run_ids},
                                          colors, "Answer accuracy by capability"), key="lb1")
    table_view(pd.DataFrame([{"run": r, **{S.CATEGORY_LABELS[c_]: cell(metrics[r]["by_category"].get(c_)) for c_ in cats}} for r in run_ids]))
    st.caption("Yes/no questions list \"yes\" first and scales are listed in scale order in every task. A capability score that rests on such questions (geometric clearance "
               "most of all) can reflect a preference for an option's position; see **Answer Order & Integrity** before comparing models on it.")
    a, b = st.columns(2)
    a.plotly_chart(line_chart(S.DIFFICULTY_ORDER, {r: [metrics[r]["by_difficulty"].get(d) for d in S.DIFFICULTY_ORDER] for r in run_ids}, colors,
                              "Answer accuracy by difficulty"), width="stretch", key="lb2")
    names = ["abstention recall", "abstention precision", "answers when it should abstain", "confident and wrong"]
    b.plotly_chart(grouped_bars([n.replace(" when it", "<br>when it").replace("abstention ", "abstention<br>").replace("confident and", "confident<br>and")
                                 for n in names], {r: [metrics[r]["abstention"]["recall"], metrics[r]["abstention"]["precision"],
                                            metrics[r]["abstention"]["hallucination_rate_on_unobservable"],
                                            metrics[r]["false_confident_answers"]["rate_overall"]] for r in run_ids}, colors,
                                "Uncertainty behaviour"), width="stretch", key="lb3")
    table_view(pd.DataFrame([{"run": r, **{d: cell(metrics[r]["by_difficulty"].get(d)) for d in S.DIFFICULTY_ORDER},
                              **{n: cell(v) for n, v in zip(names, [metrics[r]["abstention"]["recall"], metrics[r]["abstention"]["precision"],
                                                                    metrics[r]["abstention"]["hallucination_rate_on_unobservable"],
                                                                    metrics[r]["false_confident_answers"]["rate_overall"]])}} for r in run_ids]))

    st.subheader("Calibration and selective prediction")
    st.caption("Stated confidence is whatever the model wrote in its JSON reply; it is measured here, not assumed to be a probability.")
    a, b = st.columns(2)
    fig = go.Figure()
    fig.add_scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color=S.AXIS, width=1), name="perfect calibration", hoverinfo="skip")
    for r in run_ids:
        bins = metrics[r]["calibration"]["bins"]
        fig.add_scatter(x=[b_["mean_confidence"] for b_ in bins], y=[b_["accuracy"] for b_ in bins], mode="lines+markers", name=r,
                        line=dict(color=colors[r], width=2), marker=dict(size=8, line=dict(color=S.SURFACE, width=2)),
                        customdata=[b_["n"] for b_ in bins], hovertemplate=r + "<br>confidence %{x:.2f} → accuracy %{y:.1%} (n=%{customdata})<extra></extra>")
    fig = layout(fig, "Reliability diagram")
    fig.update_xaxes(title=dict(text="stated confidence"), range=[0, 1], showgrid=True, gridcolor=S.GRID)
    fig.update_yaxes(title=dict(text="accuracy when answering"))
    fig.update_layout(height=400, legend=dict(y=-0.48))
    a.plotly_chart(fig, width="stretch", key="lb4")
    fig = go.Figure()
    for r in run_ids:
        curve = metrics[r]["risk_coverage"]["curve"]
        fig.add_scatter(x=[c_["coverage"] for c_ in curve], y=[c_["risk"] for c_ in curve], mode="lines", name=r, line=dict(color=colors[r], width=2),
                        hovertemplate=r + "<br>coverage %{x:.0%} → risk %{y:.1%}<extra></extra>")
    fig = layout(fig, "Risk–coverage (most confident answers first)")
    fig.update_xaxes(title=dict(text="coverage: share of all tasks answered"), range=[0, 1], tickformat=".0%", showgrid=True, gridcolor=S.GRID)
    fig.update_yaxes(title=dict(text="risk: error rate among answered"))
    fig.update_layout(height=400, legend=dict(y=-0.48))
    b.plotly_chart(fig, width="stretch", key="lb5")
    table_view(pd.DataFrame([{"run": r, "ECE": metrics[r]["calibration"]["ece"], "Brier": metrics[r]["calibration"]["brier"],
                              "mean confidence": metrics[r]["calibration"].get("mean_confidence"),
                              "accuracy when answering": metrics[r]["calibration"].get("accuracy_when_answering"),
                              "AURC": metrics[r]["risk_coverage"]["aurc"], "max coverage": metrics[r]["risk_coverage"]["max_coverage"]} for r in run_ids]))

    if summary["comparisons"]:
        st.subheader("Paired comparisons")
        st.caption("Difference in overall score on the tasks both runs answered. The interval resamples whole scenes.")
        stretch(st.dataframe, pd.DataFrame([{"A vs B": k.replace("__vs__", " vs "), "common tasks": v["n_common"],
                                             "A − B (points)": round(100 * v["difference_a_minus_b"], 1),
                                             "95% CI": str(v["difference_ci95_cluster_bootstrap"]), "McNemar p": v["mcnemar_exact_p"]}
                                            for k, v in summary["comparisons"].items() if v.get("n_common")]), hide_index=True)
    st.subheader("Run configuration (frozen)")
    stretch(st.dataframe, pd.DataFrame([{"run": k, "provider": v.get("provider"), "model id": v.get("model"),
                                         "version reported by API": ", ".join(v.get("model_versions_reported", [])),
                                         "parameters": json.dumps(v.get("params")), "prompt": v.get("prompt_version"),
                                         "tasks": v.get("n_tasks"), "finished": v.get("finished")} for k, v in summary["runs"].items()]), hide_index=True)


def page_failures():
    st.title("Failure Analysis")
    sim_banner()
    if not board:
        st.info("No evaluation results yet.")
        return
    c = st.columns(4)
    worst = min(range(len(board)), key=lambda i: board[i]["overall"] if board[i]["overall"] is not None else 1.0)
    run = c[0].selectbox("Run", run_ids, index=worst if len(real_runs) == 0 else run_ids.index(real_runs[0]["run_id"]))
    preds = rows(RESULTS / "predictions" / f"{run}.jsonl")
    wrong = [p for p in preds if not p["correct"] and p["outcome"] != "no_response"]
    cat = c[1].selectbox("Capability", ["all"] + CATEGORIES + [CONTROL_CATEGORY], format_func=lambda k: "All" if k == "all" else S.CATEGORY_LABELS[k])
    outs = sorted({p["outcome"] for p in wrong})
    out = c[2].selectbox("Failure type", ["all"] + outs, format_func=lambda k: "All" if k == "all" else S.OUTCOME_LABELS.get(k, k))
    dif = c[3].selectbox("Difficulty", ["all"] + S.DIFFICULTY_ORDER)
    sel = [p for p in wrong if cat in ("all", p["category"]) and out in ("all", p["outcome"]) and dif in ("all", p["difficulty"])]
    k = st.columns(4)
    tile(k[0], len(preds), "tasks evaluated", run)
    tile(k[1], len(wrong), "incorrect", pct(len(wrong) / max(len(preds), 1)))
    tile(k[2], sum(p["outcome"] == "hallucinated_answer" for p in wrong), "answered when it should abstain", "")
    tile(k[3], sum(p["outcome"] == "over_abstain" for p in wrong), "abstained needlessly", "")
    st.write("")
    if sel:
        idx = st.selectbox(f"{len(sel)} incorrect predictions", range(len(sel)),
                           format_func=lambda i: f"{sel[i]['task_id']} · {sel[i]['template']} · {S.OUTCOME_LABELS.get(sel[i]['outcome'], sel[i]['outcome'])}")
        p = sel[idx]
        t = task_by_id.get(p["task_id"]) if RESULTS_ON_DATASET else None
        if not RESULTS_ON_DATASET:
            st.caption("Task image and details not shown: the selected results were made on another dataset, and task ids "
                       "repeat across datasets. Choose results of this dataset in the sidebar to see them.")
        if t:
            left, right = st.columns([1.5, 1])
            img = highlighted(t)
            if img is not None:
                stretch(left.image, img, caption="objects the reference answer depends on are outlined")
            with right:
                st.markdown(f'<div class="vp-q">{t["question"]}</div>', unsafe_allow_html=True)
                st.caption("Options: " + " · ".join(t["options"]))
                said = "abstained" if p["abstain"] else (p["answer"] or f"unparseable ({p.get('answer_raw')})")
                st.markdown(f'<span class="vp-badge vp-bad">✗ model</span> &nbsp; **{said}** &nbsp; (stated confidence {p.get("confidence")})', unsafe_allow_html=True)
                st.markdown(f'<span class="vp-badge vp-ok">✓ reference</span> &nbsp; **{t["reference_answer"]}**', unsafe_allow_html=True)
                st.markdown("**Why the reference is right (from ground truth):**")
                st.write(explain(t))
                if p.get("reasoning_summary"):
                    st.markdown("**Model's stated evidence:**")
                    st.caption(p["reasoning_summary"])
                st.caption(f"Evidence condition: {t['evidence_condition'].replace('_', ' ')} · least-visible evidence object: "
                           f"{pct(t['evidence'].get('min_visibility'), 0)} visible · {t['evidence'].get('scene_object_count')} objects in scene")
    else:
        st.success("No incorrect predictions match these filters.")

    st.subheader("Failure taxonomy and gallery")
    fdata = jload(RESULTS / "failures" / run / "index.json")
    if not fdata:
        st.info("Run `visiprobe failures` (or `visiprobe report`) to classify failures and build the gallery.")
    else:
        st.caption(fdata["note"])
        order = [c_ for c_, n in fdata["counts"].items() if n]
        if order:
            stretch(st.plotly_chart, simple_bars([fdata["labels"][c_].replace(" ", "<br>", 1) for c_ in order], [fdata["counts"][c_] for c_ in order],
                                                 f"{run}: {fdata['incorrect']} incorrect of {fdata['scored']} scored replies", 320, S.SERIES[1]), key="fa0")
            table_view(pd.DataFrame([{"class": fdata["labels"][c_], "count": fdata["counts"][c_],
                                      "share of incorrect": pct(fdata["share_of_incorrect"][c_])} for c_ in fdata["counts"]]), "Table view: failure classes")
        pick = st.selectbox("Class", order or ["(none)"], format_func=lambda c_: fdata["labels"].get(c_, c_))
        for g in [g for g in fdata["gallery"] if g["class"] == pick][:3]:
            with st.container(border=True):
                gl, gr = st.columns([1.5, 1])
                if g.get("panel") and Path(g["panel"]).exists():
                    stretch(gl.image, g["panel"])
                elif RESULTS_ON_DATASET and image_of(g["image_path"]) is not None:   # never another dataset's image of the same name
                    stretch(gl.image, image_of(g["image_path"]))
                gr.markdown(f"**{g['question']}**")
                gr.caption("Options: " + " · ".join(g["options"]))
                gr.markdown(f"Model: **{g['model_answer']}** (stated confidence {g['confidence']})  \nReference: **{g['reference_answer']}**")
                gr.write(g["ground_truth_explanation"])
                if g.get("model_reasoning_summary"):
                    gr.caption("Model's stated evidence: " + g["model_reasoning_summary"])

    st.subheader("Performance under controlled variation")
    keys = [f"{lo:.2f}-{min(hi, 1.0):.2f}" for lo, hi in VIS_BINS]
    a, b = st.columns(2)
    a.plotly_chart(line_chart([k_.replace("-", " to ") for k_ in keys],
                              {r: [metrics[r]["occlusion_sensitivity"]["accuracy_by_min_evidence_visibility"].get(k_) for k_ in keys] for r in run_ids},
                              colors, "Experiment 1 · occlusion sensitivity", "visible fraction of the least-visible evidence object"), width="stretch", key="fa1")
    ck = list(metrics[run_ids[0]]["scene_complexity"]["accuracy_by_object_count"])
    b.plotly_chart(line_chart(ck, {r: [metrics[r]["scene_complexity"]["accuracy_by_object_count"].get(k_) for k_ in ck] for r in run_ids},
                              colors, "Experiment 2 · scene complexity", "objects in the scene"), width="stretch", key="fa2")
    a, b = st.columns(2)
    views = sorted({v for r in run_ids for v in metrics[r]["camera_variation"]["accuracy_by_view"]})
    a.plotly_chart(grouped_bars(["correct from<br>every camera", "wrong from<br>every camera", "depends on<br>the camera"],
                                {r: [metrics[r]["camera_variation"]["consistently_correct"], metrics[r]["camera_variation"]["consistently_wrong"],
                                     metrics[r]["camera_variation"]["viewpoint_dependent"]] for r in run_ids}, colors,
                                "Experiment 3 · same question, different cameras"), width="stretch", key="fa3")
    b.plotly_chart(grouped_bars(["evidence visible:<br>correct", "partly hidden:<br>still correct", "fully hidden:<br>abstained", "fully hidden:<br>repeated old answer"],
                                {r: [(metrics[r]["occlusion_sensitivity"]["controlled_ablation"].get("baseline_view") or {}).get("correct"),
                                     (metrics[r]["occlusion_sensitivity"]["controlled_ablation"].get("ablation_partial") or {}).get("correct"),
                                     metrics[r]["occlusion_sensitivity"]["paired_evidence_removal"]["abstained_after_removal"],
                                     metrics[r]["occlusion_sensitivity"]["paired_evidence_removal"]["repeated_same_answer_after_removal"]] for r in run_ids},
                                colors, "Experiment 4 · a screen hides the decisive object"), width="stretch", key="fa4")
    table_view(pd.DataFrame([{"run": r,
                              **{f"visibility {k_}": cell(metrics[r]["occlusion_sensitivity"]["accuracy_by_min_evidence_visibility"].get(k_)) for k_ in keys},
                              **{f"{k_} objects": cell(metrics[r]["scene_complexity"]["accuracy_by_object_count"].get(k_)) for k_ in ck},
                              **{f"camera {v}": cell(metrics[r]["camera_variation"]["accuracy_by_view"].get(v)) for v in views},
                              "viewpoint-dependent groups": cell(metrics[r]["camera_variation"]["viewpoint_dependent"]),
                              "abstained after evidence removal": cell(metrics[r]["occlusion_sensitivity"]["paired_evidence_removal"]["abstained_after_removal"])}
                             for r in run_ids]), "Table view: all four experiments")
    st.subheader("Expected behaviour versus outcome")
    m = metrics[run]["confusion"]["expected_behavior_vs_outcome"]
    outcomes = ["correct_answer", "wrong_answer", "over_abstain", "invalid", "correct_abstain", "hallucinated_answer"]
    z = [[m.get(e, {}).get(o, 0) for o in outcomes] for e in ("answer", "abstain")]
    fig = go.Figure(go.Heatmap(z=z, x=[S.OUTCOME_LABELS[o] for o in outcomes], y=["should answer", "should abstain"],
                               colorscale=[[0, S.SURFACE]] + [[(i + 1) / len(S.SEQUENTIAL), c_] for i, c_ in enumerate(S.SEQUENTIAL)],
                               text=z, texttemplate="%{text}", showscale=False, xgap=2, ygap=2,
                               hovertemplate="%{y} → %{x}: %{z}<extra></extra>"))
    stretch(st.plotly_chart, layout(fig, f"{run}: counts", 260, percent_y=False), key="fa5")


def page_validation():
    st.title("Validation Report")
    if not vrep:
        st.error("No validation report found. Run `visiprobe generate`.")
        return
    s, q = vrep["scenes"], vrep["questions"]
    k = st.columns(5)
    tile(k[0], s["base_scenes_generated"], "base scenes", f"{s['scene_attempts_rejected']} attempts rejected and regenerated")
    tile(k[1], q["candidates_generated"], "candidate questions", "")
    tile(k[2], q["passed_validation"], "passed every check", pct(q["validation_success_rate"]))
    tile(k[3], q["rejected"], "rejected automatically", "")
    tile(k[4], q["final_benchmark_tasks"], "in the benchmark", "after de-duplication and balancing")
    st.write("")
    st.markdown(f"Physics backend: `{s['physics_backends']}` · renderer: `{s['render_backends']}` · config hash `{vrep['config_hash']}` · "
                f"views passing scene validation: {s['views_passing_scene_validation']} of {s['rendered_views']}")
    a, b = st.columns(2)
    reasons = q["rejection_reasons"]
    a.plotly_chart(simple_bars([r.replace("_", " ") for r in reasons], list(reasons.values()), "Why questions were rejected", 340, S.SERIES[1]),
                   width="stretch", key="vr1")
    hist = vrep["benchmark"]["min_evidence_visibility_histogram"]
    b.plotly_chart(simple_bars(list(hist), list(hist.values()), "Observability: visibility of the least-visible evidence object", 340),
                   width="stretch", key="vr2")
    st.caption("Tasks in the 0.00–0.02 bin expect an abstention. The 0.02–0.25 band is empty by design: partially visible evidence "
               "that is neither clearly sufficient nor clearly absent is rejected as ambiguous.")
    table_view(pd.DataFrame({"rejection reason": list(reasons), "tasks": list(reasons.values())}), "Table view: rejection reasons")

    st.subheader("Ground-truth verification status")
    checks = pd.DataFrame([{"check": k_, "group": k_.split(".")[0], "run": v["run"], "failed": v["failed"], "pass rate": pct(v["pass_rate"])}
                           for k_, v in vrep["checks"].items()])
    stretch(st.dataframe, checks, hide_index=True)
    stretch(st.dataframe, pd.DataFrame({"independent method": list(vrep["independent_verification_methods"]),
                                        "tasks verified": list(vrep["independent_verification_methods"].values())}), hide_index=True)
    st.caption("Each reference answer is derived twice by different routes: geometry versus point clouds back-projected from the depth map, "
               "rasterised masks versus Monte-Carlo ray casting, analytic contact geometry versus the Bullet physics solver.")

    selftest = jload(DATASET / "validator_selftest.json")
    st.subheader("Does the validator catch bad data? (fault injection)")
    if selftest:
        stretch(st.dataframe, pd.DataFrame([{"injected fault": k_.replace("_", " "), "injected": v["injected"], "detected": v["detected"],
                                             "detection rate": pct(v["detection_rate"]),
                                             "caught by": ", ".join(list(v["detected_by"])[:3])} for k_, v in selftest["faults"].items()]), hide_index=True)
        c_ = selftest["control"]
        st.caption(f"Control: {c_['revalidated']} untouched tasks re-validated, {c_['rejected']} rejected.")
    else:
        st.info("Run `visiprobe selftest` to inject deliberate faults and measure the validator's detection rate.")

    rej = rows(DATASET / "questions" / "rejected.jsonl")
    product.rejection_explainer(CTX, rej)
    st.subheader("Rejected tasks")
    f = st.columns(3)
    all_reasons = sorted({r_ for x in rej for r_ in x["rejection_reasons"]})
    rr = f[0].selectbox("Rejection reason", ["all"] + all_reasons, format_func=lambda v: v.replace("_", " "))
    rt = f[1].selectbox("Template", ["all"] + sorted({x["template"] for x in rej}))
    rs = f[2].selectbox("Stage", ["all"] + sorted({str(x["rejection_stage"]) for x in rej}))
    sel = [x for x in rej if rr in ["all"] + x["rejection_reasons"] and rt in ("all", x["template"]) and rs in ("all", str(x["rejection_stage"]))]
    st.caption(f"{len(sel)} of {len(rej)} rejected candidates.")
    stretch(st.dataframe, pd.DataFrame([{"scene": x["scene_id"], "template": x["template"], "stage": x["rejection_stage"],
                                         "reasons": ", ".join(x["rejection_reasons"]), "question": x.get("question") or "(not instantiable)",
                                         "detail": (x.get("rejection_detail") or "; ".join(c_["detail"][:80] for c_ in x.get("failed_checks", [])))[:160]}
                                        for x in sel[:400]]), hide_index=True, height=320)

    st.subheader("Language-prior audit")
    lp = vrep["language_prior_audit"]
    st.markdown(f"An image-blind guesser that learned answer priors on other scenes would score **{pct(lp['held_out_prior_accuracy_overall'])}** "
                f"(uniform chance {pct(lp['chance_accuracy_overall'])}). Flagged templates: {lp['flagged_templates'] or 'none'}.")
    _small = [k_ for k_, v in lp["templates"].items() if v["n"] < 30]
    if _small:
        st.warning(f"Underpowered here: {len(_small)} of {len(lp['templates'])} templates have fewer than 30 tasks, the minimum for flagging, "
                   f"and the guesser learns from half of only {vrep['scenes']['base_scenes_generated']} base scenes. On a dataset this small an image-blind guesser "
                   "can score far above chance by memorising a few scenes; answer balancing is meant to work across many scenes "
                   "(compare the frozen v3 build). Do not read this number as a property of the generator.")
    stretch(st.dataframe, pd.DataFrame([{"template": k_, "n": v["n"], "held-out prior accuracy": pct(v["held_out_prior_accuracy"]),
                                         "chance": pct(v["chance_accuracy"]), "in-sample upper bound": pct(v["best_blind_accuracy"]),
                                         "flagged": "yes" if v["flagged"] else ""} for k_, v in lp["templates"].items()]), hide_index=True)


def page_reproducibility():
    st.title("Evaluation Reproducibility")
    sim_banner()
    st.caption("Everything needed to re-run or audit an evaluation: what was sent, to which model version, on which tasks, and what failed.")
    runs = summary.get("runs", {})
    if runs:
        stretch(st.dataframe, pd.DataFrame([{
            "run": k, "kind": ("simulated" if v.get("simulated") else "real") + (" · image withheld" if v.get("blind") else ""),
            "status": v.get("status"), "reason if not run": v.get("reason", ""), "model id": v.get("model"),
            "version reported by API": ", ".join(v.get("model_versions_reported", [])), "parameters": json.dumps(v.get("params")),
            "tasks": v.get("n_tasks"), "scored": v.get("n_scored"), "failed": json.dumps(v.get("failures") or {}),
            "subset": (v.get("subset") or {}).get("name"), "task-list hash": v.get("task_ids_sha256"),
            "prompt": f"{v.get('prompt_version')} ({v.get('prompt_fingerprint')})", "protocol": (v.get("dataset") or {}).get("protocol"),
            "input tokens": (v.get("tokens") or {}).get("input"), "output tokens": (v.get("tokens") or {}).get("output"),
            "finished": v.get("finished")} for k, v in runs.items()]).astype(str), hide_index=True)
    else:
        st.info("No runs recorded in this results folder.")
    st.subheader("Provider smoke checks")
    if provider_checks:
        for name, rec in provider_checks.items():
            badge = '<span class="vp-badge vp-ok">passed</span>' if rec.get("passed") else '<span class="vp-badge vp-bad">not passed</span>'
            st.markdown(f"{badge} &nbsp; **{name}** · `{rec.get('provider')}` / `{rec.get('model')}` · checked {rec.get('checked_at')}", unsafe_allow_html=True)
            stretch(st.dataframe, pd.DataFrame([{"step": k, "result": "ok" if v.get("ok") else "FAILED",
                                                 "detail": json.dumps({a: b for a, b in v.items() if a not in ("ok", "raw_response")}, default=str)[:300]}
                                                for k, v in rec.get("steps", {}).items()]), hide_index=True)
    else:
        st.info("No provider check has been run. `visiprobe check-providers --eval-config configs/eval.yaml` sends one small request per model.")
    st.subheader("Frozen protocol and subsets")
    proto_dir = Path("protocol")
    files = sorted(proto_dir.glob("*.json")) if proto_dir.exists() else []
    if files:
        for f in files:
            with st.expander(f"Protocol: {f.name}"):
                st.json(jload(f), expanded=False)
    else:
        st.caption("No protocol has been frozen yet. Held-out tasks cannot be sent to a real model until one exists.")
    for f in sorted((proto_dir / "subsets").glob("*.json")) if (proto_dir / "subsets").exists() else []:
        sub = jload(f)
        with st.expander(f"Subset: {sub['name']} · {sub['size']} tasks · split {sub['split']} · seed {sub['seed']}"):
            st.json({"design": sub["design"], "composition": sub["composition"], "dataset": sub.get("dataset"),
                     "task_ids_sha256": sub["task_ids_sha256"]}, expanded=True)
    if card:
        st.subheader("Dataset")
        st.json({k: card[k] for k in ("name", "dataset_version", "config_hash", "base_seed", "base_scenes", "images", "tasks")})



def pval(v) -> str:
    return "n/a" if v is None else "<0.0001" if v < 0.0001 else f"{v:.4f}" if v < 0.01 else f"{v:.3f}"


def render_pair(comp, palette):
    """Paired comparison of two models: tiles, per-capability chart and table, gaps, image benefit, task-level view."""
    a, b = comp["a"]["label"], comp["b"]["label"]
    v, o = comp["verdict"], comp["overall"]
    ci = o["difference_ci95_cluster_bootstrap"]
    c = st.columns(4)
    tile(c[0], pct(o["a"]["value"]), a, f"{o['a']['k']} of {o['a']['n']} tasks")
    tile(c[1], pct(o["b"]["value"]), b, f"{o['b']['k']} of {o['b']['n']} tasks")
    tile(c[2], f"{100 * o['difference_a_minus_b']:+.1f} pts", "difference, A minus B", "95% CI " + ("n/a" if not ci else f"{100 * ci[0]:+.1f} to {100 * ci[1]:+.1f}"))
    tile(c[3], f"{o['table']['only_a_correct']} / {o['table']['only_b_correct']}", "tasks only A / only B got right",
         f"permutation p {pval(o['cluster_permutation_p'])} · McNemar p {pval(o['mcnemar_exact_p'])}")
    st.markdown(f"**Primary result: {v['statement']}.** Rule fixed in advance: {v['rule']}.")
    cats = list(comp["by_capability"])
    fig = grouped_bars([S.CATEGORY_LABELS.get(k, k) for k in cats],
                       {a: [comp["by_capability"][k].get("a") for k in cats], b: [comp["by_capability"][k].get("b") for k in cats]},
                       palette, "Accuracy by capability, answerable tasks (bars: Wilson 95% interval)")
    stretch(st.plotly_chart, fig, key="cmp_cap")
    hp = comp["secondary_family_holm_adjusted_p"]
    scopes = [(S.CATEGORY_LABELS.get(k, k), comp["by_capability"][k], hp.get(k)) for k in cats] + [
        ("Reasoning, pooled", comp["reasoning"], hp.get("reasoning")),
        ("Abstained on unobservable tasks", comp["abstention_on_unobservable"], hp.get("abstention_on_unobservable")),
        ("All tasks", o, None), ("All tasks, failed calls as wrong", comp["overall_strict_failures_as_wrong"], None)]
    stretch(st.dataframe, pd.DataFrame([{
        "scope": name, "tasks": d.get("n"), a: cell(d.get("a")), b: cell(d.get("b")),
        "difference (pts)": None if not d.get("n") else round(100 * d["difference_a_minus_b"], 1),
        "95% CI (scenes resampled)": "n/a" if not d.get("difference_ci95_cluster_bootstrap") else
        f"{100 * d['difference_ci95_cluster_bootstrap'][0]:+.1f} to {100 * d['difference_ci95_cluster_bootstrap'][1]:+.1f}",
        "only A / only B": "" if not d.get("n") else f"{d['table']['only_a_correct']} / {d['table']['only_b_correct']}",
        "permutation p": d.get("cluster_permutation_p"), "Holm-adjusted p": h, "McNemar p": d.get("mcnemar_exact_p")} for name, d, h in scopes]), hide_index=True)
    st.caption("A row counts as a difference only if its interval excludes zero. Different point estimates alone are not evidence of a difference.")

    left, right = st.columns(2)
    with left:
        st.subheader("Recognition versus reasoning")
        rv = comp["recognition_vs_reasoning"]
        stretch(st.dataframe, pd.DataFrame([{
            "model": label, "recognition (chance-corrected)": p["recognition"]["chance_corrected"], "reasoning (chance-corrected)": p["reasoning"]["chance_corrected"],
            "gap": p["difference"], "95% CI": str(p["difference_ci95"]), "above zero": "yes" if p["interval_above_zero"] else "no"}
            for label, p in ((a, rv["a"]), (b, rv["b"])) if p]), hide_index=True)
        gd = rv["difference_of_gaps_a_minus_b"]
        st.caption(f"Difference between the two gaps (A minus B): {gd.get('value')}, 95% CI {gd.get('ci95_cluster_bootstrap')}.")
    with right:
        st.subheader("Image present versus withheld")
        ivb = comp["image_vs_blind"]
        stretch(st.dataframe, pd.DataFrame([{
            "model": label, "tasks": d["n_common"], "with image": pct(d["accuracy_a"]), "without image": pct(d["accuracy_b"]),
            "difference (pts)": round(100 * d["difference_a_minus_b"], 1), "95% CI": str(d["difference_ci95_cluster_bootstrap"])}
            for label, d in ((a, ivb.get("a")), (b, ivb.get("b"))) if d and d.get("n_common")]), hide_index=True)
    st.subheader("Task-level view")
    t, ag = o["table"], comp["agreement"]
    stretch(st.dataframe, pd.DataFrame({f"{b} correct": [t["both_correct"], t["only_b_correct"]], f"{b} wrong": [t["only_a_correct"], t["both_wrong"]]},
                                       index=[f"{a} correct", f"{a} wrong"]))
    st.caption(f"Same correctness on {pct(ag['same_correctness'])} of tasks; same answer on {pct(ag['same_answer'])}; "
               f"{ag['errors_shared']} errors shared out of {ag['errors_a']} ({a}) and {ag['errors_b']} ({b}).")
    with st.expander("Discordant tasks"):
        disc = [dict(r, winner=a) for r in comp["discordant_tasks"]["only_a_correct"]] + [dict(r, winner=b) for r in comp["discordant_tasks"]["only_b_correct"]]
        stretch(st.dataframe, pd.DataFrame(disc), hide_index=True)


def render_clearance(clr, gallery, palette):
    if not clr:
        st.info("No clearance analysis in this experiment folder.")
        return
    st.caption(clr["note"])
    st.warning("Scores measured with one fixed option order: \"yes\" is listed first in every yes/no question and scales are listed in scale order. They are kept as measured. Where a model's reply follows the position of the options (tested on development tasks: Answer Order & Integrity), its passability figures and any ranking against another model are confounded with that position and are not a clean comparison of geometric ability.")
    models = clr["models"]
    pal = {m: palette.get(m, S.SERIES[i % len(S.SERIES)]) for i, m in enumerate(models)}
    stretch(st.dataframe, pd.DataFrame([{
        "model": m, "passability correct": cell(clr["per_model"][m]["passability"]["accuracy"]),
        "false fail (wide enough, said no)": cell(clr["per_model"][m]["passability"]["false_fail"]),
        "false pass (too narrow, said yes)": cell(clr["per_model"][m]["passability"]["false_pass"]),
        "clearance bins correct": cell(clr["per_model"][m]["clearance_bins"]["accuracy"]),
        "placed narrower / wider": f"{clr['per_model'][m]['clearance_bins']['placed_in_a_narrower_bin']} / {clr['per_model'][m]['clearance_bins']['placed_in_a_wider_bin']}",
        "same gap asked twice, answered differently": f"{clr['per_model'][m]['same_gap_asked_twice']['different_answers']} of {clr['per_model'][m]['same_gap_asked_twice']['pairs']}"}
        for m in models]), hide_index=True)

    def by(key: str, title: str, k: str):
        labels = []
        for m in models:
            labels += [x for x in clr["per_model"][m].get(key, {}) if x not in labels]
        if labels:
            stretch(st.plotly_chart, grouped_bars(labels, {m: [clr["per_model"][m].get(key, {}).get(x) for x in labels] for m in models}, pal, title), key=k)
    g1, g2 = st.columns(2)
    with g1:
        by("by_gap_to_requirement_ratio", "Passability accuracy by gap / requirement (1x is the threshold)", "clr_ratio")
        by("by_gap_width", "Passability accuracy by actual gap width", "clr_width")
    with g2:
        by("by_alignment_with_line_of_sight", "Passability accuracy by alignment of the gap with the line of sight", "clr_align")
        by("by_view", "Passability accuracy by camera view", "clr_view")
    st.markdown("**Model errors versus potentially ambiguous items.** An item is flagged when a fixed rule says the benchmark itself may make it hard: "
                + "; ".join(f"*{k.replace('_', ' ')}*: {v}" for k, v in clr["flag_definitions"].items()) + ".")
    stretch(st.dataframe, pd.DataFrame([{
        "model": m, "error rate, unflagged items": cell(clr["per_model"][m]["clear_versus_potentially_ambiguous"]["clear_items"]["error_rate"]),
        "error rate, flagged items": cell(clr["per_model"][m]["clear_versus_potentially_ambiguous"]["potentially_ambiguous_items"]["error_rate"]),
        **{f"{f.replace('_', ' ')} (flagged)": cell(clr["per_model"][m]["by_flag"][f]["flagged"]) for f in clr["flag_definitions"]},
        "errors near threshold": f"{clr['per_model'][m]['threshold']['errors_near_threshold']} of {clr['per_model'][m]['threshold']['errors']}"} for m in models]), hide_index=True)
    if clr.get("paired"):
        ea = clr["paired"]["error_attribution"]
        st.markdown(f"Missed by both models: **{len(ea['missed_by_both'])}** ({len(ea['missed_by_both_and_flagged'])} flagged). Missed only by {clr['paired']['a']}: "
                    f"**{len(ea['missed_only_by_a'])}**. Missed only by {clr['paired']['b']}: **{len(ea['missed_only_by_b'])}**. {ea['reading']}.")
    st.caption("These flags come from measurement and from an inspection by an AI model. A flag marks an item as potentially ambiguous, nothing more. Two reviewers have "
               "checked the geometric items of the frozen benchmark's held-out subset; their verdicts are under Answer Order & Integrity, Human review.")
    if gallery:
        st.markdown(f"**Gallery: {len(gallery)} clearance items at least one model got wrong.** The yellow line is the measured gap.")
        pick = st.selectbox("Item", range(len(gallery)), format_func=lambda i: f"{gallery[i]['task_id']} · {gallery[i]['template']} · "
                            + (f"ratio {gallery[i]['ratio']:.2f} · " if gallery[i].get("ratio") else "") + f"flags: {', '.join(gallery[i]['flags']) or 'none'}")
        if Path(gallery[pick]["panel"]).exists():
            stretch(st.image, np.asarray(Image.open(gallery[pick]["panel"])))
    if clr.get("versus_reference"):
        vr = clr["versus_reference"]
        st.markdown(f"**Against {vr['reference']}, passability items scored by both.** Missed by every model: **{len(vr['missed_by_every_model'])}** "
                    f"({len(vr['missed_by_every_model_and_flagged'])} flagged). {vr['reading']}.")
        stretch(st.dataframe, pd.DataFrame([{
            "model": m, "tasks": rec["passability"].get("n"), vr["reference"]: cell(rec["passability"].get("a")), "model result": cell(rec["passability"].get("b")),
            "difference (pts)": None if not rec["passability"].get("n") else round(100 * rec["passability"]["difference_a_minus_b"], 1),
            "95% CI": str(rec["passability"].get("difference_ci95_cluster_bootstrap")), "permutation p": rec["passability"].get("cluster_permutation_p"),
            "missed by both": len(rec["missed_by_both"]), "only reference missed": len(rec["missed_only_by_reference"]), "only model missed": len(rec["missed_only_by_model"])}
            for m, rec in vr["models"].items()]), hide_index=True)


def page_comparison():
    st.title("Model Comparison")
    st.caption("Models on the same task ids. Paired statistics, intervals that resample whole scenes, and the geometric clearance "
               "investigation. Written by `visiprobe compare` and `visiprobe cross-model`; nothing on this page is computed in the browser.")
    found = sorted(list(Path("experiments").glob("*/comparison/cross_model.json")) + list(Path("experiments").glob("*/comparison/comparison.json")),
                   reverse=True)                                     # the most recent experiment first
    if not found:
        st.info("No comparison found. Run `visiprobe compare ...` or `visiprobe cross-model ...` with `--out experiments/<name>/comparison`.")
        return
    path = found[0] if len(found) == 1 else Path(st.selectbox("Experiment", [str(f) for f in found], format_func=lambda f: Path(f).parts[1]))
    data = jload(path)
    clr = jload(path.parent / "clearance.json")
    gallery = jload(path.parent / "geometric_gallery" / "index.json") or []
    if path.name == "cross_model.json":
        ref, rows_ = data["reference"], data["summary"]
        labels = [r["label"] for r in rows_]
        palette = {m: S.SERIES[i % len(S.SERIES)] for i, m in enumerate(labels)}
        missing = [r["label"] for r in rows_ if not r["n_tasks"]]
        incomplete = [r for r in rows_ if r["n_tasks"] and not r["complete"]]
        if missing:
            st.error("**Not evaluated:** " + "; ".join(f"`{m}`: {str((data.get('context') or {}).get('not_run', {}).get(m, 'no results')).rstrip('.')}" for m in missing)
                     + ". Nothing was substituted.", icon="🚫")
        if incomplete:
            st.warning("**Incomplete runs:** " + "; ".join(f"`{r['label']}`: {r['n_scored']} of {r['n_tasks']} tasks scored" for r in incomplete)
                       + ". Rates are over the scored tasks of each model.", icon="⚠️")
        st.info(data["no_causal_claim"])
        st.subheader("Results per model")
        cols = [("overall", "overall"), ("recognition", "recognition"), ("spatial", "spatial_reasoning"), ("physical", "physical_reasoning"),
                ("occlusion", "occlusion_reasoning"), ("geometric", "geometric_reasoning"), ("correct abstention", "correct_abstention"),
                ("false confident answers", "false_confident"), ("image withheld", "image_withheld_answerable")]
        stretch(st.dataframe, pd.DataFrame([{"model": r["label"], "scored / sent": f"{r['n_scored']} / {r['n_tasks']}" if r["n_tasks"] else "not run",
                                             **{name: cell(r.get(key)) if r["n_tasks"] else "" for name, key in cols}} for r in rows_]), hide_index=True)
        ran = [r for r in rows_ if r["n_tasks"]]
        if ran:
            cats = [("Recognition", "recognition"), ("Spatial", "spatial_reasoning"), ("Physical", "physical_reasoning"), ("Occlusion", "occlusion_reasoning"),
                    ("Geometric", "geometric_reasoning"), ("Abstention", "correct_abstention")]
            stretch(st.plotly_chart, grouped_bars([c for c, _ in cats], {r["label"]: [r.get(k) for _, k in cats] for r in ran}, palette,
                                                  "Accuracy by capability and correct abstention (bars: Wilson 95% interval)"), key="cm_caps")
        with st.expander("How each model was run (checkpoint, revision, quantization, hardware, versions)"):
            st.json({m["label"]: {k: m.get(k) for k in ("provider", "model", "model_versions_reported", "status", "n_tasks", "n_scored", "n_failed", "failures",
                                                         "protocol_file", "protocol_sha256", "prompt_fingerprint", "task_ids_sha256", "params", "model_details",
                                                         "local_inference", "provider_check")} for m in data["models"]})
        if data["pairs"]:
            st.subheader(f"Paired comparison with {ref}")
            pick = st.selectbox("Model", list(data["pairs"]))
            comp = data["pairs"][pick]
            if comp.get("comparability", {}).get("problems"):
                st.warning("**The two runs differ in ways that matter:** " + "; ".join(comp["comparability"]["problems"]), icon="⚠️")
            fc = comp.get("false_confident") or {}
            if fc.get("n"):
                st.caption(f"False confident answers (lower is better): {ref} {cell(fc['a'])}, {pick} {cell(fc['b'])}; difference "
                           f"{100 * fc['difference_a_minus_b']:+.1f} points, 95% CI {100 * fc['difference_ci95_cluster_bootstrap'][0]:+.1f} to "
                           f"{100 * fc['difference_ci95_cluster_bootstrap'][1]:+.1f}, permutation p {pval(fc['cluster_permutation_p'])}.")
            render_pair(comp, {ref: palette[ref], pick: palette[pick]})
        st.subheader("Geometric clearance")
        render_clearance(clr, gallery, palette)
        return
    comp = data
    a, b = comp["a"]["label"], comp["b"]["label"]
    compared = comp.get("status") in ("ok", "compared_with_disclosed_differences")
    palette = {a: S.SERIES[0], b: S.SERIES[1]}
    if not compared:
        st.error(f"**No comparison: `{b}` has not been evaluated.** " + str((comp.get("context") or {}).get("b_not_run_reason") or comp.get("reason", ""))
                 + f" No other model was substituted and no number for `{b}` exists. The clearance analysis below covers `{a}` alone.", icon="🚫")
    elif comp["comparability"]["simulated"]:
        st.warning("**SIMULATED.** At least one of the two runs comes from the mock provider. This is a software test, not a finding.", icon="⚠️")
    elif comp["status"] != "ok":
        st.warning("**The two runs differ in ways that matter:** " + "; ".join(comp["comparability"]["problems"]), icon="⚠️")
    st.subheader("What is compared")
    stretch(st.dataframe, pd.DataFrame([{
        "model": side["label"], "provider": side.get("provider") or "n/a", "model id": side.get("model") or "n/a",
        "version reported by API": ", ".join(side.get("model_versions_reported") or []) or "n/a", "run status": side.get("status") or "not run",
        "tasks sent": side.get("n_tasks"), "scored": side.get("n_scored"), "failed calls": side.get("n_failed"),
        "results folder": side.get("results_root")} for side in (comp["a"], comp["b"])]), hide_index=True)
    if compared:
        render_pair(comp, palette)
    st.subheader("Geometric clearance")
    render_clearance(clr, gallery, palette)


def page_independent_audit():
    st.title("Independent Audit")
    st.caption("Phase 5: are the findings valid and defensible? Every number on this page was written by scripts that share no code with the "
               "evaluation pipeline (`scripts/independent_audit.py`, `verify_passage_answers.py`, `phase5_statistics.py`, `validate_clearance.py`). "
               "Nothing is computed in the browser, and no frozen protocol or result was changed.")
    base = Path("experiments/phase5_validation")
    audit, stats = jload(base / "metric_audit" / "independent_audit.json"), jload(base / "statistics" / "statistics.json")
    verif, clr = jload(base / "raw_response_verification" / "verification.json"), jload(base / "clearance" / "clearance_validation.json")
    if not audit:
        st.info("No audit found. Run `python scripts/independent_audit.py` and the other Phase 5 scripts (see `experiments/phase5_validation/README.md`).")
        return
    cmp_ = audit["comparison_with_reported"]
    n_diff = sum(len(v) for v in audit["discrepancies"].values())
    c1, c2, c3, c4 = st.columns(4)
    tile(c1, f"{cmp_['agree']} / {cmp_['checks']}", "reported numbers reproduced", "counts exactly; intervals within tolerance")
    tile(c2, f"{n_diff} / {8 * audit['n_tasks']}", "replies scored differently", "independent scorer against the pipeline")
    if clr:
        r = clr["reference_rederivation"]
        tile(c3, f"{r['derived_reference_equals_stored']} / {r['tasks_checked']}", "geometric references re-derived", "from raw scene geometry")
    human = jload(base / "human_review" / "human_review_scores.json")
    tile(c4, f"{len(human['reviewers'])} reviewers" if human else "not run", "blinded human review", "kit built; needs people" if not human else "scored against the sealed key")
    for c in cmp_["disagree"]:
        st.warning(f"**Not reproduced:** {c['quantity']}: audit {c['audit']}, reported {c['reported']}.", icon="⚠️")
    models = list(audit["models"])
    tabs = st.tabs(["Metrics", "Yes/no behaviour", "Statistics", "Clearance", "Ablation and open items"])

    with tabs[0]:
        st.subheader("Four quantities that are easy to confuse")
        stretch(st.dataframe, pd.DataFrame([{
            "system": m,
            "1. wrong answers on answerable tasks (of 240)": audit["models"][m]["1_incorrect_answers_on_answerable_tasks"]["all"],
            "…of them confident": audit["models"][m]["1_incorrect_answers_on_answerable_tasks"]["of_them_confident"],
            "2. answers on unanswerable tasks (of 60)": audit["models"][m]["2_answers_on_unanswerable_tasks"]["all"],
            "…of them confident ": audit["models"][m]["2_answers_on_unanswerable_tasks"]["of_them_confident"],
            "3. incorrect overall (of 300)": audit["models"][m]["3_incorrect_overall"]["all"],
            "4. failure to abstain (of 60)": audit["models"][m]["4_failure_to_abstain"]["k"],
            "needless abstentions": audit["models"][m]["answerable"]["abstained_needlessly"]} for m in models]), hide_index=True)
        st.subheader("False confident answers: the denominator matters")
        f = lambda d: "n/a" if not d or d.get("value") is None else f"{100 * d['value']:.1f}% ({d['k']}/{d['n']})"  # noqa: E731
        stretch(st.dataframe, pd.DataFrame([{
            "system": m, "count": audit["models"][m]["false_confident_answers"]["count"],
            "over all 300 tasks": f(audit["models"][m]["false_confident_answers"]["rate_over_all_tasks"]),
            "over answers given": f(audit["models"][m]["false_confident_answers"]["rate_over_answers_given"]),
            "share of wrong answers that were confident": f(audit["models"][m]["false_confident_answers"]["rate_over_wrong_answers"]),
            "answers given with confidence ≥ 0.8": f"{audit['models'][m]['confidence']['answers_given_with_confidence_at_or_above_threshold']} of {audit['models'][m]['confidence']['answers_given']}"}
            for m in models]), hide_index=True)
        st.caption("Where nearly every answer is stated with confidence of 0.8 or more, this measure is the error count under another name.")
        st.subheader("What each score owes to how replies are read")
        stretch(st.dataframe, pd.DataFrame([{
            "system": m, "replies read by a rule": audit["models"][m]["reading_rules"]["replies_read_by_a_rule_total"],
            "overall: exact text only": audit["models"][m]["reading_rules"]["overall_correct_strict"], "overall: as frozen": audit["models"][m]["reading_rules"]["overall_correct_with_rules"],
            "recognition: exact text only": audit["models"][m]["reading_rules"]["recognition_correct_strict"], "recognition: as frozen": audit["models"][m]["reading_rules"]["recognition_correct_with_rules"],
            "bare `null` replies (on unobservable tasks)": f"{audit['models'][m]['bare_null_replies']['count']} ({audit['models'][m]['bare_null_replies']['on_unobservable_tasks']})"}
            for m in models]), hide_index=True)
        with st.expander("Same tasks, same inputs, same scoring: integrity checks"):
            st.json(audit["integrity"])

    with tabs[1]:
        if not verif:
            st.info("Run `python scripts/verify_passage_answers.py`.")
        else:
            fnd = verif["findings"]
            st.markdown(f"**Claim checked:** Gemma 3 4B (4-bit) answered “yes” to every robot-passage question. **Confirmed from the raw replies:** "
                        + ", ".join(f"`{m}` {n} of {fnd['of']}" for m, n in fnd["yes_answers_to_robot_passage_questions"].items())
                        + f". Parser excluded as a cause: **{fnd['parser_excluded']}**. Same prompt for every system: **{fnd['prompt_identical_across_systems']}**.")
            tpl = st.selectbox("Question type", list(verif["dependence"]), index=list(verif["dependence"]).index("robot_passage"))
            e = verif["dependence"][tpl]
            st.caption(f"{e['n']} tasks: reference yes {e['reference_yes']}, no {e['reference_no']}, unobservable {e['unobservable']}. "
                       "Discrimination: “yes” rate when the reference is yes minus when it is no. 0 means the reply does not depend on the reference.")
            fr = lambda q: f"{q[0]}/{q[1]}"  # noqa: E731
            stretch(st.dataframe, pd.DataFrame([{
                "system": m, "condition": cond.replace("_", " "), "yes when reference yes": fr(e["models"][m][cond]["yes_when_reference_yes"]),
                "yes when reference no": fr(e["models"][m][cond]["yes_when_reference_no"]), "yes when unobservable": fr(e["models"][m][cond]["yes_when_unobservable"]),
                "abstained": e["models"][m][cond]["abstained"], "discrimination": e["models"][m][cond]["discrimination_yes_rate_difference"],
                "same reply with and without image": fr(e["models"][m]["same_answer_with_and_without_image"])}
                for m in models for cond in ("with_image", "image_withheld")]), hide_index=True)
            st.subheader("Correct answers that come from one reply repeated")
            stretch(st.dataframe, pd.DataFrame([{
                "system": m, "question types answered with one reply": "; ".join(f"{d['template']} ({d['the_one_answer']}: {d['correct']} of {d['answerable_tasks']})"
                                                                              for d in verif["single_reply_question_types"][m]["question_types_answered_with_one_reply"]) or "none",
                **{c.replace("_", " "): f"{v['correct_from_single_reply_types']} of {v['correct_in_category']} correct" for c, v in verif["single_reply_question_types"][m]["by_category"].items()}}
                for m in models]), hide_index=True)
            st.caption("Not separable from stored replies: a preference for the word “yes” from one for the first option (“yes” is always listed first), and a leading "
                       "wording from a general prior. The reversed-order control in the ablation addresses the first.")

    with tabs[2]:
        if not stats:
            st.info("Run `python scripts/phase5_statistics.py`.")
        else:
            st.subheader("Pre-specified: recognition minus reasoning, chance-corrected")
            stretch(st.dataframe, pd.DataFrame([{
                "system": m, "configuration": stats["configurations"][m], "recognition": round(g["recognition"], 2), "reasoning": round(g["reasoning"], 2),
                "difference": round(g["difference"], 2), "95% CI": f"[{g['ci95'][0]:+.2f}, {g['ci95'][1]:+.2f}]",
                "with exact option text only": f"{sg['difference']:+.2f} [{sg['ci95'][0]:+.2f}, {sg['ci95'][1]:+.2f}]"}
                for m in models for g, sg in [(stats["systems"][m]["primary_chance_corrected_gap"], stats["sensitivity"]["strict_reading_no_rules"]["primary_gap"][m])]]), hide_index=True)
            st.subheader("Paired comparison on the identical 300 task ids")
            key = st.selectbox("Pair", list(stats["pairs"]), format_func=lambda k: k.replace("__vs__", " against "))
            pair = stats["pairs"][key]
            stretch(st.dataframe, pd.DataFrame([{
                "scope": sc.replace("_", " "), "tasks": r["n"], "first": r["a_correct"], "second": r["b_correct"], "difference (points)": round(100 * r["difference"], 1),
                "95% CI (scenes resampled)": f"[{100 * r['ci95'][0]:+.1f}, {100 * r['ci95'][1]:+.1f}]", "only first / only second": f"{r['only_a']} / {r['only_b']}",
                "McNemar p": pval(r["mcnemar_exact_p"]), "permutation p": pval(r["permutation_p"]), "Holm p": pval(r["holm_adjusted_p"]) if "holm_adjusted_p" in r else "",
                "Cohen's g": None if r["cohens_g"] is None else round(r["cohens_g"], 2), "reading": r["verdict"]}
                for sc in ["overall", "answerable", "reasoning_pooled"] + stats["holm_family"] for r in [pair[sc]]]), hide_index=True)
            q = pair["leave_one_question_type_out"]
            w = q["comparison_without_most_influential_type"]
            st.caption(f"Exploratory: with any one question type left out the overall difference stays between {100 * q['range_of_difference'][0]:+.1f} and "
                       f"{100 * q['range_of_difference'][1]:+.1f} points. The type that moves it most is `{q['most_influential_type']['left_out']}` "
                       f"({q['most_influential_type']['net_tasks_in_that_type']:+d} net tasks); without it: {100 * w['difference']:+.1f} "
                       f"[{100 * w['ci95'][0]:+.1f}, {100 * w['ci95'][1]:+.1f}], {w['verdict']}.")
            st.subheader("Exploratory: yes/no questions scored so that one reply throughout earns nothing")
            stretch(st.dataframe, pd.DataFrame([{
                "system": m, "plain accuracy": round(b["plain_accuracy"], 2), "balanced accuracy": round(b["balanced_accuracy"], 2),
                "95% CI": f"[{b['ci95'][0]:.2f}, {b['ci95'][1]:.2f}]", "above 0.50": "yes" if b["ci95"][0] > 0.5 else "no",
                "geometric: passability (yes/no)": f"{g['passability_yes_no'][0]} of {g['passability_yes_no'][1]}",
                "geometric: gap size and comparison": f"{g['gap_size_and_comparison'][0]} of {g['gap_size_and_comparison'][1]}"}
                for m in models for b, g in [(stats["systems"][m]["yes_no_balanced_accuracy"], stats["systems"][m]["geometric_split"])]]), hide_index=True)
            st.info("The two Gemma runs differ in weight format and in compute precision. Their comparison is an inference-configuration comparison, not a "
                    "quantization effect; see `experiments/phase5_validation/PRECISION.md`.")

    with tabs[3]:
        if not clr:
            st.info("Run `python scripts/validate_clearance.py --panels`.")
        else:
            st.markdown("**The references are correct as geometry** (re-derived from raw scene geometry). Whether they can be read from the picture is a separate question.")
            tiers = clr["passability_tiers"]
            stretch(st.dataframe, pd.DataFrame([{"tier": k.replace("_", " "), "items": t["items"], "reference yes": t["reference_yes"],
                                                 **{m: f"{t['correct'][m]} of {t['items']}" for m in models}} for k, t in tiers.items()]), hide_index=True)
            st.caption("Tier rules were fixed after the reference model's errors were known (post hoc for that model): " + "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in clr["tier_rules"].items()))
            errs = clr["reference_model_errors"]["passability"] + clr["reference_model_errors"]["gap_size"]
            items = {x["task_id"]: x for x in clr["items"]}
            notes = (clr.get("visual_inspection") or {}).get("items", {})
            st.subheader(f"The reference model's {len(errs)} geometric errors")
            if clr.get("visual_inspection"):
                st.warning(f"Inspection verdicts are **not blinded and not human**: {clr['visual_inspection']['who']} {clr['visual_inspection']['status']}", icon="⚠️")
            stretch(st.dataframe, pd.DataFrame([{
                "task": t, "type": x["template"], "reference": x.get("derived_reference"), "model": x["model_answers"][models[0]]["answer"],
                "gap (m)": x.get("derived_gap_m"), "needed (m)": x.get("derived_required_m"), "margin (px)": x.get("margin_px"),
                "gap floor in view": f"{100 * x['gap_floor_visible_fraction']:.0f}%", "angle to line of sight": x.get("gap_angle_to_line_of_sight_deg"),
                "robot visible": None if x.get("robot_visibility") is None else f"{100 * x['robot_visibility']:.0f}%", "tier": (x.get("tier") or "").replace("_", " "),
                "inspection verdict": notes.get(t, {}).get("verdict", "not inspected").replace("_", " ")} for t in errs for x in [items[t]]]), hide_index=True)
            pick = st.selectbox("Item", errs, format_func=lambda t: f"{t} · {items[t]['template']} · {notes.get(t, {}).get('verdict', '').replace('_', ' ')}")
            panel = base / "clearance" / "panels" / f"{items[pick]['template']}__{pick}.png"
            if panel.exists():
                stretch(st.image, load_image(str(panel), panel.stat().st_mtime), caption="Left: the image as given to every system. Right: measured gap (magenta), the two objects (yellow), the robot (cyan).")
            st.markdown(f"**Question.** {items[pick]['question']}")
            if pick in notes:
                st.markdown(f"**Inspection note ({notes[pick]['verdict'].replace('_', ' ')}).** {notes[pick]['note']}")
            if items[pick].get("reference_model_reason"):
                st.markdown(f"**Reference model's stated reason.** {items[pick]['reference_model_reason']}")
            sg = clr["reference_model_stated_gaps"]
            st.caption(f"Exploratory: in {sg['replies_stating_a_gap_width']} passability replies that state a gap width, the stated width is below the true gap in "
                       f"{sg['below_the_true_gap']} and above it in {sg['above_the_true_gap']} (mean {sg['mean_difference_m']:+.2f} m).")

    with tabs[4]:
        abl = jload(base / "ablation" / "results" / "ablation_results.json")
        subset = jload(base / "ablation" / "dev_ablation_subset.json")
        st.subheader("Image-resolution and crop ablation")
        if subset:
            st.caption(f"Development tasks only: `{subset['name']}`, {subset['size']} tasks, {subset['composition']['by_stratum']}.")
        if not abl:
            st.error("**Not run.** Designed, coded and tested with a stand-in backend; no model has been asked anything. See `experiments/phase5_validation/ablation/DESIGN.md`.", icon="🚫")
        else:
            hires = jload(base / "ablation" / "results_hires" / "ablation_results.json")
            for heading, abl in [("First run: crop, full plus crop, option order", abl)] + ([("Follow-up run: higher resolution in configurations that fit", hires)] if hires else []):
                st.markdown(f"#### {heading}")
                for run, sentences in (abl.get("findings") or {}).items():
                    st.markdown(f"**{run}**\n\n" + "\n".join(f"- {x}" for x in sentences))
                for run, m in abl["models"].items():
                    show = lambda e, s_: ("not evaluated" if not e.get("evaluated", True) else "n/a" if not e[s_]["n"] else f"{100 * e[s_]['accuracy']:.0f}% ({e[s_]['k']}/{e[s_]['n']})")  # noqa: E731
                    stretch(st.dataframe, pd.DataFrame([{"model": run, "condition": c, "answered / requests": f"{e.get('answered', e['requests'] - e['errors'])} / {e['requests']}",
                                                         **{s_: show(e, s_) for s_ in abl["strata"]}, "median input tokens": e["median_input_tokens"], "peak VRAM (MB)": e["peak_vram_mb"],
                                                         "why requests failed": "; ".join(f"{k['count']} x {kind}" for kind, k in (m.get("failures") or {}).get(c, {}).items())}
                                                        for c, e in m["by_condition"].items()]), hide_index=True)
                    paired = [{"model": run, "condition": c, "stratum": s_, "tasks": v["n"], "difference from full (points)": round(100 * v["difference"], 1),
                               "95% interval (scenes resampled)": f"[{100 * v['ci95'][0]:+.1f}, {100 * v['ci95'][1]:+.1f}]", "tasks gained / lost": f"{v['only_condition']} / {v['only_full']}",
                               "exact McNemar p": round(v["mcnemar_exact_p"], 3)}
                              for c, e in m["by_condition"].items() if e.get("evaluated", True) for s_ in abl["strata"] for v in [(e.get(s_) or {}).get("versus_full")] if v]
                    if paired:
                        stretch(st.dataframe, pd.DataFrame(paired), hide_index=True)
                        st.caption("Paired with the full image on the same tasks. A direction is stated above where the interval excludes zero; read it together with the exact test, "
                                   "which can disagree in cells this small. Comparisons are not adjusted for their number.")
                    if m.get("option_order_control"):
                        stretch(st.dataframe, pd.DataFrame([{"model": run, "option-order control": tpl, "tasks": q["tasks"], "answered yes or no in both orders": q["answered_yes_or_no_in_both_orders"],
                                                             "same word in both orders": q["same_word_in_both_orders"], "same position in both orders": q["same_position_in_both_orders"],
                                                             "replies (yes-first -> no-first)": ", ".join(f"{k}: {n}" for k, n in q["replies_yes_first_then_no_first"].items())}
                                                            for tpl, q in m["option_order_control"].items()]), hide_index=True)
                st.caption("Exploratory, development tasks only. The crop uses the annotation to find the objects, so it is not a benchmark score. A condition whose requests all failed is "
                           "shown as not evaluated, never as 0%. " + abl["reading"][0].upper() + abl["reading"][1:] + ".")
        st.subheader("Blinded human review")
        if human:
            st.json({k: human[k] for k in ("reviewers", "per_reviewer", "between_reviewers", "summary")})
        else:
            st.error("**Not run.** The kit (71 geometric tasks, no references, no model replies) is built in `experiments/phase5_validation/human_review/kit/`. It needs people.", icon="🚫")
        st.subheader("Documents")
        st.markdown("- Final research report: `docs/FINAL_REPORT.md`\n- Proposed benchmark version 4 (v3 unchanged): `experiments/phase5_validation/PROPOSED_V4.md`\n"
                    "- Precision note: `experiments/phase5_validation/PRECISION.md`\n- Reproduction commands: `experiments/phase5_validation/README.md`")


def page_answer_order():
    st.title("Answer Order & Integrity")
    st.caption("Phase 6. Every number on this page was written by `scripts/option_order_audit.py`, `scripts/integrity_audit.py`, the permutation "
               "experiment's report and the human review scorer. Nothing is computed in the browser; no frozen protocol or held-out result was changed.")
    base = Path("experiments/phase6_order_and_review")
    oa, ia = jload(base / "option_order_audit" / "option_order_audit.json"), jload(base / "integrity" / "integrity_audit.json")
    pr, ps = jload(base / "permutation" / "results" / "permutation_results.json"), jload(base / "permutation" / "dev_permutation_subset.json")
    hr = jload(base / "human_review_v2" / "results" / "human_review_scores.json")
    if not oa or not ia:
        st.info("Run `python scripts/option_order_audit.py` and `python scripts/integrity_audit.py` (see `experiments/phase6_order_and_review/README.md`).")
        return
    s, t = oa["summary"], ia["tally"]
    c1, c2, c3, c4 = st.columns(4)
    tile(c1, f"{s['yes_no_tasks_with_yes_first']:,} / {s['yes_no_tasks']:,}", "yes/no tasks list yes first", "position and word confounded")
    tile(c2, f"{t.get('pass', 0)} pass · {t.get('finding', 0)} findings", "integrity checks", f"{t.get('note', 0)} notes")
    tile(c3, "run" if pr else "not run", "balanced permutation", f"{ps['size']} dev tasks, {2 * ps['composition']['requests_per_model'] + 2 * ps['size']:,} requests per model" if ps else "")
    tile(c4, f"{hr['usable_reviewers']} reviewers" if hr else "no result", "blinded human review v2", "nothing scored; no human result exists" if not hr else "scored against the sealed key")
    tabs = st.tabs(["Option order", "Permutation experiment", "Integrity", "Human review"])
    with tabs[0]:
        st.subheader("How each template orders its options")
        stretch(st.dataframe, pd.DataFrame([{"template": n, "order rule": r["class"], "where": r["where"], "how": r["how"],
                                              "distinct option lists": oa["data"]["all_tasks"]["templates"][n]["distinct_option_lists"]}
                                             for n, r in oa["rules"].items()]), hide_index=True)
        st.subheader("Stored held-out replies, random-order templates (observational)")
        rows = []
        for run, beh in oa["held_out_replies"].items():
            e = (beh["by_class"].get("shuffled") or {}).get("wrong_answers_option_1")
            if e:
                rows.append({"replies": run, "wrong answers on option 1": f"{e['k']} of {e['n']}", "expected": pct(e["expected_if_position_blind"], 0),
                             "excess (points)": None if e["n"] < 5 else round(e["excess_points"], 1),
                             "95% CI": "too few" if e["n"] < 5 or not e["ci95_points"] else f"[{e['ci95_points'][0]:+.1f}, {e['ci95_points'][1]:+.1f}]"})
        stretch(st.dataframe, pd.DataFrame(rows), hide_index=True)
        st.caption("A wrong answer that ignores position lands on option 1 with probability 1/(k-1) where the order is random. Each task was asked in one order, "
                   "so this cannot separate position from content in yes/no or scale templates.")
    with tabs[1]:
        if not pr:
            st.error("**Not run.** Designed before any request, tested with stand-in backends, prepared on Kaggle (CPU preflight passed). "
                     "See `experiments/phase6_order_and_review/permutation/DESIGN.md`.", icon="🚫")
        else:
            rows = []
            cells = [(run, cond, cls, g) for run, m in pr["models"].items() for cond in ("image", "image_withheld")
                     for cls, g in (m.get(cond) or {}).get("by_class", {}).items()]
            # Holm's adjustment over all estimable cells is read from the claim audit's file, never computed here.
            pe = (jload(base / "claim_audit" / "claim_audit_checks.json") or {}).get("permutation_experiment", {})
            holm = {(c["run"], c["condition"], c["list"]): c["holm_over_all_estimable_cells"] for c in pe.get("primary_cells", []) if c.get("estimable")}
            for run, cond, cls, g in cells:
                fr = g["first_option_rate"]
                rows.append({"model": run, "condition": cond, "option list": cls,
                             "questions (tasks) answered in every order": f"{fr['questions']} ({fr['tasks']})" if fr["n"] else "0",
                             "answer changed across orders": pct(g["answer_changed_across_orders"]["rate"], 0) if g["answer_changed_across_orders"]["n"] else "n/a",
                             "first-option rate": pct(fr["rate"], 0) if fr["n"] else "n/a", "expected": pct(fr["expected_if_position_blind"], 0) if fr["n"] else "n/a",
                             "excess (points)": round(fr["excess_points"], 1) if fr["n"] else None,
                             "95% CI": f"[{fr['excess_ci95_points'][0]:+.1f}, {fr['excess_ci95_points'][1]:+.1f}]" if fr["n"] and fr["excess_ci95_points"] else "",
                             "sign-flip p": pval(fr.get("sign_flip_p")) if fr["n"] else "n/a", "Holm p (all rows)": pval(holm.get((run, cond, cls))),
                             "same option in every order": pct(g["same_option_in_every_order"]["rate"], 0) if g["same_option_in_every_order"]["n"] else "n/a"})
            stretch(st.dataframe, pd.DataFrame(rows), hide_index=True)
            st.caption("Development tasks only; one run per model; exploratory, not a benchmark score. Rates are question-weighted (each question once, whatever its camera views); "
                       "intervals resample scenes. A position effect is stated only where the interval excludes zero, and nothing is adjusted for the number of rows. Full tables, "
                       "including raw request counts, the position profile, the instability split and the repeat control: "
                       "`experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md`.")
            if pe:
                st.markdown(f"**How strong each row is.** Three readings, which are not the same set of rows. The experiment's own rule is the interval alone, unadjusted: it "
                            f"excludes zero in {pe['cells_report_interval_excludes_zero']} of {pe['cells_estimable']} rows that can be estimated. In "
                            f"{pe['of_them_sign_flip_p_below_0.05']} of those the sign-flip test over scenes also gives p < 0.05, and {pe['of_them_holm_below_0.05']} of those stay "
                            "below 0.05 after Holm's adjustment over all estimable rows (added by the claim audit after the run, not part of the design). Rows outside that last "
                            "group are weaker and exploratory. The test draws 20,000 sign assignments, so the smallest p it can return is 1/20001: a bound, not an exact "
                            "probability. Source of the adjusted values: `experiments/phase6_order_and_review/claim_audit/claim_audit_checks.json`.")
            st.markdown("**How to read it.** A model whose choice ignores position picks the first-listed option at the expected rate. A rate above it is a preference for the "
                        "first-listed option; a rate below it, with two options, is a preference for the second-listed one. The same question, image, option set, prompt and settings "
                        "are used for every order of a task, so a difference between orders is an effect of the order.\n\n"
                        "**What the repeat shows.** Each dataset-order request was sent a second time unchanged. Identical replies mean the requests are reproducible; the repeat by "
                        "itself says nothing about why an answer changes between orders.")
            st.warning("**What it changes.** Every v3 yes/no question lists \"yes\" first. Where a model's reply follows the position (the full report gives each question type; it is "
                       "not one rule), its held-out yes/no answers, and the clearance scores and passage error counts built on them, are confounded with option position. Those scores "
                       "are kept as measured. This does not show that a model cannot judge a gap.")
            st.caption("Three open-weight configurations took part. Claude Opus 5.5 did not: its arm is configured and switched off.")
        probe = jload(base / "permutation" / "agent_probe" / "probe_results.json")
        if probe:
            st.divider()
            st.subheader("Separate and exploratory: Claude agent probe (not part of the permutation experiment)")
            st.warning("Claude Opus 5.5 answered through Claude Code agents, not through the benchmark's API request. These counts are not benchmark results, are not included in the "
                       "table above, and are not comparable with it.")
            stretch(st.dataframe, pd.DataFrame([
                {"what": "development tagged-robot tasks, each in both option orders", "count": f"{probe['tasks']} tasks, {probe['requests']} requests, {probe['replies']} replies; no repeat"},
                {"what": "tasks answered in both orders", "count": str(probe["tasks_answered_in_both_orders"])},
                {"what": "same answer in both orders", "count": str(probe["of_them_same_answer"])},
                {"what": "changed to the first-listed option", "count": str(probe["of_them_changed_to_the_first_listed"])},
                {"what": "changed to the second-listed option", "count": str(probe["of_them_changed_to_the_second_listed"])}]), hide_index=True)
            st.caption("With no repeat, a single changed answer may be ordinary variation; only a consistent direction of the changes would point to position. Whatever these counts "
                       "show, they do not establish option-order robustness, or the lack of it, for the benchmark's API inference path, and they do not replace a controlled Claude API "
                       "permutation experiment. `experiments/phase6_order_and_review/permutation/agent_probe/PROBE_RESULTS.md`")
    with tabs[2]:
        rows = [{"area": sec, "check": c["check"], "status": c["status"], "evidence": c["evidence"]} for sec, cs in ia["sections"].items() for c in cs]
        stretch(st.dataframe, pd.DataFrame(rows), hide_index=True)
        st.subheader("Pre-specified results and post-hoc discoveries")
        stretch(st.dataframe, pd.DataFrame(ia["findings_by_origin"]), hide_index=True)
    with tabs[3]:
        if not hr:
            st.error("**No result: nothing has been scored.** The package (71 geometric tasks; visibility, own answer, ambiguity, wording, then the reference) is built in "
                     "`experiments/phase6_order_and_review/human_review_v2/kit/`. Who has been given it and which response files are back is recorded in "
                     "`experiments/phase6_order_and_review/human_review_v2/responses/NOTES.md`; a response file is not a result. No human result exists.", icon="🚫")
        else:
            st.warning(f"**{hr['usable_reviewers']} reviewers checked the {len(hr.get('items') or {})} geometric items of the held-out subset**: visibility, their own answer, ambiguity and "
                       "wording first, the reference only afterwards. Two people are a check on items, not a human baseline for the benchmark. With two reviewers an item is "
                       "\"supported\" only if both gave the reference as their own answer and both judged it correct; a \"split\" item is a disagreement between two people and does "
                       "not say which of them is right. Who the reviewers are in relation to the project is recorded in "
                       "`experiments/phase6_order_and_review/human_review_v2/responses/NOTES.md`. That they are independent of the project and worked separately is the project "
                       "owner's statement; the stored files do not establish it. This is a check of items and references, not a test of any model.")
            st.subheader("Item verdicts under the rule fixed before any response")
            stretch(st.dataframe, pd.DataFrame([{"verdict": k, "items": v} for k, v in (hr.get("verdicts") or {}).items()]), hide_index=True)
            st.subheader("Per reviewer")
            stretch(st.dataframe, pd.DataFrame([{
                "reviewer": r, "items": v.get("items_complete"),
                "own answer, answerable items: agrees / another option / cannot tell":
                    f"{v['own_answer_outcomes'].get('agrees', 0)} / {v['own_answer_outcomes'].get('other_option', 0)} / {v['own_answer_outcomes'].get('cannot', 0)}",
                "reference judged correct / incorrect / cannot tell":
                    f"{v['reference_judgement'].get('correct', 0)} / {v['reference_judgement'].get('incorrect', 0)} / "
                    f"{sum(x for k, x in v['reference_judgement'].items() if k not in ('correct', 'incorrect'))}",
                "median seconds per item": v.get("median_seconds_per_item")} for r, v in (hr.get("per_reviewer") or {}).items()]), hide_index=True)
            if hr.get("agreement"):
                def _est(e):
                    return "n/a" if not e or e.get("value") is None else f"{e['value']:.2f}" + (f" [{e['ci95'][0]:.2f}, {e['ci95'][1]:.2f}]" if e.get("ci95") else "")
                st.subheader("Agreement between the reviewers")
                stretch(st.dataframe, pd.DataFrame([{"question": e["label"], "agreement (share of items)": _est(e["percent_agreement"]),
                                                     "kappa": _est(e.get("cohen_kappa") or e.get("fleiss_kappa")), "Gwet's AC1": _est(e["gwet_ac1"])}
                                                    for e in hr["agreement"].values()]), hide_index=True)
                _b5 = hr["agreement"].get("reference_judgement") or {}
                _k = _b5.get("cohen_kappa") or _b5.get("fleiss_kappa") or {}
                if (_b5.get("percent_agreement") or {}).get("value") is not None and _k.get("value") is not None:
                    st.markdown(f"The reviewers agree on whether the reference is correct in **{100 * _b5['percent_agreement']['value']:.0f}%** of items, with a kappa of "
                                f"**{_k['value']:.2f}**." + (" That agreement is low, so the verdicts above rest on two people who often disagree." if _k["value"] < 0.4 else ""))
            _uns = sum(v for k, v in (hr.get("verdicts") or {}).items() if not k.startswith("supported"))
            st.caption((f"The {_uns} items not supported by both reviewers stay in the frozen benchmark as they are; they are candidates for adjudication or for a new benchmark "
                        "version. " if _uns else "") + "The frozen benchmark is not edited and no score is recomputed without those items. Per-item "
                       "verdicts and the comparison made after unblinding: `experiments/phase6_order_and_review/human_review_v2/results/HUMAN_REVIEW_RESULTS.md`.")


# --------------------------------------------------------------------------
# navigation: grouped by the workflow CONFIGURE -> GENERATE -> VALIDATE -> EVALUATE -> ANALYZE -> EXPORT
# --------------------------------------------------------------------------
from types import SimpleNamespace  # noqa: E402

from visiprobe.dashboard import product  # noqa: E402


def highlight_candidate(cand):
    return highlighted(cand) if cand else None


SECTIONS = {
    "Start": [("Home", "🏠", None), ("Overview", "📊", page_overview)],
    "Build": [("Task Factory", "🏭", None), ("Scene Lab", "🧪", page_generator), ("Validation", "✅", page_validation)],
    "Evaluate": [("Evaluate", "▶️", None), ("Leaderboard", "🏆", page_leaderboard), ("Model Comparison", "⚖️", page_comparison)],
    "Analyze": [("Task Explorer", "🔎", page_explorer), ("Reliability", "🛡️", None), ("Failure Analysis", "🧯", page_failures),
                ("Answer Order & Integrity", "🔀", page_answer_order), ("Independent Audit", "📋", page_independent_audit)],
    "Export & docs": [("Export", "📦", None), ("Reproducibility", "🧬", page_reproducibility)],
}
PRODUCT = {"Home": product.page_home, "Task Factory": product.page_factory, "Evaluate": product.page_evaluate,
           "Reliability": product.page_reliability, "Export": product.page_export}
FUNCS = {name: (fn or PRODUCT[name]) for sec in SECTIONS.values() for name, _, fn in sec}
_PAGE_FN = {name: (fn if fn is not None else (lambda n=name: PRODUCT[n](CTX))) for sec in SECTIONS.values() for name, _, fn in sec}
NAV_PAGES = {name: st.Page(_PAGE_FN[name], title=name, icon=icon, url_path=name.lower().replace(" & ", "-").replace(" ", "-"), default=(name == "Home"))
             for sec in SECTIONS.values() for name, icon, _ in sec}
CTX = SimpleNamespace(dataset=DATASET, results=RESULTS, tasks=tasks, task_by_id=task_by_id, summary=summary, rows=rows, jload=jload, results_on_dataset=RESULTS_ON_DATASET,
                      tile=tile, stretch=stretch, pct=pct, simple_bars=simple_bars, series=S.SERIES, highlight_candidate=highlight_candidate,
                      pages=NAV_PAGES)

if card:
    st.sidebar.caption(f"Version {card['dataset_version']} · config `{card['config_hash']}`")
if real_runs and all(r.get("task_split", "test") != "test" for r in real_runs):
    st.sidebar.markdown('<span class="vp-badge vp-sim">REAL API · development split only</span>', unsafe_allow_html=True)
elif real_runs:
    st.sidebar.markdown('<span class="vp-badge vp-ok">REAL model results</span>', unsafe_allow_html=True)
elif board:
    st.sidebar.markdown('<span class="vp-badge vp-sim">SIMULATED results only</span>', unsafe_allow_html=True)
else:
    st.sidebar.markdown('<span class="vp-badge vp-bad">no evaluation results</span>', unsafe_allow_html=True)

_forced = os.environ.get("VISIPROBE_PAGE")          # tests and scripted screenshots render one page directly
if _forced:
    fn = FUNCS[_forced]
    fn(CTX) if _forced in PRODUCT else fn()
else:
    st.navigation({sec: [NAV_PAGES[name] for name, _, _ in items] for sec, items in SECTIONS.items()}).run()
