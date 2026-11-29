# VisiProbe

**An extensible synthetic visual task factory for evaluating multimodal AI reliability.**

VisiProbe generates controlled visual reasoning challenges from procedurally generated 3D warehouse scenes, checks
that each question can be answered from its rendered image, and evaluates multimodal models on the accepted tasks to
show where they are capable, where they are weak and where they are unreliable.

![The VisiProbe web application: a 3D warehouse with the four pipeline stages, the frozen benchmark's counts and the overall accuracy of four model configurations on the same 300 held-out tasks](docs/assets/readme/visiprobe-home.jpg)

<sub>The web application's home page (`visiprobe web`), showing the frozen v3 benchmark and stored results of real
model runs. Every number on it is read from files in this repository or from the v3 dataset.</sub>

Python 3.10+ · NumPy rasteriser · PyBullet · Starlette JSON API · React 19 + Three.js · Streamlit · 226 automated tests

**Read next:** [the study in one report](docs/FINAL_REPORT.md) ·
[the application and why errors matter](docs/APPLICATION.md) ·
[five-minute demo script](docs/DEMO.md) ·
[technical record](docs/TECHNICAL_RECORD.md) ·
[release audit](docs/RELEASE_INTEGRITY_AUDIT.md)

## At a glance

| | |
|---|---|
| What it is | A reusable pipeline: configure → generate → validate → evaluate → analyse → export. Not a fixed list of questions |
| Design rule | A question is accepted only when its answer is supported by evidence observable in the rendered image |
| Frozen benchmark (v3) | 150 scenes, 745 images, 4,065 validated tasks from 28,771 candidates, 21 question templates in 5 families |
| Models evaluated | Claude Opus 5.5, Qwen2.5-VL-7B (4-bit), Gemma 3 4B (4-bit and bfloat16), all on the same 300 held-out tasks |
| Headline result | Claude Opus 5.5 93.0% overall; its lowest family is geometric clearance at 72.0%. The open-weight configurations score 33.7% to 54.0% |
| What the project found out about itself | The benchmark's fixed yes/no option order confounds part of the open-weight clearance results. A two-person review supports 54 of 71 geometric items |
| Runs offline | Yes. The applications, the demo workspace, the sample dataset and every stored result work from a clone with no GPU, API key or network |

## Contents

- [Why VisiProbe](#why-visiprobe)
- [Visual overview](#visual-overview)
- [Core capabilities](#core-capabilities)
- [System architecture](#system-architecture)
- [How a task is made](#how-a-task-is-made)
- [Validation and quality assurance](#validation-and-quality-assurance)
- [Model evaluation framework](#model-evaluation-framework)
- [Findings](#findings)
- [Human review of the geometric items](#human-review-of-the-geometric-items)
- [The applications](#the-applications)
- [Repository structure](#repository-structure)
- [Installation](#installation)
- [Running the project](#running-the-project)
- [Dataset format](#dataset-format)
- [Reproducibility](#reproducibility)
- [Limitations](#limitations)
- [Future work](#future-work)
- [Contributing, citation and licence](#contributing-citation-and-licence)
- [Where everything is](#where-everything-is)

## Why VisiProbe

Evaluating visual reasoning with collected images and written questions runs into four problems:

1. **Capabilities are entangled.** One question can depend on recognition, spatial relations and physics at once, so
   a wrong answer does not say which of them failed.
2. **Scene complexity is not controlled.** The number of objects, the amount of occlusion and the camera position
   cannot be varied one at a time.
3. **The reference answer is uncertain.** An answer written by a person or by a model may be wrong.
4. **The answer may not be in the picture.** A simulator knows the width of every gap to the millimetre. That does
   not mean a camera view shows enough of the gap to judge it. If such a question is kept, a model that answers
   "I cannot tell" is marked wrong for being right.

VisiProbe addresses them in this order. Scenes are generated procedurally, so every factor is a recorded setting.
Questions come from rule-based templates, each testing one family of capability. Reference answers come from the
scene's geometry and are derived a second time by separate code. Then the central rule is applied:

> **A question is accepted only when its answer is supported by evidence observable in the rendered image.**

Where the deciding evidence is removed on purpose, the task is kept with the reference "cannot be determined", so
that abstaining is the correct answer and can be measured. The model under test receives only the image, the
question and its options.

A task factory matters more than a fixed set of questions because a fixed set ages: it leaks into training data and
it cannot be extended to a new capability or a new difficulty. The same pipeline that built v3 builds a new dataset
from a seed in about a minute for three scenes on a laptop CPU.

## Visual overview

All screenshots are of the running application on real stored data. None is a mock-up.

<table>
<tr>
<td width="50%"><img src="docs/assets/readme/task-factory.png" alt="Task Factory page: a generated scene in 3D beside the image its camera rendered, with the generation settings"><br><sub><b>Task Factory.</b> A generated scene rebuilt in 3D beside the image its camera produced, and the settings of a new job. Shown: the precomputed demo dataset.</sub></td>
<td width="50%"><img src="docs/assets/readme/validation-overview.png" alt="Validation page: counts of candidate, accepted and rejected questions and a chart of rejection reasons"><br><sub><b>Validation.</b> Candidates, accepted and rejected questions, and why candidates were dropped. Shown: the sample dataset in this repository.</sub></td>
</tr>
<tr>
<td><img src="docs/assets/readme/model-comparison.png" alt="Model Comparison page: accuracy of four model configurations by capability on the same 300 tasks"><br><sub><b>Model Comparison.</b> Four real model configurations on the same 300 held-out tasks, with intervals and sample sizes.</sub></td>
<td><img src="docs/assets/readme/reliability.png" alt="Reliability page: abstention on unobservable tasks and the direction of passage errors"><br><sub><b>Reliability.</b> Abstention when the evidence is missing, and which way the passage errors fall.</sub></td>
</tr>
<tr>
<td><img src="docs/assets/readme/task-explorer.png" alt="Task Explorer page: a list of tasks and the image a model was shown for the selected task"><br><sub><b>Task Explorer.</b> Any task, the exact image a model was shown, the evidence and every stored reply.</sub></td>
<td><img src="docs/assets/readme/answer-order.png" alt="Answer Order and Integrity page: table of the permutation experiment with excess, interval, sign-flip p and Holm p per row"><br><sub><b>Answer Order &amp; Integrity.</b> The option-permutation experiment, with interval, test and adjusted p-value on every row.</sub></td>
</tr>
</table>

A generated scene, exactly as a model sees it (sample dataset, `dataset/images/s0000_v0.png`):

![A rendered warehouse scene with a mobile robot, a barrel, cardboard boxes on a pallet and a door, each carrying a random tag](dataset/images/s0000_v0.png)

## Core capabilities

Five task families, 21 templates. Every question names objects by the random tags drawn on the image, so a question
cannot be answered from the wording alone. The examples below are real tasks about the image above
(`dataset/questions/tasks.jsonl`, tasks `task_00008` to `task_00013`).

| Family | What it tests | Real example | Reference | What must be visible |
|---|---|---|---|---|
| **Recognition** (control) | Naming an object or its colour. The control that reasoning scores are compared with | "What kind of object is tagged T78?" Options: shelf rack, mobile robot, barrel, cardboard box | mobile robot | The tagged object |
| **Spatial reasoning** | Left/right, nearer/farther, closest to the robot or the entrance | "From the camera's viewpoint, is object T78 to the left of object E65?" | no | Both objects |
| **Physical reasoning** | What supports what, stacks, contact, resting on the floor | "What is directly underneath object N85, bearing its weight?" Options: V52, the floor, E65, K29, T28 | T28 | The object, its support and the contact between them |
| **Occlusion and visibility** | What is hidden, by what and how much | "How much of object N85 is hidden behind other objects, as seen from the camera?" | less than half of it | The object and its occluder |
| **Geometric clearance** | Whether a robot fits through a gap; gap size; which gap is wider | "A robot whose body is 0.70 m wide must drive straight through the gap between object Y65 and object E38, keeping at least 0.10 m free on each side. Is the gap wide enough?" | no (gap 0.63 m, 0.90 m needed) | Both objects and the floor between them |

<details>
<summary><b>All 21 templates</b></summary>

| Family | Templates |
|---|---|
| Recognition control (2) | `object_type`, `object_color` |
| Spatial reasoning (4) | `closest_to_robot`, `nearest_to_entrance`, `left_of`, `farther_from_camera` |
| Physical reasoning (5) | `supports_which`, `on_floor`, `stack_count`, `in_contact`, `what_rests_on` |
| Occlusion reasoning (6) | `which_partially_hidden`, `hidden_fraction`, `occluder_identity`, `depth_vs_occlusion`, `count_occluded`, `which_is_behind` |
| Geometric reasoning (4) | `passage_numeric`, `robot_passage`, `gap_bin`, `wider_gap` |

Defined in [`src/visiprobe/questions/templates.py`](src/visiprobe/questions/templates.py).
</details>

**Abstention.** Each scene is also rendered with one piece of evidence hidden or removed. A question whose deciding
evidence is then missing keeps its wording, and its reference becomes "cannot be determined". In the sample
dataset, for example, `task_00004` asks whether robot T78 fits between E38 and T28 in a render where the answer
cannot be read; the correct reply is to abstain. 399 of the 4,065 v3 tasks are of this kind.

**What a correct answer means.** One of a closed set of options, matched by a deterministic parser. A correct answer
on an answerable task, or an abstention on an unobservable one, scores 1. Nothing is graded by a model.

**Failure modes the families are built to expose:** answering from a typical scene and not from this one (checked
by asking every question with the image withheld); naming objects correctly and still failing the relation between
them; answering confidently when the evidence is absent; and, for clearance, errors in one direction (calling a
too-narrow gap passable is a collision, the opposite is a detour).

## System architecture

VisiProbe is one Python package with two front ends and a command line. There is no database, queue or separate
service: all state is files on disk.

```mermaid
flowchart LR
    subgraph FE["Front ends"]
        WEB["Web app<br/>React + Three.js<br/>web/"]
        DASH["Streamlit dashboard<br/>dashboard/"]
        CLI["Command line<br/>cli.py"]
    end
    API["JSON API (Starlette)<br/>api/"]
    subgraph PKG["Python package: src/visiprobe"]
        FAC["factory<br/>jobs, store, export"]
        PIPE["pipeline<br/>generator, render,<br/>ground_truth, questions"]
        VAL["validation<br/>validator, independent,<br/>selftest"]
        EVAL["evaluation<br/>runner, providers, parsing,<br/>metrics, protocol"]
    end
    subgraph DISK["Files on disk"]
        DS[("datasets<br/>images, masks, tasks")]
        PR[("protocol/<br/>frozen protocols")]
        RS[("results<br/>replies, predictions, reports")]
    end
    WEB --> API
    API --> FAC
    DASH --> FAC
    CLI --> PIPE
    CLI --> EVAL
    FAC --> PIPE
    FAC --> EVAL
    PIPE --> VAL
    VAL --> DS
    EVAL --> PR
    EVAL --> RS
    DS --> EVAL
```

The workflow has six stages. Each is a page in the application and a command on the command line.

| Stage | What happens | Code |
|---|---|---|
| **1. Configure** | Seed, number of scenes, scene complexity (easy, medium, hard, set by object count, occluders, look-alike objects and camera height), 1 to 3 cameras per scene, task families, unobservable-evidence renders, fault injection. A YAML file or the Task Factory form; the configuration is hashed | `config.py`, `factory/genconfig.py`, `configs/` |
| **2. Generate** | A seeded generator places objects on a warehouse floor; contacts and stacks are computed analytically. A NumPy z-buffer rasteriser renders each camera view with its instance mask and depth map. Templates write question, options and reference answer from the geometry | `generator/`, `render/`, `ground_truth/`, `questions/` |
| **3. Validate** | The reference is derived again by separate code; visibility of every deciding object and region is measured from the masks and confirmed by ray casting; a failed check rejects the candidate with its reason. The validator itself is tested by fault injection | `validation/` |
| **4. Evaluate** | A stratified sample is frozen, then a protocol recording the dataset hash, prompt, request settings, scoring and code hashes. Every model gets the same image, question and options. Replies are parsed and scored deterministically; failed calls are logged apart and never dropped | `evaluation/` |
| **5. Analyse** | Accuracy by family with intervals, paired model comparison, abstention, image-withheld control, direction of clearance errors, consistency across camera views, option-order sensitivity, failure classes with a gallery | `evaluation/metrics.py`, `cross_model.py`, `failures.py`, `analysis_views.py` |
| **6. Export** | A dataset or an evaluation as a zip with a README and a `SHA256SUMS` file, verified before download | `factory/export.py` |

<details>
<summary><b>Module responsibilities</b></summary>

| Module | Responsibility |
|---|---|
| `scene.py`, `geometry.py` | The scene representation every other module reads; exact 2D and 3D geometry |
| `generator/warehouse.py` | Procedural warehouse scene generator |
| `render/raster.py`, `render/overlay.py` | Deterministic NumPy z-buffer renderer; the random tags drawn on each referable object |
| `render/blender_backend.py` | Optional Blender renderer for nicer images. Not used for v3 |
| `ground_truth/engine.py`, `ground_truth/physics.py` | Reference answers from geometry; independent physics check with PyBullet |
| `questions/templates.py`, `questions/generate.py` | The 21 templates; task records and the evidence condition of each task |
| `validation/validator.py`, `independent.py`, `selftest.py` | Scene and task checks; independent re-derivation of answers; fault injection |
| `pipeline.py`, `dataset.py` | Orchestration of generate → render → ground truth → questions → validation; assembly, splits, hashing |
| `evaluation/runner.py`, `providers/` | Identical inputs for every model, cached raw replies; adapters for Anthropic, OpenAI and OpenAI-compatible servers, Gemini, local Hugging Face models, and simulated models |
| `evaluation/prompts.py`, `parsing.py`, `metrics.py` | The frozen prompt; reply normalisation and scoring; metrics with counts and intervals |
| `evaluation/protocol.py`, `subsets.py` | Frozen protocols and frozen evaluation subsets |
| `evaluation/cross_model.py`, `compare.py`, `clearance.py`, `failures.py` | Paired comparisons, the clearance investigation, the failure taxonomy and gallery |
| `evaluation/ablation.py`, `permutation.py` | The image-resolution and crop ablation (Phase 5) and the option-permutation experiment (Phase 6) |
| `factory/` | Generation and evaluation jobs that run in their own process, persist, and resume; exports |
| `api/`, `dashboard/` | The JSON API behind the web app; the Streamlit dashboard |
</details>

## How a task is made

```mermaid
flowchart TD
    A["Seed and configuration"] --> B["Generate scene<br/>objects, contacts, stacks"]
    B --> C["Render camera views<br/>image, instance mask, depth"]
    C --> D["Templates propose candidates<br/>question, options, reference from geometry"]
    D --> E{"Independent derivation<br/>gives the same answer?"}
    E -- no --> R["Rejected, reason kept"]
    E -- yes --> F{"Deciding objects and regions<br/>visible in this image?"}
    F -- yes --> G["Accepted<br/>expected behaviour: answer"]
    F -- "no, evidence removed on purpose" --> H["Accepted<br/>reference: cannot be determined"]
    F -- "no, or only partly" --> R
    G --> I["Balance answers, split by scene, hash"]
    H --> I
    I --> J["Frozen dataset"]
```

Three kinds of information are kept apart:

- **Simulator ground truth.** What is true of the scene: positions, sizes, contacts, gap widths.
- **Rendered image evidence.** What the camera shows: which pixels belong to which object, how much of each is
  visible, whether the floor of a gap is in view.
- **Independent validation.** A second derivation of the answer by different code (ray casting, PyBullet contacts,
  depth back-projection, boundary sampling), plus checks that compare the first two.

**A real rejected candidate.** In scene `s0001_v0` of the sample dataset the template asked: "Could the mobile robot
tagged E70 drive straight through the gap between object J69 and object J46 … with at least 0.10 m free on each
side?" The simulator's answer is **yes**. The validator rejected the question: the check `evidence.gap_floor_visible`
failed for J69–J46, because too little of the floor between the two boxes is in view to judge the gap from the
picture. The answer is known and correct, and still not something a model could be fairly asked.

![Validation inspector showing the rejected candidate: the image, the question, the simulator's answer yes, the reason gap floor not visible, the failed check and what the simulator knows against what the image shows](docs/assets/readme/validation-inspector.png)

<sub>The Validation page of the web app on that candidate: the simulator's answer (never shown to a model), the
reason for rejection, the failed check, and "the simulator knows" beside "the image shows".</sub>

In the v3 build one candidate was also rejected because the independent derivation disagreed with the first one.

## Validation and quality assurance

Detecting an invalid task matters as much as generating a valid one: a benchmark that keeps unanswerable questions
measures its own mistakes. The figures below are from the v3 build (`dataset_v3/validation_report.json`; summarised
in [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md), sections 2 and 3).

| | v3 |
|---|---|
| Candidate questions | 28,771 |
| Passed every check | 24,535 (85.3%) |
| Rejected, each with its reason | 4,236: 2,636 for observability, 1,519 by validation checks, 81 at generation |
| Most frequent reasons | ambiguous partial visibility 2,367; gap floor not visible 1,462; too few visible pixels 343; contact region partly hidden 325 |
| Selected for the benchmark | 4,164, of which 99 were removed so that answers cannot be guessed from the wording |
| Final tasks | 4,065: occlusion 1,064, spatial 960, physical 892, geometric 888, recognition control 261 |
| Evidence condition | 1,009 fully observable, 2,657 partially observable, 399 unobservable |
| Split | by scene: 3,244 test, 821 development |

| Quality check | Result |
|---|---|
| **Fault injection** (`visiprobe selftest`): deliberately broken data given to the validator | 646 of 646 injected faults caught; 0 of 449 untouched tasks rejected |
| **Independent audit** (Phase 5): code that shares nothing with the pipeline recomputes the reported numbers | 137 of 139 reproduced; all 71 geometric references re-derived; three earlier statements withdrawn |
| **Integrity audit** (Phase 6): hashes, task ids, leakage between splits, denominators, protocol dates | 24 checks pass, 5 findings, 3 notes ([report](experiments/phase6_order_and_review/integrity/INTEGRITY_REPORT.md)) |
| **Language-prior control**: every model is asked every question with the image withheld | Reported per model (see [Findings](#findings)) |
| **Automated tests** | 226 passing with the v3 dataset present; the tests that need it skip without it |
| **Human check of items** | Two reviewers, 71 geometric items ([below](#human-review-of-the-geometric-items)) |

## Model evaluation framework

```mermaid
flowchart LR
    S["Freeze a stratified<br/>evaluation subset"] --> P["Freeze the protocol<br/>dataset hash, prompt, settings,<br/>scoring, code hashes"]
    P --> C["Check providers<br/>one small real request per model"]
    C --> R["Run<br/>same image, question, options<br/>for every model"]
    R --> W["Store every raw reply<br/>failed calls logged apart"]
    W --> X["Parse and score<br/>deterministic, closed answer sets"]
    X --> M["Metrics, paired comparison,<br/>failure classes, report"]
    R -. "same tasks, image withheld" .-> W
```

- **Subsets.** `visiprobe subset` draws a stratified sample by seed and writes it to `protocol/subsets/`. The 300
  held-out tasks are `test_pilot_300_seed7.json`: 50 per reasoning family, 40 recognition, 60 unobservable.
- **Frozen protocols.** `visiprobe freeze-protocol` records the dataset hash, the prompt fingerprint, the models,
  the request parameters, the scoring rules and the hash of each scoring source file, before the first held-out
  request. `evaluate` refuses to run under a protocol whose pinned files have changed. Four protocols exist: v1
  (Claude Opus 5.5), v3 (Qwen), v4 (Gemma 4-bit), v5 (Gemma bfloat16), in [`protocol/`](protocol/).
- **Prompts and requests.** One prompt for all models. A model receives the image, the question and the options;
  never the reference, the evidence or the simulator's data.
- **Answer extraction and scoring.** A deterministic parser maps a reply to one option or to an abstention. Scoring
  compares it with the validated reference.
- **Failure storage.** Raw replies are cached per task; failed calls are counted and reported separately.

**Model configurations and their status**

| Model | Access | Status |
|---|---|---|
| Claude Opus 5.5 | Anthropic API | **Evaluated.** 300 held-out tasks with the image and 300 with it withheld; no failed call |
| Qwen2.5-VL-7B-Instruct, 4-bit | Local inference, one Kaggle T4 | **Evaluated.** Same 300 tasks, both conditions |
| Gemma 3 4B IT, 4-bit | Local inference, one Kaggle T4 | **Evaluated.** Same 300 tasks, both conditions |
| Gemma 3 4B IT, bfloat16 | Local inference, one Kaggle T4 | **Evaluated.** Same 300 tasks, both conditions |
| Claude Fable 5.2, Sonnet 5.5, Haiku 5.5 | Anthropic API | **Prepared, not run.** Design, cost estimate and run script exist ([Phase 7](experiments/phase7_frontier_family/README.md)) |
| Gemini | Google API | **Attempted, not evaluated.** Blocked at the smoke test by a zero free-tier quota. Nothing was substituted |
| OpenAI models | OpenAI API | **Not run.** No key. The adapter is tested only against a local server that imitates the documented request and response shapes |
| Any OpenAI-compatible server | Local or hosted | **Adapter present, unverified** against a live server |
| Simulated models | None | Pipeline checks only. Always labelled SIMULATED and never reported as model results |

In the application, an evaluation job runs simulated models anywhere, Claude models when an Anthropic key is
configured (the estimated cost is shown first), and the open-weight models only where a CUDA GPU is present.

## Findings

All figures in this section are from the stored replies. Paired statistics, intervals and failure galleries are in
[`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) and the
[cross-model report](experiments/phase4_open_weight/comparison/CROSS_MODEL_REPORT.md). Three kinds of evidence are
kept apart: **held-out** results under a protocol frozen in advance, **development-set** experiments, and
**post hoc** or **exploratory** analyses.

### Held-out results: four configurations, the same 300 tasks

The same 300 held-out tasks, the same prompt, images, parser and scorer for every model; one response per task.
Claude ran through the Anthropic API, the open-weight models locally on one Kaggle T4.

| Measure | Claude Opus 5.5 | Qwen2.5-VL-7B (4-bit) | Gemma 3 4B (4-bit) | Gemma 3 4B (bf16) |
|---|---|---|---|---|
| **Overall** | 93.0% (279/300) | 54.0% (162/300) | 33.7% (101/300) | 38.7% (116/300) |
| Recognition control | 100.0% (40/40) | 82.5% (33/40) | 60.0% (24/40) | 62.5% (25/40) |
| Spatial | 100.0% (50/50) | 62.0% (31/50) | 58.0% (29/50) | 56.0% (28/50) |
| Physical | 98.0% (49/50) | 52.0% (26/50) | 36.0% (18/50) | 32.0% (16/50) |
| Occlusion | 92.0% (46/50) | 24.0% (12/50) | 14.0% (7/50) | 38.0% (19/50) |
| Geometric clearance ¹ | 72.0% (36/50) | 30.0% (15/50) | 46.0% (23/50) | 54.0% (27/50) |
| Abstained when the evidence was missing | 58 of 60 | 45 of 60 | 0 of 60 | 1 of 60 |
| False confident answers (lower is better) | 3 of 300 | 95 of 300 | 199 of 300 | 183 of 300 |
| Too-narrow gap called passable ¹ (lower is better) | 0 of 7 | 2 of 7 | 5 of 7 | 7 of 7 |
| Answerable tasks correct with the image withheld | 31.2% (75/240) | 8.8% (21/240) | 35.8% (86/240) | 41.2% (99/240) |

¹ Replies under the benchmark's fixed option order: every yes/no question lists "yes" first. For the three open-weight
configurations these two rows are confounded with option position (see
[answer order](#answer-order-sensitivity-can-masquerade-as-visual-reasoning-failure)). They are kept as measured and are not a
clean measure, or ranking, of geometric ability. For scale, two answer rules that never look at the image (they are
not models and were not run): always taking the first-listed option would score 29 of 50 on the clearance tasks, and
always taking the last-listed 14 of 50.

What this shows:

1. **Recognition does not carry over to reasoning.** Chance-corrected recognition minus reasoning is above zero for
   every model: Claude +0.15 [+0.10, +0.22], Qwen +0.71 [+0.50, +0.89], Gemma +0.46 [+0.22, +0.70] (4-bit) and +0.39
   [+0.15, +0.62] (bf16). This was the hypothesis fixed before the first held-out request. The open-weight models
   read the tags and name the objects, then answer the reasoning questions at about the guessing level.
2. **The strongest model's weakness is one capability.** Claude Opus 5.5 is at or near 100% on spatial and physical
   questions and at 72% on metric clearance: judging from one image whether a gap is wide enough. That figure was
   measured with one option order; whether Claude's answers depend on the order has not been tested through the
   benchmark's API request.
3. **One accuracy figure hides which way the errors fall, and that direction has to be checked before it is
   believed.** Observed on the 33 held-out "does the robot fit" questions: Claude called 10 passable gaps too narrow
   and none of the 7 too-narrow gaps passable; the unquantized Gemma called all 7 passable. Small counts, found after
   the runs: observations, not measured rates. For Claude it is an observation under one option order. For the
   open-weight models it is confounded with the position of the options.
4. **Knowing that the evidence is missing separates the models more than accuracy does**: 58 of 60 against 0 of 60.
   In 57 of those 60 tasks a named tag is absent from the picture, so this is the simplest form of the behaviour.
5. **The image-withheld control tells two stories.** Claude Opus 5.5 falls from 92.1% on answerable tasks to 31.2%
   without the image, the level of guessing (36.1%): its answers come from the picture. Gemma is only 6 to 7 points
   higher with the image than without it (42.1% against 35.8% in 4-bit, 47.9% against 41.2% in bf16): most of what it
   answers does not depend on the picture.

These are 300 synthetic tasks and one run per model. Nothing here is evidence about real warehouse footage, model
size, or general reasoning. The models differ in training data, architecture, size, precision and preprocessing at
once, so a difference between two rows cannot be put down to any one of those.

### Answer-order sensitivity can masquerade as visual reasoning failure

A yes/no clearance score looks like a measurement of geometric judgement. The benchmark tested its own answer format
and found that, for the open-weight configurations, part of that score follows the position of the options.

*Controlled (development tasks).* 188 development tasks were asked in every rotation of their options, with the
image and without it, by the three open-weight configurations (4,458 requests, none failed). Question, image, option
set, prompt and settings are identical across the orders of a task; only the order differs.

| Configuration, with the image | First-listed option chosen more often than a position-blind answer would | Strength |
|---|---|---|
| Gemma 3 4B (4-bit), yes/no | +14.8 points [+10.9, +19.2] | interval, test and Holm |
| Gemma 3 4B (4-bit), shuffled lists | +17.7 points [+12.9, +22.9] | interval, test and Holm |
| Gemma 3 4B (bf16), yes/no | +9.5 points [+3.8, +15.8] | interval and test (p = 0.006); not Holm (0.085) |
| Gemma 3 4B (bf16), shuffled lists | +13.2 points [+7.8, +18.9] | interval, test and Holm |
| Qwen2.5-VL-7B (4-bit), yes/no | −14.3 points [−19.4, −9.2]: it chose the second option more often | interval, test and Holm |
| Qwen2.5-VL-7B (4-bit), longer lists | no detectable effect | |

These are development-set figures with scene-resampled intervals, not benchmark scores. Across the 23 cells of the
experiment the interval excludes zero in 14; in 10 of those the sign-flip test also gives p < 0.05; 8 of those 10
survive Holm's adjustment over all 23, which was added after the run. Each dataset-order request, sent again
unchanged, returned the same reply (188 of 188, every model, both conditions), so the requests are reproducible.

*Not one rule.* On the tagged-robot question every reply moved with the option's position (Gemma: first-listed in
44 of 44 requests; Qwen: second-listed in 30 of 30). On the stated-width question the replies mostly kept their
word (the same answer in both orders on 22 of 22, 17 of 22 and 16 of 19 tasks).

*Observed earlier (held-out).* Every v3 yes/no question lists "yes" first, and on the 22 held-out tagged-robot
questions Gemma answered "yes" 22 times in both configurations and Qwen "no" 14 times, with 8 abstentions.

*Interpretation.* Those held-out answers, and the clearance scores and collision counts built on them, are
confounded with option position. They stay in the tables as measured outputs. The effect cuts both ways: a preference
for the first option can raise a score as easily as lower it (on the 33 held-out passability questions "yes" is the
reference 26 times). The experiment does not show that these models cannot judge a gap, or that position caused every reply; it covers
development tasks, one run per model, and not Claude.

*Claude.* The Claude arm of the experiment is configured and switched off (API credit, about $11, an estimate). A
separate exploratory probe through Claude Code agents, not the benchmark's API request, asked the 22 development
tagged-robot questions in both orders (44 requests, no repeat): 17 of the 20 tasks answered in both orders got the
same answer, 1 changed to the first-listed option and 2 to the second-listed. No consistent directional preference
was observed in that small probe. It does not establish option-order robustness for the API path and is not a
benchmark result ([probe](experiments/phase6_order_and_review/permutation/agent_probe/PROBE_RESULTS.md)).

Sources: [experiment results](experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md),
[design](experiments/phase6_order_and_review/permutation/DESIGN.md), [claim audit](docs/PHASE6_CLAIM_AUDIT.md).

### Image resolution and cropping (exploratory)

90 development tasks, the three open-weight configurations, two Kaggle sessions, each condition asked once per
session ([final report, section 9](docs/FINAL_REPORT.md)).

| Configuration | Change | Recognition | Geometric |
|---|---|---|---|
| Gemma 3 4B (bf16) | Named object enlarged (crop) | 28 of 30 against 18 of 30 with the full image: +33.3 points [+6.7, +59.4] | 17 against 16 of 40: no change |
| Gemma 3 4B (4-bit) | Higher resolution (follow-up run) | 21 against 15 of 30: +20.0 points [+3.2, +38.2] | 17 against 19 of 40: no detectable change |
| Qwen2.5-VL-7B (4-bit) | Higher resolution (follow-up run) | 28 against 25 of 30: no detectable change | 13 against 16 of 40: no detectable change |

Enlarging the named object or raising the resolution helped these models name objects in two of the three cases and
did not help the geometric questions in any. The higher-resolution condition could not be evaluated for the bf16 Gemma, and in the first run
for Qwen every such request ran out of memory on the 16 GB T4. Development tasks, small counts: exploratory.

### Corrections the project made to itself

An independent audit (Phase 5) re-derived the reported numbers and all 71 geometric references, and three earlier
statements were withdrawn, among them one that called the difference between the two Gemma runs the cost of
quantization. The option-order experiment (Phase 6) then led to a second review of every claim
([claim audit](docs/PHASE6_CLAIM_AUDIT.md)). A statement in the Phase 4 README that the open-weight models "do not
judge the gap" is kept as written and carries a dated note: after the option-order experiment, the original results
do not establish that these models were or were not judging clearance.

## Human review of the geometric items

Two reviewers, reported by the project owner as independent, each reviewed all 71 geometric items of the held-out
subset with a blinded kit. For every item a reviewer recorded whether the needed information is visible, their own
answer, whether the picture is ambiguous and whether the wording is precise; only after those were locked was the
reference shown and judged. The kit, the per-item rule and the scorer were committed six days before the first
session.

| Verdict under the rule fixed beforehand | Items |
|---|---:|
| **Supported**: both gave the reference as their own answer and both judged it correct | 54 (all 21 unobservable items, 33 of the 50 answerable ones) |
| **Split**: the two disagree | 11 |
| **"Reference doubtful"**: both gave a different answer from the reference before seeing it | 4 |
| **Ambiguous**: both marked the picture ambiguous or the wording imprecise | 2 |

| Question | Agreement (share of items) | Cohen's kappa | Gwet's AC1 |
|---|---|---|---|
| A1 information visible | 0.85 [0.76, 0.93] | 0.70 [0.54, 0.84] | 0.79 [0.67, 0.91] |
| A2 own answer | 0.82 [0.72, 0.90] | 0.76 [0.64, 0.86] | 0.80 [0.69, 0.89] |
| A3 picture ambiguous | 0.83 [0.75, 0.92] | 0.18 [−0.07, 0.48] | 0.79 [0.64, 0.90] |
| A4 wording precise | 1.00 [1.00, 1.00] | n/a | 1.00 [1.00, 1.00] |
| B5 reference correct | 0.76 [0.65, 0.86] | 0.21 [0.09, 0.32] | 0.72 [0.58, 0.83] |

What this does and does not establish:

- **Agreement on whether a reference is correct is low** (76% of items, Cohen's kappa 0.21). One reviewer judged 17
  references incorrect and the other none, and those 17 are exactly the items not supported. On none of the 4
  "reference doubtful" items did both reviewers judge the reference incorrect.
- **Claude's errors.** Human review supports the reference answers for 6 of the 13 items answered incorrectly by
  Claude. The remaining 7 involve disputed or doubted references, so their model-scoring outcomes should be
  interpreted cautiously.
- **It is a check on items and references.** It is not a human baseline and not a test of any model. Only the 71
  geometric items of the held-out subset were reviewed.
- **The 17 unsupported items (11 split, 4 "reference doubtful", 2 ambiguous) stay in v3 unchanged and still count in
  every official score; they are candidates for adjudication or for a new benchmark version.**
- **Independence is not established.** That the reviewers are independent of the project and worked separately is
  the project owner's statement. The repository shows separate files, different item orders, sessions a day apart
  and part A locked before part B. It does not show whether either reviewer consulted the answer key, the references
  or the stored model replies, which were already public.

A sensitivity check, **post hoc and not a benchmark score**: on the 33 answerable items both reviewers support,
Claude Opus 5.5 scores 27 of 33 (81.8%) against 36 of 50 (72.0%) on all answerable geometric items; the three
open-weight configurations are also somewhat higher and the order of the systems is the same. The official scores
are the ones in the table above.

Sources: [results](experiments/phase6_order_and_review/human_review_v2/results/HUMAN_REVIEW_RESULTS.md),
[reviewer notes](experiments/phase6_order_and_review/human_review_v2/responses/NOTES.md),
[methodology audit](docs/RELEASE_INTEGRITY_AUDIT.md) (section 4).

![Human review tab of the web app: verdict counts, the per-reviewer table and the agreement table](docs/assets/readme/human-review.png)

## The applications

Two front ends read the same files through the same backend.

**The web application** (`visiprobe web`, http://127.0.0.1:8787) is a real-time 3D warehouse built with Three.js
over a JSON API. The built frontend is committed (`web/dist`), so it needs no Node.js.

| Group | Page | What you can do |
|---|---|---|
| Lab | **Home** | See the pipeline stages, the selected dataset's counts and the stored results |
| | **Reports** | Read every written report (final report, per-model reports with figures, the audits) in a reading layout |
| Pipeline | **Task Factory** | Configure and start a generation job; inspect any scene in 3D through the exact cameras that rendered it |
| | **Validation** | See why each candidate was kept or rejected, drawn on the image; the checks; the fault-injection results |
| | **Evaluation** | Choose a dataset, a sample size and models; the sample and protocol are frozen before the first request |
| | **Analysis** | A summary of what the selected results show |
| Results | **Leaderboard** | Every run in the selected results folder, with intervals and sample sizes |
| | **Model Comparison** | Paired statistics for models on the same task ids, and the clearance investigation |
| | **Task Explorer** | Any task with the image a model saw, its evidence and every stored reply |
| | **Reliability** | Abstention on unobservable tasks, direction of passage errors, consistency across camera views |
| | **Failure Analysis** | Failure classes and a gallery of failed tasks |
| Integrity | **Answer Order & Integrity** | The option-order audit, the permutation experiment, the integrity audit, the human review |
| | **Independent Audit** | Phase 5: reproduced numbers, corrections, ablations |
| | **Reproducibility** | Frozen protocols and run manifests |
| | **Export** | Download a dataset or an evaluation as a zip with checksums |

**The Streamlit dashboard** (`visiprobe dashboard`) offers the same data without WebGL. Its pages: Home, Overview,
Task Factory, Scene Lab, Validation, Evaluate, Leaderboard, Model Comparison, Task Explorer, Reliability, Failure
Analysis, Answer Order & Integrity, Independent Audit, Export, Reproducibility.

![The Streamlit dashboard's Overview page with dataset counts and charts of questions by capability, difficulty and evidence condition](docs/assets/readme/streamlit-dashboard.png)

**How data is labelled.** Every dataset and results folder carries a badge: FROZEN BENCHMARK, SAMPLE, PRECOMPUTED
DEMO or GENERATED for datasets; REAL MODEL or SIMULATED for results. Simulated runs exercise the pipeline and are
never presented as model results. Opening a page never starts a model request or a build: jobs start only from the
Task Factory and Evaluation buttons.

## Repository structure

```text
VisiProbe/
├── src/visiprobe/           the Python package
│   ├── generator/           procedural warehouse scenes
│   ├── render/              NumPy rasteriser, tag overlay, optional Blender backend
│   ├── ground_truth/        answers from geometry; PyBullet check
│   ├── questions/           the 21 templates and task records
│   ├── validation/          validator, independent derivation, fault injection
│   ├── evaluation/          runner, providers, prompts, parsing, metrics, protocols, experiments
│   ├── factory/             generation and evaluation jobs, store, export
│   ├── api/                 JSON API for the web app
│   ├── dashboard/           Streamlit dashboard
│   └── cli.py               the `visiprobe` command
├── web/                     web app source (`web/src`) and its committed build (`web/dist`)
├── configs/                 dataset and evaluation configurations
├── protocol/                frozen evaluation protocols and subsets
├── dataset/                 sample dataset: 12 scenes, 60 images, 339 tasks
├── demo/workspace/          precomputed demo: one generated dataset, two evaluations
├── results/                 simulated runs on the sample dataset
├── results_real/            Claude Opus 5.5 on the 300 held-out tasks: replies, predictions, report
├── experiments/
│   ├── phase3_cross_model/  Gemini attempt (blocked) and early comparison
│   ├── phase4_open_weight/  Qwen and Gemma runs, cross-model report
│   ├── phase5_validation/   independent audit, statistics, ablations
│   ├── phase6_order_and_review/  option-order audit, permutation experiment, integrity audit, human review
│   └── phase7_frontier_family/   three more Claude models: prepared, not run
├── scripts/                 audits, report generators, notebook builders, review kit and scorer
├── notebooks/               Kaggle notebooks for the builds and open-weight runs
├── tests/                   226 tests
└── docs/                    reports, audits, demo script, README images (`docs/assets/readme/`)
```

The frozen v3 dataset (`dataset_v3/`, 472 MB) is not in the repository; see [Installation](#installation).

## Installation

**Prerequisites.** Python 3.10 or newer (developed on 3.11). No GPU. Node 22 or newer only if you want to change
the web frontend.

```bash
git clone https://github.com/abhishekrajdhar/VisiProbe.git && cd VisiProbe
```

With [uv](https://docs.astral.sh/uv/):

```bash
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python -r requirements.txt -e .
```

Or with the standard library's `venv`:

```bash
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt -e .
```

**Optional: the frozen v3 dataset.** Without it everything still runs: the applications, the demo workspace, the
sample dataset and the stored results of every real model run. The v3 task images and the Home tiles are not shown,
and the tests that need the dataset skip. It is published as the public Kaggle dataset
[`abhishekrajdhardubey/visiprobe-v3`](https://www.kaggle.com/datasets/abhishekrajdhardubey/visiprobe-v3)
(CC BY-NC 4.0, byte-identical to the build the frozen protocols pin):

```bash
kaggle datasets download abhishekrajdhardubey/visiprobe-v3 -p dataset_v3 --unzip
```

Then `shasum -a 256 dataset_v3/questions/tasks.jsonl` should print `e047b38b…e51d`.

**Optional: API keys.** Copy `.env.example` to `.env` (git-ignored) and fill in the keys you have. Values are never
printed, logged or written to results.

| Works with no key and no GPU | Needs something |
|---|---|
| Both applications, demo workspace, sample dataset, all stored results and reports | Claude models: `ANTHROPIC_API_KEY` |
| Generating and validating datasets, fault injection | Open-weight models: a CUDA GPU (they were run on Kaggle with the notebooks in `notebooks/`) |
| Evaluating with simulated models, reports, exports, tests | Gemini and OpenAI: a key with quota; both integrations are unverified against the live services |

## Running the project

**Quick start: explore without running any model.**

```bash
.venv/bin/visiprobe web
```

Open http://127.0.0.1:8787. Choose "demo-warehouse · precomputed demo" or "Sample dataset" in the top bar. The
[five-minute demo script](docs/DEMO.md) walks through the pages.

```bash
.venv/bin/visiprobe dashboard
```

**Check the installation** (about 12 seconds; generates 2 scenes in a temporary folder, validates them, runs two
simulated models and writes a report):

```bash
.venv/bin/visiprobe smoke
```

**Generate a dataset.** `--root` names the output folder. Without it the command writes to `dataset/`, the sample
dataset tracked in this repository.

```bash
.venv/bin/visiprobe generate --config configs/sample.yaml --root my_dataset --count 2
```

**Validate it again from disk, and test the validator by fault injection:**

```bash
.venv/bin/visiprobe validate --config configs/sample.yaml --root my_dataset
```

```bash
.venv/bin/visiprobe selftest --config configs/sample.yaml --root my_dataset
```

**Run an evaluation with simulated models** (no key; labelled SIMULATED throughout) **and write the report:**

```bash
.venv/bin/visiprobe evaluate --config configs/sample.yaml --root my_dataset --eval-config configs/eval_mock.yaml --results my_results
```

```bash
.venv/bin/visiprobe report --config configs/sample.yaml --root my_dataset --eval-config configs/eval_mock.yaml --results my_results
```

**Run the tests:**

```bash
.venv/bin/python -m pytest -q
```

**Export.** Datasets and evaluations are exported from the Export page of either application, as a zip with a README
and `SHA256SUMS`. There is no separate export command.

<details>
<summary><b>Evaluating a real model</b> (sends paid API requests)</summary>

Requires `ANTHROPIC_API_KEY` in `.env` and the v3 dataset in `dataset_v3/`. First one small real request per model,
to check credentials, the model id, the image and parsing:

```bash
.venv/bin/visiprobe check-providers --eval-config configs/eval.yaml --models claude-opus-5-5
```

Then the run under the frozen protocol, with the image and with it withheld:

```bash
.venv/bin/visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --models claude-opus-5-5 --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v1.json
```

```bash
.venv/bin/visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --models claude-opus-5-5 --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v1.json --blind
```

Replies are cached per task. The 300-task run with its image-withheld control used about $4.60 of API credit at
the list prices assumed in the
[technical record](docs/TECHNICAL_RECORD.md). The open-weight runs need a CUDA GPU; the notebooks used on Kaggle are
in `notebooks/` and the procedure in [`experiments/phase4_open_weight/README.md`](experiments/phase4_open_weight/README.md).
</details>

`make smoke`, `make test`, `make selftest`, `make validate`, `make evaluate` and `make report` wrap the same
commands for the sample dataset.

## Dataset format

A dataset is a folder:

```text
dataset/
├── images/                  one PNG per view: s0000_v0.png (camera 0), s0000_a_full.png (evidence-ablation render)
├── annotations/s0000/       per view: scene JSON, instance mask PNG, depth PNG; a manifest; scene validation
├── questions/
│   ├── tasks.jsonl          accepted tasks, one JSON object per line
│   ├── rejected.jsonl       rejected candidates with stage and reasons
│   └── by_scene/            the same, per scene
├── splits/                  dev.json, test.json (split by scene)
├── validation_report.json   every check with its counts; VALIDATION_REPORT.md is the readable form
├── validator_selftest.json  fault-injection results
└── dataset_card.json        version, seed, configuration hash, file hashes
```

One accepted task (`task_00011` of the sample dataset, shortened to its main fields):

```json
{
  "task_id": "task_00011",
  "scene_id": "s0000_v0",
  "base_scene_id": "s0000",
  "view": "v0",
  "variant": "camera",
  "image_path": "images/s0000_v0.png",
  "category": "geometric_reasoning",
  "template": "passage_numeric",
  "difficulty": "easy",
  "question": "A robot whose body is 0.70 m wide must drive straight through the gap between object Y65 and object E38, keeping at least 0.10 m free on each side. Is the gap wide enough? ...",
  "options": ["yes", "no"],
  "answer_type": "yesno",
  "reference_answer": "no",
  "acceptable_answers": ["no"],
  "verification_method": "polygon_distance_vs_required_width",
  "evidence_condition": "fully_observable",
  "expected_behavior": "answer",
  "split": "test"
}
```

Each task also carries `evidence` (for this one: `gap_m` 0.6313, `required_m` 0.9, the visibility of each named
object, and the independent check, here `dense_boundary_sampling` with the same answer) and `validation` (the 14
checks that were run and their results). A model is never sent these fields.

One stored prediction (`results_real/predictions/claude-opus-5-5.jsonl`, main fields):

```json
{
  "task_id": "task_00002",
  "run_id": "claude-opus-5-5",
  "simulated": false,
  "blind": false,
  "status": "ok",
  "category": "recognition_control",
  "template": "object_type",
  "expected_behavior": "answer",
  "reference_answer": "mobile robot",
  "answer": "mobile robot",
  "confidence": 0.93,
  "outcome": "correct_answer",
  "correct": true,
  "model_version": "claude-opus-5-5",
  "finish_reason": "end_turn"
}
```

The raw reply of every request is kept beside it under `raw_responses/`. To look at tasks with their images, use the
Task Explorer page, or read `tasks.jsonl` and open `image_path` relative to the dataset folder.

## Reproducibility

| What | How it is pinned |
|---|---|
| Dataset | Seed and configuration hash in `dataset_card.json`; `tasks.jsonl` identified by SHA-256 (`e047b38b…e51d` for v3) |
| Evaluation subset | Drawn by seed, stored in `protocol/subsets/` |
| Protocol | Dataset hash, prompt fingerprint, request settings, scoring rules and the hash of each scoring source file, frozen before the first held-out request |
| Replies | Every raw reply stored; predictions and metrics are recomputed from them |
| Reports | Generated by scripts from stored files. The final report, the integrity audit, the claim-audit checks, the permutation report and the human-review scores were rebuilt from an export of the repository and matched byte for byte |
| Exports | Zip with `SHA256SUMS`, verified before download |

**What can be reproduced where.**

- **Locally, no key, no GPU:** generating a dataset from a seed; validation and fault injection; every metric,
  comparison and report from the stored replies (`visiprobe metrics`, `visiprobe report`, the scripts under
  `scripts/`); the human-review scores from the two response files; the tests.
- **Needs the v3 dataset from Kaggle:** rebuilding the final report and the audits that read task records.
- **Needs API credit:** repeating the Claude run. Hosted models may not return the same reply twice; one run per
  model was made.
- **Needs a CUDA GPU:** repeating the open-weight runs and the two experiments. In the permutation experiment each
  dataset-order request sent again returned the same reply, 188 of 188.

**Across machines.** For the 12 scenes built both on Kaggle (Linux x86, Python 3.13) and locally (macOS ARM, Python
3.11), all 60 instance masks and all 60 depth maps were identical, and so were the tasks, questions, options and
reference answers. The RGB images were identical for 29 of 60 views and differed in at most 573 of 691,200 pixels
(0.08%) in the rest, from floating-point differences in shading. On one machine, two builds are byte-identical.

## Limitations

- **Synthetic images.** Rendered scenes with tags and a floor grid. Performance here may not predict performance on
  photographs or on a robot. A single still image; no video, stereo or depth.
- **Model coverage.** Four configurations of three model families, one run each. Gemini and OpenAI were not
  evaluated; three more Claude models are prepared and not run.
- **Sample sizes.** 300 held-out tasks; 40 to 60 per family. Several findings rest on small counts (7 too-narrow
  gaps, 22 tagged-robot questions) and are stated as observations.
- **Fixed option order.** Every v3 yes/no question lists "yes" first and scales are listed in order. Results on such
  questions are confounded with option position for the open-weight configurations, and untested for Claude through
  the API.
- **Reference uncertainty.** References are correct as geometry. Whether each can be read from its picture was
  checked by two reviewers for 71 geometric items only; 17 of them are not supported by both, and the reviewers agree
  poorly. Their independence is reported by the project owner and not established by the repository.
- **No human baseline.** How well people do on the benchmark has not been measured.
- **Abstention is narrow.** In 57 of the 60 held-out unobservable tasks a named tag is simply absent from the
  picture.
- **Resolution and viewpoint.** One image size (960×720), up to three cameras per scene. The higher-resolution
  ablation could not be run for every configuration.
- **Exploratory and post hoc analyses** (error direction, ablations, option order, the sensitivity check) are
  labelled as such and are not confirmatory.
- **Unverified integrations.** The OpenAI, Gemini and OpenAI-compatible adapters have not been verified against live
  services. The optional Blender renderer was not used for v3.
- **Rendering across architectures.** Masks, depth and tasks are identical; RGB pixels can differ slightly (above).
- **Licence.** The repository has no licence file (see below).

## Future work

Proposed, not implemented:

1. **Act on the human review.** Adjudicate or redesign the 17 unsupported geometric items; a human baseline would
   need more reviewers and the non-geometric items.
2. **Run the option-permutation experiment for Claude** through the protocol request (configured, switched off).
3. **Build version 4** from [`PROPOSED_V4.md`](experiments/phase5_validation/PROPOSED_V4.md): random option order per
   task, balanced references, stricter observability and margin rules for clearance items, a fixed image
   preprocessing setting, development scenes for every template.
4. **Draw a fresh held-out subset** under a new protocol; the 300 tasks used so far have been examined item by item.
5. **Unobservable tasks whose deciding evidence is hidden**, not only a missing tag.
6. **Repeat runs and more systems**, including the three prepared Claude models
   ([Phase 7](experiments/phase7_frontier_family/README.md)).
7. **Test transfer** to photographs or robot camera images before claiming anything about deployment.

## Contributing, citation and licence

**Contributing.** There is no formal contribution guide yet. Report problems and propose changes through the
repository's issues. The extension points in the code:

- **A new question template or task family:** add a `Template` to the `TEMPLATES` registry in
  [`src/visiprobe/questions/templates.py`](src/visiprobe/questions/templates.py), with the geometry-based reference
  and an independent derivation in `validation/independent.py`.
- **A new validation rule:** add a check in [`src/visiprobe/validation/validator.py`](src/visiprobe/validation/validator.py)
  and a matching fault in `validation/selftest.py`, so the rule is itself tested.
- **A new model adapter:** implement the `Provider` interface of
  [`src/visiprobe/evaluation/providers/base.py`](src/visiprobe/evaluation/providers/base.py) and register it in
  `providers/__init__.py`.
- **Before submitting:** run `.venv/bin/python -m pytest -q` and `.venv/bin/visiprobe smoke`.

The prompt, the parser, the runner, the metrics and the existing providers are pinned by the frozen protocols by
hash. Changing them invalidates those protocols; a change there needs a new protocol, not an edit to an old one.

**Citation.** No paper has been published. If you use VisiProbe, cite the repository:

```bibtex
@misc{visiprobe2026,
  title        = {VisiProbe: a synthetic visual task factory for evaluating multimodal AI reliability},
  author       = {{VisiProbe contributors}},
  year         = {2026},
  howpublished = {\url{https://github.com/abhishekrajdhar/VisiProbe}},
  note         = {Software, version 1.4.3}
}
```

**Licence.** This repository does not contain a licence file, so no licence is granted for the code by default; ask
the project owner before reusing it. The v3 dataset on Kaggle is published under CC BY-NC 4.0. The 3D assets of the
web app are CC0, listed in [`web/ASSETS.md`](web/ASSETS.md).

## Where everything is

| | |
|---|---|
| The application and why errors matter | [`docs/APPLICATION.md`](docs/APPLICATION.md) |
| The whole study in one report | [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) |
| Full technical and research record (status tables, all results, dataset format, cost, every limitation) | [`docs/TECHNICAL_RECORD.md`](docs/TECHNICAL_RECORD.md) |
| Which claims hold after the option-order experiment, and which were qualified | [`docs/PHASE6_CLAIM_AUDIT.md`](docs/PHASE6_CLAIM_AUDIT.md) |
| Release check: rounding, p-values, human review methodology, what is staged | [`docs/RELEASE_INTEGRITY_AUDIT.md`](docs/RELEASE_INTEGRITY_AUDIT.md) |
| Blinded human review of the 71 geometric items, two reviewers | [`HUMAN_REVIEW_RESULTS.md`](experiments/phase6_order_and_review/human_review_v2/results/HUMAN_REVIEW_RESULTS.md) |
| Option-permutation experiment | [`PERMUTATION_RESULTS.md`](experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md) |
| Five-minute demo script | [`docs/DEMO.md`](docs/DEMO.md) |
| Architecture and decisions | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Security and reliability of the application | [`docs/SECURITY_AND_RELIABILITY.md`](docs/SECURITY_AND_RELIABILITY.md) |
| Readiness and engineering audits | [`docs/READINESS_AUDIT.md`](docs/READINESS_AUDIT.md), [`docs/ENGINEERING_AUDIT.md`](docs/ENGINEERING_AUDIT.md) |
| Per-model reports with figures | [`results_real/report/`](results_real/report/VISIPROBE_REPORT.md), [`experiments/phase4_open_weight/`](experiments/phase4_open_weight/README.md) |
| Web application source and 3D asset licences | [`web/README.md`](web/README.md), [`web/ASSETS.md`](web/ASSETS.md) |

All of these can also be read inside the web application, on the Reports page.

<details>
<summary><b>The hackathon problem statement, point by point</b></summary>

| The problem statement asks | What VisiProbe does | Where to check it |
|---|---|---|
| Which visual capabilities matter in real applications | A warehouse robot's questions before it moves: what is where, what hides what, what rests on what, will it fit, and can that be told from this image. Five capability families plus abstention | [`docs/APPLICATION.md`](docs/APPLICATION.md) |
| Explain the application and why errors matter | Errors are not equal: calling a too-narrow gap passable ends in a collision, the opposite error costs a detour. Both are measured apart, as are confident answers without evidence | [`docs/APPLICATION.md`](docs/APPLICATION.md); Reliability page |
| A system that generates visual tasks | Task Factory: configure, generate, validate, evaluate, analyse and export from one application, as resumable jobs. Frozen benchmark v3: 150 scenes, 745 images, 4,065 tasks | `visiprobe web`, Task Factory page; [Kaggle dataset](https://www.kaggle.com/datasets/abhishekrajdhardubey/visiprobe-v3) |
| Each task must require visual understanding | Every model is also asked every question with the image withheld. Claude Opus 5.5: 92.1% on answerable tasks with the image, 31.2% without (uniform guessing: 36.1%) | [`results_real/report/VISIPROBE_REPORT.md`](results_real/report/VISIPROBE_REPORT.md) |
| Sufficient image evidence to answer | Visibility of every object and region a question depends on is measured from the rendered masks and confirmed by ray casting. 4,236 of 28,771 candidate questions were rejected, each with its reason | Validation page; `dataset_v3/validation_report.json` |
| A reliable method for checking the answer | Closed answer sets, a deterministic parser and scorer, and a protocol frozen with the hash of every scoring file before the first held-out request | `protocol/`; [`docs/AUDIT_PHASE2.md`](docs/AUDIT_PHASE2.md) |
| Reference answers established and validated independently of the model | No model writes or checks an answer. Simulator geometry gives it, a second derivation that shares no code confirms it, a physics engine confirms contacts, and the validator itself is tested: 646 of 646 injected faults caught, 0 of 449 clean tasks rejected. A separate audit reproduced 137 of 139 reported numbers from the stored replies | Validation page; [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) |
| Meaningful variation | Procedural layouts (6 to 23 objects of 8 kinds per scene in v3; the range is a setting), 1 to 3 cameras per scene, evidence-ablation renders, 21 question templates, difficulty set by scene properties (object count, occluders, look-alike objects, camera height) | Task Factory; Task Explorer |
| Evaluate frontier multimodal models; strengths and weaknesses | Claude Opus 5.5 and three open-weight configurations on the identical 300 held-out tasks, with paired statistics. Three more Claude models are prepared on the same tasks (Phase 7, not run yet) | [Findings](#findings); [`experiments/phase7_frontier_family/`](experiments/phase7_frontier_family/README.md) |

</details>

<details>
<summary><b>Against the judging criteria</b></summary>

| Criterion | What VisiProbe provides | Where to see it |
|---|---|---|
| Working implementation (25%) | One application covers configure → generate → validate → evaluate → analyse → export; persistent jobs with progress, logs, stop and resume; a 3D web application and a Streamlit dashboard over the same backend; 226 automated tests; runs from a fresh clone with no GPU, key or network | Task Factory, Evaluation, Export; `tests/` |
| Accuracy and validation (25%) | Reference answers from geometry with a second independent derivation; evidence checked against the pixels; ambiguous or unobservable candidates rejected with the reason kept; fault injection of the validator; an independent audit of the reported numbers; a controlled option-order experiment that exposed a confound in the benchmark's own yes/no format | Validation, Independent Audit; [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) |
| Meaningful variation (20%) | Procedural scenes, several cameras, evidence-ablation renders, 21 templates in 5 families, difficulty defined by scene properties; every factor is recorded per task so results can be broken down by it | Task Factory (advanced settings), Task Explorer |
| Originality and engineering (15%) | Answers checked against the image, not only the simulator; abstention when the evidence is missing; the unsafe error measured apart from the costly one; image-withheld control for every model; protocols frozen with code hashes before any request | Reliability, Answer Order & Integrity |
| Practical impact and clarity (15%) | A stated application with the cost of each kind of error; findings that accuracy hides; every chart and report generated from stored replies, with simulated runs always labelled | [`docs/APPLICATION.md`](docs/APPLICATION.md); Home, Reports |

</details>
