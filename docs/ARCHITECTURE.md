# VisiProbe: architecture, implementation plan and engineering decisions

## Implementation plan (as executed)

The project was built in milestones, each finished with working, executed code before the next began.

| # | Milestone | Outcome | How it was checked |
|---|---|---|---|
| 0 | Inspect the environment | Empty folder, Python 3.11 available, no Blender, no API keys, 8 GB free disk | shell inspection |
| 1 | Scene representation and generator | `scene.py`, `geometry.py`, `generator/warehouse.py` | rendered one scene per difficulty and looked at them |
| 2 | Reference renderer | `render/raster.py`, `render/overlay.py` | hand-built scene; floor pixels back-project onto z = 0 |
| 3 | Ground-truth engine | `ground_truth/engine.py`, `ground_truth/physics.py` | analytic vs. PyBullet agreement on 45 scenes: 45/45 |
| 4 | Question generation | `questions/templates.py`, `questions/generate.py` | printed the questions of two scenes and read them |
| 5 | Independent validation | `validation/independent.py`, `validation/validator.py` | 6-scene trial; later fault injection |
| 6 | Dataset pipeline | `pipeline.py`, `dataset.py` | sample dataset, re-validation from disk |
| 7 | Evaluation | `evaluation/*` | simulated providers; oracle must score 100% |
| 8 | Report, figures, dashboard | `evaluation/report.py`, `figures.py`, `dashboard/app.py` | all eight pages opened in a browser, no exceptions |
| 9 | Blender backend | `render/blender_backend.py`, `blender_script.py` | Eevee and Cycles, silhouette agreement ≥ 99.98% |
| 10 | Fault injection | `validation/selftest.py` | exposed a gap (stale images), which was then closed |
| 11 | Tests, notebook, docs | `tests/`, `notebooks/`, `docs/` | 136 tests passing at the time |
| 12 | Full build on Kaggle (v1) | 150 scenes, 4,103 tasks | all steps exit 0; prior audit showed skewed answers |
| 13 | Answer balancing, corrected audit, rebuild (v2) | 150 scenes, 4,065 rows | blind prior 39.2% vs. 35.7% chance; 4 duplicate rows found by comparing with the local build |
| 14 | Duplicate filter, rebuild (v3) | 150 scenes, 4,065 distinct tasks | 0 duplicates, 4,164 of 4,164 verdicts reproduced, blind prior 39.0% vs. 35.6% chance |
| 15 | Pre-evaluation audit and evaluation hardening (1.1.0) | `docs/AUDIT_PHASE2.md`; `evaluation/provider_check.py`, `subsets.py`, `protocol.py`, `failures.py`; rewritten provider clients | 20 new tests against a local imitation of each provider API; simulated rehearsal of the 300-task pilot on v3 |
| 16 | First real requests (Anthropic only) | provider check, 60-task dev subset | check passed 7 of 7 steps; 60 of 60 calls succeeded and parsed; parser unchanged. Found and fixed: dev runs were not labelled as development-split in manifest, report and dashboard. OpenAI and Gemini: no credentials, not run. |
| 17 | Protocol v1 frozen; held-out pilot (Anthropic only) | `protocol/eval_protocol_v1.json`, `results_real/` | 300 test tasks with and without the image, 600 calls, 0 failed; pinned code unchanged at report time; results and limits in the README |
| 18 | Phase 3: second model (Gemini 4 Carbon) | `experiments/phase3_cross_model/`, `evaluation/compare.py`, `clearance.py` | identifier confirmed by the account registry; smoke test failed with HTTP 429, free-tier quota zero; **not evaluated, nothing substituted**; comparison and clearance code tested, clearance investigation run on Claude |
| 19 | Phase 4: open-weight models on a Kaggle T4 | `providers/hf_local_provider.py`, `evaluation/cross_model.py`, `scripts/notebook_openweight.py`, `experiments/phase4_open_weight/` | checkpoints and licences verified from official pages; smoke run on a Tesla T4 (VRAM, latency, placement, parsing measured); Qwen2.5-VL-7B in 4-bit evaluated on the identical 300 tasks under protocol v3, 300 of 300 in both conditions; paired comparison with Claude; Gemma 3 4B evaluated the same way under protocol v4 after the account owner supplied the licence token, in 4-bit because the unquantized settings hit a loader defect; the defect was then fixed outside the pinned files and Gemma was also run unquantized under protocol v5 (+5.0 points over the 4-bit run on the same tasks) |
| 20 | Phase 5: independent validation (1.3.0) | `scripts/independent_audit.py`, `verify_passage_answers.py`, `phase5_statistics.py`, `validate_clearance.py`, `build_human_review_kit.py`, `score_human_review.py`, `phase5_report.py`; `evaluation/ablation.py`, `ablation_backends.py`; `experiments/phase5_validation/`; `docs/FINAL_REPORT.md` | audit from stored replies. Audit scripts share no code with the pipeline: 137 of 139 reported numbers reproduced, 0 of 2,400 replies scored differently, 71 of 71 geometric references re-derived. Three earlier statements corrected. Review kit opened in a browser; ablation rehearsed end to end with a stand-in backend; dashboard page opened with no exceptions; 144 tests passing. Then one new run on development tasks only (image ablation, Gemma and Qwen on a Kaggle T4, 2.2 h): 4 of 5 conditions completed for both models, the higher-resolution condition ran out of GPU memory on all 90 requests and is reported as not evaluated; 778 replies re-scored independently with no difference. Follow-up run (1.3.1, same tasks, 1.94 h): higher resolution in configurations that fit (4-bit Gemma with pan-and-scan, Qwen upsampled 1.4x) and the option-order control for 4-bit Gemma; 389 of 389 requests answered, 389 replies re-scored independently with no difference; results in `ablation/results_hires/`. Not run: human review |
| 21 | Phase 6: answer order and integrity (1.4.0) | `scripts/option_order_audit.py`, `integrity_audit.py`, `build_human_review_kit_v2.py`, `score_human_review_v2.py`, `phase6_report_sections.py`, `notebook_permutation.py`, `make_permutation_notebook.py`; `evaluation/permutation.py`; `experiments/phase6_order_and_review/` | option order of every template audited from stored files (yes/no and scales fixed, 11 templates random and uniform per question group); integrity audit: 21 of 29 checks pass, 5 findings, 3 notes; review package v2 checked in a browser (lock before reveal, reviewer-specific order, decoder agrees with the builder); permutation experiment rehearsed with a stand-in backend and passed its CPU preflight on Kaggle. Not run at that milestone: the permutation experiment on GPUs (run later, on 2026-11-27: 4,458 requests, results in `permutation/results/`, claims checked in `docs/PHASE6_CLAIM_AUDIT.md`), the human review |
| 22 | Productization: Task Factory | `factory/` (`store.py` jobs and locks, `genconfig.py`, `generation.py`, `evaluation.py`, `export.py`, `worker.py`), `dashboard/product.py`, navigation in `dashboard/app.py`, `scripts/build_demo.py`, `scripts/check_dashboard_pages.py`, `demo/workspace/`; `docs/ENGINEERING_AUDIT.md`, `SECURITY_AND_RELIABILITY.md`, `DEMO.md` | audit of the repository first; generation and evaluation jobs run as separate processes with a lock, progress, cancel, resume and an honest final status; every generation job revalidates from disk, injects faults and rebuilds a scene from its seed; every evaluation job freezes one sample and one protocol for all its models; 200 tests passing at the time; every page rendered headless on v3, the sample and the demo dataset (`docs/logs/23_dashboard_pages.txt`); frozen assets and pinned protocol code unchanged |
| 23 | 3D web frontend | `src/visiprobe/api/` (JSON API over the existing backend, Starlette, read-only except Task Factory jobs and exports), `catalog.py` and `analysis_views.py` (shared with Streamlit), `web/` (React, TypeScript, Vite, React Three Fiber, Drei, Recharts, Framer Motion, Zustand, Tailwind) | API tests (`tests/test_api.py`: stored numbers unchanged, path refusals, confirmation for real requests, no cross-dataset reply matching, no secrets); type-check and production build; every page checked in a browser against the running API |

## Data flow

```text
seed, difficulty, config
        │
        ▼
generator/warehouse.py ──► Scene (objects made of box / cylinder parts, room, light, 3 cameras)
        │                        │
        │                        ├─► ground_truth/physics.py   Bullet: penetration, contacts, stability   ─┐
        ▼                        │                                                                         │ scene
render/raster.py ────────────────┤                                                                         │ validation
   RGB image, instance mask,     ├─► ground_truth/engine.py    support, contact, gaps, occlusion, spatial ─┘
   depth map, amodal masks       │
        │                        ▼
        │              questions/templates.py   propose candidates from verified relations, build the task
        │              questions/generate.py    evidence condition: fully / partially / unobservable
        ▼                        │
validation/validator.py ◄────────┘   scene · evidence · ground-truth (independent.py) · question checks
        │
        ▼
pipeline.py   select (de-duplicate, balance), evidence-ablation variants, per-scene manifest
dataset.py    tasks.jsonl, rejected.jsonl, splits, validation report, prior audit
        │
        ▼
evaluation/runner.py ──► providers ──► raw_responses ──► parsing.py ──► predictions ──► metrics.py
                                                                                   └──► figures.py, report.py, dashboard
```

## Engineering decisions

**The reference renderer is a NumPy rasteriser, and Blender is optional.** The brief prefers Blender with a Python
fallback. Ground truth needs instance masks, depth and amodal masks that match the image exactly; getting those from
Eevee depends on version-specific passes and a GPU context that a headless Kaggle container may not provide. So one
deterministic CPU rasteriser produces the image and every annotation in a single pass. It needs only NumPy, renders a
960×720 view in about a second, and gives byte-identical output on every machine. Blender is supported as a beauty
renderer: the scene is exported as the exact triangles of the reference mesh, and each Blender image is accepted only
if a flat id pass agrees with the reference masks. Blender can therefore improve the look of an image but can never
change what is true about it. If Blender is missing or fails, generation continues with the reference renderer and
records why.

**Every solid is a vertical prism.** Objects are yaw-rotated boxes and vertical cylinders (cylinders are 24-gon prisms
in both the renderer and the geometry). Footprints are convex polygons, 3D distance decomposes into a polygon distance
and a height gap, and support reduces to "face heights coincide and footprints overlap". That restriction is what makes
the reference answers exact rather than approximate.

**Tags instead of referring expressions.** "The box on the left" is ambiguous and leaks information. Random tags drawn
on the image remove both problems. A tag is anchored at the interior point of the object's *visible* mask farthest from
its boundary, and small objects get a leader line.

**Abstention is expected only when missing evidence is detectable.** If a hidden box sits on top of a stack, a model
cannot know there is something to be uncertain about, so demanding abstention would be unfair. The benchmark expects
abstention only when a named object has no tag in the image or the contact region is visibly blocked; evidence that is
missing in an undetectable way causes the task to be rejected.

**A phantom option.** Support questions include one tag that exists nowhere in the scene. Without it, a model could
answer a hidden-support question by elimination (the only option not visible elsewhere must be the supporter).

**The validator is tested by fault injection.** A validation pass rate says nothing unless the validator can fail.
`visiprobe selftest` breaks scenes, masks and answers on purpose and counts detections. Its first run showed that an
image left stale after a scene edit was caught only 2 times in 6, which led to the image-versus-geometry check.

**Answer priors are engineered against, then measured.** The first full build showed that an image-blind guesser
could beat chance by a wide margin on a few templates: stack counts were almost always 0 or 1, "nothing" was always
the last option, and narrow gaps were validated less often than wide ones. Three things changed in response:

- *Supply.* Each template now proposes candidates for every answer its scene can support (one per gap-width class,
  per hidden-fraction class, per count, both yes and no), with two or three candidates for answers that are in short
  supply, so a scarce answer is not lost to a single failed validation.
- *Selection.* Each template has a target answer mix (`BALANCE` in `questions/templates.py`). For every scene the
  selector knows which answer is wanted and prefers a candidate with that answer. The wanted answer is
  block-randomised: each run of len(mix) consecutive turns of a template uses every entry of the mix exactly once in
  a hashed order. That needs no state shared between parallel workers, keeps the mix exact, and avoids tying an answer
  to the difficulty cycle. When the wanted answer is unavailable, scarce answers are taken first and the remaining
  ones in a hashed order, since a fixed fallback would recreate the skew.
- *Backstop.* At dataset assembly, surplus tasks are dropped until no answer exceeds its target share by more than
  ten points, never removing more than half of a template. View-invariant questions are dropped as whole groups so
  cross-camera and ablation pairs stay intact.

`stack_count` also changed shape: its options are now `0`, `1`, `2 or more`, because taller stacks are too rare to be
answer classes of their own, and no selection rule can balance five options when two of them made up 94% of the
answers in the first build.

The audit that measures the result uses repeated two-fold cross-validation by base scene and reports the better of
two blind strategies (most frequent answer, most frequent correct position), floored at chance. An earlier
leave-one-scene-out version was biased low on balanced templates (it scored a perfectly balanced yes/no template at
0%), which made the benchmark look better than it was; a unit test now pins the correct behaviour.

**Scene-clustered statistics.** Tasks from one scene share objects and lighting, so intervals on headline numbers
resample whole base scenes. Cells with fewer than 30 samples are flagged.

**No fabricated results.** Without credentials the pipeline runs a simulated provider whose records are flagged, whose
run names begin with `SIMULATED`, and whose presence makes the report print a banner and state that there are no
findings.

**Refusal fallbacks are off for Claude.** The Anthropic API can re-run a declined request on another model. In a
benchmark that would attribute one model's answer to another, so it is disabled by default; if enabled, such responses
are flagged and excluded from the model's metrics.

## Deviations from the suggested layout

- Code lives in `src/visiprobe/<module>/` rather than `src/<module>/` so the project installs as a normal package.
- A `render/` package was added next to `generator/`.
- Depth is stored as a 16-bit PNG in millimetres rather than as an array file: portable, and the validator runs on
  exactly what is stored.

## Extending

- **New template**: add `propose` and `build` functions and a `Template(...)` entry in `questions/templates.py`, then a
  branch in `validation/validator.py::recompute` that derives the answer by a different route. The validator fails
  closed: until that branch exists, every task of the new template is rejected as not verifiable.
- **New provider**: subclass `Provider` in `evaluation/providers/`, implement `generate`, register it in
  `providers/__init__.py`.
- **New object class**: add a factory in `scene.py` built from box / cylinder parts and a material in `render/raster.py`.
