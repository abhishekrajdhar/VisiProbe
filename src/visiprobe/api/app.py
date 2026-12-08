"""VisiProbe JSON API: the web frontend's only way into the backend.

    visiprobe web                 # http://127.0.0.1:8787 (API + the built frontend in web/dist)
    python -m visiprobe.api

Read-only over stored datasets, results and reports; the only writes go through the existing Task Factory (new jobs in
the workspace, exports in workspace/exports). No credential is ever returned: model availability says only whether a
key or a GPU is present. Bind to localhost: like the Streamlit dashboard, it has no login of its own.
"""
from __future__ import annotations

import base64
import io
import json
import math
import os
from pathlib import Path
from typing import Any, Dict

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import data as D
from .. import catalog

REPO = catalog.REPO
WEB_DIST = REPO / "web" / "dist"


def _finite(x: Any) -> Any:
    """JSON has no Infinity or NaN: stored reports sometimes hold them (an unbounded odds-ratio interval, for example).
    They are sent as the strings "Infinity", "-Infinity" and "NaN", which keeps their meaning; nothing is replaced by a number."""
    if isinstance(x, float) and not math.isfinite(x):
        return "NaN" if math.isnan(x) else ("Infinity" if x > 0 else "-Infinity")
    if isinstance(x, dict):
        return {k: _finite(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_finite(v) for v in x]
    return x


class SafeJSON(JSONResponse):
    def render(self, content: Any) -> bytes:
        try:
            return json.dumps(content, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        except ValueError:                     # only then walk the payload
            return json.dumps(_finite(content), ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def ok(payload: Any, status: int = 200) -> JSONResponse:
    return SafeJSON(payload, status_code=status)


def err(message: str, status: int = 400, **extra) -> JSONResponse:
    return JSONResponse({"error": message, **extra}, status_code=status)


def _q(request: Request) -> Dict[str, str]:
    return dict(request.query_params)


def _int(request: Request, name: str, default: int, hi: int = 10_000) -> int:
    try:
        return max(0, min(hi, int(request.query_params.get(name, default))))
    except ValueError:
        return default


def guarded(fn):
    """Uniform errors: unknown things are 404, invalid input 400, never a stack trace with paths."""
    async def wrapper(request: Request):
        try:
            return await fn(request)
        except D.NotFound as exc:
            return err(f"not found: {exc}", 404)
        except ValueError as exc:
            return err(str(exc), 400)
        except PermissionError as exc:
            return err(str(exc), 409)
        except FileNotFoundError as exc:
            return err(f"not found: {Path(str(exc)).name}", 404)
    return wrapper


# ------------------------------------------------------------------------------------------------ overview
@guarded
async def health(request: Request):
    return ok({"ok": True, **D.environment()})


@guarded
async def overview(request: Request):
    """Home page numbers, all read from stored files: the frozen benchmark, the real held-out results, job counts."""
    from ..factory import store

    def collect():
        v3 = catalog.dataset("v3")
        bench = None
        if v3:
            root = catalog._abs(v3["key"])
            card, vr, st = D.read_json(root / "dataset_card.json"), D.read_json(root / "validation_report.json"), D.read_json(root / "validator_selftest.json")
            if card and vr:
                bench = {"base_scenes": card["base_scenes"], "images": card["images"], "tasks": card["tasks"], "seed": card["base_seed"],
                         "candidates": vr["questions"]["candidates_generated"], "passed": vr["questions"]["passed_validation"],
                         "rejected": vr["questions"]["rejected"], "validation_success_rate": vr["questions"]["validation_success_rate"],
                         "by_category": card.get("categories"),
                         "faults_injected": sum(f["injected"] for f in st["faults"].values()) if st else None,
                         "faults_detected": sum(f["detected"] for f in st["faults"].values()) if st else None,
                         "blind_prior": vr.get("language_prior_audit", {}).get("held_out_prior_accuracy_overall"),
                         "chance": vr.get("language_prior_audit", {}).get("chance_accuracy_overall")}
        real = []
        for rid in ("results_real", "frontier_family", "open_weight"):
            r = catalog.results_folder(rid)
            if not r:
                continue
            s = D.read_json(catalog._abs(r["key"]) / "metrics" / "summary.json", {}) or {}
            for row in s.get("leaderboard", []):
                if not row.get("simulated"):
                    real.append({"results_id": rid, **row})
        jobs = store.list_jobs()
        return {"benchmark": bench, "real_results": real, "datasets": D.dataset_list(), "results": D.results_list(),
                "jobs": {"total": len(jobs), "running": sum(j["status"] in ("running", "queued", "cancelling") for j in jobs),
                         "recent": [_job_brief(j) for j in jobs[:6]]}}
    return ok(await run_in_threadpool(collect))


# ------------------------------------------------------------------------------------------------ datasets
@guarded
async def datasets(request: Request):
    return ok(await run_in_threadpool(D.dataset_list))


@guarded
async def dataset(request: Request):
    return ok(await run_in_threadpool(D.dataset_summary, request.path_params["dataset_id"]))


@guarded
async def tasks(request: Request):
    return ok(await run_in_threadpool(D.task_list, request.path_params["dataset_id"], _q(request), _int(request, "offset", 0, 10**6),
                                      _int(request, "limit", 60, 500)))


@guarded
async def task(request: Request):
    return ok(await run_in_threadpool(D.task_detail, request.path_params["dataset_id"], request.path_params["task_id"]))


@guarded
async def rejected(request: Request):
    return ok(await run_in_threadpool(D.rejected_list, request.path_params["dataset_id"], _q(request), _int(request, "offset", 0, 10**6),
                                      _int(request, "limit", 40, 500)))


@guarded
async def rejected_one(request: Request):
    return ok(await run_in_threadpool(D.rejected_detail, request.path_params["dataset_id"], request.path_params["source_id"]))


@guarded
async def scenes(request: Request):
    return ok(await run_in_threadpool(D.scene_list, request.path_params["dataset_id"]))


@guarded
async def scene(request: Request):
    return ok(await run_in_threadpool(D.scene_detail, request.path_params["dataset_id"], request.path_params["scene_id"]))


@guarded
async def image(request: Request):
    p = await run_in_threadpool(D.safe_image, request.query_params.get("path", ""))
    return FileResponse(p, headers={"Cache-Control": "public, max-age=3600"})


@guarded
async def render(request: Request):
    png = await run_in_threadpool(D.colorized, request.query_params.get("path", ""), request.query_params.get("kind", ""))
    return Response(png, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})


# ------------------------------------------------------------------------------------------------ results and reports
@guarded
async def results(request: Request):
    return ok(await run_in_threadpool(D.results_list))


@guarded
async def results_one(request: Request):
    return ok(await run_in_threadpool(D.results_summary, request.path_params["results_id"]))


@guarded
async def predictions(request: Request):
    return ok(await run_in_threadpool(D.predictions, request.path_params["results_id"], request.path_params["run"], _q(request),
                                      _int(request, "offset", 0, 10**6), _int(request, "limit", 100, 1000)))


@guarded
async def replies(request: Request):
    ds = request.query_params.get("dataset", "")
    return ok(await run_in_threadpool(D.replies_for_task, request.path_params["results_id"], ds, request.path_params["task_id"]))


@guarded
async def failures(request: Request):
    return ok(await run_in_threadpool(D.failures, request.path_params["results_id"]))


@guarded
async def reliability(request: Request):
    return ok(await run_in_threadpool(D.reliability, request.query_params.get("dataset", ""), request.query_params.get("results", "")))


@guarded
async def report(request: Request):
    return ok(await run_in_threadpool(D.report, request.path_params["name"]))


@guarded
async def documents(request: Request):
    return ok(await run_in_threadpool(D.document_list))


@guarded
async def document(request: Request):
    return ok(await run_in_threadpool(D.document, request.path_params["doc_id"]))


@guarded
async def protocols(request: Request):
    return ok(await run_in_threadpool(D.protocols))


# ------------------------------------------------------------------------------------------------ models and jobs
def _job_brief(j: Dict[str, Any]) -> Dict[str, Any]:
    from ..factory import store
    return {k: j.get(k) for k in ("id", "kind", "title", "status", "created_at", "updated_at", "progress", "error", "config", "result", "sessions")} | {
        "precomputed": store.is_precomputed(j), "paths": {k: D.rel(store.path(j, k)) for k in (j.get("paths") or {})}}


@guarded
async def models(request: Request):
    from ..factory import evaluation as E

    def collect():
        n = _int(request, "tasks", 20, 2000)
        withheld = request.query_params.get("image_withheld") == "true"
        out = []
        for m in E.registry():
            why = E.availability(m)
            out.append({"name": m["name"], "label": m.get("label", m["name"]), "provider": m["provider"], "model": m.get("model"),
                        "simulated": bool(m.get("simulated")), "available": why is None, "why_not": why, "note": m.get("note"),
                        "estimated_cost_usd": E.cost_estimate(m, n, withheld)})
        return out
    return ok(await run_in_threadpool(collect))


@guarded
async def factory_options(request: Request):
    from ..factory import genconfig as G
    return ok({"families": G.FAMILIES, "difficulties": G.DIFFICULTIES, "defaults": G.DEFAULT_FORM, "limits": G.LIMITS})


@guarded
async def factory_plan(request: Request):
    from ..factory import genconfig as G
    cleaned, problems = G.validate_form(await request.json())
    if problems:
        return ok({"ok": False, "problems": problems})
    return ok({"ok": True, "form": cleaned, "plan": G.describe(G.build_config(cleaned, "workspace/datasets/preview"))})


@guarded
async def eval_datasets(request: Request):
    from ..factory import evaluation as E
    return ok([{k: v for k, v in d.items() if k not in ("root", "config")} for d in await run_in_threadpool(E.known_datasets)])


@guarded
async def jobs(request: Request):
    from ..factory import store
    kind = request.query_params.get("kind") or None
    return ok([_job_brief(store.refresh(j)) for j in await run_in_threadpool(store.list_jobs, kind)])


@guarded
async def job(request: Request):
    from ..factory import store
    jid = request.path_params["job_id"]
    store.check_id(jid)
    j = await run_in_threadpool(lambda: store.refresh(store.load(jid)))
    return ok({**_job_brief(j), "log": store.tail_log(jid, _int(request, "log_lines", 60, 400))})


@guarded
async def create_generation(request: Request):
    from .. import factory
    from ..factory import store
    form = await request.json()
    job = await run_in_threadpool(factory.create_generation_job, form)
    if form.get("start", True):
        job = await run_in_threadpool(store.start, job["id"])
    return ok(_job_brief(job), 201)


@guarded
async def create_evaluation(request: Request):
    from ..factory import evaluation as E
    from ..factory import store
    form = await request.json()
    job = await run_in_threadpool(E.create_job, form)          # refuses real models without confirm_requests
    if form.get("start", True):
        job = await run_in_threadpool(store.start, job["id"])
    return ok(_job_brief(job), 201)


@guarded
async def cancel_job(request: Request):
    from ..factory import store
    jid = request.path_params["job_id"]
    store.check_id(jid)
    return ok(_job_brief(await run_in_threadpool(store.cancel, jid)))


@guarded
async def resume_job(request: Request):
    from ..factory import store
    jid = request.path_params["job_id"]
    store.check_id(jid)
    return ok(_job_brief(await run_in_threadpool(store.start, jid)))


# ------------------------------------------------------------------------------------------------ export
@guarded
async def export(request: Request):
    from ..factory import export as X
    kind, key = request.path_params["kind"], request.path_params["key"]

    def build():
        if kind == "dataset":
            if key == "v3":
                raise ValueError("the frozen v3 benchmark is distributed through its own build, not exported here")
            root = catalog.dataset_root(key)
            if root is None:
                raise D.NotFound(key)
            info = X.export_dataset(root, key)
        elif kind == "results":
            r = catalog.results_folder(key)
            if r is None:
                raise D.NotFound(key)
            info = X.export_evaluation(catalog._abs(r["key"]), key)
        else:
            raise D.NotFound(kind)
        verified = X.verify_zip(Path(info["path"]))
        return {**{k: v for k, v in info.items() if k != "path"}, "file": Path(info["path"]).name, "verified": verified}
    return ok(await run_in_threadpool(build))


@guarded
async def download(request: Request):
    from ..factory import store
    name = request.path_params["name"]
    p = (store.workspace() / "exports" / name).resolve()
    if p.parent != (store.workspace() / "exports").resolve() or p.suffix != ".zip" or not p.is_file():
        raise D.NotFound(name)
    return FileResponse(p, filename=name, media_type="application/zip")


# ------------------------------------------------------------------------------------------------ scene lab (live)
@guarded
async def scene_lab(request: Request):
    """Build one scene live from a seed (generator, physics check, render, ground truth, validation): about 8 s, in memory."""
    body = await request.json()
    seed, difficulty = int(body.get("seed", 4242)), str(body.get("difficulty", "medium"))
    if difficulty not in ("easy", "medium", "hard") or not 0 <= seed <= 10**9:
        raise ValueError("seed 0..1e9 and difficulty easy|medium|hard")

    def build():
        import numpy as np
        from PIL import Image
        from ..config import load_config
        from ..pipeline import build_base_scene
        from ..render import overlay

        def png(arr) -> str:
            buf = io.BytesIO()
            Image.fromarray(np.asarray(arr)).save(buf, format="PNG", optimize=True)
            return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        man = build_base_scene(seed % 10000, load_config(None), persist=False, seed=seed, difficulty=difficulty)
        if man["status"] != "ok":
            return {"ok": False, "status": man["status"], "rejected_attempts": man.get("rejected_attempts")}
        views = []
        for c in man["contexts"]:
            rend = man["renders"][c.scene.scene_id]
            a = c.ann
            mine = [t for t in man["tasks"] if t["scene_id"] == c.scene.scene_id]
            views.append({"scene_id": a["scene_id"], "view": a["view"], "variant": a["variant"], "camera": a["camera"], "room": a["room"],
                          "objects": a["objects"], "relations": a.get("relations"), "width": a["image"]["width"], "height": a["image"]["height"],
                          "image": png(rend.labelled), "mask": png(overlay.colorize_mask(rend.mask)), "depth": png(overlay.colorize_depth(rend.depth)),
                          "tasks": [{k: t.get(k) for k in ("template", "category", "question", "options", "reference_answer", "validation_status",
                                                            "rejection_reasons", "rejection_stage", "evidence_condition", "verification_method")}
                                    for t in mine]})
        return {"ok": True, "seed": seed, "difficulty": difficulty, "physics_backend": man.get("physics_backend"), "views": views,
                "note": "built live in memory; nothing is written to any dataset"}
    return ok(await run_in_threadpool(build))


# ------------------------------------------------------------------------------------------------ app
API = [
    Route("/api/health", health), Route("/api/overview", overview),
    Route("/api/datasets", datasets), Route("/api/datasets/{dataset_id}", dataset),
    Route("/api/datasets/{dataset_id}/tasks", tasks), Route("/api/datasets/{dataset_id}/tasks/{task_id}", task),
    Route("/api/datasets/{dataset_id}/rejected", rejected), Route("/api/datasets/{dataset_id}/rejected/{source_id}", rejected_one),
    Route("/api/datasets/{dataset_id}/scenes", scenes), Route("/api/datasets/{dataset_id}/scenes/{scene_id}", scene),
    Route("/api/image", image), Route("/api/render", render),
    Route("/api/results", results), Route("/api/results/{results_id}", results_one),
    Route("/api/results/{results_id}/predictions/{run}", predictions), Route("/api/results/{results_id}/replies/{task_id}", replies),
    Route("/api/results/{results_id}/failures", failures), Route("/api/reliability", reliability),
    Route("/api/reports/{name}", report), Route("/api/protocols", protocols),
    Route("/api/documents", documents), Route("/api/documents/{doc_id}", document),
    Route("/api/models", models), Route("/api/factory/options", factory_options), Route("/api/factory/plan", factory_plan, methods=["POST"]),
    Route("/api/eval-datasets", eval_datasets),
    Route("/api/jobs/generation", create_generation, methods=["POST"]), Route("/api/jobs/evaluation", create_evaluation, methods=["POST"]),
    Route("/api/jobs", jobs), Route("/api/jobs/{job_id}", job),
    Route("/api/jobs/{job_id}/cancel", cancel_job, methods=["POST"]), Route("/api/jobs/{job_id}/resume", resume_job, methods=["POST"]),
    Route("/api/export/{kind}/{key}", export, methods=["POST"]), Route("/api/exports/{name}", download),
    Route("/api/scene-lab", scene_lab, methods=["POST"]),
]


class SPAStatic(StaticFiles):
    """The built frontend; unknown non-API paths fall back to index.html (client-side routes)."""
    async def get_response(self, path: str, scope):
        try:
            resp = await super().get_response(path, scope)
        except Exception:
            resp = None
        if resp is None or resp.status_code == 404:
            resp = await super().get_response("index.html", scope)
            path = "index.html"
        if path in ("", ".", "index.html") or path.endswith("/index.html"):
            resp.headers["Cache-Control"] = "no-cache"      # the page names hashed assets: always fetch it fresh after a rebuild
        return resp


async def api_not_found(request: Request):
    return err(f"no such endpoint: {request.url.path}", 404)


def create_app() -> Starlette:
    os.chdir(REPO)                       # relative paths in records and configs are repository-relative
    routes = list(API) + [Route("/api/{rest:path}", api_not_found, methods=["GET", "POST"])]
    if (WEB_DIST / "index.html").exists():
        routes.append(Mount("/", app=SPAStatic(directory=str(WEB_DIST), html=True), name="web"))
    return Starlette(routes=routes)


def main(host: str = "127.0.0.1", port: int = 8787) -> None:
    import uvicorn
    uvicorn.run(create_app(), host=host, port=port, log_level="info")


if os.environ.get("VERCEL"):
    if not os.environ.get("VISIPROBE_WORKSPACE"):
        os.environ["VISIPROBE_WORKSPACE"] = "/tmp/visiprobe_workspace"
    app = create_app()
