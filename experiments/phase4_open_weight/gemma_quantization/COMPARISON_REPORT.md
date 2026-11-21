# VisiProbe: cross-model comparison

_Generated 2026-11-21 15:58. Model A: `gemma-3-4b-it (unquantized)` from `experiments/phase4_open_weight/results`. Model B: `gemma-3-4b-it (4-bit)` from `experiments/phase4_open_weight/results`. Every number is read from machine-written files; model A's files are read, never written._

## 1. What is compared

| | Model A | Model B |
|---|---|---|
| Label | gemma-3-4b-it (unquantized) | gemma-3-4b-it (4-bit) |
| Provider | hf_local | hf_local |
| Model identifier | `google/gemma-3-4b-it` | `google/gemma-3-4b-it` |
| Version reported by the API | ['google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767'] | ['google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767'] |
| Request parameters | `{'revision': '093f9f388b31de276ce2de164bdc2081324b9767', 'model_class': 'Gemma3ForConditionalGeneration', 'dtype': 'bfloat16', 'max_new_tokens': 512}` | `{'revision': '093f9f388b31de276ce2de164bdc2081324b9767', 'model_class': 'Gemma3ForConditionalGeneration', 'dtype': 'float32', 'quantization': {'load_in_4bit': True, 'bnb_4bit_quant_type': 'nf4', 'bnb_4bit_use_double_quant': True, 'bnb_4bit_compute_dtype': 'float32'}, 'max_new_tokens': 512}` |
| Results folder | `experiments/phase4_open_weight/results` | `experiments/phase4_open_weight/results` |
| Run status | completed | completed |
| Tasks sent | 300 | 300 |
| Replies scored | 300 | 300 |
| Failed calls | 0 | 0 |
| Failure types | none | none |
| Replies the parser could not read | 1 | 0 |

Provider check for `gemma-3-4b-it (4-bit)` (2026-11-21T06:41:19): passed.

## 2. Comparability

- Same task ids: **yes** (300 common; task-list hash `e63e4133fe249880`).
- Same prompt: fingerprint `4a048bd5b1a2`. Split: test / test.
- Frozen protocols: `protocol/eval_protocol_v5_gemma-3-4b-it-unquantized.json` and `protocol/eval_protocol_v4_gemma-3-4b-it.json`. Request-building, parsing, scoring and metric files pinned by both: 8, of which 0 differ.
- Pairs scored by both models: 300; pairs left out because a call failed for either model: 0.
- Problems found: none.

## 3. Analysis plan (fixed before any result for model B existed)

- **Primary:** paired difference in overall accuracy (correct answer, or abstention when the evidence is not in the image) on the tasks both models were scored on; 95% interval from resampling base scenes; two-sided sign-flip permutation test over base scenes.
- **Decision rule:** a model is called better only if the 95% clustered interval of the difference excludes zero; otherwise the result is reported as 'no difference detected at this sample size'.
- Secondary: the same paired analysis for each capability, the recognition control, the pooled reasoning tasks and abstention on unobservable tasks; permutation p-values adjusted with Holm's method across this family.
- Secondary: difference between the two models' recognition-versus-reasoning gaps (chance-corrected).
- Secondary: image versus image-withheld, per model, and the difference between the two image benefits.
- Exploratory: task-level agreement and the list of discordant tasks.
- Exploratory: per-template and per-difficulty tables.
- Exploratory: geometric clearance analysis (evaluation/clearance.py).
- Failed calls: a task enters a paired analysis only if both models returned a scorable reply; failed, refused and truncated calls are counted per model, and a strict analysis that counts them as wrong is reported next to it.

## 4. Primary comparison: overall accuracy

| Scope | Tasks | gemma-3-4b-it (unquantized) | gemma-3-4b-it (4-bit) | Difference A - B (points) | 95% CI (scenes resampled) | Only A / only B correct | Permutation p | McNemar p |
|---|---:|---|---|---:|---|---|---:|---:|
| All tasks | 300 | 38.7% [33.3, 44.3] (116/300) | 33.7% [28.6, 39.2] (101/300) | +5.0 | [+1.1, +8.9] | 28 / 13 | 0.026 | 0.028 |
| All tasks, failed calls counted as wrong | 300 | 38.7% [33.3, 44.3] (116/300) | 33.7% [28.6, 39.2] (101/300) | +5.0 | [+1.1, +8.9] | 28 / 13 | 0.026 | 0.028 |
| Answerable tasks | 240 | 47.9% [41.7, 54.2] (115/240) | 42.1% [36.0, 48.4] (101/240) | +5.8 | [+1.2, +10.7] | 27 / 13 | 0.032 | 0.038 |

**Result: gemma-3-4b-it (unquantized) scored higher; the clustered 95% interval of the difference excludes zero.** Difference +5.0 points, 95% interval [+1.1, +8.9], permutation p = 0.026, exact McNemar p = 0.028.
Effect sizes: 41 discordant pairs, of which gemma-3-4b-it (unquantized) won 68% (exact 95% interval 52% to 82%); matched odds ratio 2.154; Cohen's g 0.1829.

## 5. Per capability

| Scope | Tasks | gemma-3-4b-it (unquantized) | gemma-3-4b-it (4-bit) | Difference A - B (points) | 95% CI (scenes resampled) | Only A / only B correct | Permutation p | McNemar p | Holm-adjusted p |
|---|---:|---|---|---:|---|---|---:|---:|---:|
| Spatial | 50 | 56.0% [42.3, 68.8] (28/50) | 58.0% [44.2, 70.6] (29/50) | -2.0 | [-8.5, +4.2] | 1 / 2 | 1.000 | 1.000 | 1.000 |
| Occlusion | 50 | 38.0% [25.9, 51.8] (19/50) | 14.0% [7.0, 26.2] (7/50) | +24.0 | [+10.0, +40.0] | 15 / 3 | 0.0075 | 0.0075 | 0.052 |
| Physical | 50 | 32.0% [20.8, 45.8] (16/50) | 36.0% [24.1, 49.9] (18/50) | -4.0 | [-14.0, +5.7] | 2 / 4 | 0.688 | 0.688 | 1.000 |
| Geometric | 50 | 54.0% [40.4, 67.0] (27/50) | 46.0% [33.0, 59.6] (23/50) | +8.0 | [-3.9, +20.8] | 6 / 2 | 0.357 | 0.289 | 1.000 |
| Recognition (control) | 40 | 62.5% [47.0, 75.8] (25/40) | 60.0% [44.6, 73.7] (24/40) | +2.5 | [-7.5, +12.5] | 3 / 2 | 1.000 | 1.000 | 1.000 |
| Reasoning, four capabilities pooled | 200 | 45.0% [38.3, 51.9] (90/200) | 38.5% [32.0, 45.4] (77/200) | +6.5 | [+1.0, +12.3] | 24 / 11 | 0.035 | 0.041 | 0.207 |

Answerable tasks only. `*` marks cells under 30 tasks. Holm adjustment covers the five capability rows, the pooled reasoning row and the abstention row of section 7. A row counts as a difference only if its interval excludes zero and its adjusted p is below 0.05.

## 6. Recognition versus reasoning

| Model | Recognition control (chance-corrected) | Reasoning, pooled (chance-corrected) | Gap | 95% CI | Interval above zero |
|---|---:|---:|---:|---|---|
| gemma-3-4b-it (unquantized) | 0.50 (n=40) | 0.11 (n=200) | +0.39 | [+0.15, +0.62] | yes |
| gemma-3-4b-it (4-bit) | 0.47 (n=40) | 0.00 (n=200) | +0.46 | [+0.22, +0.70] | yes |

Difference between the two gaps (A minus B): -0.07, 95% interval [-0.24, +0.10]; the interval includes zero, so the gaps are not distinguishable at this sample size.

## 7. Abstention

| Scope | Tasks | gemma-3-4b-it (unquantized) | gemma-3-4b-it (4-bit) | Difference A - B (points) | 95% CI (scenes resampled) | Only A / only B correct | Permutation p | McNemar p | Holm-adjusted p |
|---|---:|---|---|---:|---|---|---:|---:|---:|
| Unobservable tasks: abstained | 60 | 1.7% [0.3, 8.9] (1/60) | 0.0% [0.0, 6.0] (0/60) | +1.7 | [+0.0, +5.4] | 1 / 0 | 1.000 | 1.000 | 1.000 |

Abstained on answerable tasks: gemma-3-4b-it (unquantized) 0.0% [0.0, 1.6] (0/240); gemma-3-4b-it (4-bit) 0.0% [0.0, 1.6] (0/240). Almost all unobservable tasks name an object that is completely hidden, a case the prompt describes, so this measures instructed detection of a missing referent.

## 8. Image present versus image withheld

| Model | Tasks | With image | Without image | Difference (points) | 95% CI |
|---|---:|---:|---:|---:|---|
| gemma-3-4b-it (unquantized) | 240 | 47.9% | 41.2% | +6.7 | [+0.0, +13.7] |
| gemma-3-4b-it (4-bit) | 240 | 42.1% | 35.8% | +6.2 | [+0.4, +12.6] |

Difference between the two image benefits (A minus B): +0.4 points, 95% interval [-6.3, +7.0] (n=240). Without the image, on the same tasks: gemma-3-4b-it (unquantized) 41.2% [35.2, 47.6] (99/240), gemma-3-4b-it (4-bit) 35.8% [30.0, 42.1] (86/240), difference +5.4 points [-1.2, +12.2].


## 9. Task-level view

| | gemma-3-4b-it (4-bit) correct | gemma-3-4b-it (4-bit) wrong |
|---|---:|---:|
| **gemma-3-4b-it (unquantized) correct** | 88 | 28 |
| **gemma-3-4b-it (unquantized) wrong** | 13 | 171 |

Same correctness on 86.3% of tasks (Cohen's kappa 0.7048); same answer on 79.0%. Errors: 184 for gemma-3-4b-it (unquantized), 199 for gemma-3-4b-it (4-bit), 171 shared (overlap 0.8066). Where both were wrong, they gave the same answer on 149 of 171 tasks.

**Only gemma-3-4b-it (unquantized) correct: 28 tasks.** task_00029 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_00234 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_00309 (object_color: reference white, gemma-3-4b-it (unquantized) white, gemma-3-4b-it (4-bit) purple); task_00500 (object_color: reference ABSTAIN, gemma-3-4b-it (unquantized) ABSTAIN, gemma-3-4b-it (4-bit) white); task_00523 (passage_numeric: reference yes, gemma-3-4b-it (unquantized) yes, gemma-3-4b-it (4-bit) no); task_00638 (gap_bin: reference between 0.5 m and 1 m, gemma-3-4b-it (unquantized) between 0.5 m and 1 m, gemma-3-4b-it (4-bit) less than 0.5 m); task_00734 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_00989 (object_type: reference plastic crate, gemma-3-4b-it (unquantized) plastic crate, gemma-3-4b-it (4-bit) shelf rack); task_01192 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_01244 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_01308 (hidden_fraction: reference less than half of it, gemma-3-4b-it (unquantized) less than half of it, gemma-3-4b-it (4-bit) more than half of it); task_01374 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_01406 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_01449 (object_type: reference cardboard box, gemma-3-4b-it (unquantized) cardboard box, gemma-3-4b-it (4-bit) plastic crate); task_01595 (gap_bin: reference between 0.5 m and 1 m, gemma-3-4b-it (unquantized) between 0.5 m and 1 m, gemma-3-4b-it (4-bit) less than 0.5 m); task_01679 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_01844 (occluder_identity: reference J04, gemma-3-4b-it (unquantized) J04, gemma-3-4b-it (4-bit) P91); task_01877 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_01924 (wider_gap: reference between S95 and E18, gemma-3-4b-it (unquantized) between S95 and E18, gemma-3-4b-it (4-bit) between X04 and C10); task_01931 (wider_gap: reference between S95 and E18, gemma-3-4b-it (unquantized) between S95 and E18, gemma-3-4b-it (4-bit) between X04 and C10); task_02131 (gap_bin: reference between 0.5 m and 1 m, gemma-3-4b-it (unquantized) between 0.5 m and 1 m, gemma-3-4b-it (4-bit) less than 0.5 m); task_02198 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_02693 (in_contact: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_02802 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_03227 (which_is_behind: reference S02, gemma-3-4b-it (unquantized) S02, gemma-3-4b-it (4-bit) K50); task_03488 (in_contact: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_03963 (depth_vs_occlusion: reference no, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_03974 (farther_from_camera: reference J06, gemma-3-4b-it (unquantized) J06, gemma-3-4b-it (4-bit) M67)

**Only gemma-3-4b-it (4-bit) correct: 13 tasks.** task_00002 (object_type: reference mobile robot, gemma-3-4b-it (unquantized) cardboard box, gemma-3-4b-it (4-bit) mobile robot); task_00361 (closest_to_robot: reference U20, gemma-3-4b-it (unquantized) Z08, gemma-3-4b-it (4-bit) U20); task_00880 (passage_numeric: reference no, gemma-3-4b-it (unquantized) yes, gemma-3-4b-it (4-bit) no); task_01164 (which_partially_hidden: reference G89, gemma-3-4b-it (unquantized) P98, gemma-3-4b-it (4-bit) G89); task_01234 (closest_to_robot: reference Z23, gemma-3-4b-it (unquantized) V22, gemma-3-4b-it (4-bit) Z23); task_01294 (in_contact: reference yes, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_01569 (in_contact: reference yes, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_01666 (occluder_identity: reference F75, gemma-3-4b-it (unquantized) P04, gemma-3-4b-it (4-bit) F75); task_02115 (in_contact: reference yes, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_02525 (count_occluded: reference 3, gemma-3-4b-it (unquantized) 2, gemma-3-4b-it (4-bit) 3); task_02832 (in_contact: reference yes, gemma-3-4b-it (unquantized) no, gemma-3-4b-it (4-bit) yes); task_03335 (passage_numeric: reference no, gemma-3-4b-it (unquantized) yes, gemma-3-4b-it (4-bit) no); task_03693 (object_type: reference barrel, gemma-3-4b-it (unquantized) cardboard box, gemma-3-4b-it (4-bit) barrel)

| Template | Tasks | gemma-3-4b-it (unquantized) correct | gemma-3-4b-it (4-bit) correct | Only A | Only B |
|---|---:|---:|---:|---:|---:|
| closest_to_robot | 31 | 11 | 13 | 0 | 2 |
| count_occluded | 11 | 0 | 1 | 0 | 1 |
| depth_vs_occlusion | 12 | 12 | 0 | 12 | 0 |
| farther_from_camera | 10 | 6 | 5 | 1 | 0 |
| gap_bin | 14 | 5 | 2 | 3 | 0 |
| hidden_fraction | 11 | 1 | 0 | 1 | 0 |
| in_contact | 16 | 3 | 5 | 2 | 4 |
| left_of | 14 | 7 | 7 | 0 | 0 |
| nearest_to_entrance | 11 | 4 | 4 | 0 | 0 |
| object_color | 22 | 18 | 16 | 2 | 0 |
| object_type | 23 | 8 | 8 | 2 | 2 |
| occluder_identity | 6 | 2 | 2 | 1 | 1 |
| on_floor | 19 | 9 | 9 | 0 | 0 |
| passage_numeric | 15 | 1 | 2 | 1 | 2 |
| robot_passage | 32 | 17 | 17 | 0 | 0 |
| stack_count | 20 | 2 | 2 | 0 | 0 |
| supports_which | 9 | 1 | 1 | 0 | 0 |
| what_rests_on | 4 | 1 | 1 | 0 | 0 |
| which_is_behind | 5 | 3 | 2 | 1 | 0 |
| which_partially_hidden | 5 | 1 | 2 | 0 | 1 |
| wider_gap | 10 | 4 | 2 | 2 | 0 |

## 10. Geometric clearance

71 clearance questions were evaluated (50 answerable: 33 passability, 13 clearance-bin, the rest compare two gaps). Exploratory. Flags are fixed rules chosen after the first model's errors were read and before any second-model result existed. There is no human baseline for these questions.

### Passability: false passes and false fails

| Model | Correct | False fail (gap wide enough, answered no) | False pass (gap too narrow, answered yes) | Abstained or unreadable |
|---|---|---|---|---|
| gemma-3-4b-it (unquantized) | 54.5% [38.0, 70.2] (18/33) | 30.8% [16.5, 50.0] (8/26) * | 100.0% [64.6, 100.0] (7/7) * | 0 |
| gemma-3-4b-it (4-bit) | 57.6% [40.8, 72.8] (19/33) | 34.6% [19.4, 53.8] (9/26) * | 71.4% [35.9, 91.8] (5/7) * | 0 |

### Which answers each model gave, by question type (added after the results were seen)

A model that gives the same answer to every question of a type is not judging the gap: its score on that type is then the share of questions for which that answer happens to be right, and every breakdown of that score by gap width, angle or visibility reflects the answer key, not the model.

| Model | Question type | Reference: yes / no | Answered yes | Answered no | Abstained | Distinct answers given |
|---|---|---|---:|---:|---:|---:|
| gemma-3-4b-it (unquantized) | width read from the robot in the image | 17 / 5 | 22 | 0 | 0 | 1 (constant) |
| gemma-3-4b-it (unquantized) | width stated in the question | 9 / 2 | 3 | 8 | 0 | 2 |
| gemma-3-4b-it (4-bit) | width read from the robot in the image | 17 / 5 | 22 | 0 | 0 | 1 (constant) |
| gemma-3-4b-it (4-bit) | width stated in the question | 9 / 2 | 0 | 11 | 0 | 1 (constant) |

### By gap-to-requirement ratio

Accuracy on passability questions. A ratio of 1 is the yes/no threshold; the generator rejects questions within 15% of it.

| Model | 0-0.8x | 0.8-1x | 1-1.2x | 1.2-1.5x | 1.5-2x | over 2x |
|---|---|---|---|---|---|---|
| gemma-3-4b-it (unquantized) | 0.0% [0.0, 49.0] (0/4) * | 0.0% [0.0, 56.1] (0/3) * | 66.7% [20.8, 93.8] (2/3) * | 54.5% [28.0, 78.7] (6/11) * | 75.0% [40.9, 92.8] (6/8) * | 100.0% [51.0, 100.0] (4/4) * |
| gemma-3-4b-it (4-bit) | 25.0% [4.6, 69.9] (1/4) * | 33.3% [6.2, 79.2] (1/3) * | 66.7% [20.8, 93.8] (2/3) * | 54.5% [28.0, 78.7] (6/11) * | 62.5% [30.6, 86.3] (5/8) * | 100.0% [51.0, 100.0] (4/4) * |

### By actual gap width

Accuracy on passability questions, grouped by the measured gap.

| Model | 0-0.5 m | 0.5-1 m | 1-1.5 m | 1.5-2 m | over 2 m |
|---|---|---|---|---|---|
| gemma-3-4b-it (unquantized) | 0.0% [0.0, 79.3] (0/1) * | 20.0% [5.7, 51.0] (2/10) * | 71.4% [45.4, 88.3] (10/14) * | 100.0% [61.0, 100.0] (6/6) * | 0.0% [0.0, 65.8] (0/2) * |
| gemma-3-4b-it (4-bit) | 0.0% [0.0, 79.3] (0/1) * | 40.0% [16.8, 68.7] (4/10) * | 64.3% [38.8, 83.7] (9/14) * | 100.0% [61.0, 100.0] (6/6) * | 0.0% [0.0, 65.8] (0/2) * |

### By camera view

v0 to v2 are cameras; a_part and a_full are view 0 with a screen added.

| Model | a_full | a_part | v0 | v1 | v2 |
|---|---|---|---|---|---|
| gemma-3-4b-it (unquantized) | 0.0% [0.0, 65.8] (0/2) * | 63.6% [35.4, 84.8] (7/11) * | 56.2% [33.2, 76.9] (9/16) * | 33.3% [6.2, 79.2] (1/3) * | 100.0% [20.6, 100.0] (1/1) * |
| gemma-3-4b-it (4-bit) | 50.0% [9.4, 90.5] (1/2) * | 63.6% [35.4, 84.8] (7/11) * | 62.5% [38.6, 81.5] (10/16) * | 33.3% [6.2, 79.2] (1/3) * | 0.0% [0.0, 79.3] (0/1) * |

### By alignment of the gap with the line of sight

Thirds of the passability items. High alignment means the gap points away from the camera and is foreshortened.

| Model | low (up to 0.34) | middle (0.34-0.66) | high (over 0.66) |
|---|---|---|---|
| gemma-3-4b-it (unquantized) | 9.1% [1.6, 37.7] (1/11) * | 90.9% [62.3, 98.4] (10/11) * | 63.6% [35.4, 84.8] (7/11) * |
| gemma-3-4b-it (4-bit) | 18.2% [5.1, 47.7] (2/11) * | 81.8% [52.3, 94.9] (9/11) * | 72.7% [43.4, 90.2] (8/11) * |

### By apparent length of the gap in the image

Thirds of the passability items by projected length.

| Model | low (up to 85.80 px) | middle (85.80-120.40 px) | high (over 120.40 px) |
|---|---|---|---|
| gemma-3-4b-it (unquantized) | 41.7% [19.3, 68.0] (5/12) * | 54.5% [28.0, 78.7] (6/11) * | 70.0% [39.7, 89.2] (7/10) * |
| gemma-3-4b-it (4-bit) | 50.0% [25.4, 74.6] (6/12) * | 54.5% [28.0, 78.7] (6/11) * | 70.0% [39.7, 89.2] (7/10) * |

### By camera distance

Thirds of the passability items by distance from the camera to the gap.

| Model | low (up to 6.02 m) | middle (6.02-7.21 m) | high (over 7.21 m) |
|---|---|---|---|
| gemma-3-4b-it (unquantized) | 33.3% [13.8, 60.9] (4/12) * | 72.7% [43.4, 90.2] (8/11) * | 60.0% [31.3, 83.2] (6/10) * |
| gemma-3-4b-it (4-bit) | 41.7% [19.3, 68.0] (5/12) * | 81.8% [52.3, 94.9] (9/11) * | 50.0% [23.7, 76.3] (5/10) * |

### Do errors cluster near the threshold?

| Model | Errors | Of them near the threshold | Error rate near the threshold | Error rate away from it | Widest passable gap answered 'no' (ratio) |
|---|---:|---:|---|---|---:|
| gemma-3-4b-it (unquantized) | 15 | 10 | 83.3% [55.2, 95.3] (10/12) * | 23.8% [10.6, 45.1] (5/21) * | 1.7204 |
| gemma-3-4b-it (4-bit) | 14 | 9 | 75.0% [46.8, 91.1] (9/12) * | 23.8% [10.6, 45.1] (5/21) * | 1.7204 |

"Near" means the gap is within 30% of the requirement.

### Model errors versus potentially ambiguous items

An item is flagged when a fixed rule says the benchmark itself may make it hard: **near threshold** (gap within 30% of the requirement, or within 25% of a clearance-bin edge); **third object in gap** (another object on the floor stands in the measured gap); **depth aligned** (gap runs within 30 degrees of the line of sight (foreshortened)); **low visibility** (one of the two objects is less than half visible). 27 of 50 answerable clearance items carry at least one flag (near threshold: 22, third object in gap: 0, depth aligned: 8, low visibility: 4).

| Model | Error rate on unflagged items | Error rate on flagged items | near threshold: flagged / not | third object in gap: flagged / not | depth aligned: flagged / not | low visibility: flagged / not |
|---|---|---|---|---|---|---|
| gemma-3-4b-it (unquantized) | 29.4% [13.3, 53.1] (5/17) * | 62.5% [38.6, 81.5] (10/16) * | 83.3% [55.2, 95.3] (10/12) * / 23.8% [10.6, 45.1] (5/21) * | n/a / 45.5% [29.8, 62.0] (15/33) | 20.0% [3.6, 62.5] (1/5) * / 50.0% [32.6, 67.4] (14/28) * | 0.0% [0.0, 65.8] (0/2) * / 48.4% [32.0, 65.2] (15/31) |
| gemma-3-4b-it (4-bit) | 29.4% [13.3, 53.1] (5/17) * | 56.2% [33.2, 76.9] (9/16) * | 75.0% [46.8, 91.1] (9/12) * / 23.8% [10.6, 45.1] (5/21) * | n/a / 42.4% [27.2, 59.2] (14/33) | 20.0% [3.6, 62.5] (1/5) * / 46.4% [29.5, 64.2] (13/28) * | 0.0% [0.0, 65.8] (0/2) * / 45.2% [29.2, 62.2] (14/31) |

Passability items only. Errors on unflagged items cannot be put down to the flagged properties; errors on flagged items may be the model's or the item's. No human has answered these questions, so neither reading is established.

Both models were scored on the same passability items. Missed by both: 13 (9 flagged, 4 not flagged); missed only by gemma-3-4b-it (unquantized): 2; missed only by gemma-3-4b-it (4-bit): 1. an item both models miss and that carries a flag is a candidate ambiguous benchmark item; an item only one model misses is more likely a model error; neither label is established without human answers.

| Scope | Tasks | gemma-3-4b-it (unquantized) | gemma-3-4b-it (4-bit) | Difference (points) | 95% CI | Only A / only B correct | Permutation p | McNemar p |
|---|---:|---|---|---:|---|---|---:|---:|
| Passability | 33 | 54.5% [38.0, 70.2] (18/33) | 57.6% [40.8, 72.8] (19/33) | -3.0 | [-13.8, +6.5] | 1 / 2 | 1.000 | 1.000 |
| All clearance questions | 50 | 54.0% [40.4, 67.0] (27/50) | 46.0% [33.0, 59.6] (23/50) | +8.0 | [-3.9, +20.8] | 6 / 2 | 0.357 | 0.289 |

### Clearance bins and repeated gaps

| Model | Clearance-bin accuracy | Placed in a narrower bin | Placed in a wider bin | Same gap asked twice: pairs | ...answered differently |
|---|---|---:|---:|---:|---:|
| gemma-3-4b-it (unquantized) | 38.5% [17.7, 64.5] (5/13) * | 6 | 2 | 9 | 0 |
| gemma-3-4b-it (4-bit) | 15.4% [4.3, 42.2] (2/13) * | 9 | 2 | 9 | 0 |

### Gallery of misjudged clearances

27 panels in `geometric_gallery/`: every clearance item at least one model got wrong. The yellow line is the measured gap; the two objects are outlined. Three examples:

**task_02462** (passage_numeric; flags: none)

![task_02462](geometric_gallery/passage_numeric__task_02462.png)

**task_02466** (passage_numeric; flags: none)

![task_02466](geometric_gallery/passage_numeric__task_02466.png)

**task_02366** (gap_bin; flags: near_threshold, depth_aligned)

![task_02366](geometric_gallery/gap_bin__task_02366.png)

## 11. Failed calls and exclusions

- `gemma-3-4b-it (unquantized)`: 300 tasks sent, 300 scored, 0 failed ; 1 scored replies the parser could not read (counted as incorrect).
- `gemma-3-4b-it (4-bit)`: 300 tasks sent, 300 scored, 0 failed ; 0 scored replies the parser could not read (counted as incorrect).

Failed calls are listed in each results folder under `logs/api_failures.jsonl` and are never scored as wrong answers in the paired analysis; the strict row in section 4 shows the result if they are.

## 12. Limits

- One response per task per model: run-to-run variance is not measured, so a small difference may be noise within a model.
- 300 tasks: the paired interval is the honest statement of what this sample can and cannot distinguish.
- Providers differ in reasoning controls and image preprocessing; each ran at its documented medium or default setting, recorded in section 1.
- The recognition control is easy by construction; there is no human baseline; images are synthetic.
- Secondary and exploratory tables are many; only the primary comparison is a pre-specified test.
- Nothing here supports claims about cognition, general reasoning, other models or real footage.

## 13. Reproduction

```bash
visiprobe compare --config configs/v3.yaml --a experiments/phase4_open_weight/results --run-a gemma-3-4b-it-unquantized --label-a gemma-3-4b-it (unquantized) --b experiments/phase4_open_weight/results --run-b gemma-3-4b-it --label-b gemma-3-4b-it (4-bit) --out experiments/phase4_open_weight/gemma_quantization
```
