"""Product pages of the dashboard: Home, Task Factory, Evaluate, Reliability, Export, and the rejection explainer.

Every number shown is read from files written by the pipeline or by a job; nothing here computes a result the files do
not contain, and nothing starts work unless a button is pressed. `ctx` carries the shared state of `app.py` (selected
dataset and results, loaders, chart helpers).
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from visiprobe import factory
from visiprobe.factory import evaluation as E
from visiprobe.factory import export as X
from visiprobe.factory import genconfig as G
from visiprobe.factory import store

REPO = store.REPO
STATUS_BADGE = {"completed": ("vp-ok", "completed"), "partial": ("vp-sim", "finished with problems"), "failed": ("vp-bad", "failed"),
                "running": ("vp-sim", "running"), "queued": ("vp-sim", "queued"), "cancelling": ("vp-sim", "stopping"),
                "cancelled": ("vp-bad", "cancelled"), "interrupted": ("vp-bad", "interrupted"), "created": ("vp-sim", "not started")}
STAGES = {"generation": ["generate", "assemble", "revalidate", "faults", "integrity"], "evaluation": ["sample", "protocol", "evaluate", "metrics"]}
REASONS = {
    "ambiguous_partial_visibility": "An object the answer depends on is partly hidden: neither clearly visible nor clearly absent. Whether the evidence can be seen is itself unclear, so the question is dropped.",
    "gap_floor_not_visible": "Too little of the floor between the two objects is in view to judge the gap from the picture, even though the simulator knows its width.",
    "too_few_visible_pixels": "A named object covers too few pixels to be recognised reliably.",
    "contact_region_partly_hidden": "The place where two objects touch, or one rests on another, is hidden from this camera.",
    "corridor_blocked": "Something stands in the corridor between the two objects, so the passage question would not be about the gap alone.",
    "language_prior_rebalance": "Removed to keep the answer distribution balanced, so that a model guessing the most common answer cannot score well.",
    "unnamed_evidence_hidden": "An object that decides the answer but is not named in the question is hidden.",
    "label_not_placed": "No tag could be drawn for a named object without overlapping others.",
    "visibility_not_reproducible": "Ray casting did not reproduce the visibility measured from the mask: the evidence measure is not trustworthy for this view.",
    "tag_covers_object": "The tag covers too much of its object.",
    "contact_interface_not_visible": "The contact surface is not visible.",
    "independent_answer_disagrees": "A second, independent derivation of the answer disagreed with the first.",
    "hidden_object_has_tag": "An object meant to be hidden still has a visible tag.",
    "ambiguous_margin": "The simulator's answer wins by too small a margin to be seen in the image (for example two distances within 25% of each other, or a gap too close to the requirement).",
    "referent_not_visible": "A named object is not visible in this view.",
    "non_unique_support": "More than one object supports the target, so 'what is underneath' has no single answer.",
    "non_unique_answer": "More than one option satisfies the question.",
    "support_changed": "The support relation changed when the scene was checked, so the answer is not stable.",
}


def badge(status: str) -> str:
    cls, text = STATUS_BADGE.get(status, ("vp-sim", status))
    return f'<span class="vp-badge {cls}">{text}</span>'


def _load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except (json.JSONDecodeError, OSError):
        return None


# ------------------------------------------------------------------------------------------------ Home
def page_home(ctx):
    st.title("VisiProbe")
    st.markdown("#### A synthetic visual task factory for testing whether multimodal models can see what they claim to see")
    st.markdown(
        "VisiProbe builds 3D warehouse scenes, renders them, writes reasoning questions from the **scene's own geometry and physics**, "
        "and then checks each question against the **rendered pixels**: a question survives only if its answer can actually be seen. "
        "Where the evidence is hidden, the correct behaviour is to abstain. Models are then evaluated on identical tasks under a "
        "protocol frozen before any request.")
    a, b, c = st.columns(3)
    a.markdown("**Why synthetic, and why validated**\n\nImage-question pipelines that ask a language model to write questions about a "
               "picture cannot tell whether the answer is visible. Here every reference comes from simulator ground truth, a second "
               "independent derivation checks it, and observability checks reject what the camera cannot show.")
    b.markdown("**What you find out**\n\nWhether a model recognises objects but fails to reason about them; whether it abstains "
               "when evidence is missing or answers confidently anyway; whether its answer depends on the order of the options; "
               "where geometric judgement breaks down.")
    c.markdown("**Who it is for**\n\nTeams building or choosing vision-language models, robotics developers who need spatial and "
               "physical judgement they can trust, and evaluation teams who need tasks whose answers are provably correct.")
    st.subheader("How it works")
    steps = [("Configure", "seed, scenes, objects, cameras, task families", "Task Factory"), ("Generate", "procedural 3D scenes, renders, candidate questions", "Task Factory"),
             ("Validate", "18 checks per question, independent re-derivation, fault injection", "Validation"),
             ("Evaluate", "same tasks and frozen protocol for every model", "Evaluate"), ("Analyze", "accuracy, abstention, reliability, failures", "Leaderboard"),
             ("Export", "dataset and results with checksums", "Export")]
    cols = st.columns(len(steps))
    for col, (name, text, page) in zip(cols, steps):
        with col.container(border=True):
            st.markdown(f"**{name}**")
            st.caption(text)
            if page in ctx.pages:
                st.page_link(ctx.pages[page], label=f"Open {page}")
    st.subheader("The frozen benchmark, in numbers from its files")
    card = _load(REPO / "dataset_v3" / "dataset_card.json")
    vr = _load(REPO / "dataset_v3" / "validation_report.json")
    stx = _load(REPO / "dataset_v3" / "validator_selftest.json")
    if card and vr:
        k = st.columns(5)
        ctx.tile(k[0], card["base_scenes"], "base scenes", f"seed {card['base_seed']}")
        ctx.tile(k[1], card["images"], "rendered images", "camera views and evidence ablations")
        ctx.tile(k[2], f"{vr['questions']['candidates_generated']:,}", "candidate questions", "generated from scene state")
        ctx.tile(k[3], f"{card['tasks']:,}", "accepted tasks", f"{ctx.pct(vr['questions']['validation_success_rate'])} passed validation")
        if stx:
            inj = sum(f["injected"] for f in stx["faults"].values())
            det = sum(f["detected"] for f in stx["faults"].values())
            ctx.tile(k[4], f"{det}/{inj}", "injected faults caught", "deliberately broken data")
    else:
        st.info("The frozen v3 dataset is not present in this checkout (it is built on Kaggle; see README).")
    rows = []
    for label, folder in (("results_real", "Claude Opus 5.5"), ("experiments/phase4_open_weight/results", None)):
        s = _load(REPO / label / "metrics" / "summary.json")
        for r in (s or {}).get("leaderboard", []):
            if not r["blind"] and not r["simulated"]:
                rows.append({"model": r["run_id"], "held-out tasks": r["n_scored"], "overall": ctx.pct(r["overall"]), "recognition": ctx.pct(r["recognition_control"]),
                             "reasoning (pooled)": ctx.pct(r["reasoning_accuracy"]), "geometric": ctx.pct(r["geometric_reasoning"]),
                             "abstention recall": ctx.pct(r["abstention_recall"])})
    if rows:
        st.markdown("**Precomputed real results** (300 held-out tasks, protocols frozen before any request; not re-run here):")
        ctx.stretch(st.dataframe, pd.DataFrame(rows), hide_index=True)
    st.subheader("Models this installation can evaluate")
    reg = []
    for m in E.registry():
        why = E.availability(m)
        reg.append({"model": m["label"], "backend": m["provider"], "available here": "yes" if why is None else "no", "why not / note": why or m["note"]})
    ctx.stretch(st.dataframe, pd.DataFrame(reg), hide_index=True)
    gens, evs = store.list_jobs("generation"), store.list_jobs("evaluation")
    st.caption(f"Workspace `{store.workspace()}`: {sum(not store.is_precomputed(j) for j in gens)} generation jobs, {sum(not store.is_precomputed(j) for j in evs)} evaluation jobs. "
               f"Precomputed demonstration: {sum(store.is_precomputed(j) for j in gens + evs)} jobs in `{store.demo_workspace().relative_to(REPO) if store.demo_workspace().is_relative_to(REPO) else store.demo_workspace()}`.")


# ------------------------------------------------------------------------------------------------ job panels
def _job_table(jobs: List[Dict[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame([{"job": j["id"], "title": j["title"], "status": STATUS_BADGE.get(j["status"], ("", j["status"]))[1],
                          "progress": f"{j['progress'].get('done', 0)}/{j['progress'].get('total') or '?'} {j['progress'].get('stage') or ''}",
                          "created": j["created_at"].replace("T", " "), "kind": "precomputed demo" if store.is_precomputed(j) else "yours"} for j in jobs])


def _controls(ctx, job):
    c = st.columns(4)
    pre = store.is_precomputed(job)
    if job["status"] in ("queued", "running") and not pre:
        if c[0].button("Stop", key=f"stop-{job['id']}", help="Stops at the next safe point; completed work is kept"):
            store.cancel(job["id"]); st.rerun()
    if job["status"] in store.RESUMABLE and not pre:
        if c[0].button("Start" if job["status"] == "created" else "Resume", key=f"go-{job['id']}", type="primary"):
            try:
                store.start(job["id"])
            except (RuntimeError, PermissionError) as exc:
                st.error(str(exc))
            st.rerun()
    if pre:
        c[0].markdown('<span class="vp-badge vp-sim">precomputed demonstration</span>', unsafe_allow_html=True)


def _progress(job):
    p = job["progress"]
    done, total = p.get("done") or 0, p.get("total") or 0
    st.markdown(f"{badge(job['status'])} &nbsp; stage **{p.get('stage') or '-'}** &nbsp;·&nbsp; {p.get('message', '')}", unsafe_allow_html=True)
    if job["status"] == "completed":           # every stage finished; the stored counter belongs to the last stage only
        st.progress(1.0, text="all stages finished")
    elif total:
        st.progress(min(1.0, done / total), text=f"{done} of {total}")
    order = STAGES[job["kind"]]
    if p.get("stage") in order:
        i = order.index(p["stage"])
        st.caption(" → ".join((f"✓ {s}" if k < i or job["status"] == "completed" else f"**{s}**" if k == i else s) for k, s in enumerate(order)))


# ------------------------------------------------------------------------------------------------ Task Factory
def page_factory(ctx):
    st.title("Task Factory")
    st.caption("Configure a synthetic warehouse benchmark, generate it, and watch every candidate question go through validation. "
               "Jobs run in their own process and survive closing this page; a stopped job resumes from the last finished scene.")
    left, right = st.columns([1.05, 1])
    with left:
        st.subheader("1. Configure")
        d = G.DEFAULT_FORM
        form: Dict[str, Any] = {}
        a, b = st.columns(2)
        form["name"] = a.text_input("Dataset name", d["name"])
        form["seed"] = b.number_input("Random seed", 0, 2 ** 31 - 1, int(d["seed"]), help="The same seed and settings rebuild the same scenes")
        a, b = st.columns(2)
        form["scenes"] = a.number_input("Base scenes", 1, 200, int(d["scenes"]), help="Each base scene is rendered from every camera view")
        form["camera_views"] = b.select_slider("Camera views per scene", [1, 2, 3], int(d["camera_views"]))
        form["difficulties"] = st.multiselect("Scene complexity (cycled over scenes)", G.DIFFICULTIES, d["difficulties"],
                                              help="easy: 4 to 6 objects, no occluders, high cameras; medium: 7 to 10 objects, racks, 1 to 2 occluders, "
                                                   "look-alike objects; hard: 11 to 15 objects, 2 to 3 occluders, low cameras")
        form["families"] = st.multiselect("Task families", list(G.FAMILIES), d["families"], format_func=lambda k: G.FAMILIES[k])
        a, b = st.columns(2)
        form["unobservable"] = a.toggle("Unobservable-evidence tasks", d["unobservable"], help="Adds two evidence-ablation renders per scene in which "
                                        "the deciding object is partly or fully hidden; the correct answer is then to abstain")
        form["fault_injection"] = b.toggle("Fault-injection test", d["fault_injection"], help="Breaks data on purpose and checks the validator catches it (about 25 s)")
        with st.expander("Advanced: layout per complexity level"):
            items, occ, racks = {}, {}, {}
            for lvl in G.DIFFICULTIES:
                c1, c2, c3 = st.columns(3)
                items[lvl] = list(c1.slider(f"Objects ({lvl})", 2, 18, tuple(d["items"][lvl]), key=f"it-{lvl}"))
                occ[lvl] = list(c2.slider(f"Occluders ({lvl})", 0, 4, tuple(d["occluders"][lvl]), key=f"oc-{lvl}"))
                racks[lvl] = c3.slider(f"Rack probability ({lvl})", 0.0, 1.0, float(d["rack_prob"][lvl]), 0.05, key=f"rk-{lvl}")
            form.update({"items": items, "occluders": occ, "rack_prob": racks})
            a, b = st.columns(2)
            form["dev_fraction"] = a.slider("Development share of scenes", 0.0, 0.5, float(d["dev_fraction"]), 0.05)
            form["workers"] = b.number_input("Worker processes", 1, 8, 1)
        cleaned, problems = G.validate_form(form)
        if problems:
            for p in problems:
                st.error(p)
        else:
            plan = G.describe(G.build_config(cleaned, "datasets/preview"))
            st.info(f"Plan: {cleaned['scenes']} scenes × {plan['views_per_scene']} views = **{plan['images_expected']} images**; "
                    f"families: {', '.join(G.FAMILIES[f] for f in cleaned['families'])}; about **{plan['estimated_seconds']} s** on this machine "
                    f"(estimate). Content hash `{plan['config_hash']}`.")
        if st.button("Create job and start", type="primary", disabled=bool(problems)):
            job = factory.create_generation_job(cleaned)
            store.start(job["id"])
            st.session_state["factory_job"] = job["id"]
            st.rerun()
    with right:
        st.subheader("2. Jobs")
        jobs = store.list_jobs("generation")
        if not jobs:
            st.info("No generation job yet. Configure one on the left; the defaults build a small benchmark in about a minute.")
            return
        ctx.stretch(st.dataframe, _job_table(jobs), hide_index=True, height=min(260, 38 + 35 * len(jobs)))
        ids = [j["id"] for j in jobs]
        sel = st.selectbox("Job", ids, index=ids.index(st.session_state["factory_job"]) if st.session_state.get("factory_job") in ids else 0,
                           format_func=lambda i: f"{i} · {next(j['title'] for j in jobs if j['id'] == i)}")
        st.session_state["factory_job"] = sel
    _factory_detail(ctx, sel)


@st.fragment(run_every=2.0)
def _factory_detail(ctx, job_id):
    job = store.refresh(store.load(job_id))
    st.divider()
    st.subheader(f"3. {job['title']}  ·  `{job['id']}`")
    _progress(job)
    _controls(ctx, job)
    r = job.get("result")
    if job.get("error"):
        st.error(job["error"])
    if r:
        k = st.columns(6)
        ctx.tile(k[0], r["images"], "images rendered", f"{r['scenes']['ok']} of {r['scenes']['requested']} scenes ok")
        ctx.tile(k[1], r["candidates"], "candidate questions", "from scene geometry and physics")
        ctx.tile(k[2], r["accepted_tasks"], "accepted tasks", f"{r['passed_validation']} passed validation; selected per view")
        ctx.tile(k[3], r["rejected"], "rejected", f"acceptance rate {ctx.pct(r['acceptance_rate'])}")
        ctx.tile(k[4], ctx.pct(r["observability_failure_rate"]), "rejected for observability", "answer not recoverable from the image")
        fi = r.get("fault_injection")
        if fi:
            inj = sum(v["injected"] for kk, v in fi.items() if isinstance(v, dict))
            det = sum(v["detected"] for kk, v in fi.items() if isinstance(v, dict))
            ctx.tile(k[5], f"{det}/{inj}", "injected faults caught", f"{fi['clean_controls_rejected']} clean controls rejected")
        else:
            ctx.tile(k[5], "off", "fault injection", "not run for this job")
        c1, c2, c3 = st.columns(3)
        fam = {G.FAMILIES.get(k_, k_): v for k_, v in r["by_family"].items()}
        c1.plotly_chart(ctx.simple_bars(list(fam), list(fam.values()), "Accepted tasks by family", 300), width="stretch", key=f"f1-{job_id}")
        c2.plotly_chart(ctx.simple_bars(list(r["by_difficulty"]), list(r["by_difficulty"].values()), "By scene complexity", 300), width="stretch", key=f"f2-{job_id}")
        rr = dict(sorted(r["rejection_reasons"].items(), key=lambda kv: -kv[1])[:6])
        c3.plotly_chart(ctx.simple_bars([x.replace("_", " ") for x in rr], list(rr.values()), "Top rejection reasons", 300, ctx.series[1]), width="stretch", key=f"f3-{job_id}")
        checks = [{"check": "verdicts reproduced from disk", "result": f"{r['revalidation']['reproduced']} of {r['revalidation']['rechecked']}",
                   "ok": r["revalidation"]["not_reproduced"] == 0}]
        checks += [{"check": name.replace("_", " "), "result": ", ".join(f"{k_} {v}" for k_, v in c_.items() if k_ != "ok" and not isinstance(v, list) or (isinstance(v, list) and v)),
                    "ok": c_["ok"]} for name, c_ in r["integrity"].items()]
        df = pd.DataFrame(checks)
        df["ok"] = df["ok"].map({True: "✓", False: "✗"})
        ctx.stretch(st.dataframe, df, hide_index=True)
        if r["problems"]:
            st.warning("Problems recorded: " + "; ".join(r["problems"]))
        st.caption(f"Content hash `{r['config_hash']}` · seed {r['seed']} · tasks.jsonl sha256 `{r['tasks_sha256'][:16]}…` · "
                   f"{r['duplicate_candidates_removed']} duplicate candidates removed · {r['excluded_by_configuration']} candidates of unselected families "
                   f"listed apart (not counted as rejected) · {r['questions_with_several_views']} questions asked from several views.")
        b = st.columns(3)
        if b[0].button("Explore this dataset", key=f"use-{job_id}", help="Selects it in the sidebar for every analysis page"):
            st.session_state["_select_dataset"] = str(store.path(job, "dataset"))
            st.rerun(scope="app")
        if "Evaluate" in ctx.pages:
            b[1].page_link(ctx.pages["Evaluate"], label="Evaluate a model on it")
        if "Export" in ctx.pages:
            b[2].page_link(ctx.pages["Export"], label="Download it")
    with st.expander("Log"):
        st.code(store.tail_log(job_id, 40) or "(no output yet)", language="text")


# ------------------------------------------------------------------------------------------------ Evaluate
def page_evaluate(ctx):
    st.title("Evaluate")
    st.caption("Pick a dataset, a sample size and models. The sample and a protocol (dataset hash, prompt, model settings, sample) are frozen "
               "before the first request, so every model in the job answers the same tasks the same way. Stored replies are reused if a job is "
               "resumed. Nothing is sent until you press Start.")
    ds = E.known_datasets()
    if not ds:
        st.info("No dataset yet: build one in the Task Factory.")
        return
    left, right = st.columns([1.05, 1])
    with left:
        st.subheader("1. Configure")
        keys = [d["key"] for d in ds]
        key = st.selectbox("Dataset", keys, format_func=lambda k: next(d["label"] for d in ds if d["key"] == k))
        dsel = next(d for d in ds if d["key"] == key)
        if dsel.get("note"):
            st.caption(dsel["note"])
        a, b, c = st.columns(3)
        split = a.selectbox("Split", dsel["splits"])
        size = b.number_input("Sample size", 1, 2000, 20, help="Start small; the sample is stratified by family and expected behaviour")
        seed = c.number_input("Sample seed", 0, 10 ** 6, 7)
        reg = E.registry()
        avail = {m["name"]: E.availability(m) for m in reg}
        rows = [{"model": m["label"], "name": m["name"], "available here": "yes" if avail[m["name"]] is None else "no", "note": avail[m["name"]] or m["note"]} for m in reg]
        ctx.stretch(st.dataframe, pd.DataFrame(rows).drop(columns=["name"]), hide_index=True)
        usable = [m["name"] for m in reg if avail[m["name"]] is None]
        label = {m["name"]: m["label"] for m in reg}
        models = st.multiselect("Models", usable, [usable[0]] if usable else [], format_func=lambda n: label[n])
        withheld = st.toggle("Also ask with the image withheld (language-prior control)", False)
        prev = [j for j in store.list_jobs("evaluation") if j["config"]["dataset"] == key and j["status"] in ("completed", "partial")]
        reuse = st.selectbox("Use the same tasks as an earlier evaluation (to add a model to a comparison)", [None] + [j["id"] for j in prev],
                             format_func=lambda i: "no: draw a new sample" if i is None else f"{i} · {next(j['title'] for j in prev if j['id'] == i)}")
        by = {m["name"]: m for m in reg}
        real = [m for m in models if not by[m].get("simulated")]
        cost = sum((E.cost_estimate(by[m], int(size), withheld) or 0.0) for m in real)
        confirm = False
        if real:
            st.warning(f"Real requests: {', '.join(label[m] for m in real)}. Estimated cost for hosted models about **${cost:.2f}** (from token counts "
                       "measured in the held-out run; an estimate). One extra request per model checks the provider first.")
            confirm = st.checkbox("I understand that requests will be sent and may cost money")
        if any(by[m].get("simulated") for m in models):
            st.info("Simulated models read the answer key: they test the pipeline and are labelled SIMULATED in every result. They are not model results.")
        if st.button("Create job and start", type="primary", disabled=not models):
            try:
                job = E.create_job({"dataset": key, "split": split, "size": int(size), "seed": int(seed), "models": models, "image_withheld": withheld,
                                    "reuse_sample_of": reuse, "confirm_requests": confirm})
                store.start(job["id"])
                st.session_state["eval_job"] = job["id"]
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    with right:
        st.subheader("2. Jobs")
        jobs = store.list_jobs("evaluation")
        if not jobs:
            st.info("No evaluation job yet.")
            return
        ctx.stretch(st.dataframe, _job_table(jobs), hide_index=True, height=min(260, 38 + 35 * len(jobs)))
        ids = [j["id"] for j in jobs]
        sel = st.selectbox("Job", ids, index=ids.index(st.session_state["eval_job"]) if st.session_state.get("eval_job") in ids else 0,
                           format_func=lambda i: f"{i} · {next(j['title'] for j in jobs if j['id'] == i)}")
        st.session_state["eval_job"] = sel
    _eval_detail(ctx, sel)


@st.fragment(run_every=2.0)
def _eval_detail(ctx, job_id):
    job = store.refresh(store.load(job_id))
    st.divider()
    st.subheader(f"3. {job['title']}  ·  `{job['id']}`")
    _progress(job)
    _controls(ctx, job)
    if job.get("error"):
        st.error(job["error"])
    r = job.get("result")
    if r:
        s = r["sample"]
        st.markdown(f"Sample **{s['size']}** tasks ({s['split']} split, requested {s['requested']}; {s['method']}) · ids sha256 `{s['task_ids_sha256'][:16]}…` · "
                    f"protocol sha256 `{r['protocol_sha256'][:16]}…`")
        rows = []
        for row in r["leaderboard"]:
            run = r["runs"].get(row["run_id"], {})
            rows.append({"run": row["run_id"], "kind": "SIMULATED" if row["simulated"] else "REAL", "image": "withheld" if row["blind"] else "shown",
                         "tasks scored": row["n_scored"], "failed requests": run.get("counts", {}).get("errors"), "overall": ctx.pct(row["overall"]),
                         "recognition": ctx.pct(row["recognition_control"]), "reasoning": ctx.pct(row["reasoning_accuracy"]), "geometric": ctx.pct(row["geometric_reasoning"]),
                         "abstention recall": ctx.pct(row["abstention_recall"]), "false confident": ctx.pct(row["false_confident_rate"])})
        ctx.stretch(st.dataframe, pd.DataFrame(rows), hide_index=True)
        if r.get("all_simulated"):
            st.warning("Every run in this job is SIMULATED (mock provider). These numbers test the pipeline; they are not model results.")
        if r["problems"]:
            st.warning("Problems recorded: " + "; ".join(r["problems"]))
        if st.button("Open these results in the analysis pages", key=f"open-{job_id}"):
            st.session_state["_select_dataset"] = r["dataset_root"]
            st.session_state["_select_results"] = str(store.path(job, "results"))
            st.rerun(scope="app")
    with st.expander("Log"):
        st.code(store.tail_log(job_id, 40) or "(no output yet)", language="text")


# ------------------------------------------------------------------------------------------------ Reliability
def page_reliability(ctx):
    st.title("Reliability")
    st.caption(f"Dataset `{ctx.dataset}` · results `{ctx.results}`. Computed from the stored predictions of the selected results, counted per "
               "question where a question was asked from several camera views.")
    if not ctx.results_on_dataset:
        st.info("The selected results were made on another dataset. Task ids repeat across datasets, so replies are matched to tasks "
                "only for results of this dataset: choose them in the sidebar, or evaluate this dataset on the Evaluate page.")
        return
    preds = {}
    for f in sorted((ctx.results / "predictions").glob("*.jsonl")) if (ctx.results / "predictions").exists() else []:
        rs = [x for x in ctx.rows(f) if x["task_id"] in ctx.task_by_id]
        if rs:
            preds[f.stem] = rs
    if not preds:
        st.info("No predictions for this dataset in the selected results. Run an evaluation (Evaluate page) or choose matching results in the sidebar.")
        return
    sim = {r["run_id"]: r["simulated"] for r in ctx.summary.get("leaderboard", [])}
    st.subheader("When the evidence is not in the image")
    rows = []
    for run, rs in preds.items():
        un = [x for x in rs if ctx.task_by_id[x["task_id"]]["expected_behavior"] == "abstain"]
        if not un:
            continue
        ab = sum(1 for x in un if x.get("abstain"))
        conf = sum(1 for x in un if not x.get("abstain") and x.get("answer") is not None and (x.get("confidence") or 0) >= 0.8)
        rows.append({"run": run, "kind": "SIMULATED" if sim.get(run) else "REAL", "unobservable tasks": len(un), "abstained": ab, "answered anyway": len(un) - ab,
                     "answered with confidence >= 0.8": conf, "abstention recall": ctx.pct(ab / len(un))})
    if rows:
        ctx.stretch(st.dataframe, pd.DataFrame(rows), hide_index=True)
        st.caption("An answer to an unobservable task is a claim about something the image does not show. The validator guarantees these tasks "
                   "are unobservable: the deciding object or region is hidden or absent, confirmed by masks and ray casting.")
    else:
        st.info("The selected results contain no task that expects abstention.")
    st.subheader("Consistency across camera views")
    rows = []
    for run, rs in preds.items():
        groups = defaultdict(list)
        for x in rs:
            t = ctx.task_by_id[x["task_id"]]
            if t["expected_behavior"] == "answer" and t.get("variant", "camera") == "camera":
                groups[t["qgroup_id"]].append(x)
        multi = {g: v for g, v in groups.items() if len(v) > 1}
        if not multi:
            continue
        same_correct = sum(1 for v in multi.values() if len({bool(x.get("correct")) for x in v}) == 1)
        same_answer = sum(1 for v in multi.values() if len({x.get("answer") for x in v}) == 1)
        rows.append({"run": run, "kind": "SIMULATED" if sim.get(run) else "REAL", "questions asked from 2+ views": len(multi), "tasks in them": sum(len(v) for v in multi.values()),
                     "same answer in every view": f"{same_answer} ({ctx.pct(same_answer / len(multi), 0)})", "right or wrong in every view alike": f"{same_correct} ({ctx.pct(same_correct / len(multi), 0)})"})
    if rows:
        ctx.stretch(st.dataframe, pd.DataFrame(rows), hide_index=True)
        st.caption("The scene, and so the correct answer, is the same in every view; only the camera moves. Counts are per question, not per view.")
    else:
        st.info("No question of the selected results was asked from more than one camera view.")
    st.subheader("Sensitivity to the order of the options")
    perm = _load(REPO / "experiments/phase6_order_and_review/permutation/results/permutation_results.json")
    audit = _load(REPO / "experiments/phase6_order_and_review/option_order_audit/option_order_audit.json")
    if perm:
        st.markdown("The balanced permutation experiment has results: see the **Answer Order & Integrity** page.")
    else:
        st.markdown("The balanced permutation experiment (188 development tasks, every rotation of the options, with and without the image, "
                    "4,458 requests) is designed and prepared on Kaggle and **has not been run**. Until it is, the only measurements are observational:")
    if audit:
        rows = []
        for run, beh in audit["held_out_replies"].items():
            e = (beh["by_class"].get("shuffled") or {}).get("wrong_answers_option_1")
            if e and e["n"] >= 5:
                rows.append({"replies (v3 held-out)": run, "wrong answers on option 1": f"{e['k']} of {e['n']}", "expected": ctx.pct(e["expected_if_position_blind"], 0),
                             "excess (points)": f"{e['excess_points']:+.1f} [{e['ci95_points'][0]:+.1f}, {e['ci95_points'][1]:+.1f}]"})
        ctx.stretch(st.dataframe, pd.DataFrame(rows), hide_index=True)
        st.caption("Where options are shuffled, a wrong answer that ignores position lands on option 1 with probability 1/(k-1). Observational: each task was asked in one order.")
    if "Failure Analysis" in ctx.pages:
        st.page_link(ctx.pages["Failure Analysis"], label="Common failure patterns: Failure Analysis")


# ------------------------------------------------------------------------------------------------ Export
def page_export(ctx):
    st.title("Export")
    st.caption("Archives include a README and a SHA256SUMS file; each is re-read and checked before it is offered for download. "
               "Credentials and lock files are never included.")
    a, b = st.columns(2)
    with a:
        st.subheader("Dataset")
        ds = [d for d in E.known_datasets() if not d.get("frozen")]
        if not ds:
            st.info("No exportable dataset yet.")
        else:
            key = st.selectbox("Dataset to export", [d["key"] for d in ds], format_func=lambda k: next(d["label"] for d in ds if d["key"] == k))
            d = next(x for x in ds if x["key"] == key)
            if st.button("Build archive", key="exp-ds", type="primary"):
                info = X.export_dataset(Path(d["root"]), key)
                st.session_state["export_ds"] = (info, X.verify_zip(Path(info["path"])))
            if st.session_state.get("export_ds"):
                info, ver = st.session_state["export_ds"]
                (st.success if ver["ok"] else st.error)(f"{info['files']} files, {info['bytes'] / 1e6:.1f} MB; {ver['tasks']} tasks; checksums "
                                                        + ("verified" if ver["ok"] else "FAILED: " + "; ".join(ver["problems"])))
                if ver["ok"]:
                    with open(info["path"], "rb") as fh:
                        st.download_button("Download dataset (.zip)", fh, file_name=Path(info["path"]).name, mime="application/zip")
        st.caption("The frozen v3 benchmark is not exported from here: it is versioned by its own hash and distributed through its build.")
    with b:
        st.subheader("Evaluation")
        evs = [j for j in store.list_jobs("evaluation") if j["status"] in ("completed", "partial")]
        if not evs:
            st.info("No finished evaluation job yet.")
        else:
            jid = st.selectbox("Evaluation to export", [j["id"] for j in evs], format_func=lambda i: f"{i} · {next(j['title'] for j in evs if j['id'] == i)}")
            job = next(j for j in evs if j["id"] == jid)
            if st.button("Build archive", key="exp-ev", type="primary"):
                info = X.export_evaluation(store.path(job, "results"), jid)
                st.session_state["export_ev"] = (info, X.verify_zip(Path(info["path"])))
            if st.session_state.get("export_ev"):
                info, ver = st.session_state["export_ev"]
                (st.success if ver["ok"] else st.error)(f"{info['files']} files, {info['bytes'] / 1e6:.1f} MB; checksums " + ("verified" if ver["ok"] else "FAILED"))
                if ver["ok"]:
                    with open(info["path"], "rb") as fh:
                        st.download_button("Download evaluation (.zip)", fh, file_name=Path(info["path"]).name, mime="application/zip")


# ------------------------------------------------------------------------------------------------ rejection explainer
def rejection_explainer(ctx, rejected: List[Dict[str, Any]]):
    st.subheader("Why was this candidate rejected?")
    st.caption("The simulator knows every answer exactly. A question is kept only if that answer can also be recovered from the picture a "
               "model is shown; here is the evidence for one rejection, with the objects it concerns outlined.")
    if not rejected:
        st.info("No rejected candidate in this dataset.")
        return
    reasons = sorted({r for x in rejected for r in x["rejection_reasons"]}, key=lambda r: -sum(r in x["rejection_reasons"] for x in rejected))
    reason = st.selectbox("Reason", reasons, format_func=lambda r: f"{r.replace('_', ' ')} ({sum(r in x['rejection_reasons'] for x in rejected)})")
    pool = [x for x in rejected if reason in x["rejection_reasons"] and x.get("question")]
    if not pool:
        st.info("Rejections for this reason happened before a question was written (for example, no valid object set).")
        return
    i = st.number_input("Example", 1, len(pool), 1) - 1
    rec = pool[int(i)]
    base = rec["scene_id"].split("_")[0]
    cand = next((t for t in ctx.rows(ctx.dataset / "questions" / "by_scene" / f"{base}.jsonl") if t["task_id"] == rec["source_id"]), None)
    left, right = st.columns([1.4, 1])
    with left:
        img = ctx.highlight_candidate(cand) if cand else None
        if img is not None:
            ctx.stretch(st.image, img, caption="the image a model would be shown, with the named objects outlined")
    with right:
        st.markdown(f"**{rec['question']}**")
        if cand:
            st.caption("Options: " + " · ".join(cand.get("options") or []))
        st.markdown(f"Simulator answer: **{rec.get('reference_answer')}** (never shown to a model)")
        st.markdown(f"Rejected at **{rec['rejection_stage']}** · template `{rec['template']}` · {rec['difficulty']}")
        for r in rec["rejection_reasons"]:
            st.markdown(f"- **{r.replace('_', ' ')}**: {REASONS.get(r, 'see the failed checks below')}")
        if rec.get("rejection_detail"):
            st.caption(f"Detail: {rec['rejection_detail']}")
        if rec.get("failed_checks"):
            ctx.stretch(st.dataframe, pd.DataFrame([{"check": c["name"], "detail": str(c.get("detail"))[:120]} for c in rec["failed_checks"]]), hide_index=True)
        if cand and cand.get("evidence", {}).get("objects"):
            ctx.stretch(st.dataframe, pd.DataFrame([{"object": k_, "class": v["class"], "visible": f"{v['visibility']:.0%}", "pixels": v["pixels_visible"]}
                                                    for k_, v in cand["evidence"]["objects"].items()]), hide_index=True)
