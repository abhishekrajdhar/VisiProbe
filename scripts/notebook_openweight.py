"""Cells of the Kaggle notebook that runs open-weight vision-language models locally on a T4 (Phase 4).

Kept as plain source strings so that `scripts/make_notebook.py` can write the .ipynb and also execute the same cells
outside Jupyter (`--dry-run-open`), where no GPU exists and the notebook must stop cleanly.
"""

SETUP = r'''
import glob, hashlib, json, os, shlex, shutil, statistics, subprocess, sys, time
from pathlib import Path

STAGE = "@@STAGE@@"        # "smoke": checks and the development subset. "eval": held-out tasks for settings frozen beforehand.
                           # "auto": smoke, then freeze the accepted settings, then the held-out tasks, in one session.
FAMILIES = @@FAMILIES@@    # None: every model family in the candidate file. Otherwise only the families named here.
PROTOCOL_TAG = "@@TAG@@"   # used in the file name of a protocol frozen by the "auto" stage
CANDIDATES = "@@CANDIDATES@@"   # candidate settings tried by the smoke stage, relative to the experiment folder
REQUIRE_T4 = True          # the target is one Tesla T4 (16 GB). Any other GPU: stop and say so.
MAX_HOURS = 8.0            # no new request starts after this; the run then ends cleanly as "incomplete" with exact counts
MAX_CHECK_SECONDS = 40     # a single probe request slower than this marks a configuration as impractical
MAX_MEDIAN_SECONDS = 45    # a candidate is kept only if its median request on development tasks is faster
MIN_PARSED = 0.90          # ... and at least this share of its replies is readable by the frozen parser
EXPECTED_VERSION = "@@VERSION@@"
EXPECTED_TASKS_SHA256 = "@@SHA@@"
EXP = "experiments/phase4_open_weight"
DEV_SUBSET = "protocol/subsets/dev_debug_60_seed7.json"
TEST_SUBSET = "protocol/subsets/test_pilot_300_seed7.json"

ON_KAGGLE = Path("/kaggle/working").exists()
OUT = Path("/kaggle/working") if ON_KAGGLE else Path(os.environ.get("VISIPROBE_NB_OUT", "visiprobe_open_out")).resolve()
TEMP = Path("/kaggle/temp") if ON_KAGGLE else OUT / "_work"
WORK = TEMP / "VisiProbe"
LOGS = OUT / "logs"
LOGS.mkdir(parents=True, exist_ok=True)
T_START = time.time()
GO, STOP_REASON = True, None

if not (WORK / "pyproject.toml").exists():
    WORK.parent.mkdir(parents=True, exist_ok=True)
    local = os.environ.get("VISIPROBE_SRC")
    if local:
        shutil.copytree(local, WORK, ignore=shutil.ignore_patterns(".venv*", ".git", "dataset*", "results*", "kaggle_run", "dist", "__pycache__", "*.egg-info", "comparison", "audit"))
    else:
        found = glob.glob("/kaggle/input/**/pyproject.toml", recursive=True)
        if not found:
            raise SystemExit("Source not found: attach the 'visiprobe-src' dataset")
        shutil.copytree(Path(found[0]).parent, WORK)
os.chdir(WORK)

DATA = WORK / "dataset_v3"
if not (DATA / "questions" / "tasks.jsonl").exists():
    local_data = os.environ.get("VISIPROBE_DATASET_V3")
    if local_data:
        os.symlink(local_data, DATA)
    else:
        zips = glob.glob("/kaggle/input/**/visiprobe_dataset.zip", recursive=True)
        if not zips:
            raise SystemExit("v3 dataset not found: attach the 'visiprobe-full-build' notebook output")
        shutil.unpack_archive(zips[0], str(DATA))
sha = hashlib.sha256((DATA / "questions" / "tasks.jsonl").read_bytes()).hexdigest()
if sha != EXPECTED_TASKS_SHA256:
    raise SystemExit(f"Refusing to evaluate: tasks.jsonl sha256 {sha[:16]} is not the verified v3 build")
print("stage:", STAGE, "| verified v3 dataset:", DATA, "| outputs:", OUT)

STEPS = {}
PY = sys.executable
VP = f"{PY} -m visiprobe.cli"
def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=WORK).stdout.strip()
def run(name, cmd, tail=20):
    t0 = time.time()
    log = LOGS / f"{name}.txt"
    with open(log, "w") as fh:
        proc = subprocess.run(cmd, shell=True, stdout=fh, stderr=subprocess.STDOUT, cwd=WORK)
    STEPS[name] = {"seconds": round(time.time() - t0, 1), "exit_code": proc.returncode}
    lines = [l for l in log.read_text(errors="replace").splitlines() if "pybullet build time" not in l]
    print("\n".join(lines[-tail:]))
    print(f"--- [{name}] exit {proc.returncode} in {STEPS[name]['seconds']} s")
    return proc.returncode
'''

HARDWARE = r'''
# ---- what hardware did this session get?
HW = {"nvidia_smi": sh("nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv,noheader"),
      "cpu_count": os.cpu_count(), "disk_free_gb": round(shutil.disk_usage(str(TEMP if TEMP.exists() else OUT)).free / 2 ** 30, 1)}
try:
    HW["ram_gb"] = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30, 1)
except Exception:
    HW["ram_gb"] = None
if os.environ.get("VISIPROBE_NB_FAKE_GPU"):                     # local rehearsal of the notebook's control flow only
    HW["nvidia_smi"] = "0, Tesla T4 (rehearsal), 15360 MiB, 0"
gpu_names = [l.split(",")[1].strip() for l in HW["nvidia_smi"].splitlines() if l.count(",") >= 2]
HW["gpu_names"] = gpu_names
HW["is_t4"] = bool(gpu_names) and "T4" in gpu_names[0]
print("GPU(s):", HW["nvidia_smi"] or "NONE VISIBLE", "| CPUs:", HW["cpu_count"], "| RAM GB:", HW["ram_gb"], "| free disk GB:", HW["disk_free_gb"])
if not gpu_names:
    GO, STOP_REASON = False, "no GPU is attached to this session (accelerator off, or GPU quota exhausted); nothing was run"
elif REQUIRE_T4 and not HW["is_t4"]:
    GO, STOP_REASON = False, f"the session was given '{gpu_names[0]}', not a Tesla T4; nothing was run"
print("proceed:", GO, "|", STOP_REASON or "GPU is a T4")
'''

INSTALL = r'''
VERSIONS = {}
if GO:
    if os.environ.get("VISIPROBE_SKIP_INSTALL") != "1":
        run("00_install_visiprobe", f"{PY} -m pip install -q -e . --no-deps", tail=3)
    def ver(mod):
        out = sh(f"{PY} -c \"import {mod}; print({mod}.__version__)\"")
        return out.splitlines()[-1] if out else None
    def as_tuple(v):
        nums = []
        for part in str(v).split(".")[:3]:
            digits = "".join(ch for ch in part if ch.isdigit())
            nums.append(int(digits) if digits else 0)
        return tuple(nums)
    need = []
    tv = ver("transformers")
    if tv is None or as_tuple(tv) < (4, 50, 0):
        need.append("transformers>=4.50")                        # Gemma 3 "is supported starting from transformers 4.50.0"
    for mod in ("accelerate", "bitsandbytes", "huggingface_hub"):
        if ver(mod) is None:
            need.append(mod)
    for mod, pkg in (("cv2", "opencv-python-headless"), ("yaml", "pyyaml"), ("PIL", "pillow"), ("pandas", "pandas"), ("matplotlib", "matplotlib")):
        if not sh(f"{PY} -c \"import {mod}; print(1)\""):
            need.append(pkg)
    if need and os.environ.get("VISIPROBE_SKIP_INSTALL") != "1":
        run("01_pip", f"{PY} -m pip install -q -U " + " ".join(f"'{n}'" for n in need), tail=5)
    VERSIONS = {m: ver(m) for m in ("visiprobe", "torch", "transformers", "accelerate", "bitsandbytes", "huggingface_hub", "tokenizers", "numpy")}
    VERSIONS["python"] = sys.version.split()[0]
    VERSIONS["installed_now"] = need
    print("versions:", json.dumps(VERSIONS))
    if VERSIONS["visiprobe"] != EXPECTED_VERSION:
        GO, STOP_REASON = False, f"the attached source is VisiProbe {VERSIONS['visiprobe']}, expected {EXPECTED_VERSION}: the visiprobe-src dataset is out of date"
if GO:
    TOKEN_NOTE = None
    try:
        from kaggle_secrets import UserSecretsClient
        os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")
    except Exception as exc:
        TOKEN_NOTE = f"{type(exc).__name__}: {str(exc)[:200]}"          # says why the secret was not readable; never contains it
    print("Hugging Face token:", "present" if os.environ.get("HF_TOKEN") else f"absent (licence-gated repositories cannot be downloaded) [{TOKEN_NOTE}]")
    HW["hf_token_note"] = TOKEN_NOTE
    os.environ["HF_HOME"] = str(TEMP / "hf")
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["VISIPROBE_LOCAL_DEADLINE"] = str(T_START + MAX_HOURS * 3600)
    rep = sh(f"{PY} -c \"import json; from visiprobe.evaluation.providers.hf_local_provider import gpu_report; print('GPUREPORT' + json.dumps(gpu_report()))\"")
    line = next((l for l in rep.splitlines() if l.startswith("GPUREPORT")), None)
    HW["torch"] = json.loads(line[len("GPUREPORT"):]) if line else {"cuda_available": False, "detail": rep[-300:]}
    print("torch sees:", json.dumps(HW["torch"]))
    # The defect of 2026-11-21, checked on this GPU: a peak-memory reset before CUDA is initialised fails; after the
    # provider registry has initialised CUDA it works. Neither command loads bitsandbytes or any model.
    raw = subprocess.run(f"{PY} -c \"import torch; torch.cuda.reset_peak_memory_stats(0); print('RESET ok')\"", shell=True, capture_output=True, text=True, cwd=WORK)
    fixed = subprocess.run(f"{PY} -c \"import torch; from visiprobe.evaluation.providers import ModelSpec, get_provider; "
                           f"get_provider(ModelSpec('probe', 'hf_local', 'none/none', {{}})); torch.cuda.reset_peak_memory_stats(0); print('RESET ok')\"",
                           shell=True, capture_output=True, text=True, cwd=WORK)
    HW["counter_reset_before_cuda_init"] = "works" if "RESET ok" in raw.stdout else "fails: " + (raw.stderr.strip().splitlines() or ["?"])[-1][:160]
    HW["counter_reset_after_registry_init"] = "works" if "RESET ok" in fixed.stdout else "fails: " + (fixed.stderr.strip().splitlines() or ["?"])[-1][:160]
    print("peak-memory reset before CUDA init:", HW["counter_reset_before_cuda_init"], "| after the registry initialised CUDA:", HW["counter_reset_after_registry_init"])
    if not HW["torch"].get("cuda_available") and not os.environ.get("VISIPROBE_NB_FAKE_GPU"):
        GO, STOP_REASON = False, "torch reports no usable CUDA device; nothing was run"
    elif HW["torch"].get("cuda_smoke") is False and not os.environ.get("VISIPROBE_NB_FAKE_GPU"):
        GO, STOP_REASON = False, f"torch cannot execute on this GPU ({HW['torch'].get('cuda_error')}); nothing was run"
print("proceed:", GO, "|", STOP_REASON or "environment ready")
'''

HELPERS = r'''
def read_jsonl(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()] if Path(path).exists() else []

def run_facts(res, run_id):
    """Latency, memory and parsing facts of one run, read from the files the evaluation wrote."""
    preds = read_jsonl(Path(res) / "predictions" / f"{run_id}.jsonl")
    raws = [json.loads(p.read_text()) for p in sorted((Path(res) / "raw_responses" / run_id).glob("*.json"))] if (Path(res) / "raw_responses" / run_id).exists() else []
    ok = [r for r in raws if r.get("status") != "error"]
    secs = [r["provider_meta"].get("generation_seconds") for r in ok if (r.get("provider_meta") or {}).get("generation_seconds") is not None]
    tps = [r["provider_meta"].get("tokens_per_second") for r in ok if (r.get("provider_meta") or {}).get("tokens_per_second")]
    vram = [r["provider_meta"].get("peak_vram_mb") for r in ok if (r.get("provider_meta") or {}).get("peak_vram_mb")]
    man = json.loads((Path(res) / "runs" / f"{run_id}.json").read_text()) if (Path(res) / "runs" / f"{run_id}.json").exists() else {}
    count = lambda key: {k: sum(1 for r in preds if str(r.get(key)) == k) for k in sorted({str(r.get(key)) for r in preds})}
    scored = [r for r in preds if r.get("outcome") != "no_response"]
    return {"run_id": run_id, "status": man.get("status"), "reason": man.get("reason"), "n_tasks": len(preds), "n_scored": len(scored),
            "n_failed": man.get("n_failed"), "failures": man.get("failures"), "model_versions_reported": man.get("model_versions_reported"),
            "parse_status": count("parse_status"), "finish_reason": count("finish_reason"), "outcomes": count("outcome"),
            "parsed_share": round(sum(1 for r in scored if r.get("parse_status") == "ok") / len(scored), 4) if scored else None,
            "median_seconds": round(statistics.median(secs), 2) if secs else None, "p90_seconds": round(sorted(secs)[int(0.9 * (len(secs) - 1))], 2) if secs else None,
            "max_seconds": round(max(secs), 2) if secs else None, "median_tokens_per_second": round(statistics.median(tps), 2) if tps else None,
            "peak_vram_mb": max(vram) if vram else None, "tokens": man.get("tokens"), "split": man.get("split"),
            "first_errors": [str(r.get("error"))[:240] for r in raws if r.get("status") == "error"][:2]}

def check_facts(res, name):
    path = Path(res) / "provider_checks.json"
    rec = (json.loads(path.read_text()).get("checks", {}) if path.exists() else {}).get(name)
    if not rec:
        return {"ran": False}
    det = (rec["steps"].get("model_identifier") or {}).get("detail")
    keep = ("repo_id", "commit_sha", "gated", "license", "license_name", "model_class", "processor_class", "dtype_requested", "quantization",
            "quantized_linear_layers", "parameters", "parameter_devices", "parameter_dtypes", "all_parameters_on_gpu", "gpu_name", "device",
            "load_seconds", "vram_after_load_mb", "vram_reserved_after_load_mb", "image_preprocessing", "processor_call_arguments",
            "chat_template_sha256", "generation", "versions", "problems")
    req = rec["steps"].get("request") or {}
    return {"ran": True, "passed": rec.get("passed"), "failed_steps": [k for k, v in rec["steps"].items() if not v.get("ok")],
            "model": {k: det.get(k) for k in keep} if isinstance(det, dict) else {"error": str(det)[:400]},
            "probe_seconds": req.get("latency_s"), "probe_error": str(req.get("error"))[:300] if req.get("error") else None,
            "image_read_correctly": (rec["steps"].get("image_transmission") or {}).get("ok"),
            "probe_expected": (rec["steps"].get("image_transmission") or {}).get("expected"), "probe_got": (rec["steps"].get("image_transmission") or {}).get("got")}
'''

SMOKE = r'''
SMOKE = {}
if GO and STAGE in ("smoke", "auto"):
    import yaml
    cfg = yaml.safe_load(open(f"{EXP}/{CANDIDATES}"))
    families = {}
    for m in cfg["models"]:
        families.setdefault(m["family"], []).append(m)
    for family, candidates in families.items():
        if FAMILIES and family not in FAMILIES:
            continue
        SMOKE[family] = {"candidates": [], "selected": None}
        for cand in candidates:
            name = cand["name"]
            res = OUT / "smoke" / name
            rc = run(f"smoke_{name}", f"{VP} evaluate --config configs/v3.yaml --eval-config {EXP}/{CANDIDATES} --results {res} "
                     f"--subset {DEV_SUBSET} --models {name} --check-first --also-blind --max-check-seconds {MAX_CHECK_SECONDS}", tail=30)
            chk, img, blind = check_facts(res, name), run_facts(res, name), run_facts(res, name + "__blind")
            reasons = []
            if not chk.get("ran"):
                reasons.append("the provider check did not run: " + str(img.get("reason") or "see the log"))
            elif not chk.get("passed"):
                reasons.append("provider check failed at: " + ", ".join(chk["failed_steps"]) + (f" ({chk['probe_error']})" if chk.get("probe_error") else "")
                               + (f" ({chk['model'].get('error')})" if chk["model"].get("error") else ""))
            if rc == 3:
                reasons.append(f"one probe request took {chk.get('probe_seconds')} s (limit {MAX_CHECK_SECONDS} s)")
            if chk.get("passed") and rc == 0:
                if img["status"] != "completed":
                    reasons.append(f"development run {img['status']}: {img['n_scored']} of {img['n_tasks']} scored {img['failures']}")
                if img["parsed_share"] is not None and img["parsed_share"] < MIN_PARSED:
                    reasons.append(f"only {100 * img['parsed_share']:.0f}% of replies were readable by the parser")
                if img["median_seconds"] is not None and img["median_seconds"] > MAX_MEDIAN_SECONDS:
                    reasons.append(f"median request time {img['median_seconds']} s (limit {MAX_MEDIAN_SECONDS} s)")
            elif rc not in (0, 3) and not reasons:
                reasons.append(f"evaluation exited with code {rc}")
            accepted = not reasons
            SMOKE[family]["candidates"].append({"name": name, "params": cand["params"], "exit_code": rc, "accepted": accepted, "rejected_because": reasons,
                                                "check": chk, "dev_with_image": img, "dev_image_withheld": blind})
            print(f"=== {name}: {'ACCEPTED' if accepted else 'rejected: ' + '; '.join(reasons)}")
            if accepted:
                SMOKE[family]["selected"] = name
                break
            gated = "licence-gated" in json.dumps(chk) or "licence-gated" in str(img.get("reason"))
            if gated:
                SMOKE[family]["blocked"] = "licence-gated repository: accept the licence on the model page and supply HF_TOKEN"
                print(f"=== {family}: not accessible, remaining candidates skipped")
                break
            if time.time() > T_START + MAX_HOURS * 3600:
                break
elif STAGE in ("smoke", "auto"):
    print("Smoke stage NOT run:", STOP_REASON)
'''

AUTO = r'''
# ---- "auto" stage: freeze the accepted settings inside this session, then run the held-out tasks under that protocol.
# The settings are whatever the fixed rule above accepted; nothing is chosen by hand and no held-out task is sent
# before the protocol file exists.
AUTO = {}
if GO and STAGE == "auto":
    import yaml
    cfg = yaml.safe_load(open(f"{EXP}/{CANDIDATES}"))
    by_name = {m["name"]: m for m in cfg["models"]}
    (OUT / "protocols").mkdir(exist_ok=True)
    (OUT / "configs").mkdir(exist_ok=True)
    res = OUT / "results"
    last_cfg = None
    for family, rec in SMOKE.items():
        if not rec.get("selected"):
            AUTO[family] = {"status": "not run", "reason": rec.get("blocked") or "no candidate setting was accepted in the smoke stage"}
            print(f"=== {family}: held-out stage NOT run:", AUTO[family]["reason"])
            continue
        cand, acc = by_name[rec["selected"]], rec["candidates"][-1]
        final = {"results_root": str(res), "split": "test", "max_tasks": None, "sample_seed": cfg.get("sample_seed", 7),
                 "confident_threshold": cfg["confident_threshold"], "bootstrap_samples": cfg["bootstrap_samples"], "retry": cfg["retry"],
                 "models": [{"name": family, "provider": cand["provider"], "model": cand["model"], "rpm": cand["rpm"],
                             "concurrency": cand["concurrency"], "params": cand["params"]}]}
        cfg_path = OUT / "configs" / f"eval_{family}.yaml"
        with open(cfg_path, "w") as fh:
            yaml.safe_dump(final, fh, sort_keys=False)
        rel = f"protocol/eval_protocol_{PROTOCOL_TAG}_{family}.json"            # relative, so the run record points at a path that also exists in the repository
        m, d = acc["check"].get("model", {}), acc["dev_with_image"]
        notes = (f"Protocol {PROTOCOL_TAG}: {cand['model']} at commit {m.get('commit_sha')}, local inference on one Tesla T4, on the identical 300 held-out "
                 f"task ids of protocol v1, with and without the image. Settings are the smoke-stage candidate {rec['selected']}, the first in the order fixed in "
                 f"advance to pass the functional rule (provider check passed; at least {int(100 * MIN_PARSED)} percent of 60 development replies parseable; median "
                 f"request at most {MAX_MEDIAN_SECONDS} s); development accuracy was not a criterion. Frozen automatically inside the Kaggle session, after the "
                 f"development run and before any held-out request. Environment: {m.get('gpu_name')}, torch {VERSIONS.get('torch')}, transformers "
                 f"{VERSIONS.get('transformers')}, bitsandbytes {VERSIONS.get('bitsandbytes')}. Measured on the development tasks: {m.get('vram_after_load_mb')} MB "
                 f"after loading, {d.get('peak_vram_mb')} MB peak, median {d.get('median_seconds')} s per request, {d.get('n_scored')} of {d.get('n_tasks')} answered.")
        rc_freeze = run(f"freeze_{family}", f"{VP} freeze-protocol --config configs/v3.yaml --eval-config {cfg_path} --models {family} --subset {TEST_SUBSET} "
                        f"--out {rel} --notes {shlex.quote(notes)}", tail=6)
        if rc_freeze != 0 or not Path(rel).exists():
            AUTO[family] = {"status": "not run", "reason": f"the protocol could not be frozen (exit code {rc_freeze}); no held-out task was sent"}
            print(f"=== {family}: held-out stage NOT run:", AUTO[family]["reason"])
            continue
        shutil.copy(rel, OUT / "protocols" / Path(rel).name)
        rc = run(f"eval_{family}", f"{VP} evaluate --config configs/v3.yaml --eval-config {cfg_path} --results {res} --models {family} "
                 f"--subset {TEST_SUBSET} --protocol {rel} --check-first --also-blind --max-check-seconds 120", tail=16)
        last_cfg = cfg_path
        AUTO[family] = {"exit_code": rc, "protocol": rel, "selected": rec["selected"], "check": check_facts(res, family),
                        "with_image": run_facts(res, family), "image_withheld": run_facts(res, family + "__blind")}
        w = AUTO[family]["with_image"]
        print(f"=== {family}: {w['status']}; {w['n_scored']} of {w['n_tasks']} held-out tasks scored; image withheld: "
              f"{AUTO[family]['image_withheld']['n_scored']} of {AUTO[family]['image_withheld']['n_tasks']}")
    if last_cfg:
        run("metrics", f"{VP} metrics --eval-config {last_cfg} --results {res}", tail=6)
'''

EVAL = r'''
EVAL = {}
if GO and STAGE == "eval":
    import yaml
    final_path = Path(f"{EXP}/eval_open.yaml")
    if not final_path.exists():
        print("Held-out stage NOT run: experiments/phase4_open_weight/eval_open.yaml is missing (write it from the smoke results, then freeze the protocol)")
    else:
        final = yaml.safe_load(open(final_path))
        protocol = final.get("protocol_file")
        res = OUT / "results"
        for m in final["models"]:
            if not m.get("enabled", True):
                continue
            name = m["name"]
            if not protocol or not Path(protocol).exists():
                EVAL[name] = {"status": "not run", "reason": f"frozen protocol file {protocol} is missing"}
                print(name, "NOT run:", EVAL[name]["reason"])
                continue
            rc = run(f"eval_{name}", f"{VP} evaluate --config configs/v3.yaml --eval-config {final_path} --results {res} --models {name} "
                     f"--subset {TEST_SUBSET} --protocol {protocol} --check-first --also-blind --max-check-seconds 120", tail=16)
            EVAL[name] = {"exit_code": rc, "protocol": protocol, "check": check_facts(res, name), "with_image": run_facts(res, name),
                          "image_withheld": run_facts(res, name + "__blind")}
            w = EVAL[name]["with_image"]
            print(f"=== {name}: {w['status']}; {w['n_scored']} of {w['n_tasks']} held-out tasks scored; image withheld: "
                  f"{EVAL[name]['image_withheld']['n_scored']} of {EVAL[name]['image_withheld']['n_tasks']}")
        run("metrics", f"{VP} metrics --eval-config {final_path} --results {res}", tail=6)
elif STAGE == "eval":
    print("Held-out stage NOT run:", STOP_REASON)
'''

SUMMARY = r'''
summary = {"stage": STAGE, "families": FAMILIES, "proceeded": GO, "stopped_because": STOP_REASON, "hardware": HW, "versions": VERSIONS, "steps": STEPS, "auto": AUTO,
           "limits": {"require_t4": REQUIRE_T4, "max_hours": MAX_HOURS, "max_check_seconds": MAX_CHECK_SECONDS, "max_median_seconds": MAX_MEDIAN_SECONDS, "min_parsed": MIN_PARSED},
           "smoke": SMOKE, "eval": EVAL, "total_minutes": round((time.time() - T_START) / 60, 1),
           "hf_token_present": bool(os.environ.get("HF_TOKEN"))}
(OUT / "openweight_summary.json").write_text(json.dumps(summary, indent=1, default=str))
for folder in ("smoke", "results"):
    if (OUT / folder).exists():
        shutil.make_archive(str(OUT / f"openweight_{folder}"), "zip", root_dir=str(OUT / folder))
        shutil.rmtree(OUT / folder, ignore_errors=True)            # kept inside the zip
print(json.dumps({"stage": STAGE, "proceeded": GO, "stopped_because": STOP_REASON, "total_minutes": summary["total_minutes"]}, indent=1))
for family, rec in SMOKE.items():
    print(f"{family}: selected {rec.get('selected')}" + (f" | blocked: {rec['blocked']}" if rec.get("blocked") else ""))
    for c in rec["candidates"]:
        d, m = c["dev_with_image"], c["check"].get("model", {}) if c["check"].get("ran") else {}
        print(f"   {c['name']}: {'accepted' if c['accepted'] else 'rejected'} | GPU {m.get('gpu_name')} | VRAM after load {m.get('vram_after_load_mb')} MB, peak {d.get('peak_vram_mb')} MB | "
              f"load {m.get('load_seconds')} s | median {d.get('median_seconds')} s, p90 {d.get('p90_seconds')} s, {d.get('median_tokens_per_second')} tok/s | "
              f"parsed {d.get('parsed_share')} | all on GPU {m.get('all_parameters_on_gpu')} | {'; '.join(c['rejected_because'])}")
for name, rec in list(EVAL.items()) + list(AUTO.items()):
    if not rec.get("with_image"):
        print(f"{name}: held-out stage not run: {rec.get('reason')}")
    if rec.get("with_image"):
        print(f"{name}: with image {rec['with_image']['n_scored']}/{rec['with_image']['n_tasks']} scored ({rec['with_image']['status']}); "
              f"image withheld {rec['image_withheld']['n_scored']}/{rec['image_withheld']['n_tasks']} ({rec['image_withheld']['status']})")
print("failed steps:", [k for k, v in STEPS.items() if v["exit_code"] != 0] or "none")
'''

INTRO = """# VisiProbe: open-weight vision-language models on a Kaggle T4

Runs open-weight models **locally** (Hugging Face transformers, one T4, 16 GB) on the verified v3 build. Nothing is
generated or changed; the dataset is read from the output of the `visiprobe-full-build` notebook and refused if its
task file does not match the frozen hash. The hosted-model results of earlier phases are not present here and cannot
be touched.

**Attach before running**
1. *Add input > Notebooks*: `visiprobe-full-build` (provides `visiprobe_dataset.zip`).
2. *Add input > Datasets*: `visiprobe-src` (the source tree, including `protocol/` and `experiments/`).
3. Accelerator: **GPU T4**. Internet: on (model weights come from the Hugging Face Hub).
4. Only for licence-gated models (Gemma): *Add-ons > Secrets* `HF_TOKEN`, from an account that accepted the licence.

**Stages** (`STAGE` in the first cell)
- `smoke`: is the GPU a T4, can torch use it, which library versions are installed; then, for each model family, the
  candidate settings are tried in a fixed order: checkpoint lookup, load onto the GPU (never the CPU), one probe
  image-question, and the 60 **development** tasks with and without the image. Peak VRAM, load time, seconds per
  request and the share of parseable replies are measured. No held-out task is used.
- `eval`: the 300 held-out tasks of the frozen subset, with and without the image, for the settings written to
  `experiments/phase4_open_weight/eval_open.yaml` under a frozen protocol file. Refused if either is missing.

If the session is not given a T4, or the time budget runs out, the notebook stops cleanly and reports exactly what
was completed. It never substitutes a model or invents a result."""


def cells(stage: str, version: str, tasks_sha256: str, families=None, protocol_tag: str = "v4", candidates: str = "smoke_candidates.yaml"):
    setup = (SETUP.replace("@@STAGE@@", stage).replace("@@VERSION@@", version).replace("@@SHA@@", tasks_sha256)
             .replace("@@FAMILIES@@", repr(list(families)) if families else "None").replace("@@TAG@@", protocol_tag)
             .replace("@@CANDIDATES@@", candidates))
    return [("md", INTRO), ("code", setup.strip()), ("md", "## 1. Hardware"), ("code", HARDWARE.strip()),
            ("md", "## 2. Libraries, credentials, and what torch sees"), ("code", INSTALL.strip()), ("code", HELPERS.strip()),
            ("md", "## 3. Smoke stage: candidate settings on the development split"), ("code", SMOKE.strip()),
            ("md", "## 3b. Automatic stage: freeze the accepted settings, then the held-out tasks"), ("code", AUTO.strip()),
            ("md", "## 4. Held-out stage for settings frozen beforehand"), ("code", EVAL.strip()),
            ("md", "## 5. Summary"), ("code", SUMMARY.strip())]
