"""Cells of the Kaggle notebook for the image-resolution and crop ablation (Phase 5): development tasks only.

Reuses the setup, hardware and install cells of the open-weight notebook unchanged, so the source, the verified v3
dataset, the T4 requirement and the Hugging Face token are handled exactly as in Phase 4. Written by
`scripts/make_ablation_notebook.py`; `--dry-run` executes the same cells without Jupyter and without a GPU.
"""
import notebook_openweight as ow

INTRO = """# VisiProbe: image-resolution and crop ablation

**Development tasks only. Exploratory. Not a benchmark score and not a frozen protocol.**

90 development tasks (30 recognition, 40 geometric, 20 unobservable), each asked under five conditions: the full image as
in the frozen protocols, the full image with more encoder pixels, an oracle crop of the named objects, the full image
plus that crop, and (yes/no tasks only) the full image with the two options listed in reverse order.

Before running:
1. *Settings > Accelerator*: **GPU T4 x2** (one is used). Any other GPU stops the run.
2. *Add-ons > Secrets*: `HF_TOKEN`, attached to this notebook, from an account that accepted the Gemma licence.
3. Start it with **Save & Run All** in the editor. A run pushed through the Kaggle API cannot read the secret.

The notebook first asks one task per stratum under every condition and prints what each condition did to the model
input (tokens, encoder tensor, memory). A model whose plain `full` request fails is not run. A condition that fails is
reported with the reason and counted, never dropped.
"""

INTRO_HIRES = """# VisiProbe: image ablation, follow-up run

**Development tasks only. Exploratory. Not a benchmark score and not a frozen protocol.**

The first ablation run could not evaluate the higher-resolution condition: every request ran out of GPU memory. This
run repeats that condition in configurations that should fit a 16 GB T4, on the same 90 development tasks:

- **Gemma 3 4B, 4-bit** (the protocol v4 configuration): full image, full image with pan-and-scan, and the yes/no
  questions with the two options listed in reverse order.
- **Qwen2.5-VL-7B, 4-bit**: full image, and the full image upsampled by the largest of 1.4x and 1.25x that fits in
  memory. The factor is chosen on the first task by memory alone.

Before running:
1. *Settings > Accelerator*: **GPU T4 x2** (one is used). Any other GPU stops the run.
2. *Add-ons > Secrets*: `HF_TOKEN`, attached to this notebook, from an account that accepted the Gemma licence.
3. Start it with **Save & Run All** in the editor. A run pushed through the Kaggle API cannot read the secret.

A condition that fails is reported with the reason and counted, never dropped, and never shown as a score of zero.
"""

RUN = r'''
ABL = "experiments/phase5_validation/ablation"
CONFIG = "@@CONFIG@@"        # which run this notebook performs
MODELS = @@MODELS@@          # None: every enabled model in ablation.yaml
RES = OUT / "ablation_results"
SMOKE_RES = OUT / "ablation_smoke"
ABLATION = {"preflight": None, "smoke": {}, "run": {}, "stopped": None}

def write_cfg(results_root, name):
    import yaml
    cfg = yaml.safe_load((WORK / ABL / CONFIG).read_text())
    cfg["results_root"] = str(results_root)
    path = TEMP / name
    path.write_text(yaml.safe_dump(cfg))
    return path, [m["name"] for m in cfg["models"] if m.get("enabled", True) and (MODELS is None or m["name"] in MODELS)]

def per_condition(results_root, model):
    f = Path(results_root) / "predictions" / f"{model}.jsonl"
    rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []
    table = {}
    for r in rows:
        e = table.setdefault(r["condition"], {"ok": 0, "errors": 0, "error": None, "input_tokens": [], "peak_vram_mb": 0, "tensor": set(), "seconds": []})
        e["ok" if r["status"] == "ok" else "errors"] += 1
        e["error"] = e["error"] or r.get("error")
        if r.get("input_tokens"): e["input_tokens"].append(r["input_tokens"])
        if r.get("latency_s"): e["seconds"].append(r["latency_s"])
        e["peak_vram_mb"] = max(e["peak_vram_mb"], r.get("peak_vram_mb") or 0)
        if r.get("pixel_values_shape"): e["tensor"].add(str(r["pixel_values_shape"]))
    for e in table.values():
        e["input_tokens"] = sorted(e["input_tokens"])[len(e["input_tokens"]) // 2] if e["input_tokens"] else None
        e["seconds"] = round(sorted(e["seconds"])[len(e["seconds"]) // 2], 1) if e["seconds"] else None
        e["tensor"] = sorted(e["tensor"])
    return table

# ---- preflight: runs with or without a GPU, asks no model anything. Is the attached source the one this notebook was written for?
import re
PRE = {"expected_version": EXPECTED_VERSION}
init = WORK / "src" / "visiprobe" / "__init__.py"
PRE["source_version"] = (re.search(r'__version__ = "([^"]+)"', init.read_text()) or [None, None])[1] if init.exists() else None
PRE["ablation_code_present"] = all((WORK / "src" / "visiprobe" / "evaluation" / f).exists() for f in ("ablation.py", "ablation_backends.py"))
sub_path = WORK / ABL / "dev_ablation_subset.json"
PRE["config"] = CONFIG
if sub_path.exists() and (WORK / ABL / CONFIG).exists():
    _sub = json.loads(sub_path.read_text())
    _tasks = {}
    for _line in (DATA / "questions" / "tasks.jsonl").read_text().splitlines():
        if _line.strip():
            _t = json.loads(_line)
            _tasks[_t["task_id"]] = _t["split"]
    _held = set(json.loads((WORK / TEST_SUBSET).read_text())["task_ids"])
    PRE.update({"subset": _sub["name"], "subset_tasks": _sub["size"], "subset_ids_sha256": _sub["task_ids_sha256"][:16],
                "subset_ids_hash_matches": hashlib.sha256("\n".join(_sub["task_ids"]).encode()).hexdigest() == _sub["task_ids_sha256"],
                "all_tasks_are_development_tasks": all(_tasks.get(i) == "dev" for i in _sub["task_ids"]),
                "tasks_also_in_the_held_out_subset": len(_held & set(_sub["task_ids"]))})
else:
    PRE["subset"] = None
PRE["ok"] = bool(PRE["source_version"] == EXPECTED_VERSION and PRE["ablation_code_present"] and PRE.get("subset") and PRE.get("subset_ids_hash_matches")
                 and PRE.get("all_tasks_are_development_tasks") and PRE.get("tasks_also_in_the_held_out_subset") == 0)
ABLATION["preflight"] = PRE
print("preflight:", json.dumps(PRE))
if GO and not PRE["ok"]:
    GO, STOP_REASON = False, "preflight failed: the attached visiprobe-src dataset is not the version this notebook was written for, or the ablation files are missing; nothing was run"
if GO:
    _, _names = write_cfg(SMOKE_RES, "ablation_names.yaml")
    if any("gemma" in n for n in _names) and not os.environ.get("HF_TOKEN") and os.environ.get("VISIPROBE_ABLATION_REHEARSAL") != "1":
        GO, STOP_REASON = False, ("the HF_TOKEN secret is not readable in this session, so the licence-gated Gemma checkpoint cannot be downloaded; nothing was run. "
                                  "Attach the secret under Add-ons > Secrets and start the notebook with Save & Run All in the editor "
                                  "(a run pushed through the Kaggle API cannot read secrets)")

if GO:
    os.environ["VISIPROBE_LOCAL_DEADLINE"] = str(T_START + MAX_HOURS * 3600)
    smoke_cfg, names = write_cfg(SMOKE_RES, "ablation_smoke.yaml")
    full_cfg, _ = write_cfg(RES, "ablation_full.yaml")
    subset = json.loads((WORK / ABL / "dev_ablation_subset.json").read_text())
    print("development subset:", subset["name"], subset["size"], "tasks |", subset["composition"]["by_stratum"], "| models:", names)
    for name in names:                                    # one process per model, so the GPU is empty when the next one loads
        # ---- smoke: one task per stratum under every condition
        run(f"10_smoke_{name}", f"{PY} -m visiprobe.evaluation.ablation run --config {smoke_cfg} --dataset {DATA} --models {name} --limit 1", tail=8)
        table = per_condition(SMOKE_RES, name)
        ABLATION["smoke"][name] = table
        for cond, e in table.items():
            print(f"  smoke {name} / {cond}: {e['ok']} ok, {e['errors']} failed | input tokens {e['input_tokens']} | encoder tensor {e['tensor']} | peak VRAM {e['peak_vram_mb']} MB | {e['seconds']} s"
                  + (f" | {e['error'][:160]}" if e["error"] else ""))
        if not table or table.get("full", {}).get("ok", 0) == 0:
            ABLATION["run"][name] = {"not_run": "the plain `full` request failed in the smoke step: " + str((table.get("full") or {}).get("error") or "no reply recorded")[:300]}
            print(f"  -> {name} is NOT run:", ABLATION["run"][name]["not_run"])
            continue
        if time.time() > T_START + MAX_HOURS * 3600:
            ABLATION["run"][name] = {"not_run": "time budget used up before this model started"}
            continue
        # ---- all 90 tasks
        run(f"20_ablation_{name}", f"{PY} -m visiprobe.evaluation.ablation run --config {full_cfg} --dataset {DATA} --models {name}", tail=10)
        table = per_condition(RES, name)
        ABLATION["run"][name] = {c: {k: v for k, v in e.items()} for c, e in table.items()}
        choice = RES / "hires_choice" / f"{name}.json"
        if choice.exists():
            ABLATION.setdefault("hires_factor_choice", {})[name] = json.loads(choice.read_text())
            print(f"  {name}: upsampling factor used for full_hires:", ABLATION["hires_factor_choice"][name]["used"], "| tried:", ABLATION["hires_factor_choice"][name]["tried"])
    run("30_ablation_report", f"{PY} -m visiprobe.evaluation.ablation report --config {full_cfg} --dataset {DATA}", tail=3)
    if (RES / "ABLATION_RESULTS.md").exists():
        print((RES / "ABLATION_RESULTS.md").read_text()[:6000])
else:
    ABLATION["stopped"] = STOP_REASON
    print("Nothing was run:", STOP_REASON)
'''

SUMMARY = r'''
summary = {"stage": "ablation", "go": GO, "stop_reason": STOP_REASON, "hardware": HW if "HW" in globals() else None, "versions": VERSIONS if "VERSIONS" in globals() else None,
           "steps": STEPS, "ablation": ABLATION, "hours": round((time.time() - T_START) / 3600, 2), "hf_token_present": bool(os.environ.get("HF_TOKEN")),
           "note": "development tasks only; exploratory; no frozen protocol or held-out result was read or written"}
(OUT / "ablation_run_summary.json").write_text(json.dumps(summary, indent=1, default=str))
for folder in ("ablation_results", "ablation_smoke", "logs"):
    if (OUT / folder).exists():
        shutil.make_archive(str(OUT / folder), "zip", root_dir=str(OUT / folder))
print(json.dumps({**{k: summary[k] for k in ("go", "stop_reason", "hours", "hf_token_present")}, "preflight_ok": (ABLATION.get("preflight") or {}).get("ok")}, indent=1))
print("outputs:", sorted(p.name for p in OUT.iterdir()))
'''


def cells(version: str, tasks_sha256: str, models=None, config: str = "ablation.yaml"):
    setup = (ow.SETUP.replace("@@STAGE@@", "ablation").replace("@@VERSION@@", version).replace("@@SHA@@", tasks_sha256)
             .replace("@@FAMILIES@@", "None").replace("@@TAG@@", "none").replace("@@CANDIDATES@@", "none"))
    intro = INTRO if config == "ablation.yaml" else INTRO_HIRES
    return [("md", intro), ("code", setup.strip()), ("md", "## 1. Hardware"), ("code", ow.HARDWARE.strip()),
            ("md", "## 2. Libraries and credentials"), ("code", ow.INSTALL.strip()),
            ("md", "## 3. Smoke step, then the ablation, one model at a time"), ("code", RUN.replace("@@MODELS@@", repr(list(models)) if models else "None").replace("@@CONFIG@@", config).strip()),
            ("md", "## 4. Summary and archives"), ("code", SUMMARY.strip())]
