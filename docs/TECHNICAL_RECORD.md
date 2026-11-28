# VisiProbe: technical and research record

The full record behind the [README](../README.md): what has been built and run, every result with its limits, the
independent audit and what it corrected, the dataset format, reproducibility, cost and the complete list of
limitations. It was the README until 2026-11-27, when the front page was shortened; the text below is unchanged apart
from link paths. Start with the README and [the application](APPLICATION.md) if you have not read them.

## Product status

| Capability | Status | Verified by |
|---|---|---|
| Configurable generation jobs (seed, scenes, complexity, cameras, families, unobservable tasks, layout) | fully implemented | factory tests; a job created and completed in the browser |
| Progress, logs, stop, resume, one worker per job, job limit, interrupted-worker detection | fully implemented | factory tests |
| Independent validation, revalidation from disk, fault injection, integrity checks per job | fully implemented | factory tests; every job's summary |
| Rejection explorer with the reason drawn on the image | fully implemented | page renders on generated and demo data (browser and headless) |
| Evaluation jobs with a frozen sample and protocol, resumable, failures logged apart | fully implemented; Claude Opus 5.5 run live once through the job code (21 test tasks of the demo dataset, with and without the image: 42 requests, 0 failed, about $0.30) | factory tests; the live job in `demo/workspace` |
| Open-weight models (Qwen2.5-VL-7B, Gemma 3 4B 4-bit and bfloat16) | **blocked on this machine** (no CUDA GPU); run on Kaggle with the notebooks; offered in the product only where a GPU is present | availability check |
| Dashboard: home, factory, validation, evaluation, results, reliability, task explorer with model replies, export | fully implemented | all 15 pages render without error headless on v3, the sample and the demo dataset, and with every results folder (93 renders, `docs/logs/23_dashboard_pages.txt`); main flows checked in a browser |
| Dataset and evaluation export with checksums | fully implemented | export test |
| Runs from a fresh clone | fully implemented | clean clone, new virtual environment, no keys: without `dataset_v3/`, 180 tests pass and 20 skip (they need v3), every page renders and the demo files are unchanged afterwards; with v3 downloaded from the public Kaggle dataset, all 204 tests pass and 85 page renders raise no exception |
| Precomputed demonstration | fully implemented: a generated dataset, an evaluation with simulated models, and one live Claude Opus 5.5 evaluation, each labelled | `scripts/build_demo.py` (refuses to delete the paid Claude job) |
| Phase 6 option-permutation experiment | **run on Kaggle on 2026-11-27** (three open-weight configurations, development tasks; 4,458 requests, none failed) | Answer Order & Integrity page; [`PERMUTATION_RESULTS.md`](../experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md) |
| Blinded human review | two reviewers (R2, R3), reported by the project owner as independent, reviewed the 71 geometric items; scored on 2026-11-29: both support 54, 11 split, 4 "reference doubtful", 2 ambiguous; agreement on the references is low (kappa 0.21) | Answer Order & Integrity page, Human review tab |

## Research status: what has been run, and what has not

| Component | State |
|---|---|
| Scene generator, renderer, ground truth, questions, validation, dataset assembly | Run and tested. Sample dataset in `dataset/`: 12 base scenes, 60 images, 339 validated tasks. |
| PyBullet physics verification | Run. Agrees with the analytic contact engine on every generated scene. |
| Blender renderer (Eevee, Cycles fallback) | Run on macOS with `bpy` 5.0.1; silhouettes agree with the reference masks on ≥ 99.98% of pixels. Not yet run on Kaggle/Linux. |
| Validator fault injection | Run. 646 injected faults of five kinds, all detected; 0 of 449 clean tasks rejected. |
| Evaluation runner, metrics, figures, report, dashboard | Run end to end with the **simulated** provider, including the 300-task pilot subset on the v3 build. |
| Real model evaluation: Anthropic | **Run: pilot.** On 2026-11-21 `claude-opus-5-5` passed the provider check, was debugged on 60 development tasks, and was then evaluated under frozen protocol v1 on **300 held-out tasks**, with and without the image. All 600 held-out calls succeeded. Results and their limits are in [Pilot results](#pilot-results-one-real-model-300-held-out-tasks). One model, one response per task: this is a pilot, not a model comparison. |
| Real model evaluation: Gemini | **Not run: blocked at the smoke test (2026-11-21).** The account's model registry confirms `gemini-4-carbon`, and requests reach the service, but the project behind the supplied key is on the free tier, whose quota for this model is zero (HTTP 429, `limit: 0`). No other model was substituted and no Gemini result exists. The client reads quota errors and stops cleanly; that behaviour is tested against the error body the service returned. Details: [`experiments/phase3_cross_model/`](../experiments/phase3_cross_model/README.md). |
| Real model evaluation: OpenAI | **Not run.** No credentials, so no request has been sent. The client is tested only against a local server that imitates the documented request and response shapes. Its model identifier is unconfirmed. |
| Open-weight models, local inference (Phase 4) | **Run, three configurations.** `Qwen/Qwen2.5-VL-7B-Instruct` (4-bit) and `google/gemma-3-4b-it` (4-bit, and unquantized), each on one Kaggle Tesla T4 with no CPU fallback, answered the identical 300 held-out tasks with and without the image: 300 of 300 in both conditions for each, no failed calls (protocols v3, v4, v5). Gemma first ran in 4-bit because a defect in this repository's loader stopped its unquantized settings; after the fix it was run unquantized as well. Results: [Cross-model results](#cross-model-results-claude-opus-55-qwen25-vl-7b-and-gemma-3-4b). |
| Cross-model comparison | **Three runs compared with Claude, and Gemma with itself.** Paired statistics (scene-clustered interval and permutation test, exact McNemar, effect sizes, Holm adjustment), a geometric clearance investigation with a failure gallery, report generators and a dashboard page. Gemini (Phase 3) has no result and is shown as not run. |
| Evaluation protocol (version 1.1.0) | Audited before any real run: [`docs/AUDIT_PHASE2.md`](AUDIT_PHASE2.md). Frozen as `protocol/eval_protocol_v1.json` before any held-out request: dataset hash, prompt, model settings, scoring thresholds, the 300-task subset, the primary analysis, and a hash of every source file that builds requests, parses replies, scores them and computes metrics. `evaluate` refuses to run if any of them differs. |
| Independent validation (Phase 5) | **Done.** An audit that shares no code with the pipeline reproduced 137 of 139 reported numbers from the stored replies, verified the Gemma robot-passage behaviour, re-derived all 71 geometric references, and revised the statistics. Three earlier statements were corrected (see [Independent audit](#independent-audit-phase-5-what-holds-and-what-was-corrected)). An image ablation was then **run on 90 development tasks** (Gemma and Qwen, one Kaggle T4): crop, full plus crop and an option-order control completed; the higher-resolution condition ran out of GPU memory on every request. A follow-up run evaluated that condition in configurations that fit (4-bit Gemma with pan-and-scan, Qwen upsampled 1.4x; 389 of 389 requests answered) and repeated the option-order control for 4-bit Gemma. **Not run:** the blinded human review (kit built, needs people). Report: [`docs/FINAL_REPORT.md`](FINAL_REPORT.md). |
| Answer order and integrity (Phase 6) | **Audits done; experiment run; review done.** Every template's option order audited from stored files: yes/no is always `yes` first and scales are always in scale order, the other 11 templates are random and uniform. An integrity audit of 32 checks: 24 pass, 5 findings, 3 notes (see [Phase 6](#phase-6-answer-order-and-benchmark-integrity)). The balanced option-permutation experiment ran on 188 development tasks for the three open-weight configurations: position changes the chosen option for both Gemma configurations (towards the first listed) and for Qwen on yes/no questions (towards the second). **Blinded human review version 2:** two reviewers (independence reported by the project owner, not established by the repository), scored on 2026-11-29; both support 54 of the 71 geometric items, 11 split, 4 "reference doubtful", 2 ambiguous; a check on items, not a human baseline. Report: [`docs/FINAL_REPORT.md`](FINAL_REPORT.md), sections 10 to 12. |
| Tests | 204 passing locally (`docs/logs/22_product_pytest.txt`). The 87 that existed at version 1.0.0 also passed on Kaggle (Linux x86, Python 3.13) during the v3 build; the tests added since have only been run locally. |

Everything in `results/` (and in the Kaggle run's results) comes from simulated models that never look at an image. Those files exist to show that the
evaluation software works; they are labelled `SIMULATED` in every table, chart and record and must not be read as findings.
Real results live only in `results_real/`. Reports and the dashboard separate simulated runs, real API runs,
development-split runs, and failed or incomplete runs.

## Pilot results: one real model, 300 held-out tasks

`claude-opus-5-5` (Anthropic API, medium effort, one response per task), frozen protocol v1, 300 stratified test
tasks from 113 base scenes, 2026-11-21. Every table, figure and the failure gallery:
[`results_real/report/VISIPROBE_REPORT.md`](../results_real/report/VISIPROBE_REPORT.md). Raw replies:
`results_real/raw_responses/`. Brackets are Wilson 95% intervals unless stated.

| Measure | Result | Tasks |
|---|---|---|
| Overall (correct answer, or abstention when the evidence is not in the image) | 93.0% [89.5, 95.4] | 279 / 300 |
| Recognition control (type or colour of a tagged object) | 100% [91.2, 100] | 40 / 40 |
| Reasoning, four capabilities pooled | 90.5% [85.6, 93.8] | 181 / 200 |
| Spatial | 100% [92.9, 100] | 50 / 50 |
| Physical | 98.0% [89.5, 99.7] | 49 / 50 |
| Occlusion | 92.0% [81.2, 96.9] | 46 / 50 |
| Geometric (clearances and passages) | 72.0% [58.3, 82.5] | 36 / 50 |
| **Primary analysis:** chance-corrected recognition minus chance-corrected reasoning | **+0.15 [+0.10, +0.22]** (scene-clustered bootstrap) | 40 vs 200, 111 scenes |
| Abstained when the evidence was not in the image | 96.7% [88.6, 99.1] | 58 / 60 |
| Same answerable tasks with the image withheld | 31.2% [25.7, 37.4], against 92.1% with the image and 36.1% for uniform guessing | 75 / 240 |
| Failed, refused or truncated calls | 0 | 600 calls |

What this shows, and how far it goes:

- **The pre-specified hypothesis is supported for this model on this subset**: the interval for the chance-corrected
  difference lies above zero (re-weighted to the proportions of the full test split: +0.15 [+0.09, +0.21]).
- **Almost all of the difference is one capability.** Spatial, physical and occlusion questions were answered at or
  near the level of the recognition control. Geometric clearance was not (chance-corrected difference to the
  control +0.50 [+0.27, +0.73]; occlusion +0.12 [+0.03, +0.24]; physical +0.03 [0.00, +0.11]; spatial 0.00). For
  this model the finding is narrower than the hypothesis as worded: reliable recognition went together with
  unreliable *metric clearance judgement*, not with unreliable spatial or physical reasoning in general.
- **The geometric errors point one way** (post hoc, not pre-specified): of 26 questions whose gap was wide enough,
  10 were answered "not wide enough"; of 6 whose gap was too narrow, none was answered "wide enough"; 3 of 13
  clearance estimates fell one bin too low and none too high. The misjudged passages were 16% to 69% wider than
  required; all 8 that were more than 70% wider than required were judged correctly. Nine gaps were asked about
  twice, in the plain view and in the same view with a screen partly hiding one of the objects involved; three got
  different answers (wrong in the plain view, right with the screen), so some of these judgements are unstable.
- **The recognition control is at ceiling and is easy by construction.** A gap to it shows that these reasoning
  questions were harder for the model than these recognition questions. It does not by itself locate a deficit in
  the model, and **no human baseline exists** to say how well people judge the same gaps from one image.
- **Abstention was near-complete but means something narrow.** In 54 of the 60 unobservable tasks the named object
  is completely hidden, so its tag is absent, which is the case the prompt describes; the model abstained on 53 of
  those and on 5 of the 6 where the object is visible but the deciding region is hidden. Once it noted that the object had no tag and then chose
  among the remaining options anyway, at 0.85 stated confidence. Of 39 questions asked before and after a screen
  hid the decisive object, it abstained after removal on 38 and never repeated its earlier answer.
- **No dependence on occlusion, scene size or difficulty level was detectable**: 93.4% on fully visible evidence
  against 91.0% on partly hidden evidence (difference interval −4.6 to +9.3 points); easy 95.0%, medium 90.1%,
  hard 91.1%. The benchmark's difficulty levels did not separate easy from hard tasks for this model. Viewpoint
  consistency was not measured: the pilot subset contains no question asked from more than one camera.
- **The scores depend on the image.** With the image withheld the model answered every task and did no better than
  uniform guessing, so answer priors do not explain the result.
- **Stated confidence ran low**: mean 0.80 against 92.1% accuracy when answering (expected calibration error 0.12).
- **One reply could not be scored**: a count question with options 0 to 4 was answered `5`, while the reply's own
  summary says all four objects are hidden, which is the reference. Under the frozen parser it is an incorrect
  answer and stays one; counting it as correct would give 280 of 300.

Limits: one model, one run per task (run-to-run variance unmeasured), 300 tasks, one prompt wording, synthetic
images of simple solids. Differences between conditions are associations within this benchmark, not causal effects.
Nothing here is evidence about real warehouse footage, about other models, or about cognition or general reasoning.

## Cross-model results: Claude Opus 5.5, Qwen2.5-VL-7B and Gemma 3 4B

The same 300 held-out task ids, the same system prompt, question text and image bytes in every request (verified per
request), the same parser and scorer. The two open-weight models ran locally in 4-bit on one Kaggle T4.
Full report: [`experiments/phase4_open_weight/comparison/CROSS_MODEL_REPORT.md`](../experiments/phase4_open_weight/comparison/CROSS_MODEL_REPORT.md);
how each was run and what to know about it: [`experiments/phase4_open_weight/`](../experiments/phase4_open_weight/README.md).

| Measure | Claude Opus 5.5 | Qwen2.5-VL-7B (4-bit) | Gemma 3 4B (4-bit) | Gemma 3 4B (unquantized) |
|---|---|---|---|---|
| **Overall** (primary) | 93.0% (279/300) | 54.0% (162/300) | 33.7% (101/300) | 38.7% (116/300) |
| Recognition control | 100.0% (40/40) | 82.5% (33/40) | 60.0% (24/40) | 62.5% (25/40) |
| Spatial | 100.0% (50/50) | 62.0% (31/50) | 58.0% (29/50) | 56.0% (28/50) |
| Physical | 98.0% (49/50) | 52.0% (26/50) | 36.0% (18/50) | 32.0% (16/50) |
| Occlusion | 92.0% (46/50) | 24.0% (12/50) | 14.0% (7/50) | 38.0% (19/50) |
| Geometric clearance | 72.0% (36/50) | 30.0% (15/50) | 46.0% (23/50) | 54.0% (27/50) |
| Reasoning, pooled (guessing gives about 38%) | 90.5% (181/200) | 42.0% (84/200) | 38.5% (77/200) | 45.0% (90/200) |
| Correct abstention (unobservable) | 96.7% (58/60) | 75.0% (45/60) | 0.0% (0/60) | 1.7% (1/60) |
| False confident answers (lower is better) | 1.0% (3/300) | 31.7% (95/300) | 66.3% (199/300) | 61.0% (183/300) |
| Abstained on answerable tasks | 0.4% (1/240) | 16.2% (39/240) | 0.0% (0/240) | 0.0% (0/240) |
| Image withheld, answerable tasks correct | 31.2% (75/240) | 8.8% (21/240) | 35.8% (86/240) | 41.2% (99/240) |

Paired differences from Claude overall (points, 95% interval, scenes resampled): Qwen +39.0 [+32.8, +45.0]; Gemma 4-bit
+59.3 [+53.3, +65.5]; Gemma unquantized +54.3 [+48.9, +60.1]. These intervals are from the Phase 4 comparison
(`experiments/phase4_open_weight/comparison/CROSS_MODEL_REPORT.md`). The Phase 5 statistical report, which the final
report quotes, resampled the same differences separately and gives [+33.0, +45.0], [+53.2, +65.4] and [+48.7, +59.9]:
the same point estimates, with limits up to 0.2 points apart from the resampling.

- Claude scored higher than every open-weight run overall and on every capability, with one exception: against
  unquantized Gemma on geometric clearance the paired interval includes zero (+18.0 [-3.9, +39.2]). **That exception is
  not a sign of comparable ability:** 17 of that run's 27 correct geometric answers are "yes" to every robot-passage
  question, given with the image and without it (Phase 5 audit).
- **Recognition without reasoning.** The open-weight runs recognise tagged objects well above chance and answer the
  reasoning questions at or near the guessing level. Chance-corrected recognition minus reasoning: Qwen +0.71
  [+0.50, +0.89], Gemma 4-bit +0.46 [+0.22, +0.70], Gemma unquantized +0.39 [+0.15, +0.62], Claude +0.15 [+0.10, +0.22].
- **On passability the open-weight replies did not vary with the gap** (exploratory): each run gave a constant or
  near-constant answer per question type, so its clearance score reflects the answer key. Unquantized Gemma passes all
  seven gaps that are too narrow; Claude passes none. Accuracy alone does not show the difference. *Qualified after
  Phase 6:* the constant answer to the tagged-robot question follows the position of the option ("yes" is always
  listed first), so these counts are confounded with option position and are not a measure of how the open-weight
  models judge a gap; that they cannot judge one is not shown either
  ([claim audit](PHASE6_CLAIM_AUDIT.md)).
- **The two Gemma runs are an inference-configuration comparison, not a quantization effect.** They differ in weight
  format (4-bit NF4 against bfloat16) and in compute precision (float32 against bfloat16) at once. The unquantized run
  is +5.0 points [+1.0, +9.2] overall, a net of 15 tasks, of which 12 are one question type whose reference is "no"
  throughout the subset and to which the two runs give opposite fixed replies. Without that type: +1.0 [-2.6, +4.7].
  An earlier version of this README called the difference the cost of quantization; that was not supported and is
  withdrawn ([`PRECISION.md`](../experiments/phase5_validation/PRECISION.md)). Gemma's processor reduces each 960 x 720
  image to one 896 x 896 tensor and 256 tokens, which changes its aspect ratio; whether that matters is what the
  ablation is designed to test.
- **This is not evidence about model size.** The systems differ in training, architecture, parameter count, precision
  and quantization, image preprocessing and reasoning budget at once. One response per task, 300 synthetic tasks.

A closer look at Claude's clearance errors alone (which gaps, how far from the threshold, how the camera sees them, and which
items may be ambiguous by construction) is in
[`experiments/phase3_cross_model/`](../experiments/phase3_cross_model/README.md). In brief: false fails 10 of 26, false
passes 0 of 7; accuracy 4 of 11 when the gap points away from the camera against 10 of 11 when it runs across the
image; 4 of the 11 passability errors fall on items with no ambiguity flag. Exploratory, small counts.

Disclosures: (1) one parser rule was added from development replies before the freeze (see the audit, section 9);
(2) the interval for the pooled primary difference was implemented after the freeze and before any held-out result
was read, in a separate module, because the frozen metrics code only produced it per capability; (3) the table on
the direction of geometric errors was added after reading the errors and is labelled post hoc wherever it appears.

## Independent audit (Phase 5): what holds and what was corrected

The findings above were then audited: every metric recomputed from the raw replies by scripts that import nothing from
the evaluation code, the most striking behaviour checked against parser and prompt explanations, the geometric
references re-derived from scene geometry, and the statistics redone with sensitivity analyses. Nothing frozen was
changed and no held-out task was sent to any model again; the one new run, an image ablation, used development tasks
only. Full report: [`docs/FINAL_REPORT.md`](FINAL_REPORT.md); index and
reproduction commands: [`experiments/phase5_validation/`](../experiments/phase5_validation/README.md).

**Holds**

- **The numbers reproduce.** 137 of 139 reported quantities; an independent scorer agrees with the pipeline on all
  2,400 replies. All four runs used the same 300 task ids, question text and image files, under protocols with
  identical prompt, parser and metric code.
- **Pre-specified primary result.** Recognition exceeds reasoning in every system beyond chance variation (table
  above). For the open-weight runs the true difference is, if anything, larger than the number shown.
- **Claude scores higher than each open-weight configuration** under every reading of the replies and with any one
  question type left out (smallest overall difference in any sensitivity analysis: 37.1 points).
- **Clearance is Claude's weakest capability** (36 of 50), and its passability errors go one way: 10 of 11 are "no"
  where the reference is "yes". Its stated gap widths are below the true gap in 23 of 26 replies (mean -0.32 m).

**Corrected**

- The Gemma "quantization" statement (see above).
- **Open-weight geometric scores are mostly base rates.** Both Gemma runs say "yes" to every answerable robot-passage,
  left-of and on-floor question. Scored so that one reply throughout earns nothing, balanced accuracy on yes/no
  questions is 0.88 for Claude and between 0.39 and 0.48 for the open-weight runs.
- **Qwen's recognition score rests on a reading rule.** 24 of its 33 correct recognition answers were given as option
  numbers. With exact option text only its primary difference is -0.02 [-0.24, +0.22]. The rule predates the held-out
  run and matches the model's stated reason every time, so the frozen score stands; the dependence is now stated.
- Three Qwen replies of a bare `null` were on unobservable tasks, not answerable ones (read as abstentions: 48 of 60
  and 165 of 300). False confident answers for unquantized Gemma are 184, not 183.

**Checked: did Gemma really answer "yes" to every robot-passage question?** Yes: 32 of 32 (4-bit) and 31 of 32
(unquantized), literally, in well-formed replies. The parser is excluded (a second, independent reading agrees on all
108 yes/no replies of every run) and the prompt is identical for every system. The reply is the same with the image
withheld and does not follow the reference, and the model's stated reasons leave the robot's width out of the test. So
it is a reply fixed by the question's text: a failure to use the image and to apply the requirement, which is a
narrower statement than wrong geometric reasoning. The stored replies could not say whether the cause was the word
"yes" or its position as option 1; the ablation below could.

**Are the clearance references defensible?** As geometry, yes: 71 of 71 re-derived independently. Of Claude's 11
passability errors, an inspection finds 5 on references the image supports, 2 borderline, 3 ambiguous (a 6 to 7 pixel
margin on a gap seen end-on) and 1 where the reference is not defensible (the robot whose width must be read is a
third visible; Claude abstained). **That inspection is not blinded and was done by an AI model of the same family as
Claude.** A blinded human review by two reviewers followed (scored on 2026-11-29; the project owner reports them as independent): both support 54 of the 71 geometric items, 11 are split, on 4 both gave a different answer from the reference, and 2 are ambiguous; their agreement on whether a reference is correct is low, kappa 0.21 (final report, section 8). No task was removed from v3; proposed changes are
in [`PROPOSED_V4.md`](../experiments/phase5_validation/PROPOSED_V4.md).

**Image ablation on development tasks (exploratory).** 90 development tasks, none in the held-out set, asked with the
full image, an oracle crop of the named objects, the full image plus the crop, and (yes/no tasks) the full image with
the two options listed in the other order. Unquantized Gemma 3 4B and 4-bit Qwen2.5-VL-7B on one Kaggle T4; frozen
question, system prompt, parser and scorer. Results:
[`ABLATION_RESULTS.md`](../experiments/phase5_validation/ablation/results/ABLATION_RESULTS.md).

| | Gemma 3 4B (bfloat16) | Qwen2.5-VL-7B (4-bit) |
|---|---|---|
| Recognition: full image / crop / full + crop (of 30) | 18 / 28 / 28 | 25 / 23 / 28 |
| Geometric: full image / crop / full + crop (of 40) | 16 / 17 / 15 | 16 / 10 / 19 |
| Correct abstention: full image / crop / full + crop (of 20) | 0 / 0 / 0 | 11 / 17 / 6 |
| Robot passage, options `yes / no` then `no / yes` | "yes" to all 14, then "no" to all 14 | second-listed option in all 8 answered both times |
| Higher-resolution full image | not evaluated: out of GPU memory on all 90 requests | not evaluated: out of GPU memory on all 90 requests |

- **Gemma's recognition is limited by what it can resolve, not by what it can recognise:** +33 points [+7, +59] with the
  named object enlarged. Its geometric answers do not move.
- **The robot-passage "yes" was the first option.** Same image, same question, options in the other order: Gemma's
  reply changes from "yes" to "no" on all 14 tasks; Qwen gives the second-listed option whichever word it is. For this
  question type the reply follows the option's position, not the picture. For the stated-width passage question both
  models mostly keep the word (12 of 15 and 11 of 12).
- **The higher-resolution condition had no result in this run.** Gemma's pan-and-scan and a 1.5x upsampling for Qwen
  were built and ran out of memory on a 16 GB T4 on every request. This is reported as not evaluated, not as a score
  of zero. It was then run in configurations that fit (next table).
- The crop is cut at a position taken from the annotation, so none of this is a benchmark score. One run, 12 to 40
  tasks per cell; differences are stated only where the paired interval excludes zero.

**Follow-up run: higher resolution in configurations that fit (exploratory).** The same 90 development tasks, in a
second Kaggle T4 session. Gemma 3 4B in the 4-bit configuration of protocol v4, with pan-and-scan (three 896 x 896
views in place of one); Qwen2.5-VL-7B with the image upsampled 1.4x, the first listed factor that fitted in memory.
Each model has its own full-image baseline in the same session; the 4-bit and bfloat16 Gemma results are not pooled.
All 389 requests were answered. Results:
[`ABLATION_RESULTS.md`](../experiments/phase5_validation/ablation/results_hires/ABLATION_RESULTS.md).

| | Gemma 3 4B (4-bit), pan-and-scan | Qwen2.5-VL-7B (4-bit), upsampled 1.4x |
|---|---|---|
| Recognition: full image / higher resolution (of 30) | 15 / 21, +20.0 points [+3.2, +38.2], exact McNemar p = 0.070 | 25 / 28, +10.0 points [-3.3, +25.9] |
| Geometric: full image / higher resolution (of 40) | 19 / 17, -5.0 points [-13.2, +0.0] | 16 / 13, -7.5 points [-23.1, +5.9] |
| Correct abstention: full image / higher resolution (of 20) | 0 / 0 | 11 / 12 |
| Robot passage, options `yes / no` then `no / yes` | "yes" to all 14, then "no" to all 14 | not repeated |
| Same replies as in the first session (full image) | not applicable: a different configuration | identical reply text on 90 of 90 tasks |

- **The 4-bit Gemma configuration shows the same position habit.** This is the configuration that answered "yes" to all
  32 held-out robot-passage questions. With the options in the other order it answered "no" to all 14 development
  tasks. The control was not run on the held-out tasks or for Claude.
- **Pan-and-scan and Gemma's recognition: a difference worth testing again, not an established one.** 7 tasks gained
  and 1 lost. The interval of the paired difference excludes zero; the exact test on those 8 tasks does not reach
  0.05, and the comparisons are not adjusted for their number. Protocols v4 and v5 used the checkpoint's default
  preprocessing (pan-and-scan off). No held-out number changes.
- **No detectable change elsewhere:** Gemma's geometric answers and abstention, and all three of Qwen's strata. With
  30 to 40 tasks per cell only large effects are visible. Upsampling adds encoder pixels, not detail.

## Phase 6: answer order and benchmark integrity

Development tasks only for anything new; no frozen protocol or held-out result changed. Index and commands:
[`experiments/phase6_order_and_review/README.md`](../experiments/phase6_order_and_review/README.md).

**How v3 orders options** ([`OPTION_ORDER_AUDIT.md`](../experiments/phase6_order_and_review/option_order_audit/OPTION_ORDER_AUDIT.md)):

| Order rule | Templates | Consequence |
|---|---|---|
| fixed: `yes`, `no` | 6 yes/no templates (1,307 tasks) | position and answer word are one variable in every v3 yes/no result |
| fixed: scale order | count_occluded, gap_bin, hidden_fraction, stack_count | position is the answer's place on the scale |
| random | the other 11 templates | reference position uniform (one count per question group; Holm-adjusted p >= 0.40) |

The frozen parser reads yes/no answers by the word and nearly all replies give the option text, so position effects are
in the replies, not the parser. In stored held-out replies with random order, wrong answers favour option 1 for Claude
and both Gemma configurations **when the image is withheld** (for example Claude: 33 of 52 against 33% expected,
+30.8 points [+16.5, +43.6]); with the image, and for Qwen, the interval includes zero or there are too few wrong
answers. That is observational. The balanced test, every task asked in every rotation of its options, with the
image and with it withheld, plus an identical repeat that measures variation with nothing changed
([`permutation/DESIGN.md`](../experiments/phase6_order_and_review/permutation/DESIGN.md)), **ran on Kaggle on
2026-11-27** for the three open-weight configurations on 188 development tasks
([`PERMUTATION_RESULTS.md`](../experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md),
run record in `results/kaggle_run_record.json`).

What it measured (question-weighted rates, intervals from resampling scenes; exploratory, one run per model):

| Configuration | Condition | Yes/no: first option against 50% | Shuffled lists: first option against 1/k | Answer changed across orders (yes/no; shuffled) |
|---|---|---|---|---|
| Gemma 3 4B (4-bit) | with the image | +14.8 [+10.9, +19.2] | +17.7 [+12.9, +22.9] | 32%; 54% |
| Gemma 3 4B (4-bit) | image withheld | +28.2 [+23.1, +33.1] | +37.3 [+31.1, +43.7] | 56%; 82% |
| Gemma 3 4B (bf16) | with the image | +9.5 [+3.8, +15.8] | +13.2 [+7.8, +18.9] | 27%; 53% |
| Gemma 3 4B (bf16) | image withheld | +31.7 [+27.4, +35.9] | +18.5 [+12.8, +24.3] | 63%; 59% |
| Qwen2.5-VL-7B (4-bit) | with the image | -14.3 [-19.4, -9.2] | -1.6 [-5.2, +1.8] | 29%; 27% |
| Qwen2.5-VL-7B (4-bit) | image withheld | -2.5 [-6.8, +0.0] (20 questions answered in both orders) | +1.0 [-3.4, +5.3] | 5%; 14% |

* 4,458 requests were planned in a manifest before the run; 4,458 were answered, none failed, and every stored request
  equals its manifest row. An independent scorer agrees with the pipeline on all 4,458 replies.
* The identical repeat of the dataset-order request reproduced the reply text on 188 of 188 tasks for every
  configuration in both conditions, and 32 of 32 replies shared with the Phase 5 ablation are identical across
  sessions. The requests are therefore reproducible (the repeat covers the dataset order only). What ties a changed
  answer to the order is the design: question, image, option set, prompt and settings are identical across the orders
  of a task.
* Of the 23 cells that can be estimated (configuration x condition x kind of option list), the interval excludes zero
  in 14; in 10 of those the sign-flip test over scenes also gives p < 0.05, and 8 stay below 0.05 under Holm's
  adjustment over all 23 (the table above holds 9 of the 10; the tenth is the 4-bit ordered scale without the image).
  The four interval-only cells are three ordered-scale cells and Qwen's "two options named" cell without the image
  (8 questions). No figure is adjusted for the number of cells in the experiment's own report; the adjustment was
  added by the claim audit. The 10 and the 8 are different sets: Gemma bf16 on yes/no with the image (+9.5, p = 0.006,
  adjusted 0.085) and Gemma 4-bit on ordered scales without it (+7.3, p = 0.015, adjusted 0.214) pass the test only.
  The test draws 20,000 sign assignments, so its smallest p is 1/20001, a bound and not an exact probability.
* Without the image the first-option share is higher than with it, by a paired difference whose interval excludes
  zero, for Gemma 4-bit on yes/no (+13.4 points) and shuffled lists (+20.5) and for Gemma bf16 on yes/no (+22.2) and
  ordered scales (+11.1). For Gemma bf16 on shuffled lists and for Qwen the interval includes zero. The image-withheld
  request also uses a different system prompt (best guess, no abstention), and Qwen abstained on 352 of its 555
  image-withheld requests.
* With the image, Gemma is correct more often when the reference is listed first: 66% (56/80) against 37% (27/80) on
  yes/no questions in 4-bit, 58% (50/80) against 39% (28/80) in bf16. For Qwen it is the reverse on yes/no: 41%
  (29/80) against 64% (50/80).
* **Not one rule.** On `robot_passage` with the image, both Gemma configurations chose the first-listed option in
  every request of 12 questions (22 tasks, 44 requests), and Qwen the second-listed in every request of 12 questions
  (15 tasks, 30 requests). On `passage_numeric` the replies mostly kept their word: the same answer in both orders on
  22 of 22 tasks (Gemma 4-bit), 17 of 22 (Gemma bf16) and 16 of 19 (Qwen). A preference found for yes/no questions as
  a whole is therefore not a general bias across question types.
* **What it does to the held-out clearance results.** *Observed:* on the 22 held-out `robot_passage` tasks, asked
  only in the order yes, no, Gemma answered "yes" on 22 of 22 in both configurations and Qwen "no" on 14 of 22 with 8
  abstentions; a reply that always takes the first-listed option scores 29 of the 50 answerable clearance tasks and
  one that always takes the last-listed 14, against measured scores of 23 and 27 (Gemma) and 15 (Qwen).
  *Controlled:* on development tasks the same replies moved with the option's position. *Interpretation:* the
  open-weight clearance scores, the collision and detour counts, and any ranking between those configurations are
  confounded with option position. They are kept as measured outputs. Not shown: that these models cannot judge a
  gap, or that position caused every reply.
* **Claude is not covered.** Its arm is switched off. An exploratory probe through Claude Code agents, not the
  protocol request (22 development `robot_passage` tasks in both orders, 44 requests, no repeat), found the same
  answer on 17 of 20 tasks answered in both orders, 1 change to the first-listed option and 2 to the second-listed:
  no consistent directional preference in that small probe, which does not establish option-order robustness for the
  API path (`permutation/agent_probe/PROBE_RESULTS.md`).
* Accuracy in the dataset order differs from the mean over all orders by at most 4.9 points for yes/no, scale and
  shuffled lists (18 cells); in the cells of 16 questions whose two options are named in the question it differs by up
  to 18.8 points.
* Not covered: Claude (the arm is switched off), held-out tasks, and the templates `on_floor`, `in_contact` and
  `stack_count`, which have no development task.

**Integrity** ([`INTEGRITY_REPORT.md`](../experiments/phase6_order_and_review/integrity/INTEGRITY_REPORT.md)): 24 checks pass
(hashes, pinned files, identical task ids, prompts and images across systems, scene-level splits, protocols frozen
before their first held-out request, 2,400 of 2,400 stored outcomes reproduced by the frozen parser, two independent
derivations of the references agreeing). Findings: the fixed option orders; `on_floor`, `in_contact` and `stack_count`
have no development task; the clearance observability rules; and 57 of the 60 held-out unobservable tasks are
unobservable because a named object is missing, so abstention results mostly test whether a tag is in the picture.

**Positioning** (final report, section 12): the pre-specified recognition-reasoning separation leads; abstention
separates the systems most sharply, within that narrower scope; answer-order sensitivity is the most robust post-hoc
finding and qualifies the yes/no and scale results; geometric clearance failure is the most specific observation and
the least established. Human review supports the reference answers for 6 of the 13 items answered incorrectly by
Claude. The remaining 7 involve disputed or doubted references, so their model-scoring outcomes should be interpreted
cautiously.

**Not run**

| Step | State | What it needs |
|---|---|---|
| Balanced option-permutation experiment (188 development tasks in every order, with the image and without it, plus a repeat control: 1,486 requests per model) | **run on 2026-11-27** (`visiprobe-option-permutation`, version 8): 4,458 of 4,458 requests answered | one Kaggle session with two T4s, 6.46 hours (estimated beforehand: 5.5 to 6) |
| Blinded human review, version 2 (71 geometric tasks: visibility, own answer, ambiguity, wording, then the reference) | done: two reviewers (independence reported by the project owner), scored on 2026-11-29 ([results](../experiments/phase6_order_and_review/human_review_v2/results/HUMAN_REVIEW_RESULTS.md)); version 1 superseded, never used | nothing further planned; a human baseline would need more reviewers and the other items |
| Permutation experiment for Claude | in the configuration, switched off | API credit (about $11, an estimate) |
| Image ablation for Claude; crop conditions for 4-bit Gemma; higher resolution for unquantized Gemma | not run | API credit (Claude arm is switched off in `ablation.yaml`); the last does not fit a 16 GB T4 |
| Controlled precision experiment for Gemma | designed, not recommended | a clear reason to want a quantization claim |

## Quick start

```bash
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python -r requirements.txt -e .
# or: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -e .

.venv/bin/visiprobe smoke                                      # 10 s self-check of the whole pipeline
.venv/bin/python -m pytest                                     # 204 tests, about 3 minutes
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

The path to a held-out evaluation is gated so that it cannot be done carelessly: `evaluate` refuses a
real provider that has not passed the one-request check for exactly the configured model, parameters and prompt, and
refuses to send held-out test tasks to a real provider unless a frozen protocol file matches the live configuration
(`docs/logs/10_evaluation_gates.txt` shows a refusal).

Credentials come from environment variables, a git-ignored `.env` file (`cp .env.example .env`) or, on Kaggle,
Secrets. They are never written to results or logs. The verified v3 dataset is expected in `dataset_v3/` (download the public
[Kaggle dataset](https://www.kaggle.com/datasets/abhishekrajdhardubey/visiprobe-v3), or unzip `visiprobe_dataset.zip` from the `visiprobe-full-build` notebook output); subsets and
protocols refuse any other build.

```bash
# 1. One small real request per model: credentials, model id, image transmission, parsing, cache, failure log
.venv/bin/visiprobe check-providers --eval-config configs/eval.yaml --results results_real_dev

# 2. Debug on 60 development tasks, with and without the image. Prompt, parser and settings may only change here.
.venv/bin/visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --results results_real_dev --subset protocol/subsets/dev_debug_60_seed7.json
.venv/bin/visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --results results_real_dev --subset protocol/subsets/dev_debug_60_seed7.json --models claude-opus-5-5 --blind

# 3. Freeze: dataset hash, prompt, model settings, scoring thresholds, test subset, analysis plan, and a hash of
#    every source file that builds requests, parses replies, scores them and computes metrics. Never overwritten.
.venv/bin/visiprobe freeze-protocol --config configs/v3.yaml --eval-config configs/eval.yaml --models claude-opus-5-5 --subset protocol/subsets/test_pilot_300_seed7.json --out protocol/eval_protocol_v1.json

# 4. Held-out pilot in its own results folder: 300 stratified test tasks, then the same 300 with the image withheld
.venv/bin/visiprobe check-providers --eval-config configs/eval.yaml --models claude-opus-5-5
.venv/bin/visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --models claude-opus-5-5 --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v1.json
.venv/bin/visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval.yaml --models claude-opus-5-5 --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v1.json --blind

# 5. Metrics, primary analysis, failure taxonomy and gallery, figures, research report; then look at it
.venv/bin/visiprobe report --config configs/v3.yaml --eval-config configs/eval.yaml
.venv/bin/visiprobe dashboard --config configs/v3.yaml --results results_real
```

These are the commands that were run on 2026-11-21 for `claude-opus-5-5`. `protocol/eval_protocol_v1.json` now exists
and covers that model only, so step 3 will refuse to write it again: evaluating another model, or changing anything
the protocol pins, means freezing a new file under a new name (and saying so next to any comparison).

Per model, step 1 sends one model-registry lookup, one probe request and one deliberately invalid request (to
prove failures are logged); step 2 sends 120 requests; step 4 repeats step 1 and sends 600. Re-running a step only
calls the API for requests that are not already cached. A model without credentials is recorded as *not run* with the reason. A call
that fails after retries, is refused, is cut off by the token limit or is answered by a fallback model is recorded
as *no response*, counted separately and never scored as a wrong answer. Model identifiers in `configs/eval.yaml`
are taken from provider documentation (sources in the file) and are checked against each provider's model registry
by step 1; replace them there if your account uses different ones.

To rehearse the whole sequence without credentials, use the simulated models:

```bash
.venv/bin/visiprobe evaluate --config configs/v3.yaml --eval-config configs/eval_mock.yaml --results results_simulated_pilot --subset protocol/subsets/test_pilot_300_seed7.json
.venv/bin/visiprobe report   --config configs/v3.yaml --eval-config configs/eval_mock.yaml --results results_simulated_pilot
```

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
recognition accuracy minus reasoning accuracy with a scene-clustered bootstrap interval, both raw and corrected for
chance (the control always has 4 options, so chance is 25%; the reasoning capabilities have 2 to 5 options and
chance between 30% and 41%).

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
| Reference answer replaced by another option | 438 | 438 |
| Object lifted 8 cm off its support | 18 | 18 |
| Object pushed 6 cm into its support | 18 | 18 |
| Evidence object erased from the stored mask | 165 | 165 |
| Scene edited after rendering (stale image), answer changed | 7 | 7 |
| *Control: untouched tasks wrongly rejected* | 449 | 0 |

The first version of the validator caught only 2 of 6 stale-image cases. That gap is why the
image-versus-geometry consistency check exists.

**5. How far language priors get you is measured, and was fixed once.** The validation report includes an audit of
what an image-blind guesser can achieve: it learns each template's most frequent answer, or most frequent correct
option position, on half of the base scenes and is scored on the other half (20 random halvings, the better strategy
reported, never below chance).

The first full build failed this audit. Stack counts were almost always 0 or 1, "nothing" was always the last option,
and several yes/no templates leaned two to one; a blind guesser was about ten points above chance. The second build
proposes candidates for every answer a scene can support, selects questions against a target answer mix, shuffles
the "nothing" option, offers `0 / 1 / 2 or more` for stack counts, and drops surplus tasks at assembly.

| | First build | Current build |
|---|---:|---:|
| Blind guesser, in-sample upper bound | 45.5% | 42.3% |
| Uniform chance | 35.1% | 35.6% |
| Blind guesser, cross-validated | not comparable* | **39.0%** |
| Templates flagged (blind gain over 12 points) | n/a | 0 of 21 |

\* The first build's audit used leave-one-scene-out scoring, which is biased low on balanced templates (it rates a
perfectly balanced yes/no template at 0%), so its 43.9% understated the problem and is not shown.

A prior is therefore still worth about 3.4 points overall. The largest remaining gaps are `depth_vs_occlusion`
(60% "no"), `what_rests_on` (34% "nothing" against a 25% target), `on_floor` and `robot_passage` (both 60/40): these sit
exactly at the cap the assembly step enforces, because questions with one of the two answers survive validation from
more cameras. Tightening `validation.max_prior_gain` trades tasks for balance. Whatever the setting, compare each model
with its own `--blind` run (image withheld) rather than with uniform chance.

Sample dataset: 2,285 candidate questions, 1,976 passed every check (86.5%), 309 rejected automatically. The main reasons
were ambiguous partial visibility (163), the floor of a gap not being visible (126) and too few visible pixels (39).
Full detail: [`dataset/VALIDATION_REPORT.md`](../dataset/VALIDATION_REPORT.md) and
[`dataset/VALIDATOR_SELFTEST.md`](../dataset/VALIDATOR_SELFTEST.md). The prior audit is not meaningful at this size.

### Full build (Kaggle, 150 base scenes, v3)

| | |
|---|---:|
| Base scenes generated / failed / regenerated | 150 / 0 / 0 |
| Images (camera views + evidence-ablation variants) | 745 (450 + 295) |
| Candidate questions | 28,771 |
| Passed every check | 24,535 (85.3%) |
| Rejected automatically | 4,236 |
| Selected, then removed by answer rebalancing | 4,164, then 99 |
| Final benchmark tasks | 4,065 (test 3,244 / dev 821) |
| Duplicate tasks | 0 |
| Tasks expecting an answer / an abstention | 3,666 / 399 |
| Question groups asked from two or more cameras | 720 |
| Selected tasks reproduced when re-validated from disk | 4,164 of 4,164 |

Tasks per capability: occlusion 1,064, spatial 960, physical 892, geometric 888, recognition control 261.

Build history: v1 (4,103 tasks) failed the answer-prior audit; v2 added answer balancing but contained 4 duplicate
`left_of` rows because one template could propose the same pair twice; v3 filters repeated candidates, and the run
summary now reports the duplicate count.

At this scale the validator rejected cases the sample never triggers: 33 tasks where ray casting did not reproduce the
rasterised visibility, 27 where the independent corridor test disagreed with the analytic one, 7 whose contact interface
was not in view, and 1 hidden object that still carried a tag. In 26,054 comparisons the reference answer and its
independent re-derivation disagreed once, and that case shows what the check is for. The question asked which object
was closest to a robot that a screen had half hidden. In 3D the answer was a box 0.80 m away. Judged from the pixels
that were actually visible, a barrel looked closer (1.20 m against 1.32 m), because the facing sides of the robot and
the box were behind the screen. The answer was correct in the simulator and not recoverable from the image, so the task
was rejected.

**Reproducibility across machines.** For the 12 scenes built both on Kaggle (Linux x86, Python 3.13) and locally
(macOS ARM, Python 3.11): all 60 instance masks and all 60 depth maps were identical, and so were all 336 tasks the
full build kept from those scenes, including questions, options and reference answers. (The local 12-scene build has
339; the other 3 were removed by the full build's answer-rebalancing step, which looks at the whole dataset.) The RGB images were identical for 29 of 60 views and differed in at most
573 of 691,200 pixels (0.08%) in the rest, from floating-point differences in shading. On one machine, two builds are
byte-identical.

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

What this layer does and does not measure: in 310 of the 322 unobservable test tasks of the v3 build, the question
names an object whose tag is nowhere in the image, and the system prompt gives exactly that as its example of when to
abstain. Abstention accuracy is therefore *instructed detection of a missing referent*. It is not evidence of general
awareness of uncertainty, and results are reported under that name.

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

- **Providers**: Anthropic (official SDK), OpenAI (Responses API; Chat Completions for compatible servers), Google
  Gemini (`generateContent`, with an Interactions API mode), any OpenAI-compatible server (vLLM, Ollama, OpenRouter:
  this is how an open-weight model can be served on a Kaggle T4), and a simulated provider for testing. None of the
  three hosted integrations has been exercised against its live service yet.
- **Provider check**: `visiprobe check-providers` asks the provider's model registry for the configured id, then
  sends one request about a generated probe image whose answer (a random tag on a coloured rectangle) cannot be
  known without reading the image, and checks parsing, caching and failure logging.
- **Frozen subsets and protocol**: `visiprobe subset` writes a stratified task list with fixed quotas per
  capability, difficulty and answerability, paired evidence-removal groups, design weights and a hash;
  `visiprobe freeze-protocol` records dataset hashes, prompt fingerprint, models, request parameters, scoring
  settings and the subset. `evaluate` verifies all of them before a held-out task leaves the machine.
- **Identical inputs**: every model gets the same PNG bytes, unmodified, and the same prompt (version `v1`).
- **Frozen settings**: model id, the version string the API reports back, all request parameters, the prompt
  fingerprint, the dataset config hash and a hash of the task list are written to `results/runs/<name>.json`.
- **Caching and resumption**: raw responses are stored per task under `results/raw_responses/`; a re-run only calls the
  API for tasks whose model, parameters, prompt or image changed.
- **Robustness**: per-model rate limit and concurrency, exponential backoff with jitter on retryable errors
  (honouring `Retry-After`), every failure appended to `<results>/logs/api_failures.jsonl`. API errors, refusals,
  truncated replies and replies served by a fallback model are typed, recorded as *no response* and never scored as
  wrong answers; a strict score that counts them as wrong is shown next to the scored one.
- **Scoring**: deterministic exact match after normalisation (`evaluation/parsing.py`). No model judges correctness.
- **Statistics**: Wilson 95% intervals on every proportion, scene-clustered bootstrap on headline numbers and paired
  model differences, exact McNemar test, and a warning flag on every cell with fewer than 30 samples. Model
  comparisons carry a flag saying whether both models were scored on the same task ids. One analysis is
  pre-specified as primary (recognition minus reasoning, chance-corrected, per model); the rest is exploratory.
- **Paired comparison**: `visiprobe compare` takes two runs on the same task ids and reports the difference with an
  interval that resamples whole scenes, a sign-flip permutation test over scenes, the exact McNemar test, effect
  sizes and Holm-adjusted secondary tests. It refuses to call runs comparable when task ids, prompt, dataset or the
  frozen protocols differ, and it never writes into either model's results folder. A model is called better only if
  the clustered interval excludes zero.
- **Failure taxonomy**: `visiprobe failures` assigns each incorrect prediction to one of nine classes by fixed rules
  (object recognition, relative spatial relations, camera-frame confusion, occlusion and visibility, depth versus
  physical contact, geometric clearance, unsupported inference, failure to abstain, output-format failure) and builds
  a gallery with the evidence objects outlined. The classes describe *which question was missed*, not why the model
  missed it.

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
  "options": ["V52", "the floor", "E65", "K29", "T28"],
  "reference_answer": "T28",
  "acceptable_answers": ["T28"],
  "verification_method": "contact_geometry+pybullet",
  "evidence": {"child": "N85", "supporter": "T28", "child_bottom_z_m": 0.15,
               "objects": {"N85": {"visibility": 0.7743}, "T28": {"visibility": 0.4997}},
               "independent_check": {"method": "pybullet_contacts+removal_test", "answer": "T28"}},
  "evidence_condition": "partially_observable",
  "expected_behavior": "answer",
  "qgroup_id": "s0000:supports_which:9ce610cf9f",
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
- Every evaluation run writes a manifest (`<results>/runs/<name>.json`): model id and the version string the API
  reported, request parameters, prompt fingerprint, dataset hashes, subset hash, counts of scored and failed calls,
  token totals, VisiProbe and Python versions. The report ends with a reproducibility section built from these, also
  written to `<results>/report/REPRODUCIBILITY.md`.
- Hosted models are not deterministic. One response per task is collected; run-to-run variance is not measured.
- Execution logs of the runs described here are in `docs/logs/`.

## Resources and cost

Measured on an Apple M4 (10 cores), sample configuration, 960×720 images:

| Step | Time |
|---|---|
| One base scene end to end (5 rendered views, ~145 candidate questions validated) | ≈ 11 CPU-seconds |
| 12 base scenes, 4 workers | 35 s wall clock |
| Fault-injection self-test (3 scenes) | 44 s |
| Re-validation of 339 tasks from disk | 17 s |
| Test suite (204 tests) | about 3 min |
| Blender Eevee, per image | ≈ 1.5 s (Cycles fallback: about 75 s per image on this machine) |

Measured on Kaggle (4 CPU cores, accelerator off) for the full 150-scene build (v3):

| Step | Time |
|---|---|
| Install, including compiling PyBullet | 4.5 min |
| Tests + smoke test | 2.6 min |
| Generation: 150 base scenes, 745 images, 28,771 candidates validated | 36.6 min |
| Fault-injection self-test | 2.2 min |
| Re-validation of 4,164 tasks from disk | 5.5 min |
| Simulated evaluation, metrics, report, demo | 0.9 min |
| **Whole notebook** | **53 min** |

The dataset zips to 265 MB. **No GPU is needed** for any of this, and no model is trained or fine-tuned. Peak memory is about 1.3 GB per worker (measured on a hard scene). The T4 only matters if you switch the
renderer to Blender or serve an open-weight model locally.

**API cost is the only external cost.** One request per task per model: about 1,000–1,300 input tokens (image plus
prompt) and 60–150 visible output tokens, plus whatever reasoning tokens the model spends. As a rough guide at Claude
Opus 5.5 list prices ($4 / $20 per million tokens) and an assumed 400 output tokens per task, that is about $0.013 per
task: around $8 for the 300-task pilot with its image-withheld control (600 requests) and around $45 for the
~3,200-task test split. Treat these as estimates; prices for the OpenAI and Google models were not looked up. The
60-task dev run comes first and its exact token totals are written to `<results>/runs/<name>.json`. Measured on
2026-11-21 for `claude-opus-5-5` at medium effort: 82,245 input and 10,988 output tokens for the 60 dev tasks, about
1,370 input and 183 output tokens per task, which is about $0.55 at the prices assumed above. The 300-task pilot
used 410,083 input and 74,696 output tokens with the image and 147,283 and 42,666 without it: about $4.60 for the
600 held-out requests at the same assumed prices.

## Kaggle

`notebooks/visiprobe_kaggle.ipynb` builds the benchmark unattended with the accelerator off: install, tests, smoke test,
full generation, self-test, re-validation, simulated evaluation (labelled), report, demo and packaging of outputs. Either attach the source as a Kaggle dataset named `visiprobe-src`
(`scripts/package_for_kaggle.sh` builds the zip) or set `SOURCE_GIT_URL` in the first code cell.

The notebook contains no shell magics. Each step writes a full log to `logs/` and the run ends with `summary.json`
(environment, step timings and exit codes, dataset and validation counts, leaderboard). Regenerate the notebook with
`python scripts/make_notebook.py`; add `--dry-run` with `VISIPROBE_SRC=$PWD VISIPROBE_NB_SCENES=2
VISIPROBE_SKIP_INSTALL=1` to execute the same cells locally on two scenes before pushing.

`notebooks/visiprobe_eval_kaggle.ipynb` evaluates real models on the finished v3 build and generates nothing. Attach
the `visiprobe-full-build` notebook output and the `visiprobe-src` dataset, switch on the Kaggle Secrets
`ANTHROPIC_API_KEY`, `OPENAI_API_KEY` and `GEMINI_API_KEY` (any subset) for the notebook, and run it. It verifies the
dataset hash, runs the provider checks and the 60-task dev subset, and stops. The held-out pilot only runs when
`RUN_TEST_PILOT = True` is set in the first cell **and** `protocol/eval_protocol_v1.json` exists in the attached
source. It has been executed locally without credentials (`--dry-run-eval`), where it stops after the provider
check; it has not been run on Kaggle.

```bash
scripts/package_for_kaggle.sh                                  # source zip, now including protocol/
mkdir -p dist/eval_kernel && cp notebooks/visiprobe_eval_kaggle.ipynb dist/eval_kernel/ && cp notebooks/kernel-metadata.eval.json dist/eval_kernel/kernel-metadata.json
kaggle kernels push -p dist/eval_kernel                        # creates the private notebook; attach Secrets in the UI, then Save & Run All
```

## Dashboard

`visiprobe dashboard` (or `streamlit run src/visiprobe/dashboard/app.py`, from the repository folder) opens 15 pages,
grouped by workflow stage. The sidebar selects the dataset (frozen v3, the shipped sample, or any generated or
precomputed-demo dataset) and the results made on it, and says whether those results are real, simulated or absent;
every page that shows scores carries the same label.

| Stage | Page | What it shows |
|---|---|---|
| Start | **Home** | what VisiProbe does, the pipeline, the frozen benchmark's numbers, recent jobs |
| | **Overview** | counts, composition, recognition versus reasoning |
| Build | **Task Factory** | configure and start generation jobs; progress, log, stop, resume; validation statistics, injected faults caught, integrity checks |
| | **Scene Lab** | one scene from a seed, generated, physics-checked, rendered and validated live; image, segmentation, depth, ground truth, question verdicts |
| | **Validation** | rejection reasons, per-check pass rates, fault-injection results, prior audit; *why was this candidate rejected?* with the objects drawn on the image |
| Evaluate | **Evaluate** | choose a dataset, a sample and models; availability, cost estimate, confirmation for paid models; the frozen sample and protocol; progress and failures |
| | **Leaderboard** | run kind and status, scored versus sent requests, failed calls, accuracy by capability and difficulty, recognition versus reasoning (raw and chance-corrected), abstention, calibration, risk-coverage, paired comparisons |
| | **Model Comparison** | models on the same task ids against a reference, paired statistics, the geometric clearance investigation |
| Analyze | **Task Explorer** | any task: image, question, options, reference behind *Reveal*, validation evidence, and every model's reply |
| | **Reliability** | abstention on unobservable tasks, consistency across camera views (each question counted once), option-order sensitivity |
| | **Failure Analysis** | failure taxonomy and gallery, incorrect predictions with the relevant objects outlined, the controlled experiments |
| | **Answer Order & Integrity** | Phase 6: option-order audit, integrity audit, the permutation experiment and its results |
| | **Independent Audit** | Phase 5: reproduced numbers, corrections, ablations, human-review package |
| Export & docs | **Export** | dataset or evaluation archives with a README and SHA256SUMS, verified before download |
| | **Reproducibility** | run manifests, provider checks, frozen protocols and subsets |

Opening a page never starts a model request or a build: jobs start only from the Task Factory and Evaluate buttons.

## Limitations

- **Synthetic-to-real gap.** Scenes are boxes, cylinders and procedural textures under simple lighting. Real warehouses
  have shrink wrap, printed labels, reflective floors, clutter, people, motion blur and lens distortion. A score here is
  evidence about geometric and physical reasoning under clean rendering, not a prediction of performance on real footage.
- **Tags.** Naming objects with drawn tags removes referring-expression ambiguity but adds a tag-reading step and covers
  part of small objects (tasks where a tag hides more than 55% of an object are rejected).
- **Three models, one pilot each.** `claude-opus-5-5`, a 4-bit `Qwen2.5-VL-7B-Instruct` and `gemma-3-4b-it` (4-bit and
  unquantized) have each been evaluated once on the same 300 held-out tasks. There is no confirmatory run on the full
  test split and no repeated run, and Qwen was not run unquantized (it does not fit a 16 GB card at 16-bit).
- **Tag legibility is not guaranteed for every model.** Gemma's default preprocessing leaves the tags only partly
  readable (24 of 40 on the recognition control), so its reasoning scores mix perception with reasoning.
- **No human baseline.** Whether a person can answer each question from the single image has not been measured. The
  validator establishes that the evidence is in the image, not that the judgement is easy. Two reviewers,
  reported by the project owner as independent, checked the 71 geometric tasks with a blinded kit and both support 54
  of them; that is a check on items, not a baseline, and the two agree poorly on the references (kappa 0.21).
- **The 300-task subset is unbalanced within question types.** It was stratified by capability, difficulty and evidence
  condition, not by question type or reference answer: every depth-versus-occlusion reference in it is "no", and
  robot-passage references are 17 "yes" to 5 "no". A single repeated reply can therefore score far from chance.
- **"Yes" is always option 1.** In all 1,307 yes/no tasks the options are listed yes, then no, so a preference for the
  word cannot be separated from a preference for the position.
- **The held-out 300 have now been examined item by item.** They must not be used to tune prompts, parsers or
  preprocessing; any such change needs development tasks, a new frozen protocol and a fresh held-out draw.
- **Abstention is narrow.** See the note under Metacognition: almost all unobservable tasks reduce to noticing that
  a named tag is absent, after being told to look for that.
- **The recognition control is easy and small** (211 test tasks, type or colour of a tagged object). If models are at
  ceiling on it, a recognition-versus-reasoning gap shows that these reasoning questions are harder than these
  recognition questions; it does not by itself locate a deficit in the model.
- **A 300-task pilot detects only large effects**: roughly ±13 points on a single capability and ±16 on the
  recognition gap. Differences between conditions are associations within a synthetic benchmark, not causal effects.
- **Benchmark accuracy is not cognition.** Scores describe behaviour on these tasks under this prompt.
- **Closed answer sets** allow deterministic scoring but permit guessing; chance and blind baselines are reported.
- **Single still image**: no video, stereo or depth sensor.
- **Stated confidence** may not reflect any internal probability.
- **Answer priors.** After rebalancing, an image-blind guesser is still about 3.4 points above uniform chance overall and
  up to 9 points on the worst templates (see the audit above). Report every model next to its own blind run.
- **Images are not bit-identical across CPU architectures.** Masks, depth maps and tasks are; RGB shading differs in
  under 0.1% of pixels. Use one published build of the images for any comparison between models.
- **Sample dataset size.** With 12 scenes many per-cell counts are below 30 and are flagged; use the full build for
  comparisons.
- The Blender backend uses flat materials and is plainer than the reference renderer's procedural textures.

## Repository layout

```text
configs/            dataset and evaluation configs (default, sample, kaggle_full, v3, eval, eval_mock)
src/visiprobe/
  scene.py geometry.py config.py pipeline.py dataset.py demo.py cli.py
  generator/        procedural warehouse scenes, camera views, evidence ablation
  render/           reference rasteriser, tag overlay, optional Blender backend
  ground_truth/     analytic engine and PyBullet verification
  questions/        21 rule-based templates, observability assessment
  validation/       independent re-derivation, validator, fault injection
  evaluation/       prompts, providers (hosted APIs and local open-weight inference), provider check, subsets,
                    protocol, runner, parsing, metrics, primary analysis, failure taxonomy, paired and multi-model
                    comparison, clearance analysis, figures, reports
  factory/          Task Factory: job store and locks, generation and evaluation jobs, worker, exports
  dashboard/        Streamlit app (app.py: research pages and navigation; product.py: Home, Task Factory,
                    Evaluate, Reliability, Export)
tests/              204 tests
protocol/           frozen evaluation subsets and frozen protocols (v1: claude-opus-5-5; v3: Qwen2.5-VL-7B; v4, v5: Gemma 3 4B)
notebooks/          Kaggle notebooks: benchmark build, hosted-model evaluation, open-weight models on a T4
scripts/            run_smoke.sh, run_full.sh, package_for_kaggle.sh, make_notebook.py
docs/               architecture and plan, pre-evaluation audit, presentation outline, demo script, logs
dataset/            sample dataset          results/   simulated evaluation outputs
demo/workspace/     precomputed demonstration: one generated dataset, one evaluation with simulated models
workspace/          your own Task Factory jobs (git-ignored; VISIPROBE_WORKSPACE moves it)
results_real/       the real-model pilot: raw replies, predictions, metrics, failure gallery, figures, report
experiments/        later experiments, each in its own folder (phase3_cross_model: Gemini, blocked;
                    phase4_open_weight: Qwen2.5-VL-7B and Gemma 3 4B on a Kaggle T4, cross-model report)
```

More detail: [`docs/ARCHITECTURE.md`](ARCHITECTURE.md), [`docs/AUDIT_PHASE2.md`](AUDIT_PHASE2.md), [`docs/PRESENTATION_OUTLINE.md`](PRESENTATION_OUTLINE.md),
[`docs/DEMO_SCRIPT.md`](DEMO_SCRIPT.md) (research demo), [`docs/DEMO.md`](DEMO.md) (product demo).
