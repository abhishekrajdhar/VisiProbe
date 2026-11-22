# Security and reliability audit (productization, 2026-11-22)

Each item: what was checked, how, and the result. "Test" names the automated test that keeps it true.

| Area | Check | Result | Kept by |
|---|---|---|---|
| Credentials | API keys come only from environment variables or a git-ignored `.env` (`cli.load_dotenv`, values never printed); Kaggle uses Secrets | ok: `.env` ignored and untracked; no key-like string in tracked files, `src/`, `scripts/`, `tests/` or `demo/` (pattern scan for Anthropic, Hugging Face, Google and OpenAI key formats) | scan in this audit; `test_dataset_and_evaluation_exports_verify_and_hold_no_secrets` |
| Credential exposure in records | job files hold the form, plan, progress and result only; evaluation configs name models and settings, never keys; logs print whether a token is present, not its value | ok | code review; export test scans archives for `sk-ant` |
| Exports | archives exclude `.env`, key and lock files and dot-files; every file has a SHA-256 in `SHA256SUMS`; the archive is re-read and verified before download | ok | `test_dataset_and_evaluation_exports_verify_and_hold_no_secrets` |
| File paths | job ids are generated and must match `^(gen|eval)-\d{8}-\d{6}-[0-9a-f]{4}$` before any path is built; jobs write only under the workspace and refuse otherwise; the demo workspace is read-only | ok | `test_job_ids_cannot_point_outside_the_workspace` |
| Frozen assets | product code never writes to `dataset_v3/`, `protocol/`, `results_real/` or `experiments/`; v3 can be evaluated only on its development split | ok: `git status` shows no change under those paths | `test_evaluation_guards` |
| Model inputs | a model receives the frozen system prompt, the question with its options and the labelled render; no reference, evidence, mask, depth or measurement | ok | `test_model_inputs_carry_no_simulator_information`; the integrity stage of every generation job |
| Duplicate execution | one worker per job (an exclusive file lock); a second start is refused; at most `VISIPROBE_MAX_JOBS` (default 2) jobs run at once | ok | `test_cancel_resume_refuse_duplicate_and_select_families`, `test_the_number_of_simultaneous_jobs_is_limited` |
| Long-running processes | jobs run as separate processes (`start_new_session`), survive the dashboard closing, and stop on request at a safe point (scene boundary; after the current request) | ok | cancel/resume test |
| Crashed workers | a job recorded as running whose worker holds no lock is reported `interrupted`, never `running`, and can be resumed | ok | `test_an_interrupted_worker_is_reported_interrupted_never_running` |
| Resume | generation reuses scenes whose manifest matches the configuration hash; evaluation reuses stored replies (cache key over model, prompt and image hash); a retried failure keeps its earlier attempt | ok | cancel/resume test; `test_evaluation_job_same_tasks_and_protocol_for_every_model_and_resumable` |
| Honest status | `completed` only if every stage and check succeeded; `partial` lists each problem; `failed` carries the error; failed model requests are stored and never scored as wrong | ok | `test_failed_requests_are_logged_not_scored` |
| Dataset corruption | job files are written atomically (temporary file and rename); per-scene outputs are complete or rebuilt (a scene counts only with its manifest); assembly is re-runnable | ok; the assembly step itself is not atomic: a kill during it leaves files that the next run rewrites | resume tests |
| Random seeds | a scene is a function of `base_seed + index` and the configuration; every generation job rebuilds its first scene from its seed and compares | ok | `test_same_seed_rebuilds_the_same_scene`; integrity stage |
| Evaluation aggregation | metrics come from the pinned metrics module; every model of a job shares one sample and one frozen protocol; the reliability page counts multi-view questions once; Phase 6 keeps its question-weighted analysis | ok | evaluation job test; Phase 6 tests |
| GPU memory | local models are offered only where CUDA is present (on Kaggle); the T4 limits found in Phase 5 are documented; nothing loads a model on this machine | ok | `availability()` |
| Memory | generation holds one scene at a time per worker; exports read one file at a time; the download button loads the finished archive (fine for demo-size datasets, large for a 150-scene build) | acceptable; noted | |
| Network exposure | the dashboard can start jobs: run it on localhost or behind authentication; it has no login of its own | documented limitation | |
| Dependencies | runs from `requirements.txt` / `pyproject.toml` in the project's virtual environment; PyBullet needs `CFLAGS="-Dfdopen=fdopen"` to build on this Mac (README) | ok | full test suite |
