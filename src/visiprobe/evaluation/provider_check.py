"""One-request smoke test per provider, run before any evaluation.

For each model of an eval config this verifies, against the live service:

  credentials         the key is present (never printed, never stored)
  model identifier    the provider's own model registry knows the configured id (no generation, no cost)
  image transmission  ONE real request about a generated probe image whose answer cannot be known without
                      reading it (two coloured rectangles carry random tags; the question asks which tag is on
                      the red one). A correct, parseable reply proves the image arrived intact and was read.
  response parsing    the reply goes through the same parser and scorer as the benchmark
  caching             the same request is issued again and must be served from the cache with zero API calls
  failure logging     one request with a deliberately invalid model id; the API's rejection must end up in
                      logs/api_failures.jsonl and in the run record as a failure, not as a wrong answer

That is one billed request per model (plus one rejected, unbilled request). Results are written to
`<results_root>/provider_checks.json`; `visiprobe evaluate` refuses to query a real provider that has no passing
check for exactly the same model, parameters and prompt.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image, ImageDraw

from ..pipeline import read_jsonl, write_json
from ..render.overlay import get_font
from .prompts import prompt_fingerprint
from .providers import ModelSpec, get_provider
from .runner import run_id_for, run_model

LETTERS = "ABCDEFGHJKLMNPRSTUVWXYZ"


def spec_fingerprint(spec: ModelSpec) -> str:
    """Identity of what was checked: a check is only valid for the same provider, model, parameters and prompt."""
    blob = json.dumps([spec.provider, spec.model, spec.params, spec.base_url, prompt_fingerprint()], sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def make_probe(out_dir: Path, seed: str) -> Dict[str, Any]:
    """A tiny dataset of one task about an image that exists nowhere else."""
    rng = np.random.default_rng(int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16))
    tags = []
    while len(tags) < 4:
        tag = f"{LETTERS[int(rng.integers(len(LETTERS)))]}{int(rng.integers(10, 100))}"
        if tag not in tags:
            tags.append(tag)
    red_left = bool(rng.integers(2))
    img = Image.new("RGB", (640, 480), (150, 152, 150))
    draw = ImageDraw.Draw(img)
    font = get_font(22)
    boxes = [((90, 170, 270, 330), tags[0]), ((370, 170, 550, 330), tags[1])]
    colours = [(200, 40, 35), (40, 80, 200)] if red_left else [(40, 80, 200), (200, 40, 35)]
    for (box, tag), colour in zip(boxes, colours):
        draw.rectangle(box, fill=colour, outline=(20, 20, 20), width=3)
        cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
        draw.rounded_rectangle([cx - 34, cy - 18, cx + 34, cy + 18], radius=5, fill=(255, 255, 255), outline=(0, 0, 0))
        left, top, right, bottom = draw.textbbox((0, 0), tag, font=font)
        draw.text((cx - (right - left) / 2 - left, cy - (bottom - top) / 2 - top), tag, fill=(0, 0, 0), font=font)
    (out_dir / "images").mkdir(parents=True, exist_ok=True)
    img.save(out_dir / "images" / "probe.png")
    answer = tags[0] if red_left else tags[1]
    options = [str(v) for v in rng.permutation(tags)]
    return {"task_id": "probe_0001", "source_id": "probe_0001", "scene_id": "probe", "base_scene_id": "probe", "view": "v0",
            "variant": "camera", "image_path": "images/probe.png", "category": "recognition_control", "template": "object_color",
            "difficulty": "easy", "question": "Which tag is on the red rectangle?", "options": options, "answer_type": "choice",
            "reference_answer": answer, "acceptable_answers": [answer], "evidence_condition": "fully_observable",
            "expected_behavior": "answer", "qgroup_id": "probe", "split": "probe",
            "evidence": {"min_visibility": 1.0, "scene_object_count": 2}}


def check_one(spec: ModelSpec, eval_cfg: Dict[str, Any]) -> Dict[str, Any]:
    results_root = Path(eval_cfg["results_root"])
    work = results_root / "provider_check" / run_id_for(spec, False)
    cfg = dict(eval_cfg)
    cfg["results_root"] = str(work)
    provider = get_provider(spec)
    out: Dict[str, Any] = {"run": spec.name, "provider": spec.provider, "model": spec.model, "params": spec.params,
                           "simulated": provider.simulated, "fingerprint": spec_fingerprint(spec),
                           "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "steps": {}, "passed": False}
    steps = out["steps"]
    reason = provider.available()
    steps["credentials"] = {"ok": reason is None, "detail": reason or "present"}
    if reason:
        return out
    steps["model_identifier"] = provider.check_model()
    if not steps["model_identifier"]["ok"]:
        return out

    task = make_probe(work / "dataset", f"{spec.name}:{time.strftime('%Y-%m-%d')}")
    quiet = lambda *_: None  # noqa: E731
    first = run_model(spec, [task], work / "dataset", cfg, progress=quiet)
    pred = (read_jsonl(work / "predictions" / f"{first['run_id']}.jsonl") or [{}])[0]
    raw_path = work / "raw_responses" / first["run_id"] / "probe_0001.json"
    raw = json.loads(raw_path.read_text(encoding="utf-8")) if raw_path.exists() else {}
    steps["request"] = {"ok": raw.get("status") == "ok", "api_status": raw.get("status"), "error": raw.get("error"),
                        "model_version_reported": raw.get("model_version"), "usage": raw.get("usage"),
                        "latency_s": raw.get("latency_s"), "attempts": raw.get("attempts"),
                        "finish_reason": raw.get("finish_reason")}
    steps["response_parsing"] = {"ok": pred.get("parse_status") == "ok" and pred.get("outcome") in ("correct_answer", "wrong_answer"),
                                 "parse_status": pred.get("parse_status"), "answer": pred.get("answer"),
                                 "confidence": pred.get("confidence"), "abstain": pred.get("abstain"),
                                 "raw_response": (raw.get("response_text") or "")[:600]}
    steps["image_transmission"] = {"ok": bool(pred.get("correct")), "expected": task["reference_answer"], "got": pred.get("answer"),
                                   "detail": "the answer depends on reading tags and colours in the probe image"}
    second = run_model(spec, [task], work / "dataset", cfg, progress=quiet)
    steps["caching"] = {"ok": second.get("counts") == {"cached": 1, "called": 0, "errors": 0}, "counts": second.get("counts")}

    if provider.simulated:
        steps["failure_logging"] = {"ok": True, "detail": "not applicable to the simulated provider"}
    else:
        bad = ModelSpec(name=spec.name + "__invalid_model_probe", provider=spec.provider, model="visiprobe-nonexistent-model-000",
                        params=spec.params, rpm=spec.rpm, concurrency=1, api_key_env=spec.api_key_env, base_url=spec.base_url)
        fcfg = dict(cfg)
        fcfg["retry"] = {"max_attempts": 2, "base_delay": 0.5, "max_delay": 1.0}
        failed = run_model(bad, [task], work / "dataset", fcfg, progress=quiet)
        log = work / "logs" / "api_failures.jsonl"
        logged = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
        fpred = (read_jsonl(work / "predictions" / f"{failed['run_id']}.jsonl") or [{}])[0]
        steps["failure_logging"] = {"ok": failed.get("status") == "failed" and bool(logged) and fpred.get("outcome") == "no_response",
                                    "run_status": failed.get("status"), "logged_errors": len(logged),
                                    "last_error": (logged[-1]["error"][:200] if logged else None),
                                    "prediction_outcome": fpred.get("outcome")}
    out["passed"] = all(s.get("ok") for s in steps.values())
    return out


def check_providers(specs: List[ModelSpec], eval_cfg: Dict[str, Any]) -> Dict[str, Any]:
    path = Path(eval_cfg["results_root"]) / "provider_checks.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"checks": {}}
    for spec in specs:
        existing["checks"][spec.name] = check_one(spec, eval_cfg)
    existing["prompt_fingerprint"] = prompt_fingerprint()
    write_json(path, existing)
    return existing


def has_passing_check(spec: ModelSpec, results_root: Path) -> Optional[str]:
    """None when `spec` may be evaluated, otherwise the reason it may not."""
    path = Path(results_root) / "provider_checks.json"
    if not path.exists():
        return "no provider check has been run (visiprobe check-providers)"
    rec = json.loads(path.read_text(encoding="utf-8")).get("checks", {}).get(spec.name)
    if not rec:
        return f"no provider check recorded for '{spec.name}'"
    if not rec.get("passed"):
        failed = [k for k, v in rec.get("steps", {}).items() if not v.get("ok")]
        return f"the provider check for '{spec.name}' failed at: {', '.join(failed) or 'unknown step'}"
    if rec.get("fingerprint") != spec_fingerprint(spec):
        return f"model, parameters or prompt changed since '{spec.name}' was checked; run check-providers again"
    return None
