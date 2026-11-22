"""Cells of the Kaggle notebook for the option-permutation experiment (Phase 6): development tasks only.

Reuses the setup, hardware and install cells of the open-weight notebook unchanged, so the source, the verified v3
dataset, the T4 requirement and the Hugging Face token are handled exactly as in Phases 4 and 5. With two T4s the two
GPU groups of `permutation.yaml` run at the same time, one process per model, each process seeing one GPU only.
Written by `scripts/make_permutation_notebook.py`; `--dry-run` executes the same cells without Jupyter and without a GPU.
"""
import notebook_openweight as ow

INTRO = """# VisiProbe: option-permutation experiment

**Development tasks only. Exploratory. Not a benchmark score and not a frozen protocol.**

188 development tasks, each asked once in every cyclic order of its options, first with the image and then with it
withheld (the frozen image-withheld prompt), and the dataset order once more in each condition as a repeat control:
1,486 requests per model. The question and the set of options stay the same; only the order in which the options are
listed changes, and, between the two conditions, the image. The models are
the three open-weight configurations of the held-out runs, with settings read from their frozen protocol files:
Gemma 3 4B 4-bit (v4) and Gemma 3 4B bfloat16 (v5) on the first GPU, one after the other; Qwen2.5-VL-7B 4-bit (v3) on
the second GPU at the same time.

Before running:
1. *Settings > Accelerator*: **GPU T4 x2** (both are used; with one, the models run one after another).
2. *Add-ons > Secrets*: `HF_TOKEN`, attached to this notebook, from an account that accepted the Gemma licence.
3. Start it with **Save & Run All** in the editor. A run pushed through the Kaggle API cannot read the secret.

Each model first answers a smoke set (two tasks of each kind of option list, every order, both conditions). A model whose
smoke step answers nothing is not run. A failed request is stored and counted, never dropped and never scored as wrong.
Estimated 5.5 to 6 hours with two T4s (not measured); no new request starts after 8 hours, and the repeats come last.
"""

RUN = r'''
import threading
EXP6 = "experiments/phase6_order_and_review/permutation"
RES = OUT / "permutation_results"
SMOKE_RES = OUT / "permutation_smoke"
SMOKE_LIMIT = 2                     # tasks per kind of option list in the smoke step
PERM = {"preflight": None, "smoke": {}, "run": {}, "stopped": None, "gpu_plan": None}

def write_cfg(results_root, name):
    import yaml
    cfg = yaml.safe_load((WORK / EXP6 / "permutation.yaml").read_text())
    cfg["results_root"] = str(results_root)
    cfg["compare_dataset_order_with"] = {}          # the Phase 5 replies are not part of the uploaded source; compared after download
    path = TEMP / name
    path.write_text(yaml.safe_dump(cfg))
    return path, [(m["name"], int(m.get("gpu_group", 0))) for m in cfg["models"] if m.get("enabled", True)]

def tally(results_root, model):
    f = Path(results_root) / "predictions" / f"{model}.jsonl"
    rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []
    lat = sorted(r["latency_s"] for r in rows if r.get("latency_s"))
    by_cond = {c: sum(1 for r in rows if r.get("condition") == c and r["status"] == "ok") for c in ("image", "image_withheld")}
    return {"requests": len(rows), "ok": sum(r["status"] == "ok" for r in rows), "ok_by_condition": by_cond, "repeats_ok": sum(1 for r in rows if r.get("repeat") and r["status"] == "ok"),
            "errors": sum(r["status"] == "error" for r in rows),
            "not_sent": sum(r["status"] == "not_sent" for r in rows), "abstained": sum(bool(r["abstain"]) for r in rows if r["status"] == "ok"),
            "first_error": next((r["error"] for r in rows if r["status"] == "error"), None), "median_seconds": lat[len(lat) // 2] if lat else None,
            "peak_vram_mb": max([r.get("peak_vram_mb") or 0 for r in rows] or [0]), "tasks": len({r["task_id"] for r in rows})}

def run_env(name, cmd, gpu):
    t0 = time.time()
    log = LOGS / f"{name}.txt"
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(gpu)}
    with open(log, "w") as fh:
        proc = subprocess.run(cmd, shell=True, stdout=fh, stderr=subprocess.STDOUT, cwd=WORK, env=env)
    STEPS[name] = {"seconds": round(time.time() - t0, 1), "exit_code": proc.returncode, "gpu": gpu}
    return proc.returncode

def worker(gpu, names, smoke_cfg, full_cfg, done_smoke=None):
    for name in names:                                 # one process per model, so the GPU is empty when the next one loads
        run_env(f"10_smoke_{name}", f"{PY} -m visiprobe.evaluation.permutation run --config {smoke_cfg} --dataset {DATA} --models {name} --limit {SMOKE_LIMIT}", gpu)
        PERM["smoke"][name] = tally(SMOKE_RES, name)
        if done_smoke is not None:
            done_smoke.set()
        if PERM["smoke"][name]["ok"] == 0:
            PERM["run"][name] = {"not_run": "no request of the smoke step was answered: " + str(PERM["smoke"][name]["first_error"])[:300]}
            continue
        if time.time() > T_START + MAX_HOURS * 3600:
            PERM["run"][name] = {"not_run": "time budget used up before this model started"}
            continue
        run_env(f"20_permutation_{name}", f"{PY} -m visiprobe.evaluation.permutation run --config {full_cfg} --dataset {DATA} --models {name}", gpu)
        PERM["run"][name] = tally(RES, name)

# ---- preflight: runs with or without a GPU, asks no model anything
import re
PRE = {"expected_version": EXPECTED_VERSION}
init = WORK / "src" / "visiprobe" / "__init__.py"
PRE["source_version"] = (re.search(r'__version__ = "([^"]+)"', init.read_text()) or [None, None])[1] if init.exists() else None
PRE["permutation_code_present"] = (WORK / "src" / "visiprobe" / "evaluation" / "permutation.py").exists()
sub_path = WORK / EXP6 / "dev_permutation_subset.json"
if sub_path.exists() and (WORK / EXP6 / "permutation.yaml").exists():
    _sub = json.loads(sub_path.read_text())
    _split = {}
    for _line in (DATA / "questions" / "tasks.jsonl").read_text().splitlines():
        if _line.strip():
            _t = json.loads(_line)
            _split[_t["task_id"]] = _t["split"]
    _held = set(json.loads((WORK / TEST_SUBSET).read_text())["task_ids"])
    _debug = set(json.loads((WORK / DEV_SUBSET).read_text())["task_ids"])
    PRE.update({"subset": _sub["name"], "subset_tasks": _sub["size"], "subset_ids_sha256": _sub["task_ids_sha256"][:16],
                "subset_ids_hash_matches": hashlib.sha256("\n".join(_sub["task_ids"]).encode()).hexdigest() == _sub["task_ids_sha256"],
                "all_tasks_are_development_tasks": all(_split.get(i) == "dev" for i in _sub["task_ids"]),
                "tasks_also_in_the_held_out_subset": len(_held & set(_sub["task_ids"])),
                "tasks_also_in_the_prompt_development_subset": len(_debug & set(_sub["task_ids"])),
                "requests_per_model": 2 * _sub["composition"]["requests_per_model"] + 2 * _sub["size"], "conditions": ["image", "image_withheld"], "repeat_dataset_order": True})
else:
    PRE["subset"] = None
try:
    import yaml as _yaml
    _cfg = _yaml.safe_load((WORK / EXP6 / "permutation.yaml").read_text())
    PRE["config_conditions"], PRE["config_repeat_dataset_order"] = _cfg.get("conditions"), _cfg.get("repeat_dataset_order")
except Exception as _exc:
    PRE["config_conditions"], PRE["config_repeat_dataset_order"] = f"unreadable: {_exc}", None
PRE["ok"] = bool(PRE["source_version"] == EXPECTED_VERSION and PRE["permutation_code_present"] and PRE.get("subset") and PRE.get("subset_ids_hash_matches")
                 and PRE["config_conditions"] == ["image", "image_withheld"] and PRE["config_repeat_dataset_order"] is True
                 and PRE.get("all_tasks_are_development_tasks") and PRE.get("tasks_also_in_the_held_out_subset") == 0
                 and PRE.get("tasks_also_in_the_prompt_development_subset") == 0)
PERM["preflight"] = PRE
print("preflight:", json.dumps(PRE))
if GO and not PRE["ok"]:
    GO, STOP_REASON = False, "preflight failed: the attached visiprobe-src dataset is not the version this notebook was written for, or the permutation files are missing; nothing was run"
if GO:
    _, _names = write_cfg(SMOKE_RES, "permutation_names.yaml")
    if any("gemma" in n for n, _ in _names) and not os.environ.get("HF_TOKEN") and os.environ.get("VISIPROBE_ABLATION_REHEARSAL") != "1":
        GO, STOP_REASON = False, ("the HF_TOKEN secret is not readable in this session, so the licence-gated Gemma checkpoint cannot be downloaded; nothing was run. "
                                  "Attach the secret under Add-ons > Secrets and start the notebook with Save & Run All in the editor "
                                  "(a run pushed through the Kaggle API cannot read secrets)")

if GO:
    os.environ["VISIPROBE_LOCAL_DEADLINE"] = str(T_START + MAX_HOURS * 3600)
    smoke_cfg, names = write_cfg(SMOKE_RES, "permutation_smoke.yaml")
    full_cfg, _ = write_cfg(RES, "permutation_full.yaml")
    n_gpus = len(HW.get("gpu_names") or []) if "HW" in globals() else 1
    groups = {}
    for name, g in names:
        groups.setdefault(g if n_gpus >= 2 else 0, []).append(name)
    PERM["gpu_plan"] = {str(g): ns for g, ns in groups.items()}
    print("GPUs visible:", n_gpus, "| plan (GPU index: models in order):", PERM["gpu_plan"], "| subset:", PRE["subset"], PRE["subset_tasks"], "tasks,", PRE["requests_per_model"], "requests per model")
    threads = []
    first_smoke = threading.Event()
    order = sorted(groups, reverse=True)               # the second GPU's worker starts first; the other waits for its smoke step,
    for i, g in enumerate(order):                      # so that two checkpoints are not loaded from disk at the same moment
        t = threading.Thread(target=worker, args=(g, groups[g], smoke_cfg, full_cfg, first_smoke if i == 0 else None), daemon=True)
        t.start()
        threads.append(t)
        if i == 0 and len(order) > 1:
            first_smoke.wait(timeout=1800)
    while any(t.is_alive() for t in threads):
        time.sleep(60)
        progress = {n: tally(RES, n)["requests"] for ns in groups.values() for n in ns}
        print(time.strftime("%H:%M:%S"), "requests stored so far:", progress, flush=True)
    for name in [n for ns in groups.values() for n in ns]:
        print(f"  smoke {name}:", PERM["smoke"].get(name))
        print(f"  run   {name}:", PERM["run"].get(name))
    run("30_permutation_report", f"{PY} -m visiprobe.evaluation.permutation report --config {full_cfg} --dataset {DATA}", tail=3)
    if (RES / "PERMUTATION_RESULTS.md").exists():
        print((RES / "PERMUTATION_RESULTS.md").read_text()[:6000])
else:
    PERM["stopped"] = STOP_REASON
    print("Nothing was run:", STOP_REASON)
'''

SUMMARY = r'''
summary = {"stage": "permutation", "go": GO, "stop_reason": STOP_REASON, "hardware": HW if "HW" in globals() else None, "versions": VERSIONS if "VERSIONS" in globals() else None,
           "steps": STEPS, "permutation": PERM, "hours": round((time.time() - T_START) / 3600, 2), "hf_token_present": bool(os.environ.get("HF_TOKEN")),
           "note": "development tasks only; exploratory; no frozen protocol or held-out result was read or written"}
(OUT / "permutation_run_summary.json").write_text(json.dumps(summary, indent=1, default=str))
for folder in ("permutation_results", "permutation_smoke", "logs"):
    if (OUT / folder).exists():
        shutil.make_archive(str(OUT / folder), "zip", root_dir=str(OUT / folder))
print(json.dumps({**{k: summary[k] for k in ("go", "stop_reason", "hours", "hf_token_present")}, "preflight_ok": (PERM.get("preflight") or {}).get("ok")}, indent=1))
print("outputs:", sorted(p.name for p in OUT.iterdir()))
'''


def cells(version: str, tasks_sha256: str):
    setup = (ow.SETUP.replace("@@STAGE@@", "permutation").replace("@@VERSION@@", version).replace("@@SHA@@", tasks_sha256)
             .replace("@@FAMILIES@@", "None").replace("@@TAG@@", "none").replace("@@CANDIDATES@@", "none"))
    return [("md", INTRO), ("code", setup.strip()), ("md", "## 1. Hardware"), ("code", ow.HARDWARE.strip()),
            ("md", "## 2. Libraries and credentials"), ("code", ow.INSTALL.strip()),
            ("md", "## 3. Smoke step, then every order of every task; the two GPUs work at the same time"), ("code", RUN.strip()),
            ("md", "## 4. Summary and archives"), ("code", SUMMARY.strip())]
