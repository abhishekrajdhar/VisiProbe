# VisiProbe

**A synthetic visual task factory: it builds 3D warehouse scenes, writes visual reasoning questions whose answers are
known exactly, proves that each answer can be seen in the rendered image, and uses the tasks to test multimodal models.**

![example scene](dataset/images/s0001_v0.png)

A generator that asks a language model to write questions about a picture cannot tell whether the answer is right, or
whether it is visible at all. VisiProbe takes every answer from the simulator's geometry, derives it a second time with
independent code, and then rejects any question whose answer the camera does not show. Where the evidence is removed on
purpose, the correct response is to say that it cannot be determined. The model under test receives only the image, the
question and its options.

## The problem statement, point by point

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
| Evaluate frontier multimodal models; strengths and weaknesses | Claude Opus 5.5 and three open-weight configurations on the identical 300 held-out tasks, with paired statistics. Three more Claude models are prepared on the same tasks (Phase 7, not run yet) | Results below; [`experiments/phase7_frontier_family/`](experiments/phase7_frontier_family/README.md) |

## What the models did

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
configurations these two rows are confounded with option position (finding 6). They are kept as measured and are not a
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
   open-weight models finding 6 shows that it is confounded with the position of the options.
4. **Knowing that the evidence is missing separates the models more than accuracy does**: 58 of 60 against 0 of 60.
   In 57 of those 60 tasks a named tag is absent from the picture, so this is the simplest form of the behaviour.
5. **The image-withheld control tells two stories.** Claude Opus 5.5 falls from 92.1% on answerable tasks to 31.2%
   without the image, the level of guessing (36.1%): its answers come from the picture. Gemma is only 6 to 7 points
   higher with the image than without it (42.1% against 35.8% in 4-bit, 47.9% against 41.2% in bf16): most of what it
   answers does not depend on the picture.
6. **The benchmark tested its own answer format and found a confound in its yes/no results.**
   *Controlled.* 188 development tasks were asked in every rotation of their options, with the image and without it,
   by the three open-weight configurations (4,458 requests, none failed). Question, image, option set, prompt and
   settings are identical across the orders of a task; only the order differs. With the image, Gemma chose the
   first-listed option more often than a position-blind answer would: +14.8 points on yes/no questions [+10.9, +19.2]
   and +17.7 on shuffled lists [+12.9, +22.9] in 4-bit, +9.5 [+3.8, +15.8] and +13.2 [+7.8, +18.9] in bf16. Qwen chose
   the second of two yes/no options more often (first option -14.3 points [-19.4, -9.2]) and showed no effect on longer
   lists. These are development-set figures with scene-resampled intervals, not benchmark scores. Of the five, four
   also hold after Holm's adjustment over all 23 cells of the experiment; the bf16 yes/no figure (+9.5) passes the
   sign-flip test (p = 0.006) but not the adjustment (0.085). Across the experiment the interval excludes zero in 14
   cells, 10 of them pass the test, and 8 of those survive the adjustment. Each dataset-order request, sent again unchanged, returned the same reply (188 of 188, every model, both
   conditions), so the requests are reproducible.
   *Not one rule.* On the tagged-robot question every reply moved with the option's position (Gemma: first-listed in
   44 of 44 requests; Qwen: second-listed in 30 of 30). On the stated-width question the replies mostly kept their
   word (the same answer in both orders on 22 of 22, 17 of 22 and 16 of 19 tasks).
   *Observed earlier.* Every v3 yes/no question lists "yes" first, and on the 22 held-out tagged-robot questions Gemma
   answered "yes" 22 times in both configurations and Qwen "no" 14 times, with 8 abstentions.
   *Interpretation.* Those held-out answers, and the clearance scores and collision counts built on them, are
   confounded with option position. They stay in the tables as measured outputs. The experiment does not show that
   these models cannot judge a gap, or that position caused every reply; it covers development tasks, one run per
   model, and not Claude.
   [Results](experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md);
   [claim audit](docs/PHASE6_CLAIM_AUDIT.md).
7. **The project audited itself and corrected its own claims.** An independent audit re-derived the numbers and all 71
   geometric references, and three earlier statements were withdrawn, among them one that called the difference between
   the two Gemma runs the cost of quantization.

Paired statistics, intervals and the failure galleries: [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) and the
[cross-model report](experiments/phase4_open_weight/comparison/CROSS_MODEL_REPORT.md). These are 300 synthetic tasks
and one run per model; nothing here is evidence about real warehouse footage, model size, or general reasoning.

## How a task is made

1. **Scene.** A seeded generator places objects on a warehouse floor; contacts and stacks are computed analytically and
   checked with PyBullet.
2. **Render.** Up to three cameras per scene, plus renders in which one piece of evidence is hidden or removed. Masks
   and depth are stored with each image.
3. **Question.** 21 rule-based templates write the question, its options and the reference answer from the geometry.
4. **Independent answer.** Separate code derives the answer again; a disagreement rejects the task.
5. **Evidence check.** The task is kept only if the objects and regions that decide the answer are visible in this
   image; otherwise it is rejected with a reason, or, where the evidence was removed on purpose, kept with the
   reference "cannot be determined".
6. **Balance and freeze.** Answer distributions are balanced so that guessing from the wording stays near chance, the
   split is by scene, and the dataset is hashed. Evaluation protocols pin that hash.

## Run it

```bash
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python -r requirements.txt -e .
.venv/bin/visiprobe web                # the 3D web application: http://127.0.0.1:8787
.venv/bin/visiprobe dashboard          # the Streamlit dashboard (same data, no WebGL needed)
```

**The web application** (`visiprobe web`) is a real-time 3D warehouse built with Three.js over a JSON API that wraps the
same backend: the four pipeline stages as platforms in the warehouse, generated scenes rebuilt in 3D from their
annotations and seen through the exact cameras that rendered them, a validation lab that shows why each question was kept
or rejected, an evaluation control room, and analysis pages built from the stored results. A Reports page shows
every written report (the final report, per-model reports with figures, the audits) in a reading layout. The built frontend is committed
(`web/dist`), so it needs no Node.js; to change it, see [`web/README.md`](web/README.md). 3D assets and their CC0 licences:
[`web/ASSETS.md`](web/ASSETS.md). The Streamlit dashboard keeps working alongside it.

1. **Task Factory**: choose a seed, scenes, scene complexity, camera views, task families, unobservable-evidence tasks
   and fault injection; start the job and watch it (about a minute for 3 scenes on a laptop CPU). Jobs run in their own
   process, survive closing the page, and resume from the last finished scene.
2. **Validation**: accepted and rejected candidates of any dataset, why each was rejected (drawn on the image), the
   validation checks, and the fault-injection results.
3. **Evaluate**: pick a dataset, a sample size and models; the sample and a protocol are frozen before the first
   request, so every model answers the same tasks. Simulated models (pipeline checks, labelled SIMULATED) always run;
   the Claude models (Opus 5.5, Fable 5.2, Sonnet 5.5, Haiku 5.5) run when an Anthropic key is configured (cost shown first); the open-weight models need a CUDA GPU
   and run on Kaggle.
4. **Leaderboard, Reliability, Task Explorer, Failure Analysis**: accuracy by capability, recognition against reasoning,
   abstention on unobservable tasks, which way the passage errors fall, consistency across camera views, option-order sensitivity, each task with every
   model's reply.
5. **Export**: the dataset or an evaluation as a zip with a README and SHA256SUMS, verified before download.

A precomputed demonstration (`demo/workspace`, rebuilt by `python scripts/build_demo.py`) lets the whole tour run
offline: [`docs/DEMO.md`](docs/DEMO.md) is a five-minute script. Product audit: [`docs/ENGINEERING_AUDIT.md`](docs/ENGINEERING_AUDIT.md);
security and reliability: [`docs/SECURITY_AND_RELIABILITY.md`](docs/SECURITY_AND_RELIABILITY.md).

**What a fresh clone contains.** Everything above runs from a clone with no GPU, no API key and no network: the demo
workspace, the sample dataset, and the stored results of every real model run (`results_real/`, `experiments/`). The
frozen v3 dataset itself (472 MB: 745 images, 4,065 tasks) is not in the repository. Without it the Home tiles and v3
task images are not shown and the tests that need it skip; its results, reports and protocols are all present. It is
published as the public Kaggle dataset [`abhishekrajdhardubey/visiprobe-v3`](https://www.kaggle.com/datasets/abhishekrajdhardubey/visiprobe-v3) (CC BY-NC 4.0, byte-identical to the
build the frozen protocols pin). Download it into `dataset_v3/` from that page, or:

```bash
kaggle datasets download abhishekrajdhardubey/visiprobe-v3 -p dataset_v3 --unzip
```

Then `shasum -a 256 dataset_v3/questions/tasks.jsonl` should print `e047b38b…e51d`.

## Against the judging criteria

| Criterion | What VisiProbe provides | Where to see it |
|---|---|---|
| Working implementation (25%) | One application covers configure → generate → validate → evaluate → analyse → export; persistent jobs with progress, logs, stop and resume; a 3D web application and a Streamlit dashboard over the same backend; 226 automated tests; runs from a fresh clone with no GPU, key or network | Task Factory, Evaluate, Export; `tests/` |
| Accuracy and validation (25%) | Reference answers from geometry with a second independent derivation; evidence checked against the pixels; ambiguous or unobservable candidates rejected with the reason kept; fault injection of the validator; an independent audit of the reported numbers; a controlled option-order experiment that exposed a confound in the benchmark's own yes/no format | Validation, Independent Audit; [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) |
| Meaningful variation (20%) | Procedural scenes, several cameras, evidence-ablation renders, 21 templates in 5 families, difficulty defined by scene properties; every factor is recorded per task so results can be broken down by it | Task Factory (advanced settings), Task Explorer |
| Originality and engineering (15%) | Answers checked against the image, not only the simulator; abstention when the evidence is missing; the unsafe error measured apart from the costly one; image-withheld control for every model; protocols frozen with code hashes before any request | Reliability, Answer Order & Integrity |
| Practical impact and clarity (15%) | A stated application with the cost of each kind of error; findings that accuracy hides; every chart and report generated from stored replies, with simulated runs always labelled | [`docs/APPLICATION.md`](docs/APPLICATION.md); Home, Reports |

## What has not been done

* **Three more Claude models** (Fable 5.2, Sonnet 5.5, Haiku 5.5) on the same 300 tasks: prepared with a design, a
  cost estimate and a run script, not run ([Phase 7](experiments/phase7_frontier_family/README.md)).
* **Models of other providers.** Gemini was blocked at the smoke test by a zero free-tier quota; no OpenAI key exists.
  Nothing was substituted.
* **The option-order experiment for Claude, and on held-out tasks.** It ran for the three open-weight configurations on
  development tasks. The Claude arm is in the configuration and switched off (API credit, about $11, an estimate).
  A separate exploratory probe through Claude Code agents, not the benchmark's API request, asked the 22 development
  tagged-robot questions in both orders (44 requests, no repeat): 17 of the 20 tasks answered in both orders got the
  same answer, 1 changed to the first-listed option and 2 to the second-listed. No consistent directional preference
  was observed in that small probe. It does not establish option-order robustness for the API path and is not a
  benchmark result ([probe](experiments/phase6_order_and_review/permutation/agent_probe/PROBE_RESULTS.md)).
* **A human baseline.** There is none. Two reviewers, reported by the project owner as independent, checked the 71
  geometric items of the held-out subset with the blinded kit. Under the rule fixed beforehand both support 54 items;
  11 are split between the two, on 4 both gave a different answer from the reference, and 2 are ambiguous. Their
  agreement on whether a reference is correct is low (76% of items, Cohen's kappa 0.21). Human review supports the
  reference answers for 6 of the 13 items answered incorrectly by Claude. The remaining 7 involve disputed or doubted
  references, so their model-scoring outcomes should be interpreted cautiously. This checks items and references. It
  is not a human baseline and not a test of any model. The 17 unsupported items (11 split, 4 "reference doubtful", 2
  ambiguous) stay in v3 unchanged and still count in every official score; they are candidates for adjudication or
  for a new benchmark version. The repository does not establish that the reviewers worked independently
  ([results](experiments/phase6_order_and_review/human_review_v2/results/HUMAN_REVIEW_RESULTS.md), [audit](docs/RELEASE_INTEGRITY_AUDIT.md)).
* **Real images.** See the limits in [`docs/APPLICATION.md`](docs/APPLICATION.md).

## Where everything is

| | |
|---|---|
| The application and why errors matter | [`docs/APPLICATION.md`](docs/APPLICATION.md) |
| The whole study in one report | [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) |
| Full technical and research record (status tables, all results, dataset format, cost, every limitation) | [`docs/TECHNICAL_RECORD.md`](docs/TECHNICAL_RECORD.md) |
| Which claims hold after the option-order experiment, and which were qualified | [`docs/PHASE6_CLAIM_AUDIT.md`](docs/PHASE6_CLAIM_AUDIT.md) |
| Release check: rounding, p-values, human review status, what is staged | [`docs/RELEASE_INTEGRITY_AUDIT.md`](docs/RELEASE_INTEGRITY_AUDIT.md) |
| Blinded human review of the 71 geometric items, two reviewers | [`HUMAN_REVIEW_RESULTS.md`](experiments/phase6_order_and_review/human_review_v2/results/HUMAN_REVIEW_RESULTS.md) |
| Five-minute demo script | [`docs/DEMO.md`](docs/DEMO.md) |
| Architecture and decisions | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Readiness audit before submission | [`docs/READINESS_AUDIT.md`](docs/READINESS_AUDIT.md) |
| Per-model reports with figures | [`results_real/report/`](results_real/report/VISIPROBE_REPORT.md), [`experiments/phase4_open_weight/`](experiments/phase4_open_weight/README.md) |
| Web application source and 3D asset licences | [`web/README.md`](web/README.md), [`web/ASSETS.md`](web/ASSETS.md) |

All of these can also be read inside the web application, on the Reports page.
