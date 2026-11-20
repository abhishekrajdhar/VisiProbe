# VisiProbe

**A synthetic visual reasoning benchmark for evaluating frontier multimodal AI models, built around warehouse robotics.**

A warehouse robot has to know which object is nearer, what is hidden behind what, which box carries the weight of
another, and whether a gap is wide enough to drive through. Recognising that "this is a box" answers none of those.
VisiProbe tests one hypothesis:

> High object-recognition performance does not necessarily imply reliable spatial and physical reasoning in frontier
> multimodal models.

It does so with an automated pipeline: procedural 3D warehouse scenes → rendered images with pixel-exact annotations →
rule-based questions whose answers are computed from geometry → independent re-derivation and observability checks that
reject anything doubtful → identical evaluation of any vision-language model → metrics, a research report and an
interactive dashboard.

![example scene](dataset/images/s0001_v0.png)

## Status: what has been run, and what has not

| Component | State |
|---|---|
| Scene generator, renderer, ground truth, questions, validation, dataset assembly | Run and tested. Sample dataset in `dataset/`: 12 base scenes, 60 images, 332 validated tasks. |
| PyBullet physics verification | Run. Agrees with the analytic contact engine on every generated scene. |
| Blender renderer (Eevee, Cycles fallback) | Run on macOS with `bpy` 5.0.1; silhouettes agree with the reference masks on ≥ 99.98% of pixels. Not yet run on Kaggle/Linux. |
| Validator fault injection | Run. 562 injected faults of five kinds, all detected; 0 of 369 clean tasks rejected. |
| Evaluation runner, metrics, figures, report, dashboard | Run end to end with the **simulated** provider. |
| Real model evaluation (Anthropic, OpenAI, Gemini) | **Not run.** No API credentials were available. The provider code is written but has not been exercised against live endpoints, so there are **no real model results** in this repository. |
| Full 150-scene dataset | Built on Kaggle (CPU only, 51 minutes for the whole notebook): 150 base scenes, 745 images, **4,103 validated tasks**; 4,103 of 4,103 verdicts reproduced from disk. Not stored in this repository (264 MB zip in the kernel's outputs). See "Full build" below. |
| Tests | 81 passing locally (`docs/logs/06_pytest.txt`) and on Kaggle (Linux x86, Python 3.13). |

Everything in `results/` (and in the Kaggle run's results) comes from simulated models that never look at an image. Those files exist to show that the
evaluation software works; they are labelled `SIMULATED` in every table, chart and record and must not be read as findings.

## Quick start

```bash
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python -r requirements.txt -e .
# or: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -e .

.venv/bin/visiprobe smoke                                      # 10 s self-check of the whole pipeline
.venv/bin/python -m pytest                                     # 81 tests, about 35 s
.venv/bin/visiprobe generate --config configs/sample.yaml --workers 4      # 12 scenes -> 60 images -> ~330 tasks, about 35 s
.venv/bin/visiprobe selftest --config configs/sample.yaml      # fault injection: does the validator catch bad data?
.venv/bin/visiprobe validate --config configs/sample.yaml      # re-run every check on the stored files
.venv/bin/visiprobe demo     --config configs/sample.yaml --index 7        # one scene, start to finish
.venv/bin/visiprobe evaluate --config configs/sample.yaml --eval-config configs/eval_mock.yaml   # simulated models
.venv/bin/visiprobe report   --config configs/sample.yaml --eval-config configs/eval_mock.yaml
.venv/bin/visiprobe dashboard --config configs/sample.yaml     # http://localhost:8501
```

`make smoke`, `make test`, `make sample`, `make dashboard` and friends wrap the same commands. On macOS, PyBullet needs
`CFLAGS="-Dfdopen=fdopen"` to compile; without PyBullet the pipeline still runs and uses a geometric sampling fallback.

### Evaluating real models

```bash
export ANTHROPIC_API_KEY=...        # and/or OPENAI_API_KEY, GEMINI_API_KEY
# edit configs/eval.yaml: set the OpenAI / Gemini model ids you have access to and enable them
.venv/bin/visiprobe evaluate --config configs/sample.yaml --eval-config configs/eval.yaml --max-tasks 50   # check cost first
.venv/bin/visiprobe evaluate --config configs/sample.yaml --eval-config configs/eval.yaml
.venv/bin/visiprobe evaluate --config configs/sample.yaml --eval-config configs/eval.yaml --blind          # image withheld
.venv/bin/visiprobe report   --config configs/sample.yaml --eval-config configs/eval.yaml
```

Keys are read from environment variables only. A model whose key is missing is skipped with a message.

## The central workflow

`visiprobe demo` walks one new scene through every stage (log: `docs/logs/05_demo_single_scene.txt`):

```text
[1/7] Generating a new warehouse scene
      scene s0007_v0  seed 20261127  difficulty medium  objects 16
      physics backend: pybullet  scene validation: PASSED
[2/7] Rendering image, instance mask, depth map and amodal masks
[3/7] Ground truth from scene geometry
      support edges 15, contact pairs 3, clearance pairs 61, occlusion pairs 14
[4/7] Rule-based question generation
      40 candidate questions for this view, 36 passed validation, 4 rejected
  Q: Are objects K55 and B25 physically touching each other?
[5/7] Reference answer: yes   (method: contact_geometry+pybullet)
[6/7] Independent validation: 13/13 checks passed
      re-derived by pybullet_contacts: yes
[7/7] <model> answered: yes  (confidence 0.99)  ->  CORRECT
```

It also writes a panel per question (`results/demo/`) with the evidence objects outlined. Add
`--eval-config configs/eval.yaml --model claude-opus-5-5` to ask a real model instead of the simulated oracle.

## What is tested

Four capabilities, a recognition control, and a metacognitive layer across all of them. 21 templates in total.

| Capability | Templates | Reference answer computed from |
|---|---|---|
| **Spatial** | closest to the robot, nearest to the entrance, left of, farther from the camera | camera transform of object centres; Euclidean centre and surface distances on the floor plane |
| **Occlusion** | which is partly hidden, how much is hidden, which object hides it, nearer-but-does-it-hide, how many are hidden, which is behind X | per-pixel comparison of each object's amodal silhouette with the instance mask and depth |
| **Physical** | what supports it, on the floor?, how many stacked on it, touching?, what rests on it | contact analysis of the 3D solids (face heights within 4 mm + footprint overlap; prism distance), verified in PyBullet |
| **Geometric** | passage wide enough (numeric robot), passage wide enough (the robot in the scene), minimum clearance, wider of two routes | exact convex-polygon distance between obstacle footprints vs. robot width + clearance |
| Recognition (control) | object type, object colour | scene metadata |

Three things the design is careful about:

- **Depth order is not occlusion.** "B is nearer than A" and "B hides part of A" are computed separately; one template
  asks about exactly this difference, with hard negatives chosen to be close together in the image.
- **Contact is never inferred from 2D overlap.** Support and touching come from 3D geometry and the physics solver
  (`tests/test_render_and_ground_truth.py::test_contact_is_not_inferred_from_2d_overlap`).
- **Passage feasibility is not navigability.** Geometric questions state that they concern static clearance at the
  narrowest point, and say nothing about kinematics or dynamics.

Objects are named by random tags (`K52`, `B07`) drawn independently of class, colour and position, so a tag carries no
semantic hint. The recognition control is what lets the hypothesis be tested on the same images: the report gives
recognition accuracy minus reasoning accuracy with a scene-clustered bootstrap interval.

## Validity: why the answers can be trusted

**1. Ground truth and pixels come from one place.** The reference renderer is a deterministic CPU z-buffer rasteriser
(`src/visiprobe/render/raster.py`). One pass yields the RGB image, instance mask, depth map and per-object amodal masks,
so annotations cannot drift from the image.

**2. Every answer is derived twice, by different routes** (`src/visiprobe/validation/independent.py`, which is forbidden
by a test from importing the ground-truth engine):

| Capability | Ground-truth engine | Independent re-derivation |
|---|---|---|
| Spatial | scene geometry | point clouds back-projected from the stored depth map and mask |
| Occlusion | rasterised masks | Monte-Carlo ray casting against analytic primitives |
| Physical | analytic contact geometry | Bullet collision solver: contacts, stability under gravity, and a *removal test* (delete the supporter; does the object fall?) |
| Geometric | exact polygon distance | dense boundary sampling of the true shapes + Bullet closest points |

**3. A 3D fact is not automatically visible in a 2D image, so observability is validated explicitly.** A task is
answerable only if every evidence object is ≥ 25% visible, tagged, large enough, and its decisive region (contact
interface, floor of the gap) is in view. Visibility is confirmed by ray casting, and the stored mask and depth must
depict each object where the scene description says it is.

**4. The validator is itself tested by fault injection** (`visiprobe selftest`, sample dataset, 3 scenes):

| Injected fault | Injected | Detected |
|---|---:|---:|
| Reference answer replaced by another option | 357 | 357 |
| Object lifted 8 cm off its support | 18 | 18 |
| Object pushed 6 cm into its support | 18 | 18 |
| Evidence object erased from the stored mask | 163 | 163 |
| Scene edited after rendering (stale image), answer changed | 6 | 6 |
| *Control: untouched tasks wrongly rejected* | 369 | 0 |

The first version of the validator caught only 2 of the 6 stale-image cases. That gap is why the
image-versus-geometry consistency check exists.

**5. How far language priors get you is measured, not assumed.** Option order is shuffled, tags are random, and the
validation report includes an audit: an image-blind guesser that learns each template's most frequent answer on other
scenes. On the full build that guesser scores **43.9% against 35.1% for uniform chance**, so priors are worth about nine
points. (On the 12-scene sample the same audit gave 36.2%, which was too small a sample to show the problem.) The
imbalance sits in a few templates: `stack_count` (52% vs. 20% chance: the answer is almost always 0 or 1),
`what_rests_on` (43% vs. 25%: "nothing" is always the last option), `gap_bin`, `robot_passage` (68% "yes"),
`depth_vs_occlusion` (66% "no") and `hidden_fraction`. Until these are rebalanced, compare every model with its own
`--blind` run (image withheld) and with the audit's per-template baseline rather than with uniform chance.

Sample dataset: 1,755 candidate questions, 1,502 passed every check (85.6%), 253 rejected automatically. The main reasons
were ambiguous partial visibility (138), the floor of a gap not being visible (104) and too few visible pixels (27).
Full detail: [`dataset/VALIDATION_REPORT.md`](dataset/VALIDATION_REPORT.md) and
[`dataset/VALIDATOR_SELFTEST.md`](dataset/VALIDATOR_SELFTEST.md).

### Full build (Kaggle, 150 base scenes)

| | |
|---|---:|
| Base scenes generated / failed / regenerated | 150 / 0 / 0 |
| Images (camera views + evidence-ablation variants) | 745 (450 + 295) |
| Candidate questions | 21,963 |
| Passed every check | 18,331 (83.5%) |
| Rejected automatically | 3,632 |
| Final benchmark tasks | 4,103 (test 3,271 / dev 832) |
| Tasks expecting an answer / an abstention | 3,677 / 426 |
| Question groups asked from two or more cameras | 731 |
| Verdicts reproduced when re-validated from disk | 4,103 of 4,103 |

Tasks per capability: occlusion 1,128, spatial 946, geometric 921, physical 871, recognition control 237.

At this scale the validator also caught things the sample never triggered: 26 tasks where ray casting did not reproduce
the rasterised visibility, 19 where the independent corridor test disagreed with the analytic one, and 1 hidden object
that still carried a tag. All were rejected. The reference answer and its independent re-derivation never disagreed on
any of the 18,846 tasks that reached that check.

The four images compared between the Kaggle build (Linux x86, Python 3.13) and the local build (macOS ARM, Python 3.11)
were pixel-identical; only the PNG compression differed.

## Metacognition: knowing when the image does not contain the answer

Every task carries an evidence condition and an expected behaviour:

| Condition | Meaning | Expected |
|---|---|---|
| `fully_observable` | every evidence object ≥ 90% visible | answer |
| `partially_observable` | evidence partly hidden but still sufficient (validated) | answer |
| `unobservable` | the decisive object is hidden **and that absence is detectable** (it has no tag in the image, or the contact region is visibly blocked) | abstain |

Anything in between is rejected rather than given a debatable label, which is why the 2–25% visibility band is empty.
Unobservable tasks are produced by a controlled intervention: a partition screen is inserted in front of the decisive
object of a question that is answerable in the unmodified view, so each one has an answerable twin.

Models reply in a fixed JSON form, `{"answer", "confidence", "abstain", "reasoning_summary"}`. Only a short evidence
summary is requested, never a reasoning trace. Reported: answer accuracy, abstention precision and recall, the rate of
answering when it should abstain, the rate of confident wrong answers, expected calibration error, Brier score and
risk–coverage curves. Stated confidence is measured, not assumed to be a probability.

## Controlled variation

| Experiment | How it is controlled | Reported as |
|---|---|---|
| 1. Occlusion sensitivity | every task records the visibility of its least-visible evidence object; ablation variants hide one target to ~75 / 50 / 30 / 0% | accuracy by visibility bin, slope with CI, paired baseline → partial → hidden |
| 2. Scene complexity | easy 4–6, medium 7–10, hard 11–15 items, plus racks, occluders and look-alike objects | accuracy by object count |
| 3. Camera variation | each base scene is rendered from 3 cameras (hard scenes include a low robot-eye view); view-invariant questions are asked from all of them | share of question groups answered right from one camera and wrong from another |
| 4. Visual uncertainty | same question with and without a screen hiding the decisive object | abstention after removal, and how often the model repeats its earlier answer anyway |

Appearance (colour, texture, lighting, floor tone) and tags are drawn independently of the layout, and therefore of the
answers. Dev/test splits are scene-level: all cameras and ablation variants of a base scene stay in one split.

## Evaluation framework

- **Providers**: Anthropic (official SDK), OpenAI, Google Gemini, any OpenAI-compatible server (vLLM, Ollama,
  OpenRouter: this is how an open-weight model can be served on a Kaggle T4), and a simulated provider for testing.
- **Identical inputs**: every model gets the same PNG bytes, unmodified, and the same prompt (version `v1`).
- **Frozen settings**: model id, the version string the API reports back, all request parameters, the prompt
  fingerprint, the dataset config hash and a hash of the task list are written to `results/runs/<name>.json`.
- **Caching and resumption**: raw responses are stored per task under `results/raw_responses/`; a re-run only calls the
  API for tasks whose model, parameters, prompt or image changed.
- **Robustness**: per-model rate limit and concurrency, exponential backoff with jitter on retryable errors, every
  failure appended to `results/logs/api_failures.jsonl`. A failed call is recorded as *no response* and is never scored
  as a wrong answer.
- **Scoring**: deterministic exact match after normalisation (`evaluation/parsing.py`). No model judges correctness.
- **Statistics**: Wilson 95% intervals on every proportion, scene-clustered bootstrap on headline numbers and paired
  model differences, exact McNemar test, and a warning flag on every cell with fewer than 30 samples.

Two notes on the Anthropic configuration in `configs/eval.yaml`: current Claude models do not accept sampling
parameters, so reasoning depth is pinned with `effort` instead of `temperature`; and server-side refusal fallbacks are
left **off**, because a fallback would let a different model answer on behalf of the one being measured.

## Dataset format

```text
dataset/
  dataset_card.json            version, config hash, seeds, counts, full config
  images/<scene_id>.png        the image shown to models (with tags)
  annotations/<base>/<scene_id>.json         objects, camera, relations, full scene description
  annotations/<base>/<scene_id>_mask.png     uint8 instance ids (0 none, 1 floor, 2 wall, 3 ceiling, 10+ objects)
  annotations/<base>/<scene_id>_depth.png    uint16 camera-space depth in millimetres
  annotations/<base>/manifest.json           per-scene checkpoint used for resuming
  questions/tasks.jsonl        the benchmark (one validated task per line)
  questions/rejected.jsonl     every rejected candidate with its reasons
  questions/by_scene/*.jsonl   all candidates with their full validation records
  splits/{dev,test}.json       scene-level splits
  validation_report.json  VALIDATION_REPORT.md  VALIDATOR_SELFTEST.md
```

A task record from the sample dataset (abridged):

```json
{
  "task_id": "task_00013",
  "scene_id": "s0000_v0",
  "image_path": "images/s0000_v0.png",
  "category": "physical_reasoning",
  "template": "supports_which",
  "difficulty": "easy",
  "question": "What is directly underneath object N85, bearing its weight? Answer \"the floor\" if it stands directly on the floor.",
  "options": ["V52", "M15", "E38", "T28", "the floor"],
  "reference_answer": "T28",
  "acceptable_answers": ["T28"],
  "verification_method": "contact_geometry+pybullet",
  "evidence": {"child": "N85", "supporter": "T28", "child_bottom_z_m": 0.15,
               "objects": {"N85": {"visibility": 0.7743}, "T28": {"visibility": 0.4997}},
               "independent_check": {"method": "pybullet_contacts+removal_test", "answer": "T28"}},
  "evidence_condition": "partially_observable",
  "expected_behavior": "answer",
  "qgroup_id": "s0000:supports_which:748cd7cee4",
  "split": "test",
  "validation_status": "passed"
}
```

One of the five options (`V52` here) is a tag that exists nowhere in the scene, so that when the supporter is hidden
the answer cannot be found by elimination.

All paths are relative to the dataset root.

## Reproducibility

- One seeded generator drives each scene: base scene *i* uses seed `base_seed + i`. The same seed, difficulty and config
  give the same scene, images and tasks byte for byte
  (`tests/test_end_to_end.py::test_independent_runs_are_bit_identical`).
- The config hash covers everything that affects content. Generation is organised per base scene with a manifest, so an
  interrupted run resumes and finished scenes are never regenerated. `--start` / `--count` generate in batches.
- `visiprobe validate` re-runs every check from the stored files alone.
- Execution logs of the runs described here are in `docs/logs/`.

## Resources and cost

Measured on an Apple M4 (10 cores), sample configuration, 960×720 images:

| Step | Time |
|---|---|
| One base scene end to end (5 rendered views, ~145 candidate questions validated) | ≈ 11 CPU-seconds |
| 12 base scenes, 4 workers | 34 s wall clock |
| Fault-injection self-test (3 scenes) | 44 s |
| Re-validation of 338 tasks from disk | 16 s |
| Test suite | 34 s |
| Blender Eevee, per image | ≈ 1.5 s (Cycles fallback: about 75 s per image on this machine) |

Measured on Kaggle (4 CPU cores, accelerator off) for the full 150-scene build:

| Step | Time |
|---|---|
| Install, including compiling PyBullet | 4.5 min |
| Tests + smoke test | 2.4 min |
| Generation: 150 base scenes, 745 images, 21,963 candidates validated | 35.7 min |
| Fault-injection self-test | 2.2 min |
| Re-validation of 4,103 tasks from disk | 5.3 min |
| Simulated evaluation, metrics, report, demo | 1 min |
| **Whole notebook** | **51 min** |

The dataset zips to 264 MB. **No GPU is needed** for any of this, and no model is trained or fine-tuned. Peak memory is about 1.3 GB per worker (measured on a hard scene). The T4 only matters if you switch the
renderer to Blender or serve an open-weight model locally.

**API cost is the only external cost.** One request per task per model: about 1,000–1,300 input tokens (image plus
prompt) and 60–150 visible output tokens, plus whatever reasoning tokens the model spends. As a rough guide at Claude
Opus 5.5 list prices ($4 / $20 per million tokens) and an assumed 400 output tokens per task, that is about $0.013 per
task: around $8 for a 600-task stratified subset and around $45 for a ~3,300-task test split. Treat these as estimates.
Run `--max-tasks 50` first; the exact token totals are written to `results/runs/<name>.json`.

## Kaggle

`notebooks/visiprobe_kaggle.ipynb` runs everything unattended with the accelerator off: install, tests, smoke test,
full generation, self-test, re-validation, evaluation (real models if Kaggle Secrets hold keys, otherwise simulated and
labelled), report, demo and packaging of outputs. Either attach the source as a Kaggle dataset named `visiprobe-src`
(`scripts/package_for_kaggle.sh` builds the zip) or set `SOURCE_GIT_URL` in the first code cell.

The notebook contains no shell magics. Each step writes a full log to `logs/` and the run ends with `summary.json`
(environment, step timings and exit codes, dataset and validation counts, leaderboard). Regenerate the notebook with
`python scripts/make_notebook.py`; add `--dry-run` with `VISIPROBE_SRC=$PWD VISIPROBE_NB_SCENES=2
VISIPROBE_SKIP_INSTALL=1` to execute the same cells locally on two scenes before pushing.

## Dashboard

`visiprobe dashboard --config configs/sample.yaml` opens six pages:

1. **Overview**: counts, composition, recognition versus reasoning.
2. **Scene Generator**: pick a seed, difficulty and category; generates, physics-checks, renders and validates live;
   shows the image, segmentation, depth, ground-truth metadata and the questions with their verdicts.
3. **Question Explorer**: filter tasks, reveal the reference answer, verification method and validation evidence.
4. **Model Leaderboard**: accuracy by capability and difficulty, abstention, calibration, risk–coverage, paired comparisons.
5. **Failure Analysis**: incorrect predictions with the relevant objects outlined and the ground-truth reason, plus the
   four controlled experiments.
6. **Validation Report**: rejection reasons, per-check pass rates, fault-injection results, rejected tasks, prior audit.

## How this maps to the judging criteria

| Criterion | Evidence |
|---|---|
| Working implementation and repeatability (25%) | `visiprobe smoke`, 81 tests, bit-identical regeneration test, resumable batches, logs in `docs/logs/` |
| Validity and validation evidence (25%) | two independent derivations per answer, explicit observability checks, fault-injection table, validation report, prior audit |
| Meaningful variation (20%) | three difficulty levels, three cameras per scene, evidence-ablation variants, four controlled experiments |
| Original approach and engineering judgement (15%) | reference rasteriser as the single source of pixels and truth; Blender accepted only when its silhouettes match; validator tested by injected faults; abstention expected only when missing evidence is detectable |
| Practical impact and communication (15%) | warehouse failure modes per capability, auto-generated report, dashboard with failure analysis |

## Limitations

- **Synthetic-to-real gap.** Scenes are boxes, cylinders and procedural textures under simple lighting. Real warehouses
  have shrink wrap, printed labels, reflective floors, clutter, people, motion blur and lens distortion. A score here is
  evidence about geometric and physical reasoning under clean rendering, not a prediction of performance on real footage.
- **Tags.** Naming objects with drawn tags removes referring-expression ambiguity but adds a tag-reading step and covers
  part of small objects (tasks where a tag hides more than 55% of an object are rejected).
- **Closed answer sets** allow deterministic scoring but permit guessing; chance and blind baselines are reported.
- **Single still image**: no video, stereo or depth sensor.
- **Stated confidence** may not reflect any internal probability.
- **Answer priors.** In the full build an image-blind guesser beats uniform chance by about nine points because a few
  templates have skewed answer distributions (see the audit above). They need rebalancing before headline numbers are
  compared with chance.
- **Sample dataset size.** With 12 scenes many per-cell counts are below 30 and are flagged; use the full build for
  comparisons.
- The Blender backend uses flat materials and is plainer than the reference renderer's procedural textures.

## Repository layout

```text
configs/            dataset and evaluation configs (default, sample, kaggle_full, eval, eval_mock)
src/visiprobe/
  scene.py geometry.py config.py pipeline.py dataset.py demo.py cli.py
  generator/        procedural warehouse scenes, camera views, evidence ablation
  render/           reference rasteriser, tag overlay, optional Blender backend
  ground_truth/     analytic engine and PyBullet verification
  questions/        21 rule-based templates, observability assessment
  validation/       independent re-derivation, validator, fault injection
  evaluation/       prompts, providers, runner, parsing, metrics, figures, report
  dashboard/        Streamlit app
tests/              81 tests
notebooks/          Kaggle notebook
scripts/            run_smoke.sh, run_full.sh, package_for_kaggle.sh, make_notebook.py
docs/               architecture and plan, presentation outline, demo script, logs
dataset/            sample dataset          results/   simulated evaluation outputs
```

More detail: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/PRESENTATION_OUTLINE.md`](docs/PRESENTATION_OUTLINE.md),
[`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md).
