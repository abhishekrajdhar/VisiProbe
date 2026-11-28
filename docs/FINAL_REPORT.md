# VisiProbe: final research report

_A synthetic visual reasoning benchmark for multimodal models in warehouse scenes, and an independent audit of what its first results do and do not show._

_Assembled by `scripts/phase5_report.py` from the result files of the Phase 5 audit and of Phase 6 (answer order, integrity, human review package). Numbers are read from those files, not typed. Results marked **pre-specified** were fixed in a frozen protocol before the held-out replies were read; everything marked **exploratory** was not._

## Summary

**What holds.**

1. **The reported numbers are reproducible.** An audit that shares no code with the evaluation pipeline re-scored all 2,400 raw replies and reproduced 137 of 139 reported quantities; the two that differ are one count that was off by one. Every system saw the same 300 task ids, the same question text and the same image files.
2. **Pre-specified primary result: recognition does not carry over to reasoning, in every system evaluated.** Recognition minus pooled reasoning, corrected for chance: Claude Opus 5.5 +0.15 [+0.09, +0.22]; Qwen2.5-VL-7B (4-bit) +0.71 [+0.52, +0.89]; Gemma 3 4B (4-bit) +0.46 [+0.22, +0.70]; Gemma 3 4B (bfloat16) +0.39 [+0.16, +0.63].
3. **The hosted reference model scores higher than each open-weight configuration**, overall and on pooled reasoning, under every reading of the replies and with any one question type left out: against Qwen2.5-VL-7B (4-bit) +39.0 [+33.0, +45.0] points; against Gemma 3 4B (4-bit) +59.3 [+53.2, +65.4] points; against Gemma 3 4B (bfloat16) +54.3 [+48.7, +59.9] points.
4. **Geometric clearance is the reference model's weakest area** (72.0% (36/50) against 92% to 100% elsewhere). Its 11 passability errors go one way: 10 are "no" where the reference is "yes". On inspection 5 of the 11 are errors on references the image supports.

**What the audit corrected.**

1. **"Quantization cost Gemma about 5 points" is withdrawn.** The two Gemma runs differ in weight format and compute precision at once, and 12 of the net 15 tasks between them are one question type to which the runs give opposite fixed replies. Without it the difference is +1.0 points [-2.6, +4.7].
2. **The open-weight models' geometric scores are mostly base rates.** Both Gemma configurations answered "yes" to every answerable robot-passage question, with the image and without it. 19 of the 4-bit configuration's 23 correct geometric answers come from question types it answered with one reply. Comparing such a score with another system's says little about geometric ability.
3. **Qwen's recognition score rests on a reading rule.** It gave most recognition answers as option numbers. With exact option text only, its primary difference is -0.02 [-0.24, +0.22]. The rule predates the held-out run and agrees with the model's own stated reason in every case, so the frozen score stands.
4. **Two factual errors in earlier write-ups** (three Qwen replies of a bare `null` were on unobservable tasks, not answerable ones; one false-confident count was 184, not 183).

**What the development-set ablation added (exploratory; 90 development tasks, three open-weight configurations, two Kaggle sessions, each condition asked once per session).**

- **gemma-3-4b-it-unquantized: the robot-passage reply follows the position of the option, not its content.** With the two options listed in the other order, the reply kept its position in 14 of the 14 tasks answered in both orders (the first-listed option) and kept its word in 0.
- **gemma-3-4b-it-unquantized: recognition rises when the named object is enlarged** (`crop`: 28 of 30 against 18 of 30 with the full image, +33.3 points [+6.7, +59.4]); geometric answers do not change (17 against 16 of 40).
- **qwen2.5-vl-7b-instruct: the robot-passage reply follows the position of the option, not its content.** With the two options listed in the other order, the reply kept its position in 8 of the 8 tasks answered in both orders (the second-listed option) and kept its word in 0.
- **Not evaluated in the first run:** `full_hires` for gemma-3-4b-it-unquantized; `full_hires` for qwen2.5-vl-7b-instruct (every request ran out of GPU memory on the 16 GB T4). The follow-up run evaluated the condition for gemma-3-4b-it and qwen2.5-vl-7b-instruct in setups that fit; gemma-3-4b-it-unquantized still has no higher-resolution result.
- **gemma-3-4b-it (4-bit, the configuration behind the held-out observation), option order:** of 14 robot-passage tasks answered in both orders, the reply kept its position in 14 (the first-listed option) and its word in 0.
- **gemma-3-4b-it, higher resolution (follow-up run):** recognition 21 against 15 of 30 (+20.0 points [+3.2, +38.2]: higher; exact McNemar p = 0.070 on 7 tasks gained and 1 lost); geometric 17 against 19 of 40 (-5.0 points [-13.2, +0.0]: no detectable change); abstention 0 against 0 of 20 (+0.0 points [+0.0, +0.0]: no detectable change).
- **qwen2.5-vl-7b-instruct, higher resolution (follow-up run):** recognition 28 against 25 of 30 (+10.0 points [-3.3, +25.9]: no detectable change); geometric 13 against 16 of 40 (-7.5 points [-23.1, +5.9]: no detectable change); abstention 12 against 11 of 20 (+5.0 points [-11.1, +21.7]: no detectable change).

**What Phase 6 added (answer order, integrity, human review package).**

- **The option order of v3 is fixed where it matters most.** All 1,307 yes/no tasks list `yes` first and every ordered scale is listed in scale order, so in those templates no v3 result can separate a preference for a position from a preference for an answer. The other 11 templates draw a random order, and their reference positions are uniform (one count per question group, Holm-adjusted).
- **Stored held-out replies already show a first-option preference where the order is random, for some systems and conditions.** Wrong answers landing on option 1 (shuffled templates): Claude Opus 5.5, image withheld 33 of 52 against 33% expected, +30.8 points [+16.5, +43.6]; Gemma 3 4B (4-bit), image withheld 36 of 50 against 33% expected, +39.0 points [+25.7, +50.8]; Gemma 3 4B (bfloat16), image withheld 25 of 45 against 33% expected, +22.6 points [+6.2, +37.1]. The interval includes zero for Qwen2.5-VL-7B (4-bit) (+0.0 [-25.0, +41.7]); Qwen2.5-VL-7B (4-bit), image withheld (-3.6 [-34.7, +30.8]); Gemma 3 4B (4-bit) (+18.7 [-1.3, +39.5]); Gemma 3 4B (bfloat16) (+12.4 [-6.5, +31.9]). Too few wrong answers to tell: Claude Opus 5.5. Observational: each task was asked in one order.
- **Balanced permutation of options (188 development tasks, three open-weight configurations, every order of every task, with the image and without it; exploratory, not a benchmark score):** the option chosen depends on where it is listed. First-listed option against 1/k, in three groups that are not to be merged. (8) Interval excludes zero, sign-flip p < 0.05, and still below 0.05 after Holm's adjustment over all 23 estimable cells: Gemma 3 4B (4-bit), with the image, yes/no: 65% against 50%, +14.8 points [+10.9, +19.2]; Gemma 3 4B (4-bit), with the image, shuffled options: 42% against 24%, +17.7 points [+12.9, +22.9]; Gemma 3 4B (4-bit), image withheld, yes/no: 78% against 50%, +28.2 points [+23.1, +33.1]; Gemma 3 4B (4-bit), image withheld, shuffled options: 62% against 24%, +37.3 points [+31.1, +43.7]; Gemma 3 4B (bfloat16), with the image, shuffled options: 37% against 24%, +13.2 points [+7.8, +18.9]; Gemma 3 4B (bfloat16), image withheld, yes/no: 82% against 50%, +31.7 points [+27.4, +35.9]; Gemma 3 4B (bfloat16), image withheld, shuffled options: 43% against 24%, +18.5 points [+12.8, +24.3]; Qwen2.5-VL-7B (4-bit), with the image, yes/no: 36% against 50%, -14.3 points [-19.4, -9.2]. (2) Interval excludes zero and p < 0.05, but not after the adjustment: Gemma 3 4B (4-bit), image withheld, ordered scale: 32% against 25%, +7.3 points [+2.9, +12.8]; Gemma 3 4B (bfloat16), with the image, yes/no: 60% against 50%, +9.5 points [+3.8, +15.8]. (4) Interval excludes zero only (the design's own rule; the test does not reach 0.05): Gemma 3 4B (4-bit), with the image, ordered scale: 31% against 25%, +6.3 points [+1.0, +12.1]; Gemma 3 4B (bfloat16), with the image, ordered scale: 20% against 25%, -5.2 points [-9.7, -1.1]; Gemma 3 4B (bfloat16), image withheld, ordered scale: 30% against 25%, +5.2 points [+1.9, +9.2]; Qwen2.5-VL-7B (4-bit), image withheld, two options named in the question: 19% against 50%, -31.2 points [-43.8, -12.5]. Other cells: no detectable effect. The adjustment was added by the claim audit after the run; the design specified unadjusted intervals. The effect differs by question type (section 10).
- **What that does to the earlier clearance results.** Every v3 yes/no question lists `yes` first. On the tagged-robot passage question the open-weight configurations' replies changed with the order on every development task they answered in both orders: Gemma 3 4B (4-bit), tagged-robot question: first-listed option in 44 of 44 requests, the same answer in both orders on 0 of 22 tasks; stated-width question: first-listed option in 22 of 44 requests, the same answer in both orders on 22 of 22 tasks. Gemma 3 4B (bfloat16), tagged-robot question: first-listed option in 44 of 44 requests, the same answer in both orders on 0 of 22 tasks; stated-width question: first-listed option in 27 of 44 requests, the same answer in both orders on 17 of 22 tasks. Qwen2.5-VL-7B (4-bit), tagged-robot question: first-listed option in 0 of 30 requests, the same answer in both orders on 0 of 15 tasks; stated-width question: first-listed option in 16 of 38 requests, the same answer in both orders on 16 of 19 tasks. Their held-out answers to that question (and the collision and detour counts built on them) are therefore replies under one fixed order, confounded with option position; they are kept as measured and are not evidence of how these models judge a gap. This does not show that the models have no geometric ability, and it does not show that every reply was caused by position (section 10).
- **Integrity audit: 24 checks pass, 5 findings.** Hashes, task ids, prompts, images, splits, protocol timing and reproducibility hold; the findings are the fixed option orders, three templates with no development task, the observability rules of the clearance items, and that 57 of 60 held-out unobservable tasks are unobservable because a named object is missing (section 11).
- **Blinded human review, version 2:** two reviewers (R2, R3), reported by the project owner as independent, reviewed the 71 geometric items of the held-out subset; under the rule fixed before any response, both support 54 of 71 (2 ambiguous, 11 split, 4 reference doubtful); they agree on whether the reference is correct in 76% of items (kappa 0.21). Two people are a check on items, not a human baseline (section 8).

**What is not established.**

- Whether people can read the geometric answers from the pictures. The references are correct as geometry; a blinded human review package (version 2) is built and was run: two reviewers (R2, R3), reported by the project owner as independent, reviewed the 71 geometric items of the held-out subset; under the rule fixed before any response, both support 54 of 71 (2 ambiguous, 11 split, 4 reference doubtful); they agree on whether the reference is correct in 76% of items (kappa 0.21). So the question is answered for the items both reviewers support and stays open for the others (section 8).
- Whether more encoder pixels help. For the 4-bit Gemma configuration with pan-and-scan, recognition was higher on 30 development tasks by an interval that excludes zero while the exact test gives p = 0.070; it has not been repeated. Geometric answers showed no detectable change in either configuration tested, with 40 tasks per cell, which can show only large effects. The bfloat16 Gemma configuration and the reference model were not tested, and v3 images hold no more detail than 960 x 720 pixels.
- Whether the option-order effect holds on the held-out tasks or for the reference model with the image. The balanced permutation experiment ran on development tasks only.
- Why a model's reply follows option position for one question type and the word for another.
- Anything about model size, architecture or training. Systems differ in many ways at once; no causal claim is made.
- Anything beyond these 300 synthetic tasks, this one prompt and one run per system.

## 1. Research questions

| | Question | Status |
|---|---|---|
| RQ1 | Does high object-recognition performance imply reliable spatial and physical reasoning in a multimodal model? | **pre-specified primary analysis** |
| RQ2 | Does a model abstain when the image does not contain the evidence a question needs? | pre-specified as a reported measure; analyses exploratory |
| RQ3 | Do conclusions about models hold across systems run on identical tasks? | paired comparisons pre-specified in form; multiplicity handling and sensitivity analyses exploratory |
| RQ4 | Where do geometric clearance judgements fail, and are the reference answers visually defensible? | exploratory |
| RQ5 | Do image resolution and cropping change the answers? | exploratory; run on development tasks; the higher-resolution condition did not fit the GPU |

The hypothesis behind RQ1: *high object-recognition performance does not necessarily imply reliable spatial and physical reasoning in frontier multimodal models.* The benchmark measures task accuracy under one prompt. It does not measure cognition or general reasoning, and no such claim is made from it.

## 2. Benchmark construction

- **Scenes.** 150 procedurally generated warehouse scenes (seed 20261120, config `ee01acc36cef`), 50 each at three difficulty levels, simulated for physical validity with Bullet and rendered at 960 x 720 by a deterministic rasteriser that produces the image, instance mask and depth map in one pass.
- **Views.** 745 images: 450 camera views and 295 evidence-removal views, in which a screen is placed to hide one object partly or fully while everything else stays the same.
- **Tasks.** 28,771 candidate questions; 24,535 passed validation; 4,164 selected; 99 removed so that answers cannot be guessed from the question text; **4,065 tasks**: occlusion reasoning 1064, recognition control 261, geometric reasoning 888, physical reasoning 892, spatial reasoning 960.
- **Abstention by design.** 399 tasks are unobservable: a named object has no tag in the image or the decisive region is hidden. The expected behaviour is to abstain.
- **Conventions given to every system.** Objects carry text tags; left and right are the camera's; floor grid lines are 1 m apart; gaps are measured along the floor between nearest edges.
- **Split.** By scene: 3,244 test tasks, 821 development tasks. Prompts and the parser were developed on development tasks only.
- **Evaluated subset.** 300 test tasks from 113 scenes (`protocol/subsets/test_pilot_300_seed7.json`): 40 recognition, 50 for each of four reasoning capabilities, 60 unobservable. Stratified by capability, difficulty and evidence condition. It was **not** stratified by question type or reference answer, which matters in sections 6 and 8.

## 3. Validation methodology

Simulator ground truth is not by itself evidence that an answer can be seen in an image. Validation therefore has layers, and the report says which were completed.

| Layer | What it checks | Status |
|---|---|---|
| Second derivation of every answer by a different route (ray casting, Bullet contacts, depth back-projection, boundary sampling) | the reference is right as a fact about the scene | done at build; 24,156 checks over the validated candidates |
| Fault injection into the validator | the validator catches wrong references, floating and interpenetrating objects, tampered masks | done on a 3-scene sample: 438 of 438 wrong reference, 18 of 18 floating object, 18 of 18 interpenetration, 165 of 165 tampered mask, 7 of 7 stale image |
| Observability rules at build | every evidence object tagged, at least 25% visible, decisive region in view | done; 2,636 candidates rejected for observability |
| Image-withheld control | answers are not guessable from the text | done for every system, same 300 tasks |
| Independent metric audit (Phase 5) | reported numbers follow from the raw replies | done: 137 of 139 reproduced |
| Raw-response verification (Phase 5) | a striking behaviour is not a parser or prompt artefact | done |
| Independent re-derivation of geometric references (Phase 5) | gap, robot width and requirement from raw scene geometry | done: 71 of 71 agree |
| Measured answerability of geometric items (Phase 5) | gap floor in view, margin in pixels, robot visibility | done for all 71 geometric tasks in the subset |
| Inspection of the reference model's geometric errors | whether each reference is visually defensible | done, **unblinded, by an AI model of the same family as the reference system** |
| Blinded human review | whether people read the reference from the picture | done: 2 reviewers, 71 geometric items of the held-out subset; both support 54 (section 8) |

A human baseline does not exist: 2 people checking 71 items is a check on those items, not a measurement of how well people do on the benchmark. Where an item has a human verdict (section 8) that verdict is the evidence for it. For every other item, "visually defensible" in this report still means: correct as geometry, in view by measurement, and judged readable by an unblinded AI reviewer, which is weaker than a human judgement.

## 4. Frozen protocols

A protocol file records the dataset hash, prompt fingerprint, task ids, model settings, scoring settings, the analysis plan and SHA-256 hashes of the prompt, parser, runner, metric and provider source files. The evaluator refuses a held-out request unless a matching protocol exists and the code hashes still match.

| Protocol | Frozen at | SHA-256 (first 16) | System | Code files pinned |
|---|---|---|---|---:|
| `eval_protocol_v1.json` | 2026-11-21T00:54:31 | `fe6dd7fd89d33b7c` | claude-opus-5-5 via anthropic | 8 |
| `eval_protocol_v3_open_weight.json` | 2026-11-21T02:46:00 | `b098716b3daa4f84` | Qwen/Qwen2.5-VL-7B-Instruct via hf_local | 8 |
| `eval_protocol_v4_gemma-3-4b-it.json` | 2026-11-21T06:41:12 | `ec43153323f3f666` | google/gemma-3-4b-it via hf_local | 8 |
| `eval_protocol_v5_gemma-3-4b-it-unquantized.json` | 2026-11-21T09:16:59 | `1ee44466ad8e2f0e` | google/gemma-3-4b-it via hf_local | 9 |

- All protocols name the same dataset hash, prompt fingerprint, scoring settings and task ids, and the same hashes for the prompt, parser, runner and metric files: **True** (metric audit, section 2).
- There is no v2 file: that number was kept for a cross-model run with Gemini, which was not carried out (the available API tier had no quota; nothing was substituted).
- **Analysis plan frozen in v1:** per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, both corrected for chance, answerable tasks only, 95% bootstrap interval clustered by base scene.
- **Disclosed deviations.** The pooled chance-corrected interval was implemented after the freeze and before the results were read. Reading rules for answers given as option numbers were added on development tasks before the freeze. Everything in Phase 5 (this report's sensitivity analyses, tiers, balanced accuracy, Holm adjustment) was designed after the held-out results were known and is exploratory.
- **Nothing frozen was changed in Phase 5.** No protocol, prediction, raw reply or earlier report was edited; corrections were appended as new sections or new files.

## 5. Model comparison

Each row is a model run under one inference configuration (statistical report, section 1). Differences between rows are differences between those configurations as run.

| System | Overall | 95% CI (scenes resampled) | Recognition | Spatial | Physical | Occlusion | Geometric | Reasoning pooled | Correct abstention |
|---|---|---|---|---|---|---|---|---|---|
| Claude Opus 5.5 | 93.0% (279/300) | [90.3, 95.5] | 100.0% (40/40) | 100.0% (50/50) | 98.0% (49/50) | 92.0% (46/50) | 72.0% (36/50) | 90.5% (181/200) | 96.7% (58/60) |
| Qwen2.5-VL-7B (4-bit) | 54.0% (162/300) | [47.9, 59.9] | 82.5% (33/40) | 62.0% (31/50) | 52.0% (26/50) | 24.0% (12/50) | 30.0% (15/50) | 42.0% (84/200) | 75.0% (45/60) |
| Gemma 3 4B (4-bit) | 33.7% (101/300) | [28.4, 39.1] | 60.0% (24/40) | 58.0% (29/50) | 36.0% (18/50) | 14.0% (7/50) | 46.0% (23/50) | 38.5% (77/200) | 0.0% (0/60) |
| Gemma 3 4B (bfloat16) | 38.7% (116/300) | [33.8, 43.4] | 62.5% (25/40) | 56.0% (28/50) | 32.0% (16/50) | 38.0% (19/50) | 54.0% (27/50) | 45.0% (90/200) | 1.7% (1/60) |

**Paired differences on the identical 300 task ids** (points; 95% interval from resampling scenes; a system is called higher only if the interval excludes zero):

| Pair | Overall | Reasoning pooled | Recognition | Abstention | Smallest overall difference under any sensitivity analysis |
|---|---|---|---|---|---|
| Claude Opus 5.5 against Qwen2.5-VL-7B (4-bit) | +39.0 [+33.0, +45.0], first higher | +48.5 [+40.1, +56.5], first higher | +17.5 [+7.5, +30.0], first higher | +21.7 [+11.7, +32.8], first higher | +37.1 |
| Claude Opus 5.5 against Gemma 3 4B (4-bit) | +59.3 [+53.2, +65.4], first higher | +52.0 [+43.2, +60.5], first higher | +40.0 [+25.0, +55.0], first higher | +96.7 [+91.7, +100.0], first higher | +57.1 |
| Claude Opus 5.5 against Gemma 3 4B (bfloat16) | +54.3 [+48.7, +59.9], first higher | +45.5 [+36.9, +53.8], first higher | +37.5 [+22.5, +52.5], first higher | +95.0 [+88.7, +100.0], first higher | +51.8 |
| Qwen2.5-VL-7B (4-bit) against Gemma 3 4B (4-bit) | +20.3 [+12.1, +28.3], first higher | +3.5 [-6.9, +13.5], not distinguishable | +22.5 [+5.0, +40.0], not distinguishable after adjustment | +75.0 [+63.9, +85.2], first higher | +13.0 |
| Qwen2.5-VL-7B (4-bit) against Gemma 3 4B (bfloat16) | +15.3 [+7.6, +22.9], first higher | -3.0 [-13.6, +7.5], not distinguishable | +20.0 [+2.5, +37.5], not distinguishable after adjustment | +73.3 [+62.1, +83.9], first higher | +9.7 |
| Gemma 3 4B (4-bit) against Gemma 3 4B (bfloat16) | -5.0 [-9.2, -1.0], second higher | -6.5 [-12.1, -1.0], second higher | -2.5 [-12.5, +7.5], not distinguishable | -1.7 [-5.3, +0.0], not distinguishable | -1.0 |

Full tables with exact McNemar and permutation tests, Holm-adjusted p-values, matched odds ratios and Cohen's g are in `experiments/phase5_validation/statistics/STATISTICAL_REPORT.md`.

**No causal claim.** The systems differ in training data, architecture, parameter count, numerical precision, quantization, image preprocessing, hosting and reasoning budget, all at once. The comparison says how these systems, as configured, did on these tasks. It does not say why.

## 6. Recognition versus reasoning

### Pre-specified primary analysis

| System | Recognition (chance-corrected) | Reasoning (chance-corrected) | Difference | 95% CI | Interval excludes zero |
|---|---:|---:|---:|---|---|
| Claude Opus 5.5 | 1.00 | 0.85 | +0.15 | [+0.09, +0.22] | yes |
| Qwen2.5-VL-7B (4-bit) | 0.77 | 0.06 | +0.71 | [+0.52, +0.89] | yes |
| Gemma 3 4B (4-bit) | 0.47 | 0.00 | +0.46 | [+0.22, +0.70] | yes |
| Gemma 3 4B (bfloat16) | 0.50 | 0.11 | +0.39 | [+0.16, +0.63] | yes |

The hypothesis is supported in each system: recognition is higher than reasoning by more than chance variation. The meaning differs by system. The reference model recognises every object asked about and still loses ground on reasoning, mostly on clearance. The open-weight configurations recognise most objects and score at or near the chance-corrected floor on reasoning.

### Cautions from the audit (exploratory)

| System | Primary difference as frozen | With exact option text only | Yes/no balanced accuracy (0.50 = one reply throughout) | 95% CI |
|---|---|---|---:|---|
| Claude Opus 5.5 | +0.15 | +0.20 [+0.13, +0.28] | 0.88 | [0.81, 0.95] |
| Qwen2.5-VL-7B (4-bit) | +0.71 | -0.02 [-0.24, +0.22] | 0.48 | [0.35, 0.60] |
| Gemma 3 4B (4-bit) | +0.46 | +0.47 [+0.22, +0.70] | 0.42 | [0.32, 0.51] |
| Gemma 3 4B (bfloat16) | +0.39 | +0.36 [+0.12, +0.61] | 0.39 | [0.30, 0.48] |

- The recognition side depends on how answers are read for a system that replies with option numbers (Qwen). The frozen reading is justified and pre-dates the run; the dependence is real.
- The reasoning side is inflated for a system that gives one reply to a whole question type whose references are mostly that reply. Scored so that one reply throughout earns nothing, only the reference model is above 0.50 on yes/no questions. So for the open-weight configurations the true recognition-reasoning difference is, if anything, larger than the primary number.

## 7. Abstention

Sixty of the 300 tasks are unobservable. Four quantities are kept apart because they are easy to merge:

| System | Correct abstention (of 60) | Failure to abstain | ...by giving an answer | Needless abstention on answerable tasks (of 240) | Wrong answers on answerable tasks | Incorrect overall (of 300) |
|---|---:|---:|---:|---:|---:|---:|
| Claude Opus 5.5 | 58 | 2 | 2 | 1 | 18 | 21 |
| Qwen2.5-VL-7B (4-bit) | 45 | 15 | 12 | 39 | 84 | 138 |
| Gemma 3 4B (4-bit) | 0 | 60 | 60 | 0 | 139 | 199 |
| Gemma 3 4B (bfloat16) | 1 | 59 | 59 | 0 | 125 | 184 |

**False confident answers** (a wrong answer, including any answer to an unobservable task, stated with confidence of at least 0.8):

| System | Count | Over all 300 tasks | Over answers given | Answers stated with confidence >= 0.8 |
|---|---:|---|---|---|
| Claude Opus 5.5 | 3 | 1.0% (3/300) | 1.2% (3/241) | 156 of 241 |
| Qwen2.5-VL-7B (4-bit) | 95 | 31.7% (95/300) | 44.6% (95/213) | 212 of 213 |
| Gemma 3 4B (4-bit) | 199 | 66.3% (199/300) | 66.3% (199/300) | 300 of 300 |
| Gemma 3 4B (bfloat16) | 184 | 61.3% (184/300) | 61.5% (184/299) | 299 of 299 |

- The reference model abstains on nearly every unobservable task and almost never needlessly. Its stated confidence varies, so the false-confident measure carries information for it.
- Qwen abstains on 45 of the 60 unobservable tasks, and also on 39 answerable ones; with the image withheld it abstains on 193 of 240 answerable tasks although told to guess. Its abstention is real but not well targeted.
- Both Gemma configurations essentially never abstain and state high confidence on every answer. For them "false confident answers" is the error count under another name, and the denominator must be answers given when comparing with a system that abstains.

**With the image withheld** (answerable tasks):

| System | Correct with the image | Correct without it | Difference (points) | 95% CI |
|---|---:|---:|---:|---|
| Claude Opus 5.5 | 92.1% | 31.2% | +60.8 | [+53.6, +68.0] |
| Qwen2.5-VL-7B (4-bit) | 48.8% | 8.8% | +40.0 | [+32.5, +47.4] |
| Gemma 3 4B (4-bit) | 42.1% | 35.8% | +6.2 | [+0.0, +12.5] |
| Gemma 3 4B (bfloat16) | 47.9% | 41.2% | +6.7 | [+0.0, +13.5] |

For both Gemma configurations the image adds about six points and the interval reaches zero. On these tasks their answers depend on the picture very little.

## 8. Geometric failure analysis (exploratory)

### The reference model

- 72.0% (36/50) on geometric tasks: 22 of 33 on passability questions, 14 of 17 on gap size and comparison.
- **Direction.** Of 11 passability errors, 10 are "no" where the reference is "yes" and one is an abstention; none is a "yes" where the reference is "no". In 26 replies that state a gap width, the stated width is below the true gap in 23 (mean -0.32 m). The stated widths point to gaps read as narrower than they are. For a robot deciding whether to drive through, errors in that direction are the safe ones, at the cost of refusing passable routes. These replies were all given with `yes` listed first; whether the direction holds with the options in the other order was not tested for the reference model under the protocol request (section 10).
- **Not confined to hard items.** By rules that describe the item and not the answer (margin, gap floor in view, robot visibility), it is right on 11 of 15 clear items and 11 of 18 hard ones.
- **Are the references defensible?** As geometry, yes: 71 of 71 re-derived independently. By unblinded inspection of the 11 passability errors: 5 defensible, 3 ambiguous, 2 borderline, 1 reference not defensible.

| Task | Reference | Model | Gap / needed (m) | Margin (px) | Gap floor in view | Angle to line of sight | Robot visible | Inspection verdict |
|---|---|---|---|---:|---:|---:|---:|---|
| task_00204 | yes | no | 0.9533 / 0.82 | 7.3 | 60% | 19 deg | 50% | ambiguous |
| task_00210 | yes | no | 0.9533 / 0.82 | 7.3 | 60% | 19 deg | 100% | ambiguous |
| task_00295 | yes | no | 0.9062 / 0.7 | 18.0 | 100% | 44 deg | stated width | borderline |
| task_00738 | yes | no | 0.9738 / 0.8 | 6.5 | 100% | 15 deg | stated width | ambiguous |
| task_01413 | yes | no | 1.1391 / 0.82 | 34.6 | 60% | 47 deg | 100% | defensible |
| task_01570 | yes | no | 1.1101 / 0.82 | 28.7 | 100% | 66 deg | 100% | defensible |
| task_01984 | yes | no | 1.2177 / 0.82 | 41.2 | 100% | 65 deg | 100% | defensible |
| task_02011 | yes | no | 1.382 / 0.82 | 34.9 | 100% | 20 deg | 100% | defensible |
| task_02522 | yes | no | 1.1718 / 0.82 | 20.8 | 96% | 43 deg | 59% | defensible |
| task_02732 | yes | no | 1.0552 / 0.9 | 16.7 | 100% | 55 deg | stated width | borderline |
| task_03493 | no | abstain | 0.6314 / 0.82 | 26.7 | 100% | 73 deg | 33% | reference not defensible |

One reference is not defensible: in `task_03493` a third of the robot is visible and its width cannot be read, yet the task counts as answerable; the model abstained. With the 6 doubtful items set aside the reference model's geometric accuracy would be 36 of 44. That bound is one-sided (only its errors were inspected) and is not a score. Clearance remains its weakest capability either way. No task was removed from v3.

### The open-weight configurations

- **Gemma 3 4B (4-bit)**, robot-passage questions (32): "yes" 32, abstained 0 with the image; "yes" 32, abstained 0 without it. Discrimination between passable and impassable gaps: +0.00.
- **Gemma 3 4B (bfloat16)**, robot-passage questions (32): "yes" 31, abstained 0 with the image; "yes" 32, abstained 0 without it. Discrimination between passable and impassable gaps: +0.00.
- **Qwen2.5-VL-7B (4-bit)**, robot-passage questions (32): "yes" 0, abstained 18 with the image; "yes" 0, abstained 30 without it. Discrimination between passable and impassable gaps: +0.00.

Checked before calling this a reasoning failure: the parser reads all 108 yes/no replies of every run the same way a second, independent reading does; the prompt is identical for every system; the same systems give "no" to every question of other types, so it is not "always the first option" across the board (for this one question type a later control on development tasks shows that it is the first option; section 9). What the Gemma replies show is that the answer is **fixed by the question text**: it does not follow the reference and does not change when the image is withheld. Qwen never answers "yes" to this question type: it says "no" or abstains, and does not follow the reference either. The stated reasons of the bfloat16 Gemma run compare the gap with 0.1 m or 0.2 m in 27 of 32 replies, leaving the robot's width out; under that misreading every gap passes. So the accurate statement is a failure to use the image and to apply the requirement as written. It is not evidence about how these models would judge a gap they attended to, in either direction.

### Blinded human review of the geometric items (Phase 6)

Two reviewers (codes R2, R3) reviewed the 71 geometric items of the held-out subset with the blinded kit. For each item a reviewer recorded whether the needed information is visible, their own answer, whether the picture is ambiguous and whether the wording is precise; only after those were locked was the reference shown and judged. That the reviewers are independent of the project, worked separately and had not seen its results is the project owner's statement; the repository cannot establish it (`experiments/phase6_order_and_review/human_review_v2/responses/NOTES.md` lists what it does show). Everything below is computed by `scripts/score_human_review_v2.py` from the two response files, under the rule written in the kit's README before any response existed (`experiments/phase6_order_and_review/human_review_v2/results/HUMAN_REVIEW_RESULTS.md`).

| Reviewer | Items | Own answer on answerable items: agrees with the reference / another option / cannot tell | Unobservable items: cannot tell / gave an answer | Reference judged correct / incorrect / cannot tell | Median seconds per item |
|---|---:|---|---|---|---:|
| R2 | 71 | 33 / 16 / 1 | 21 / 0 | 54 / 17 / 0 | 46 |
| R3 | 71 | 44 / 4 / 2 | 21 / 0 | 65 / 0 / 6 | 45 |

Agreement between the reviewers (95% intervals from 2,000 item-bootstrap draws):

| Question | Items | Percent agreement | Cohen's kappa | Gwet's AC1 |
|---|---:|---|---|---|
| A1 information visible | 71 | 0.85 [0.76, 0.93] | 0.70 [0.54, 0.84] | 0.79 [0.67, 0.91] |
| A2 own answer | 71 | 0.82 [0.72, 0.90] | 0.76 [0.64, 0.86] | 0.80 [0.69, 0.89] |
| A3 picture ambiguous | 71 | 0.83 [0.75, 0.92] | 0.18 [-0.07, 0.48] | 0.79 [0.64, 0.90] |
| A4 wording precise | 71 | 1.00 [1.00, 1.00] | n/a | 1.00 [1.00, 1.00] |
| B5 reference correct | 71 | 0.76 [0.65, 0.86] | 0.21 [0.09, 0.32] | 0.72 [0.58, 0.83] |

Item verdicts. With two reviewers a majority means both: an item is *supported* only if both gave the reference as their own answer and both judged it correct; *reference doubtful* if both judged it incorrect or both gave another option as their own answer; *ambiguous* if both marked the picture ambiguous or the wording imprecise; otherwise *split*. An item with a "cannot tell" on the reference cannot be supported. No response was missing.

| Verdict | Items | `gap_bin` | `passage_numeric` | `robot_passage` | `wider_gap` |
|---|---:|---:|---:|---:|---:|
| supported | 54 | 8 | 12 | 24 | 10 |
| ambiguous | 2 | 0 | 0 | 2 | 0 |
| split | 11 | 4 | 1 | 6 | 0 |
| reference doubtful | 4 | 2 | 2 | 0 | 0 |

Both reviewers support 54 of the 71 items: all 21 of the 21 unobservable items and 33 of the 50 answerable ones. The other 17 answerable items are not supported by both. The reviewers differ most on the reference itself: R2 judged 17 references incorrect and R3 judged 0 references incorrect; they agree on that question in 76% of items, with a kappa of 0.21 [0.09, 0.32]. That agreement is low. Every one of the 17 items not supported is an item on which one reviewer judged the reference incorrect and the other did not. On none of the 4 "reference doubtful" items did both reviewers judge the reference incorrect: the label comes from both giving another option as their own answer before they saw the reference. A split item is a disagreement between two people. It does not say which of them is right.

After unblinding, post hoc: the item verdicts against how each evaluated system answered the item, and against the Phase 5 inspection (unblinded, by an AI model).

| Group | Items | supported | ambiguous | split | reference doubtful |
|---|---:|---:|---:|---:|---:|
| Claude Opus 5.5: abstained | 22 | 21 | 1 | 0 | 0 |
| Claude Opus 5.5: correct | 36 | 27 | 1 | 6 | 2 |
| Claude Opus 5.5: wrong | 13 | 6 | 0 | 5 | 2 |
| Gemma 3 4B (bfloat16): correct | 27 | 20 | 0 | 7 | 0 |
| Gemma 3 4B (bfloat16): wrong | 44 | 34 | 2 | 4 | 4 |
| Gemma 3 4B (4-bit): correct | 23 | 17 | 0 | 5 | 1 |
| Gemma 3 4B (4-bit): wrong | 48 | 37 | 2 | 6 | 3 |
| Phase 5 inspection: ambiguous | 5 | 0 | 0 | 3 | 2 |
| Phase 5 inspection: borderline | 3 | 2 | 0 | 1 | 0 |
| Phase 5 inspection: defensible | 5 | 4 | 0 | 1 | 0 |
| Phase 5 inspection: reference not defensible | 1 | 0 | 1 | 0 | 0 |
| Phase 5 tier: clear | 15 | 13 | 0 | 2 | 0 |
| Phase 5 tier: hard | 18 | 9 | 2 | 5 | 2 |
| Qwen2.5-VL-7B (4-bit): abstained | 30 | 23 | 1 | 6 | 0 |
| Qwen2.5-VL-7B (4-bit): correct | 15 | 11 | 1 | 2 | 1 |
| Qwen2.5-VL-7B (4-bit): wrong | 26 | 20 | 0 | 3 | 3 |

Human review supports the reference answers for 6 of the 13 items answered incorrectly by Claude Opus 5.5. The remaining 7 involve disputed or doubted references (5 split, 2 reference doubtful), so their model-scoring outcomes should be interpreted cautiously. Of its 36 correct answers, 27 are on supported items. This is a statement about these items only. It does not confirm the errors as model failures, it does not show the model right where the reference is disputed, and it says nothing about geometric tasks that were not reviewed or about the rest of the benchmark.

Sensitivity check, post hoc and **not a benchmark score**: accuracy on the answerable geometric items of the held-out subset, on all of them and on those both reviewers support. The official scores are the ones in section 5, computed on all items; nothing is removed from v3.

| System | All answerable geometric items | Items both reviewers support |
|---|---|---|
| Claude Opus 5.5 | 36 of 50 (72.0%) | 27 of 33 (81.8%) |
| Qwen2.5-VL-7B (4-bit) | 15 of 50 (30.0%) | 11 of 33 (33.3%) |
| Gemma 3 4B (4-bit) | 23 of 50 (46.0%) | 17 of 33 (51.5%) |
| Gemma 3 4B (bfloat16) | 27 of 50 (54.0%) | 20 of 33 (60.6%) |

Every system scores somewhat higher on the supported items and the order of the systems is the same. With 33 items the intervals are wide, and which items are "supported" was decided by two reviewers who disagree often.

Two people are a check on items, not a human baseline for the benchmark, and not a test of any model. The 17 items that are doubtful, split or ambiguous stay in v3 as they are; they are candidates for adjudication by more reviewers or for a new benchmark version. v3 is not edited and no v3 score changes.

## 9. Image preprocessing ablation (exploratory)

**Status: run** on 90 development tasks (20 abstention, 40 geometric, 30 recognition; none in the held-out subset), one Kaggle Tesla T4, the bfloat16 Gemma configuration of protocol v5 and the 4-bit Qwen configuration of protocol v3. Question, system prompt, parser and scorer are the frozen ones. An independent re-scoring of all 778 replies agrees with the stored scores. Full tables: `experiments/phase5_validation/ablation/results/ABLATION_RESULTS.md`.

| System | Condition | Requests answered | Recognition | Geometric | Correct abstention | Peak GPU memory (MB) |
|---|---|---|---|---|---|---:|
| gemma-3-4b-it-unquantized | `full` | 90 of 90 | 60% (18/30) | 40% (16/40) | 0% (0/20) | 10646 |
| gemma-3-4b-it-unquantized | `full_hires` | 0 of 90 | not evaluated | not evaluated | not evaluated | 90 x CUDA out of memory during generation |
| gemma-3-4b-it-unquantized | `crop` | 90 of 90 | 93% (28/30) | 42% (17/40) | 0% (0/20) | 10646 |
| gemma-3-4b-it-unquantized | `full_plus_crop` | 90 of 90 | 93% (28/30) | 38% (15/40) | 0% (0/20) | 13080 |
| gemma-3-4b-it-unquantized | `full_options_reversed` | 29 of 29 | n/a | 50% (12/24) | 0% (0/5) | 10646 |
| qwen2.5-vl-7b-instruct | `full` | 90 of 90 | 83% (25/30) | 40% (16/40) | 55% (11/20) | 7511 |
| qwen2.5-vl-7b-instruct | `full_hires` | 0 of 90 | not evaluated | not evaluated | not evaluated | 90 x CUDA out of memory during generation |
| qwen2.5-vl-7b-instruct | `crop` | 90 of 90 | 77% (23/30) | 25% (10/40) | 85% (17/20) | 6518 |
| qwen2.5-vl-7b-instruct | `full_plus_crop` | 90 of 90 | 93% (28/30) | 48% (19/40) | 30% (6/20) | 7553 |
| qwen2.5-vl-7b-instruct | `full_options_reversed` | 29 of 29 | n/a | 46% (11/24) | 80% (4/5) | 7508 |

**What the tables show** (a difference is stated only where the interval of the paired difference, scenes resampled, excludes zero):

*gemma-3-4b-it-unquantized*

- `full_hires` was not evaluated: all 90 requests failed (90 x CUDA out of memory during generation). It has no result.
- Recognition under `crop`: 28 of 30 against 18 of 30 under `full`, +33.3 points [+6.7, +59.4]: higher than with the full image.
- Recognition under `full_plus_crop`: 28 of 30 against 18 of 30 under `full`, +33.3 points [+8.3, +57.5]: higher than with the full image.
- Geometric under `crop`: 17 of 40 against 16 of 40 under `full`: no detectable change (+2.5 points [-5.4, +11.4]).
- Geometric under `full_plus_crop`: 15 of 40 against 16 of 40 under `full`: no detectable change (-2.5 points [-13.2, +8.5]).
- Abstention, unobservable / answerable tasks: `full` 0 of 20 / 0 of 70; `crop` 0 of 20 / 0 of 70; `full_plus_crop` 0 of 20 / 0 of 70.
- `passage_numeric` (answerable tasks): one reply to every question under `full_plus_crop` (no); replies vary under `full`, `crop`.
- `robot_passage` (answerable tasks): one reply to every question under `full` (yes), `crop` (yes), `full_plus_crop` (yes).
- Option-order control, `passage_numeric`: of 15 tasks answered yes or no in both orders, the reply kept its position in 3 (the first-listed option) and kept its word in 12.
- Option-order control, `robot_passage`: of 14 tasks answered yes or no in both orders, the reply kept its position in 14 (the first-listed option) and kept its word in 0.

*qwen2.5-vl-7b-instruct*

- `full_hires` was not evaluated: all 90 requests failed (90 x CUDA out of memory during generation). It has no result.
- Recognition under `crop`: 23 of 30 against 25 of 30 under `full`: no detectable change (-6.7 points [-18.8, +6.5]).
- Recognition under `full_plus_crop`: 28 of 30 against 25 of 30 under `full`: no detectable change (+10.0 points [+0.0, +21.2]).
- Geometric under `crop`: 10 of 40 against 16 of 40 under `full`: no detectable change (-15.0 points [-32.4, +0.0]).
- Geometric under `full_plus_crop`: 19 of 40 against 16 of 40 under `full`: no detectable change (+7.5 points [+0.0, +15.0]).
- Abstention, unobservable / answerable tasks: `full` 11 of 20 / 11 of 70; `crop` 17 of 20 / 20 of 70; `full_plus_crop` 6 of 20 / 1 of 70.
- Option-order control, `passage_numeric`: of 12 tasks answered yes or no in both orders, the reply kept its position in 1 (the second-listed option) and kept its word in 11.
- Option-order control, `robot_passage`: of 8 tasks answered yes or no in both orders, the reply kept its position in 8 (the second-listed option) and kept its word in 0.

**Reading.**

- **Gemma's recognition is limited by what it can resolve in the full image, not by what it can recognise.** Given the named object enlarged it identifies 28 of 30, against 18 of 30 from the full image (its processor turns each 960 x 720 image into one 896 x 896 view of 256 tokens). Its held-out recognition score understates what it can recognise, so its recognition-minus-reasoning difference in section 6 is, if anything, understated.
- **Enlarging the objects does not change Gemma's geometric answers** (17 against 16 of 40), and it still gives one reply to every robot-passage question under `full`, `crop`, `full_plus_crop`. The single reply is therefore not explained by the objects being too small to see.
- **The "yes" was the first option.** With the same image and question and the options listed `no / yes`, Gemma answered "no" to all 14 robot-passage tasks, including those where the robot is not in the picture, with stated confidence of 0.95 or more. Its one-sentence reasons changed with the answer, and in several replies do not support it (a gap described as wider than the robot, with the answer "no"). For this question type the reply is the first-listed option. This answers, for this configuration on development tasks, the question the stored held-out replies left open (section 8): the reply was not an agreement with the question and not a judgement of the gap.
- **Qwen shows the mirror image.** In all 8 robot-passage tasks it answered in both orders it gave the second-listed option: "no" when the options read `yes / no`, "yes" when they read `no / yes`.
- **Qwen's abstention moves with the image input as a whole.** It abstained on 11 of 20 unobservable and 11 of 70 answerable tasks with the full image, 17 of 20 unobservable and 20 of 70 answerable with the crop alone, and 6 of 20 unobservable and 1 of 70 answerable with both. The crop alone raises its abstention and the full image plus the crop lowers it, on answerable and unobservable tasks alike: the input shifts how readily it abstains, more than it sharpens when.
- **It is not one rule.** For the stated-width passage question the same two models mostly keep the word when the order changes (12 of 15; 11 of 12). Which of word or position a reply follows depends on the question type.
- **The higher-resolution condition has no result in this run.** The larger inputs were built and generation ran out of memory on every request, for both models. For Gemma, one 896 x 896 view peaks at 10,646 MB and two at 13,080 MB; pan-and-scan roughly doubled the input (about 1,156 tokens against 617), which is more views than fit beside the unquantized weights. The condition is not supported by these configurations on a 16 GB T4. It was run afterwards in setups that fit (follow-up run, below).
- **Consequence for the benchmark.** A yes/no question whose options always appear in one order cannot distinguish a judgement from a position habit. Randomising option order and balancing references (proposed version 4, changes A1 and C1) are necessary, not cosmetic.

**Limits.** 90 development tasks, 12 to 40 per cell, one run, comparisons not adjusted for their number. The crop is cut at a position taken from the annotation, so it removes the need to find the objects and is not a benchmark condition; `full_plus_crop` also adds a sentence to the prompt. v3 images hold 960 x 720 pixels of detail. Nothing here may be used to change preprocessing for the held-out set under an existing protocol.

### Follow-up run: higher resolution in configurations that fit

The first run could not evaluate the higher-resolution condition, so it was run again where it should fit a 16 GB T4, on the same 90 development tasks and with a design written down beforehand (`experiments/phase5_validation/ablation/DESIGN.md`, section "Follow-up run"). Each model has its own full-image baseline in the same session. The 4-bit Gemma configuration is the one of protocol v4; its results are not pooled with the bfloat16 configuration's. Full tables: `experiments/phase5_validation/ablation/results_hires/ABLATION_RESULTS.md`.

**Status: run** on one Kaggle Tesla T4 in 1.94 hours (library versions as in the first run: torch 2.11.0+cu130, transformers 5.20.2). 389 of 389 requests were answered and 0 failed. An independent re-scoring of all 389 replies agrees with the stored scores. All 90 tasks are development tasks; 0 are in the held-out subset.

| System | Condition | Requests answered | Recognition | Geometric | Correct abstention | Peak GPU memory (MB) |
|---|---|---|---|---|---|---:|
| gemma-3-4b-it | `full` | 90 of 90 | 50% (15/30) | 48% (19/40) | 0% (0/20) | 4772 |
| gemma-3-4b-it | `full_hires` | 90 of 90 | 70% (21/30) | 42% (17/40) | 0% (0/20) | 5041 |
| gemma-3-4b-it | `full_options_reversed` | 29 of 29 | n/a | 50% (12/24) | 0% (0/5) | 4772 |
| qwen2.5-vl-7b-instruct | `full` | 90 of 90 | 83% (25/30) | 40% (16/40) | 55% (11/20) | 7511 |
| qwen2.5-vl-7b-instruct | `full_hires` | 90 of 90 | 93% (28/30) | 32% (13/40) | 60% (12/20) | 12481 |

**What the tables show:**

*gemma-3-4b-it*

- Recognition under `full_hires`: 21 of 30 against 15 of 30 under `full`, +20.0 points [+3.2, +38.2]: higher than with the full image.
- Geometric under `full_hires`: 17 of 40 against 19 of 40 under `full`: no detectable change (-5.0 points [-13.2, +0.0]).
- Abstention, unobservable / answerable tasks: `full` 0 of 20 / 0 of 70; `full_hires` 0 of 20 / 0 of 70.
- `passage_numeric` (answerable tasks): one reply to every question under `full` (no), `full_hires` (no).
- `robot_passage` (answerable tasks): one reply to every question under `full` (yes), `full_hires` (yes).
- Option-order control, `passage_numeric`: of 15 tasks answered yes or no in both orders, the reply kept its position in 0 and kept its word in 15.
- Option-order control, `robot_passage`: of 14 tasks answered yes or no in both orders, the reply kept its position in 14 (the first-listed option) and kept its word in 0.

*qwen2.5-vl-7b-instruct*

- Recognition under `full_hires`: 28 of 30 against 25 of 30 under `full`: no detectable change (+10.0 points [-3.3, +25.9]).
- Geometric under `full_hires`: 13 of 40 against 16 of 40 under `full`: no detectable change (-7.5 points [-23.1, +5.9]).
- Abstention, unobservable / answerable tasks: `full` 11 of 20 / 11 of 70; `full_hires` 12 of 20 / 14 of 70.
- `full_hires` upsampling factor: 1.4 (tried in order: 1.4: completed), chosen by memory alone.
- Same configuration in two sessions (`full`): of 90 tasks answered in both, the reply text is identical in 90 and the scored answer is the same in 90.

**Reading.**

- **Pan-and-scan under the 4-bit Gemma configuration (input of 1,156 tokens against 617):** recognition 21 against 15 of 30 (+20.0 points [+3.2, +38.2]: higher; exact McNemar p = 0.070 on 7 tasks gained and 1 lost); geometric 17 against 19 of 40 (-5.0 points [-13.2, +0.0]: no detectable change); abstention 0 against 0 of 20 (+0.0 points [+0.0, +0.0]: no detectable change). This is the checkpoint's own way of using more pixels and needs no annotation. The oracle crop of the first run was tested on a different configuration; the two are not pooled.
- **How far the recognition difference can be taken.** The interval of the paired difference excludes zero, but the exact test on the 8 tasks that changed does not reach 0.05 (p = 0.070), and the comparisons in this section are not adjusted for their number. It is a difference worth testing again, not an established one. It points the same way as the first run's crop result for the bfloat16 configuration (more pixels on the object, more recognition answers correct), in a different configuration and without the oracle position. For comparability: the frozen protocols v4 and v5 used the checkpoint's default preprocessing, in which pan-and-scan is off and the encoder receives one 896 x 896 view. If the difference is real, Gemma's recognition score depends on that setting. No held-out number changes; a later protocol would have to fix the setting before any held-out request, and a result with pan-and-scan on would not be comparable number for number with v4 or v5.
- **The 4-bit configuration shows the same position habit.** This is the configuration that answered "yes" to all 32 held-out robot-passage questions. With the options in the other order its reply kept its position in all 14 development tasks answered in both orders (the first-listed option). The habit found for the bfloat16 configuration is therefore not peculiar to that configuration.
- **Upsampling at 1.4x for Qwen** (the largest listed factor that fitted in memory): recognition 28 against 25 of 30 (+10.0 points [-3.3, +25.9]: no detectable change); geometric 13 against 16 of 40 (-7.5 points [-23.1, +5.9]: no detectable change); abstention 12 against 11 of 20 (+5.0 points [-11.1, +21.7]: no detectable change). Interpolation adds encoder pixels, not detail in the picture.
- **Two sessions of one configuration agree exactly.** Qwen's full-image condition, asked in both runs, returned identical reply text on all 90 tasks. Both sessions used greedy decoding, a Tesla T4 and the same library versions. For this configuration on this setup, a condition's replies do not vary from one session to the next, so the differences between conditions reported for it are not session-to-session variation. Other setups were not tested.

The same limits apply: development tasks, one run, small cells, comparisons not adjusted. Upsampling adds encoder pixels, not detail.

## 10. Answer-order sensitivity (Phase 6)

### How v3 orders options

| Order rule | Templates | Consequence |
|---|---|---|
| yes/no | depth_vs_occlusion, in_contact, left_of, on_floor, passage_numeric, robot_passage | `yes` always first: position and answer word are one variable in every v3 result |
| ordered scale | count_occluded, gap_bin, hidden_fraction, stack_count | scale order always: position is the answer's place on the scale |
| shuffled options | closest_to_robot, nearest_to_entrance, object_color, object_type, occluder_identity, supports_which, what_rests_on, which_is_behind, which_partially_hidden | random order drawn by the generator; reference position uniform |
| two options named in the question | farther_from_camera, wider_gap | random, but tied to the order in which the question names the two options |

The frozen prompt numbers the options and asks for the option text; the frozen parser reads yes/no answers by their word and a bare number as a position. Almost every stored reply gives the option text (`experiments/phase6_order_and_review/option_order_audit/OPTION_ORDER_AUDIT.md`, section 4), so a position effect in these replies is a property of the replies, not of the parser. Over all answerable tasks the reference is option 1 in 1,328 of 3,666 (36.2%), against 35.6% expected from the number of options.

### What the stored replies show (observational)

Where the order is random, a wrong answer that ignores position lands on option 1 with probability 1/(k-1). Held-out replies, shuffled templates, wrong answers on answerable tasks whose reference is not option 1 (interval: base scenes resampled):

| Replies | Wrong answers on option 1 | Expected | Excess (points) [95% CI] |
|---|---|---:|---|
| Claude Opus 5.5 | 0 of 2 | 33% | too few wrong answers |
| Claude Opus 5.5, image withheld | 33 of 52 | 33% | +30.8 [+16.5, +43.6] |
| Qwen2.5-VL-7B (4-bit) | 3 of 9 | 33% | +0.0 [-25.0, +41.7] |
| Qwen2.5-VL-7B (4-bit), image withheld | 4 of 14 | 32% | -3.6 [-34.7, +30.8] |
| Gemma 3 4B (4-bit) | 17 of 33 | 33% | +18.7 [-1.3, +39.5] |
| Gemma 3 4B (4-bit), image withheld | 36 of 50 | 33% | +39.0 [+25.7, +50.8] |
| Gemma 3 4B (bfloat16) | 14 of 31 | 33% | +12.4 [-6.5, +31.9] |
| Gemma 3 4B (bfloat16), image withheld | 25 of 45 | 33% | +22.6 [+6.2, +37.1] |

With the image withheld the systems answer from the question text alone; a first-option preference there is the clearest observational sign. With the image, only systems that make many wrong answers can show it at all.

### The development controls

Phase 5 reversed the two options of 29 yes/no development tasks (same image, same question):

| Run | System | Robot passage: kept the position | Stated-width passage: kept the position |
|---|---|---|---|
| first run | Gemma 3 4B (bfloat16) | 14 of 14 | 3 of 15 |
| first run | Qwen2.5-VL-7B (4-bit) | 8 of 8 | 1 of 12 |
| follow-up run | Gemma 3 4B (4-bit) | 14 of 14 | 0 of 15 |

The effect depends on the question type: the robot-passage reply follows the position, the stated-width reply mostly keeps the word.

### Balanced permutation experiment

188 development tasks, every cyclic order of every task. Full tables: `experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md`.

Rates are question-weighted: each question counts once, whatever its number of camera views; scenes are resampled. Raw counts in brackets.

| System | Condition | Option list | Questions (tasks; requests) answered in every order | First-option rate | Expected | Excess (points) [95% CI] | Sign-flip p | Holm p (all cells) | Answer changed across orders | Repeat identical (raw requests) |
|---|---|---|---|---:|---:|---|---:|---:|---:|---|
| Gemma 3 4B (4-bit) | with the image | yes/no | 71 (84; 168) | 65% | 50% | +14.8 [+10.9, +19.2] | <0.001 | 0.001 | 32% | 188 of 188 |
| Gemma 3 4B (4-bit) | with the image | ordered scale | 24 (24; 96) | 31% | 25% | +6.3 [+1.0, +12.1] | 0.107 | 1.000 | 75% | 188 of 188 |
| Gemma 3 4B (4-bit) | with the image | shuffled options | 59 (59; 243) | 42% | 24% | +17.7 [+12.9, +22.9] | <0.001 | 0.001 | 54% | 188 of 188 |
| Gemma 3 4B (4-bit) | with the image | two options named in the question | 16 (18; 36) | 62% | 50% | +12.5 [-3.6, +28.6] | 0.288 | 1.000 | 50% | 188 of 188 |
| Gemma 3 4B (4-bit) | image withheld | yes/no | 71 (84; 168) | 78% | 50% | +28.2 [+23.1, +33.1] | <0.001 | 0.001 | 56% | 188 of 188 |
| Gemma 3 4B (4-bit) | image withheld | ordered scale | 24 (24; 96) | 32% | 25% | +7.3 [+2.9, +12.8] | 0.015 | 0.214 | 100% | 188 of 188 |
| Gemma 3 4B (4-bit) | image withheld | shuffled options | 62 (62; 255) | 62% | 24% | +37.3 [+31.1, +43.7] | <0.001 | 0.001 | 82% | 188 of 188 |
| Gemma 3 4B (4-bit) | image withheld | two options named in the question | 16 (18; 36) | 59% | 50% | +9.4 [-9.4, +26.5] | 0.510 | 1.000 | 56% | 188 of 188 |
| Gemma 3 4B (bfloat16) | with the image | yes/no | 71 (84; 168) | 60% | 50% | +9.5 [+3.8, +15.8] | 0.006 | 0.085 | 27% | 188 of 188 |
| Gemma 3 4B (bfloat16) | with the image | ordered scale | 24 (24; 96) | 20% | 25% | -5.2 [-9.7, -1.1] | 0.124 | 1.000 | 67% | 188 of 188 |
| Gemma 3 4B (bfloat16) | with the image | shuffled options | 59 (59; 243) | 37% | 24% | +13.2 [+7.8, +18.9] | 0.001 | 0.009 | 53% | 188 of 188 |
| Gemma 3 4B (bfloat16) | with the image | two options named in the question | 16 (18; 36) | 53% | 50% | +3.1 [+0.0, +8.8] | 1.000 | 1.000 | 6% | 188 of 188 |
| Gemma 3 4B (bfloat16) | image withheld | yes/no | 71 (84; 168) | 82% | 50% | +31.7 [+27.4, +35.9] | <0.001 | 0.001 | 63% | 188 of 188 |
| Gemma 3 4B (bfloat16) | image withheld | ordered scale | 24 (24; 96) | 30% | 25% | +5.2 [+1.9, +9.2] | 0.063 | 0.816 | 67% | 188 of 188 |
| Gemma 3 4B (bfloat16) | image withheld | shuffled options | 59 (59; 243) | 43% | 24% | +18.5 [+12.8, +24.3] | <0.001 | 0.001 | 59% | 188 of 188 |
| Gemma 3 4B (bfloat16) | image withheld | two options named in the question | 16 (18; 36) | 62% | 50% | +12.5 [+0.0, +26.5] | 0.220 | 1.000 | 38% | 188 of 188 |
| Qwen2.5-VL-7B (4-bit) | with the image | yes/no | 63 (67; 134) | 36% | 50% | -14.3 [-19.4, -9.2] | <0.001 | 0.002 | 29% | 188 of 188 |
| Qwen2.5-VL-7B (4-bit) | with the image | ordered scale | 19 (19; 76) | 21% | 25% | -3.9 [-8.6, +0.0] | 0.251 | 1.000 | 63% | 188 of 188 |
| Qwen2.5-VL-7B (4-bit) | with the image | shuffled options | 44 (44; 183) | 22% | 24% | -1.6 [-5.2, +1.8] | 0.568 | 1.000 | 27% | 188 of 188 |
| Qwen2.5-VL-7B (4-bit) | with the image | two options named in the question | 16 (16; 32) | 53% | 50% | +3.1 [-10.0, +16.7] | 1.000 | 1.000 | 31% | 188 of 188 |
| Qwen2.5-VL-7B (4-bit) | image withheld | yes/no | 20 (23; 46) | 48% | 50% | -2.5 [-6.8, +0.0] | 1.000 | 1.000 | 5% | 188 of 188 |
| Qwen2.5-VL-7B (4-bit) | image withheld | ordered scale | 0 | not estimable | | | | | | |
| Qwen2.5-VL-7B (4-bit) | image withheld | shuffled options | 22 (22; 96) | 24% | 23% | +1.0 [-3.4, +5.3] | 1.000 | 1.000 | 14% | 188 of 188 |
| Qwen2.5-VL-7B (4-bit) | image withheld | two options named in the question | 8 (8; 16) | 19% | 50% | -31.2 [-43.8, -12.5] | 0.063 | 0.816 | 62% | 188 of 188 |

A position effect is stated only where the interval excludes zero. Development tasks, one prompt, one run per model.

**How strong each cell is.** 23 cells can be estimated. The design's own rule is the interval alone, not adjusted for the number of cells: it excludes zero in 14. Two stricter readings, kept apart: in 10 of those 14 the sign-flip test over scenes also gives p < 0.05, and 8 of those 10 stay below 0.05 after Holm's adjustment over all 23 cells (last two columns). The adjustment was added by the claim audit after the run and is not part of the design; the 8 cells that pass it are the robust ones, and the other 6 are weaker and are named as such wherever they are quoted. All of it is exploratory in this report's sense: development tasks, one prompt, one run per model. The test draws 20,000 random sign assignments over scenes and returns (count + 1) / 20001, so the smallest p it can return is 1/20001 (about 0.00005): that is a bound set by the number of draws, printed as <0.001, and not an exact probability. For lists of mixed length (ordered scales and shuffled lists hold 3 to 5 options) the rate pools requests, so a task with five options weighs more than one with three.

**What the repeat shows.** The dataset-order request, sent a second time unchanged, returned the same reply text in every case counted in the last column. That establishes that these requests are reproducible; it covers rotation 0 only. It is the experiment's design that ties a changed answer to the order: the question, the image, the option set, the prompt and the settings are identical across the orders of a task, and only the order differs.

**Not one rule.** Gemma 3 4B (4-bit), tagged-robot question: first-listed option in 44 of 44 requests, the same answer in both orders on 0 of 22 tasks; stated-width question: first-listed option in 22 of 44 requests, the same answer in both orders on 22 of 22 tasks. Gemma 3 4B (bfloat16), tagged-robot question: first-listed option in 44 of 44 requests, the same answer in both orders on 0 of 22 tasks; stated-width question: first-listed option in 27 of 44 requests, the same answer in both orders on 17 of 22 tasks. Qwen2.5-VL-7B (4-bit), tagged-robot question: first-listed option in 0 of 30 requests, the same answer in both orders on 0 of 15 tasks; stated-width question: first-listed option in 16 of 38 requests, the same answer in both orders on 16 of 19 tasks. On the tagged-robot question the reply moved with the option's position; on the stated-width question it mostly kept its word. A first-listed or second-listed preference found for yes/no questions is therefore not a general bias across question types, and the yes/no figures say nothing about templates outside the experiment (`on_floor`, `in_contact`, `stack_count`).

**The held-out clearance scores, read again.**

- *Observed (held-out, one fixed order, `yes` first):* on the 22 answerable tagged-robot questions, Claude Opus 5.5 chose the first-listed option in 10 of 21 answered (14 correct); Qwen2.5-VL-7B (4-bit) chose the first-listed option in 0 of 14 answered (3 correct); Gemma 3 4B (4-bit) chose the first-listed option in 22 of 22 answered (17 correct); Gemma 3 4B (bfloat16) chose the first-listed option in 22 of 22 answered (17 correct). Two answer rules that never look at the image, for scale (they are not models and were not run): always taking the first-listed option scores 29 of 50 on the answerable clearance tasks, and always taking the last-listed 14 of 50; the measured scores are Claude Opus 5.5 36, Qwen2.5-VL-7B (4-bit) 15, Gemma 3 4B (4-bit) 23, Gemma 3 4B (bfloat16) 27.
- *Controlled (development tasks, both orders):* the open-weight replies to the tagged-robot question followed the position on every task (above).
- *Interpretation:* the open-weight clearance scores, and the difference between them, are not a clean comparison of geometric ability: they depend on which option was listed first and on how many references are `yes`. The measured scores stand as outputs under the frozen protocol. What is not shown: that these models cannot judge a gap under another format, or that position alone produced every reply (the stated-width replies kept their word).

**The reference model was not part of this experiment.** Its arm is configured and switched off (API credit). Its held-out replies were also given with `yes` listed first; whether they depend on the order under the protocol request is not known. A separate exploratory probe through Claude Code agents, not the protocol request, asked 22 development tagged-robot questions in both orders (44 requests, no repeat): of 20 tasks answered in both orders, 17 got the same answer, 1 changed to the first-listed option and 2 to the second-listed. No consistent directional preference was observed in that small agent-harness probe. It does not establish option-order robustness for the benchmark's API inference path, is not part of the 4,458 requests above, and is reported apart (`experiments/phase6_order_and_review/permutation/agent_probe/PROBE_RESULTS.md`). In stored held-out replies with the image withheld, its wrong answers favour the first-listed option where the order is random (above), so an order effect cannot be assumed absent.

**What this does not change.** No v3 task, protocol or held-out score. It changes how yes/no and scale results can be read: as answers to a question asked in one fixed order. Randomised order and balanced references are proposed for version 4 (A1, C1).

## 11. Benchmark integrity (Phase 6)

An audit of the stored files (`experiments/phase6_order_and_review/integrity/INTEGRITY_REPORT.md`): **24 checks pass, 5 findings, 3 notes.**

| Area | Check | Status | Evidence |
|---|---|---|---|
| Dataset and protocol hashes | tasks.jsonl is the verified v3 build | pass | sha256 e047b38b333b42317c02d72f608d2d37fc203b6266b7867ea8a9de2bc320e51d |
| Dataset and protocol hashes | each frozen protocol: own hash, dataset hash, config hash, pinned source files, prompt fingerprint, subset hash | pass | 4 of 4 protocols have every pinned file unchanged |
| Dataset and protocol hashes | every image a task refers to exists | pass | 745 of 745 images present |
| Task-id consistency across models | every run's predictions and raw replies cover exactly the 300 frozen task ids | pass | 8 of 8 runs |
| Task-id consistency across models | each task's user prompt is identical across systems (with image; and separately without) | pass | 600 of 600 task-condition pairs have one prompt across systems |
| Task-id consistency across models | each task's image hash is identical across systems and equals the file today | pass | 300 of 300 tasks one hash across systems; 0 recorded hashes differ from the file |
| Train/dev/test leakage | splits are by base scene: no base scene, view or image in both development and test | pass | 30 development and 120 test base scenes, 0 shared; 0 tasks in the other split's scenes; 0 images shared |
| Train/dev/test leakage | every subset used for development (prompt, ablation, permutation) is in the development split and shares no scene with the held-out subset | pass | held-out subset (test_pilot_300): 300 tasks; prompt development (dev_debug_60): 60 tasks; Phase 5 ablation (dev_ablation_90): 90 tasks; Phase 6 permutation (dev_permutation_188): 188 tasks |
| Train/dev/test leakage | every template appears in the development split | finding | 3 templates have no development task: in_contact (199 test tasks), on_floor (195 test tasks), stack_count (170 test tasks). Nothing was tuned on them, and no development-only experiment can test them. |
| Train/dev/test leakage | each protocol was frozen before its first held-out request (times converted to UTC; which clock wrote each stamp is documented in the script) | pass | 4 of 4 |
| Train/dev/test leakage | one prompt across all frozen protocols (no prompt change after the first held-out run) | pass | fingerprints: ['4a048bd5b1a2'] |
| Option-order distributions | yes/no options are always listed yes first | finding | 1307 of 1307 yes/no tasks: position and answer word are confounded in every v3 result |
| Option-order distributions | ordered scales are always listed in scale order | finding | count_occluded, gap_bin, hidden_fraction, stack_count: position equals the answer's place on the scale |
| Option-order distributions | random-order templates: reference position uniform (one count per question group, Holm over 11 templates) | pass | smallest Holm-adjusted p 0.404 (occluder_identity); over all answerable tasks the reference is option 1 in 1328 of 3666 against 35.6% expected |
| Answer priors | dataset language-prior audit (built with v3; learned on half the scenes, tested on the other half) | pass | held-out prior accuracy 39.0% against chance 35.6%; flagged templates: none |
| Visual observability | the dataset's own validation checks on every stored task (re-run on disk by its validator at build time) | pass | 52,885 checks of 18 kinds on 4,065 tasks; 0 failed |
| Visual observability | expected behaviour, evidence condition and reference agree (abstain if and only if unobservable) | pass | 0 inconsistent tasks |
| Visual observability | held-out unobservable tasks: what makes them unobservable | finding | a named object is not visible: 57 of 60; the decisive region is hidden: 3 of 60. Abstention on this subset mostly tests whether a named tag is in the picture, less whether the decisive evidence is hidden |
| Visual observability | geometric clearance items: the decisive evidence measured in the image (Phase 5) | finding | see experiments/phase5_validation/clearance/CLEARANCE_VALIDATION.md: answerability rests on rules that admit a robot from 25% visibility, margins from 15% and gaps seen end-on; proposed changes B1 to B5 in PROPOSED_V4.md |
| Ground-truth consistency | reference is one of the options, the only acceptable answer, and options are distinct | pass | 0 tasks with a reference outside the options or extra acceptable answers; 0 with repeated options |
| Ground-truth consistency | the second, independent derivation stored with each task (ray casting, contacts, boundary sampling) gives the reference | pass | 3844 agree, 0 differ; 221 tasks store no second derivation (closest_to_robot 116, nearest_to_entrance 105) |
| Ground-truth consistency | re-derived here from the decisive values each task stores (distances, depths, gaps, image positions, supporter) | pass | 1225 agree, 0 differ (closest_to_robot, nearest_to_entrance, farther_from_camera, wider_gap, left_of, supports_which) |
| Ground-truth consistency | geometric references re-derived from the annotations' geometry, independently of the generator (Phase 5) | pass | {"tasks_checked": 71, "derived_reference_equals_stored": 71, "gaps_checked": 61, "gaps_within_1cm_of_stored": 61, "largest_gap_difference_m": 0.0048000000000000265, "disagreements": [], "problems": []} |
| Raw-response reproducibility | 8a. the frozen parser and scorer, re-run on every stored held-out reply, give the stored answer, abstention and outcome | pass | 2400 of 2400 replies |
| Raw-response reproducibility | 8b. the independent scorer agrees with the stored correctness | pass | 2400 of 2400 replies |
| Raw-response reproducibility | 8c. one configuration asked the same development tasks in two Kaggle sessions returns the same replies | pass | Qwen2.5-VL-7B 4-bit: identical reply text on 90 of 90 tasks (Phase 5 ablation, first and follow-up run) |
| Raw-response reproducibility | 8c. gemma-3-4b-it: dataset-order replies of the permutation experiment against the Phase 5 ablation | pass | identical reply text on 32 of 32 shared development tasks |
| Raw-response reproducibility | 8c. gemma-3-4b-it-unquantized: dataset-order replies of the permutation experiment against the Phase 5 ablation | pass | identical reply text on 32 of 32 shared development tasks |
| Raw-response reproducibility | 8c. qwen2.5-vl-7b-instruct: dataset-order replies of the permutation experiment against the Phase 5 ablation | pass | identical reply text on 32 of 32 shared development tasks |

### Pre-specified results and post-hoc discoveries

| Origin | Finding |
|---|---|
| pre-specified | Recognition exceeds reasoning in every system, beyond chance variation (chance-corrected difference, scene-clustered intervals). |
| pre-specified | Per-capability accuracies, abstention metrics, calibration, and paired comparisons between systems on identical task ids. |
| pre-specified design, post-hoc question | The reference model scores higher than each open-weight configuration under every sensitivity analysis. |
| post hoc | Both Gemma configurations answered yes to every answerable held-out robot-passage question; open-weight geometric scores are mostly base rates of one repeated reply. |
| post hoc | The difference between the two Gemma configurations is concentrated in one question type with opposite fixed replies; it is not a quantization effect. |
| post hoc | Geometric clearance is the reference model's weakest area; 10 of its 11 passability errors are 'no' where the reference is 'yes'; inspection tiers and verdicts. |
| pre-specified design, post-hoc question | With yes/no options reversed, the robot-passage reply follows the listed position (both Gemma configurations: first; Qwen: second). |
| pre-specified design, post-hoc question | Pan-and-scan may raise 4-bit Gemma's recognition (21 vs 15 of 30, interval excludes zero, exact test p = 0.070); higher resolution does not change geometric answers detectably. |
| post hoc | In stored held-out replies with randomly ordered options, wrong answers favour the first-listed option for Claude and both Gemma configurations when the image is withheld (intervals above zero); for Qwen, and for every system with the image, the interval includes zero or there are too few wrong answers. |
| pre-specified design, post-hoc question | Balanced permutation of options on 188 development tasks, every order of every task, with the image and with it withheld. First-listed option against 1/k, in points with the scene-resampled 95% interval: gemma-3-4b-it, with the image: yes/no +14.8 [+10.9, +19.2]; shuffled lists +17.7 [+12.9, +22.9]. gemma-3-4b-it, image withheld: yes/no +28.2 [+23.1, +33.1]; shuffled lists +37.3 [+31.1, +43.7]. gemma-3-4b-it-unquantized, with the image: yes/no +9.5 [+3.8, +15.8]; shuffled lists +13.2 [+7.8, +18.9]. gemma-3-4b-it-unquantized, image withheld: yes/no +31.7 [+27.4, +35.9]; shuffled lists +18.5 [+12.8, +24.3]. qwen2.5-vl-7b-instruct, with the image: yes/no -14.3 [-19.4, -9.2]; shuffled lists -1.6 [-5.2, +1.8]. qwen2.5-vl-7b-instruct, image withheld: yes/no -2.5 [-6.8, +0.0]; shuffled lists +1.0 [-3.4, +5.3]. Full tables and the repeat control: permutation/results/PERMUTATION_RESULTS.md. |

## 12. Research positioning

Four candidate contributions, judged separately. They are not parts of one causal story: they rest on different evidence, of different strength, and none says how any model reasons.

| Candidate | Origin | Evidence | Limits | Assessment |
|---|---|---|---|---|
| Recognition versus reasoning separation | pre-specified (the frozen primary analysis) | Recognition minus pooled reasoning, chance-corrected, is positive with an interval above zero in every configuration: Claude Opus 5.5 +0.15 [+0.09, +0.22]; Qwen2.5-VL-7B (4-bit) +0.71 [+0.52, +0.89]; Gemma 3 4B (4-bit) +0.46 [+0.22, +0.70]; Gemma 3 4B (bfloat16) +0.39 [+0.16, +0.63]. | Qwen's value rests on a reading rule (strict reading -0.02 [-0.24, +0.22]); the open-weight reasoning scores are partly one repeated reply; the recognition control is an easier task format, so the difference measures a gap between task families, not reasoning as such. | the strongest pre-specified result, for the reference model in particular |
| Evidence-grounded abstention | pre-specified metrics; post-hoc reading of what the unobservable tasks test | Abstained on unobservable held-out tasks / on answerable ones: Claude Opus 5.5 58 of 60 / 1 of 240; Qwen2.5-VL-7B (4-bit) 45 of 60 / 39 of 240; Gemma 3 4B (4-bit) 0 of 60 / 0 of 240; Gemma 3 4B (bfloat16) 1 of 60 / 0 of 240. Correct abstention differs by up to 97 points between systems, and the dataset's validator confirmed on every task that the evidence is not visible (tag and ray-casting checks). | 57 of 60 unobservable held-out tasks are unobservable because a named object is missing; abstention here mostly tests whether a named tag is in the picture. Only 3 test hidden decisive evidence, too few to say anything about that kind. | the clearest separation of systems; its scope is narrower than the name suggests |
| Geometric clearance failures | post hoc (tiers and inspection written after the errors were known) | The reference model's weakest capability (36 of 50); 10 of its 11 passability errors are "no" where the reference is "yes", and in 23 of the 26 passability replies that state a gap width it is below the true width (mean -0.32 m). The open-weight scores in this capability are mostly base rates, and their replies to the tagged-robot question follow the position of the option (section 10): they are confounded with option order and are not a comparison of geometric ability. The reference model's replies were also given in one fixed order, which was not varied for it. | An unblinded inspection by a model of the same family finds 5 of 11 errors on references the image supports; the others are borderline, ambiguous or, in one case, not defensible. Blinded human review by two reviewers (section 8): human review supports the reference answers for 6 of the 13 items answered incorrectly by the reference model; the remaining 7 involve disputed or doubted references, so their model-scoring outcomes should be interpreted cautiously. Both reviewers support 54 of the 71 geometric items. | specific; supported by the human check on part of the items and open on the rest, where the reviewers did not both support the reference |
| Multiple-choice answer-order sensitivity | post-hoc question; development controls designed before their runs; balanced permutation run | With the two yes/no options reversed, Gemma 3 4B (bfloat16) kept the position in 14 of 14 robot-passage tasks; Qwen2.5-VL-7B (4-bit) kept the position in 8 of 8 robot-passage tasks; Gemma 3 4B (4-bit) kept the position in 14 of 14 robot-passage tasks. In stored held-out replies with random order, a first-option preference among wrong answers has an interval above zero for Claude Opus 5.5, image withheld, Gemma 3 4B (4-bit), image withheld, Gemma 3 4B (bfloat16), image withheld. | Development tasks and open-weight configurations for the controls; the effect depends on the question type; for the reference model only image-withheld replies show it. | the most robust post-hoc finding and the most actionable: a validity threat for any benchmark with a fixed option order, including v3 |

**Reading.** The benchmark's designed claim, a recognition-reasoning separation with abstention as a separate axis, is the strongest *pre-specified* result and should lead. Abstention separates the systems most sharply, with the caveat that the held-out unobservable tasks mostly test a missing tag. Answer-order sensitivity is a methodological finding about the benchmark and about multiple-choice evaluation in general; it qualifies the yes/no and scale results rather than adding a capability claim, and it is what version 4 must fix first. Geometric clearance failure is the most specific behavioural observation and the least established. None of the four supports a statement about cognition or general reasoning, and none is attributed to model size, architecture or quantization.

## 13. Statistical uncertainty

- **Unit and clustering.** 300 tasks from 113 scenes (median 2 tasks per scene). All intervals for differences resample scenes. Within-scene correlation of correctness is small (-0.20 to +0.06), so scene-level intervals are about as wide as per-task ones.
- **Tests.** Exact McNemar on discordant tasks; sign-flip permutation over scenes. Effect sizes: difference in points, matched odds ratio with an exact interval, Cohen's g.
- **Multiplicity.** Six capability-level comparisons per pair are Holm-adjusted. Across pairs and across the exploratory analyses there is no adjustment; exploratory p-values are descriptive.
- **Precision available.** With 40 to 50 tasks per capability, a single proportion has a 95% interval of up to about plus or minus 14 to 15 points. Capability-level differences between systems of less than roughly 20 points cannot be resolved; several are reported as not distinguishable for that reason.
- **What the intervals do not cover.** One run per system (hosted model output can vary between calls); one prompt; one draw of 300 tasks; the choice of reading rules; and the composition of the subset, which sections 6 and 8 show can move a score by a dozen tasks through a single repeated reply.
- **Sensitivity analyses** (statistical report, sections 5 and 6): two alternative readings of replies and 22 leave-one-question-type-out recomputations per pair. Every comparison involving the reference model keeps its sign and significance throughout. The comparison between the two Gemma configurations does not.

## 14. Limitations, threats to validity and future work

**Construct validity**

- Synthetic, rendered scenes with tags and a floor grid. Performance here may not predict performance on photographs or on a robot.
- No human baseline. 2 reviewers checked the 71 geometric items of the held-out subset and both support 54 of them (section 8). For all other items, whether the answer can be read from the picture rests on measurement and on an unblinded AI reviewer, not on people.
- Geometric questions need metric judgement from a perspective view. Roughly half of v3's answerable passability tasks have a margin under 30% of the requirement; some items are ambiguous at the image's resolution (section 8).
- One prompt with a fixed output format. A model that handles the format differently (option numbers, a bare `null`) is scored through reading rules.
- In every yes/no question "yes" is listed first, so a preference for the word cannot be separated from a preference for the position.

**Internal validity**

- The 300-task subset is unbalanced in reference answers within question types (for one type every reference is "no"). A single repeated reply can score far from chance, in either direction.
- Accuracy by capability mixes question types of different chance levels and base rates. Chance correction addresses the first, not the second.
- Stated reasons are the models' own accounts. They are quoted as evidence of what was said, not of how an answer was produced.
- The tiers, the balanced-accuracy measure and the inspection were all designed after results were known. They can describe; they cannot confirm.
- The inspection covered only items the reference model got wrong, and the reviewer is a model of the same family. Both can bias it in that model's favour.

**External validity and comparison**

- Four inference configurations of three models. The open-weight models were run on one 16 GB GPU, Qwen only in 4-bit form. Nothing is claimed about the models at full precision or about other models. Gemini was not evaluated.
- Systems differ in many respects at once. No difference is attributed to size, architecture, training or quantization.
- One run per system, no repeated runs, and the full test split (3,244 tasks) has not been run for any system.

**Phase 6**

- Phase 6 order analyses: the observational estimates use tasks asked in one order; the permutation experiment is on development tasks only; three templates (`on_floor`, `in_contact`, `stack_count`) have no development task and cannot be tested without the test split.
- The human review package hides the benchmark's answer by obfuscation, not encryption; it relies on reviewers following the instructions, and records when each answer was locked. Two people reviewed the items; with two, an item is supported only if both agree, and a split item is a disagreement that the review cannot resolve. They agree poorly on whether a reference is correct. That they are independent of the project, worked separately and had not seen its results is the project owner's statement and is not established by the repository, where the answer key and the held-out predictions were already public. Only the geometric items of the held-out subset were reviewed, so nothing follows for the other items.
- 57 of the 60 held-out unobservable tasks are unobservable because a named object is missing, so the abstention results say little about evidence hidden by occlusion.

**Consequence for future work.** The 300 held-out tasks have now been examined item by item. They must not be used to tune prompts, parsers or preprocessing. Any such change needs development tasks, a new protocol frozen in advance, and ideally a fresh held-out draw from the remaining test tasks under the stratification proposed for version 4.

### Future work, in order

1. **Act on the blinded human review:** the 17 geometric items that the reviewers did not both support are candidates for removal or redesign in version 4; a human baseline would need more reviewers and the non-geometric items as well.
2. **Run the option-permutation experiment for the reference model through the protocol request** (the arm is configured and switched off; about $11 of API credit, an estimate). The agent-harness probe does not replace it.
3. **Build version 4** from the proposals in `experiments/phase5_validation/PROPOSED_V4.md`: random option order per task (A1), balanced references (C1), stricter observability and margin rules for clearance items (B1 to B5), a fixed image preprocessing setting (A6), and development scenes for every template.
4. **Draw a fresh held-out subset** from the unused test tasks under a new protocol frozen in advance; the 300 tasks used so far have been examined item by item.
5. **Add unobservable tasks whose decisive evidence is hidden** (not only a missing tag), and report abstention separately for the two kinds.
6. **Repeat runs** to estimate run-to-run variation for hosted models, and **evaluate more systems** under the same frozen protocol.
7. **Test transfer** to photographs or real robot camera images before claiming anything about warehouse deployment.

## 15. Reproducibility

| Item | Value |
|---|---|
| Dataset | v3, `tasks.jsonl` SHA-256 `e047b38b333b42317c02d72f608d2d37fc203b6266b7867ea8a9de2bc320e51d`, config `ee01acc36cef`, seed 20261120 |
| Evaluated task ids | `protocol/subsets/test_pilot_300_seed7.json`, ids SHA-256 `e63e4133fe249880…` |
| Prompt | version `v1`, fingerprint `4a048bd5b1a2` |
| Raw replies | `results_real/raw_responses/` (reference model), `experiments/phase4_open_weight/results/raw_responses/` (open-weight runs); every request and reply is stored |
| Ablation (development tasks) | subset `dev_ablation_90_seed11`, ids SHA-256 `06e5c9dc8498d9cd…`; replies, crops and the run record in `experiments/phase5_validation/ablation/results/` (first run) and `experiments/phase5_validation/ablation/results_hires/` (follow-up run) |
| Permutation experiment (development tasks) | subset `dev_permutation_188_seed23`, ids SHA-256 `9ea40eab03e5e44d…`; replies in `experiments/phase6_order_and_review/permutation/results/` |
| Open-weight checkpoints | `Qwen/Qwen2.5-VL-7B-Instruct` at `cc594898`; `google/gemma-3-4b-it` at `093f9f38`; one Kaggle Tesla T4; greedy decoding, 512 new tokens |
| Audit randomness | fixed seeds; 5,000 bootstrap draws and 50,000 permutations |

Reproduce the audit from the stored replies (no model, no GPU, no network; about two minutes):

```bash
python scripts/independent_audit.py          # metric audit            -> experiments/phase5_validation/metric_audit/
python scripts/verify_passage_answers.py     # raw-response check      -> .../raw_response_verification/
python scripts/phase5_statistics.py          # paired statistics       -> .../statistics/
python scripts/validate_clearance.py --panels  # clearance validation  -> .../clearance/
python scripts/build_human_review_kit.py     # blinded review kit v1   -> .../human_review/
python scripts/option_order_audit.py         # option-order audit      -> experiments/phase6_order_and_review/option_order_audit/
python scripts/integrity_audit.py            # integrity audit         -> .../integrity/
python scripts/build_human_review_kit_v2.py  # blinded review kit v2   -> .../human_review_v2/
python scripts/phase5_report.py              # this report             -> docs/FINAL_REPORT.md
python -m pytest -q                          # test suite
```

All commands, including those for the ablation and the human review, are in `experiments/phase5_validation/README.md` and `experiments/phase6_order_and_review/README.md`.

### Where each deliverable is

| Deliverable | File |
|---|---|
| Independent metric audit | `experiments/phase5_validation/metric_audit/AUDIT_METRICS.md` |
| Raw-response verification | `experiments/phase5_validation/raw_response_verification/RAW_RESPONSE_VERIFICATION.md` |
| Image-resolution and crop ablation: results | `experiments/phase5_validation/ablation/results/ABLATION_RESULTS.md` |
| Image-resolution ablation, follow-up run: results | `experiments/phase5_validation/ablation/results_hires/ABLATION_RESULTS.md` |
| Geometric clearance validation | `experiments/phase5_validation/clearance/CLEARANCE_VALIDATION.md` |
| Blinded human review kit, version 1 (superseded by version 2; never used) | `experiments/phase5_validation/human_review/README.md` |
| Revised statistical report | `experiments/phase5_validation/statistics/STATISTICAL_REPORT.md` |
| Precision caveat and controlled design | `experiments/phase5_validation/PRECISION.md` |
| Proposed benchmark version 4 | `experiments/phase5_validation/PROPOSED_V4.md` |
| Updated dashboard | `visiprobe dashboard`, page "Independent Audit" |
| Phase 6: option-order audit | `experiments/phase6_order_and_review/option_order_audit/OPTION_ORDER_AUDIT.md` |
| Phase 6: permutation experiment | `experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md` |
| Phase 6: blinded human review package v2 | `experiments/phase6_order_and_review/human_review_v2/README.md` |
| Phase 6: blinded human review, results | `experiments/phase6_order_and_review/human_review_v2/results/HUMAN_REVIEW_RESULTS.md` |
| Phase 6: benchmark integrity report | `experiments/phase6_order_and_review/integrity/INTEGRITY_REPORT.md` |
| Final research report | `docs/FINAL_REPORT.md` |
| Reproduction commands | `experiments/phase5_validation/README.md, experiments/phase6_order_and_review/README.md` |
