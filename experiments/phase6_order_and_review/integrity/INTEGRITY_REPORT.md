# Benchmark integrity report (Phase 6, deliverable 4)

_Reads stored files only; no model was asked anything. Produced by `scripts/integrity_audit.py` from `integrity_audit.json`. `pass`: the check holds. `finding`: something a reader of any v3 result must know. `note`: context, no verdict._

**24 checks pass, 5 findings, 3 notes.**

## 1. Dataset and protocol hashes

| Check | Status | Evidence |
|---|---|---|
| tasks.jsonl is the verified v3 build | **pass** | sha256 e047b38b333b42317c02d72f608d2d37fc203b6266b7867ea8a9de2bc320e51d |
| each frozen protocol: own hash, dataset hash, config hash, pinned source files, prompt fingerprint, subset hash | **pass** | 4 of 4 protocols have every pinned file unchanged |
| every image a task refers to exists | **pass** | 745 of 745 images present |

| Protocol | Frozen at | Own hash reproduces | Dataset v3 | Pinned files (changed) | Prompt fingerprint matches | Subset hash |
|---|---|---|---|---|---|---|
| eval_protocol_v1.json | 2026-11-21T00:54:31 | True | True | 8 (0) | True | True |
| eval_protocol_v3_open_weight.json | 2026-11-21T02:46:00 | True | True | 8 (0) | True | True |
| eval_protocol_v4_gemma-3-4b-it.json | 2026-11-21T06:41:12 | True | True | 8 (0) | True | True |
| eval_protocol_v5_gemma-3-4b-it-unquantized.json | 2026-11-21T09:16:59 | True | True | 9 (0) | True | True |

## 2. Task-id consistency across models

| Check | Status | Evidence |
|---|---|---|
| every run's predictions and raw replies cover exactly the 300 frozen task ids | **pass** | 8 of 8 runs |
| each task's user prompt is identical across systems (with image; and separately without) | **pass** | 600 of 600 task-condition pairs have one prompt across systems |
| each task's image hash is identical across systems and equals the file today | **pass** | 300 of 300 tasks one hash across systems; 0 recorded hashes differ from the file |

## 3. Train/dev/test leakage

| Check | Status | Evidence |
|---|---|---|
| splits are by base scene: no base scene, view or image in both development and test | **pass** | 30 development and 120 test base scenes, 0 shared; 0 tasks in the other split's scenes; 0 images shared |
| every subset used for development (prompt, ablation, permutation) is in the development split and shares no scene with the held-out subset | **pass** | held-out subset (test_pilot_300): 300 tasks; prompt development (dev_debug_60): 60 tasks; Phase 5 ablation (dev_ablation_90): 90 tasks; Phase 6 permutation (dev_permutation_188): 188 tasks |
| every template appears in the development split | **finding** | 3 templates have no development task: in_contact (199 test tasks), on_floor (195 test tasks), stack_count (170 test tasks). Nothing was tuned on them, and no development-only experiment can test them. |
| each protocol was frozen before its first held-out request (times converted to UTC; which clock wrote each stamp is documented in the script) | **pass** | 4 of 4 |
| one prompt across all frozen protocols (no prompt change after the first held-out run) | **pass** | fingerprints: ['4a048bd5b1a2'] |

| Protocol | System | Frozen at | First held-out request | Minutes from freeze to first request (UTC) |
|---|---|---|---|---:|
| eval_protocol_v1.json | claude-opus-5-5 | 2026-11-21T00:54:31 (local clock) | 2026-11-21T00:55:00 (local clock) | 0.5 |
| eval_protocol_v3_open_weight.json | qwen2.5-vl-7b-instruct | 2026-11-21T02:46:00 (local clock) | 2026-11-20T21:22:28 (kaggle clock) | 6.5 |
| eval_protocol_v4_gemma-3-4b-it.json | gemma-3-4b-it | 2026-11-21T06:41:12 (kaggle clock) | 2026-11-21T06:41:45 (kaggle clock) | 0.6 |
| eval_protocol_v5_gemma-3-4b-it-unquantized.json | gemma-3-4b-it-unquantized | 2026-11-21T09:16:59 (kaggle clock) | 2026-11-21T09:17:23 (kaggle clock) | 0.4 |

## 4. Option-order distributions

| Check | Status | Evidence |
|---|---|---|
| yes/no options are always listed yes first | **finding** | 1307 of 1307 yes/no tasks: position and answer word are confounded in every v3 result |
| ordered scales are always listed in scale order | **finding** | count_occluded, gap_bin, hidden_fraction, stack_count: position equals the answer's place on the scale |
| random-order templates: reference position uniform (one count per question group, Holm over 11 templates) | **pass** | smallest Holm-adjusted p 0.404 (occluder_identity); over all answerable tasks the reference is option 1 in 1328 of 3666 against 35.6% expected |

## 5. Answer priors

| Check | Status | Evidence |
|---|---|---|
| held-out subset: what an image-blind rule could score on answerable tasks (in-sample upper bounds) | **note** | best constant answer per template 121 of 240, best fixed position per template 139, chance 86.6 |
| dataset language-prior audit (built with v3; learned on half the scenes, tested on the other half) | **pass** | held-out prior accuracy 39.0% against chance 35.6%; flagged templates: none |
| systems with the image withheld, answerable held-out tasks (an empirical prior) | **note** | claude-opus-5-5: 75 of 240; qwen2.5-vl-7b-instruct: 21 of 240; gemma-3-4b-it: 86 of 240; gemma-3-4b-it-unquantized: 99 of 240 (in-sample best constant answer: 121) |

## 6. Visual observability

| Check | Status | Evidence |
|---|---|---|
| the dataset's own validation checks on every stored task (re-run on disk by its validator at build time) | **pass** | 52,885 checks of 18 kinds on 4,065 tasks; 0 failed |
| expected behaviour, evidence condition and reference agree (abstain if and only if unobservable) | **pass** | 0 inconsistent tasks |
| held-out unobservable tasks: what makes them unobservable | **finding** | a named object is not visible: 57 of 60; the decisive region is hidden: 3 of 60. Abstention on this subset mostly tests whether a named tag is in the picture, less whether the decisive evidence is hidden |
| geometric clearance items: the decisive evidence measured in the image (Phase 5) | **finding** | see experiments/phase5_validation/clearance/CLEARANCE_VALIDATION.md: answerability rests on rules that admit a robot from 25% visibility, margins from 15% and gaps seen end-on; proposed changes B1 to B5 in PROPOSED_V4.md |

## 7. Ground-truth consistency

| Check | Status | Evidence |
|---|---|---|
| reference is one of the options, the only acceptable answer, and options are distinct | **pass** | 0 tasks with a reference outside the options or extra acceptable answers; 0 with repeated options |
| the second, independent derivation stored with each task (ray casting, contacts, boundary sampling) gives the reference | **pass** | 3844 agree, 0 differ; 221 tasks store no second derivation (closest_to_robot 116, nearest_to_entrance 105) |
| re-derived here from the decisive values each task stores (distances, depths, gaps, image positions, supporter) | **pass** | 1225 agree, 0 differ (closest_to_robot, nearest_to_entrance, farther_from_camera, wider_gap, left_of, supports_which) |
| geometric references re-derived from the annotations' geometry, independently of the generator (Phase 5) | **pass** | {"tasks_checked": 71, "derived_reference_equals_stored": 71, "gaps_checked": 61, "gaps_within_1cm_of_stored": 61, "largest_gap_difference_m": 0.0048000000000000265, "disagreements": [], "problems": []} |

## 8. Raw-response reproducibility

| Check | Status | Evidence |
|---|---|---|
| 8a. the frozen parser and scorer, re-run on every stored held-out reply, give the stored answer, abstention and outcome | **pass** | 2400 of 2400 replies |
| 8b. the independent scorer agrees with the stored correctness | **pass** | 2400 of 2400 replies |
| 8c. one configuration asked the same development tasks in two Kaggle sessions returns the same replies | **pass** | Qwen2.5-VL-7B 4-bit: identical reply text on 90 of 90 tasks (Phase 5 ablation, first and follow-up run) |
| 8c. gemma-3-4b-it: dataset-order replies of the permutation experiment against the Phase 5 ablation | **pass** | identical reply text on 32 of 32 shared development tasks |
| 8c. gemma-3-4b-it-unquantized: dataset-order replies of the permutation experiment against the Phase 5 ablation | **pass** | identical reply text on 32 of 32 shared development tasks |
| 8c. qwen2.5-vl-7b-instruct: dataset-order replies of the permutation experiment against the Phase 5 ablation | **pass** | identical reply text on 32 of 32 shared development tasks |

## 9. Metric denominators

| Check | Status | Evidence |
|---|---|---|
| metric numerators and denominators (definitions as implemented in the pinned metrics module; Phase 5 recomputed every reported value: 137 of 139) | **note** | the denominators per system are listed in the report |

| Metric | Numerator | Denominator |
|---|---|---|
| Overall accuracy | correct answers on answerable tasks + abstentions on unobservable tasks | all scored tasks (failed calls excluded and reported apart) |
| Answer accuracy | correct answers on answerable tasks | answerable tasks; an abstention counts as not correct |
| Accuracy by capability, recognition control | correct answers in the capability | answerable tasks of the capability |
| Recognition minus reasoning (primary, chance-corrected) | kappa-type score (acc - chance)/(1 - chance) of the control minus that of the four reasoning capabilities pooled | answerable tasks of each side; chance from the number of options |
| Coverage | answerable tasks that received an answer (not an abstention, not unmatched) | answerable tasks |
| Selective accuracy | correct answers | answered answerable tasks |
| Abstention recall | abstentions on unobservable tasks | unobservable tasks |
| Abstention precision | abstentions on unobservable tasks | all abstentions |
| Over-abstention rate | abstentions on answerable tasks | answerable tasks |
| Hallucination rate on unobservable tasks | unobservable tasks without an abstention (an answer or an unreadable reply) | unobservable tasks |
| False confident answers (as reported) | matched wrong answers, including any answer to an unobservable task, with stated confidence >= 0.8 | all scored tasks; the Phase 5 audit adds the rate over answers given |
| Strict overall | correct | all tasks sent, failed calls counted as wrong |

| System | Scored tasks | Answerable | Unobservable | Answered (answerable) | Abstentions | Abstained on unobservable |
|---|---:|---:|---:|---:|---:|---:|
| claude-opus-5-5 | 300 | 240 | 60 | 238 | 59 | 58 |
| qwen2.5-vl-7b-instruct | 300 | 240 | 60 | 201 | 84 | 45 |
| gemma-3-4b-it | 300 | 240 | 60 | 240 | 0 | 0 |
| gemma-3-4b-it-unquantized | 300 | 240 | 60 | 239 | 1 | 1 |

## Pre-specified results and post-hoc discoveries, kept apart

| Origin | Finding | Basis |
|---|---|---|
| pre-specified | Recognition exceeds reasoning in every system, beyond chance variation (chance-corrected difference, scene-clustered intervals). | analysis plan frozen in protocol v1 and repeated in v3 to v5 |
| pre-specified | Per-capability accuracies, abstention metrics, calibration, and paired comparisons between systems on identical task ids. | protocols v1, v3, v4, v5 |
| pre-specified design, post-hoc question | The reference model scores higher than each open-weight configuration under every sensitivity analysis. | paired tests were planned; the sensitivity set was chosen in the Phase 5 audit |
| post hoc | Both Gemma configurations answered yes to every answerable held-out robot-passage question; open-weight geometric scores are mostly base rates of one repeated reply. | found while inspecting replies (Phase 4/5) |
| post hoc | The difference between the two Gemma configurations is concentrated in one question type with opposite fixed replies; it is not a quantization effect. | Phase 5 audit |
| post hoc | Geometric clearance is the reference model's weakest area; 10 of its 11 passability errors are 'no' where the reference is 'yes'; inspection tiers and verdicts. | tiers and verdicts written after the errors were known; unblinded, by an AI model |
| pre-specified design, post-hoc question | With yes/no options reversed, the robot-passage reply follows the listed position (both Gemma configurations: first; Qwen: second). | control designed before the ablation run; the question came from the post-hoc finding above |
| pre-specified design, post-hoc question | Pan-and-scan may raise 4-bit Gemma's recognition (21 vs 15 of 30, interval excludes zero, exact test p = 0.070); higher resolution does not change geometric answers detectably. | follow-up ablation designed before its run |
| post hoc | In stored held-out replies with randomly ordered options, wrong answers favour the first-listed option for Claude and both Gemma configurations when the image is withheld (intervals above zero); for Qwen, and for every system with the image, the interval includes zero or there are too few wrong answers. | Phase 6 option-order audit of existing replies |
| pre-specified design, post-hoc question | Balanced permutation of options on 188 development tasks, every order of every task, with the image and with it withheld. First-listed option against 1/k, in points with the scene-resampled 95% interval: gemma-3-4b-it, with the image: yes/no +14.8 [+10.9, +19.2]; shuffled lists +17.7 [+12.9, +22.9]. gemma-3-4b-it, image withheld: yes/no +28.2 [+23.1, +33.1]; shuffled lists +37.3 [+31.1, +43.7]. gemma-3-4b-it-unquantized, with the image: yes/no +9.5 [+3.8, +15.8]; shuffled lists +13.2 [+7.8, +18.9]. gemma-3-4b-it-unquantized, image withheld: yes/no +31.7 [+27.4, +35.9]; shuffled lists +18.5 [+12.8, +24.3]. qwen2.5-vl-7b-instruct, with the image: yes/no -14.3 [-19.4, -9.2]; shuffled lists -1.6 [-5.2, +1.8]. qwen2.5-vl-7b-instruct, image withheld: yes/no -2.5 [-6.8, +0.0]; shuffled lists +1.0 [-3.4, +5.3]. Full tables and the repeat control: permutation/results/PERMUTATION_RESULTS.md. | Phase 6 design written before any request and amended once, also before any request |

_"Pre-specified design, post-hoc question": the experiment and its analysis were written down before its data existed, but the question it answers arose from looking at earlier results. Such results are stronger than post-hoc observations and weaker than the frozen primary analysis._
