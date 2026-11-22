"""VisiProbe Task Factory: configurable, persistent, resumable generation and evaluation jobs.

    genconfig    the settings a user can choose, mapped onto the dataset configuration
    store        job records, workspace layout, locks, start / cancel / resume
    worker       the process that runs one job
    generation   generate -> assemble -> revalidate -> fault injection -> integrity checks
    evaluation   model registry, sample, frozen protocol, run, metrics
    export       downloadable archives with checksums
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml

from . import genconfig, store


def create_generation_job(form: Dict[str, Any]) -> Dict[str, Any]:
    """Validate the form, write the job and its dataset configuration. Does not start anything."""
    cleaned, problems = genconfig.validate_form(form)
    if problems:
        raise ValueError("; ".join(problems))
    jid = store.new_job_id("gen")
    rel_root, rel_cfg = f"datasets/{jid}", f"jobs/{jid}/config.yaml"
    cfg = genconfig.build_config(cleaned, rel_root)        # the root is relative to the workspace; the worker resolves it
    jd = store.job_dir(jid)
    jd.mkdir(parents=True, exist_ok=False)
    (jd / "config.yaml").write_text("# Written by the VisiProbe Task Factory. dataset.root is relative to the workspace. Rebuild with:\n"
                                    f"#   visiprobe generate --config <workspace>/{rel_cfg} --root <workspace>/{rel_root}\n"
                                    + yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    job = {"id": jid, "kind": "generation", "title": cleaned["name"], "created_at": store._now(), "status": "created", "config": cleaned,
           "plan": genconfig.describe(cfg), "paths": {"config": rel_cfg, "dataset": rel_root},
           "progress": {"stage": None, "done": 0, "total": cleaned["scenes"], "message": "not started"}, "sessions": [], "result": None, "error": None}
    return store.save(job)


def dataset_of(job: Dict[str, Any]) -> Path:
    return store.path(job, "dataset")
