# Engineering audit (productization, 2026-11-22)

Written before the product work, from the code and from running it (`visiprobe smoke`: 2 scenes, 10 images, 57 tasks,
57 verdicts reproduced from disk, 11 s; 169 tests passing). Status words: **working** (implemented, exercised);
**needs integration** (works, reachable only from the command line or a script); **partial**; **missing**;
**broken**.

## What exists

| Area | Where | Status | Notes |
|---|---|---|---|
| Procedural scene generation | `generator/warehouse.py`, `scene.py`, `pipeline.build_base_scene` | working | warehouse arena, racks, items, robots, occluders; 3 difficulty profiles that change object count, occluders, look-alike objects, rack probability and camera height; physics-checked (PyBullet); retries on invalid scenes; deterministic per seed |
| Camera views and evidence ablations | `generator/warehouse.py`, `pipeline.build_ablations` | working | up to 3 camera views per scene plus 2 ablation variants (target partly / fully hidden) that create unobservable-evidence tasks |
| Rendering | `render/raster.py` (default, numpy), `render/blender_backend.py` | working | labelled image, RGB, instance mask, depth; Blender optional in a separate environment |
| Ground truth | `ground_truth/engine.py`, `physics.py`, `geometry.py` | working | distances, depths, gaps, support, contact, occlusion fractions from geometry and masks |
| Question templates | `questions/templates.py` (21 templates, 5 categories) | working | margin-based rejection of ambiguous candidates, answer balancing, observability contract per template |
| Independent validation | `validation/validator.py`, `independent.py` | working | 18 check kinds per task (mask recount, ray-cast visibility, independent second derivation, tag placement, gap floor visible, labels resolve, no answer leak in the stem, ...); `revalidate` re-runs them on disk |
| Fault injection | `validation/selftest.py`, `visiprobe selftest` | needs integration | deliberately broken data must be caught; report written per dataset; not shown when generating |
| Dataset assembly | `dataset.finalize_dataset` | working | `tasks.jsonl`, `rejected.jsonl` (reasons, stage, failed checks), splits by scene, language-prior rebalance, validation report, dataset card with config hash; resume per scene by config hash |
| Evaluation runner | `evaluation/runner.py`, `providers/` | working | identical inputs for every model, cached raw replies (resumable), retries, failures kept apart from wrong answers; mock (simulated), Anthropic, OpenAI, Gemini, local Hugging Face |
| Protocol freezing and guards | `evaluation/protocol.py`, `cli.cmd_evaluate` | working | a real model needs a passing provider check; held-out tasks need a frozen protocol |
| Metrics, failures, reports | `metrics.py`, `failures.py`, `report.py`, `compare*.py` | working | per category, abstention, false-confident answers, calibration, paired comparisons, failure gallery |
| Dashboard | `dashboard/app.py` (10 pages) | partial | strong read-only analysis of stored data; the Scene Generator page builds one scene live but keeps nothing |
| Frozen research assets | `dataset_v3/`, `protocol/`, `results_real/`, `experiments/` | working | v3 (4,065 tasks), four frozen protocols, 2,400 real replies, Phase 5 and 6 audits; Phase 6 permutation run prepared on Kaggle, **not run** at the time of this audit (it ran on 2026-11-27: `experiments/phase6_order_and_review/permutation/results/`) |
| Tests | `tests/` | working | 169 tests: generation, validation, fault injection, parsing, providers, protocols, audits |

## Gaps

| Gap | Status | Consequence |
|---|---|---|
| Configure and start a dataset build without editing YAML or using a terminal | missing | the core "Task Factory" experience is not available in the product |
| Persistent jobs: id, status, progress, logs, cancel, resume, one job per dataset at a time | missing | long runs cannot be monitored or safely restarted from the interface |
| Choose task families and whether unobservable-evidence tasks are made | partial | ablation views can be switched off through `dataset.ablation_levels`; no switch for families |
| Inspect accepted and rejected candidates of a generated dataset, with the reason drawn on the image | partial | reasons are stored; only the live single-scene page shows them, without the objects marked |
| Evaluate a chosen model on a chosen sample from the interface | missing | evaluation is command-line only |
| Same task set and protocol for every model compared | needs integration | subsets and protocols exist; nothing ties them together for a new dataset |
| Export a dataset or an evaluation as a download | missing | |
| Landing page and a precomputed demonstration | missing | |
| Consistency of answers across camera views | partial | views share a question group id; no analysis or view |

Nothing tested was found broken. Two hazards: a new dataset written over an existing one (no job layer stops it), and
two generation runs on one folder at once (no lock).

## Plan, by judging weight

1. **Task Factory jobs (implementation quality, task validity).** `src/visiprobe/factory/`: build a validated config
   from a form; jobs with ids, persistent status, progress, logs, cancel at a scene boundary, resume through the
   existing per-scene resume, a lock per dataset; new datasets only under `workspace/`. Fault injection runs as part
   of the job.
2. **Validation explorer (task validity, originality).** Accepted and rejected candidates of any dataset; the reason
   and the objects involved drawn on the image; validation statistics, including fault-injection results.
3. **Evaluation jobs (implementation quality).** Model registry with availability (key present, GPU present); a
   stratified sample; a protocol frozen for the job, so every model in it sees the same tasks and prompt; resumable
   through the runner's cache; simulated pipeline checks labelled as such.
4. **Dashboard and UX (all).** A landing page, navigation by workflow stage, export downloads, a view-consistency
   analysis, and frozen assets kept apart from generated ones.
5. **Tests, security, demo, README.**

No frozen asset is touched: the v3 dataset, protocols, stored replies, manifests and the Phase 6 design stay as they
are, and product code writes only under `workspace/`.

## After implementation (same day)

| Gap | Now | Where | Checked by |
|---|---|---|---|
| Configure and start a build from the interface | done | Task Factory page; `factory/genconfig.py`, `factory/__init__.py` | factory tests; a 3-scene job created and finished in the browser |
| Persistent jobs with progress, logs, cancel, resume, a lock per job, a job limit | done | `factory/store.py`, `factory/worker.py` | factory tests (cancel, resume, duplicate start refused, interrupted worker, job limit) |
| Task families and unobservable-evidence tasks selectable | done | `dataset.finalize_dataset` (inert without a `factory` section, so earlier builds are unchanged) | family-filter test |
| Accepted and rejected candidates of any dataset, the reason drawn on the image | done | Validation page, `product.rejection_explainer` | page renders on generated, demo and v3 data |
| Evaluate chosen models on a chosen sample from the interface | done; Claude Opus 5.5 run live once (demo job, 42 requests, 0 failed); open-weight models only where a GPU is present | Evaluate page; `factory/evaluation.py` | evaluation job tests |
| Same task set and protocol for every model | done: one sample and one frozen protocol per job | `factory/evaluation.py` | `test_evaluation_job_same_tasks_and_protocol_for_every_model_and_resumable` |
| Export as a download | done, with SHA256SUMS verified before download | Export page; `factory/export.py` | export test |
| Landing page and precomputed demonstration | done | Home page; `demo/workspace`, `scripts/build_demo.py`, `docs/DEMO.md` | page tests; demo rebuilt from the script |
| Consistency across camera views | done, each question counted once | Reliability page | page renders |
| Hazards: overwriting a dataset, two runs on one folder | closed: every job writes to its own new folder under the workspace; one worker per job holds an exclusive lock | `factory/store.py` | duplicate-start test |

Frozen assets were checked unchanged at the end: `dataset_v3/questions/tasks.jsonl` still hashes to `e047b38b…e51d`, no
file under `dataset_v3/`, `protocol/`, `results_real/` or the experiment results differs from the last commit, and the
files pinned by frozen protocols v1, v3, v4 and v5 still match their recorded hashes. Security and reliability:
[`SECURITY_AND_RELIABILITY.md`](SECURITY_AND_RELIABILITY.md).
