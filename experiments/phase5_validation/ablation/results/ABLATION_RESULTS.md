# Image-resolution and crop ablation: results

_Development tasks only (90 tasks, subset `dev_ablation_90_seed11`). Exploratory. Nothing here is a benchmark score: the crop uses the annotation to find the objects, and one condition adds a sentence to the prompt. One run per model. See `DESIGN.md`._

| Condition | What the model is shown |
|---|---|
| `full` | the image as in the frozen protocols, with the checkpoint's default preprocessing |
| `full_hires` | the same full image given more encoder pixels (pan-and-scan, or upsampling before the encoder) |
| `crop` | only the region holding the objects named in the question (oracle position from the annotation) |
| `full_plus_crop` | the full image followed by that region as a second image, with one added sentence in the prompt |
| `full_options_reversed` | the full image with the two options listed as no / yes instead of yes / no |

## What the tables show

**gemma-3-4b-it-unquantized**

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

**qwen2.5-vl-7b-instruct**

- `full_hires` was not evaluated: all 90 requests failed (90 x CUDA out of memory during generation). It has no result.
- Recognition under `crop`: 23 of 30 against 25 of 30 under `full`: no detectable change (-6.7 points [-18.8, +6.5]).
- Recognition under `full_plus_crop`: 28 of 30 against 25 of 30 under `full`: no detectable change (+10.0 points [+0.0, +21.2]).
- Geometric under `crop`: 10 of 40 against 16 of 40 under `full`: no detectable change (-15.0 points [-32.4, +0.0]).
- Geometric under `full_plus_crop`: 19 of 40 against 16 of 40 under `full`: no detectable change (+7.5 points [+0.0, +15.0]).
- Abstention, unobservable / answerable tasks: `full` 11 of 20 / 11 of 70; `crop` 17 of 20 / 20 of 70; `full_plus_crop` 6 of 20 / 1 of 70.
- Option-order control, `passage_numeric`: of 12 tasks answered yes or no in both orders, the reply kept its position in 1 (the second-listed option) and kept its word in 11.
- Option-order control, `robot_passage`: of 8 tasks answered yes or no in both orders, the reply kept its position in 8 (the second-listed option) and kept its word in 0.

These are statements about 90 development tasks under one prompt and one run per model. They are not benchmark scores, and with 12 to 40 tasks per cell only large effects are visible.

## What was completed

| Model | Condition | Requests | Answered | Failed | Why |
|---|---|---:|---:|---:|---|
| gemma-3-4b-it-unquantized | `full` | 90 | 90 | 0 |  |
| gemma-3-4b-it-unquantized | `full_hires` | 90 | 0 | 90 | 90 x CUDA out of memory during generation (input of 1,112 to 1,177 tokens) |
| gemma-3-4b-it-unquantized | `crop` | 90 | 90 | 0 |  |
| gemma-3-4b-it-unquantized | `full_plus_crop` | 90 | 90 | 0 |  |
| gemma-3-4b-it-unquantized | `full_options_reversed` | 29 | 29 | 0 |  |
| qwen2.5-vl-7b-instruct | `full` | 90 | 90 | 0 |  |
| qwen2.5-vl-7b-instruct | `full_hires` | 90 | 0 | 90 | 90 x CUDA out of memory during generation (input of 2,298 to 2,363 tokens) |
| qwen2.5-vl-7b-instruct | `crop` | 90 | 90 | 0 |  |
| qwen2.5-vl-7b-instruct | `full_plus_crop` | 90 | 90 | 0 |  |
| qwen2.5-vl-7b-instruct | `full_options_reversed` | 29 | 29 | 0 |  |

**Not evaluated:** `full_hires` for gemma-3-4b-it-unquantized; `full_hires` for qwen2.5-vl-7b-instruct. Every request of these conditions failed, so they have no accuracy and appear in no comparison below. A failed request is not a wrong answer and is not presented as one.
- gemma-3-4b-it-unquantized: the larger input was built (about 1,156 input tokens against 617 for `full`), and generation then ran out of GPU memory. The condition is not supported by this configuration on a 16 GB T4.
- qwen2.5-vl-7b-instruct: the larger input was built (about 2,341 input tokens against 1,236 for `full`), and generation then ran out of GPU memory. The condition is not supported by this configuration on a 16 GB T4.

## gemma-3-4b-it-unquantized

| Condition | Recognition | Geometric | Abstention (correct on unobservable) | Unreadable replies | Median s | Peak VRAM (MB) | Median input tokens | Encoder tensor |
|---|---|---|---|---:|---:|---:|---:|---|
| `full` | 60% (18/30) | 40% (16/40) | 0% (0/20) | 0 | 9.106 | 10646 | 617 | [1, 3, 896, 896] |
| `crop` | 93% (28/30) | 42% (17/40) | 0% (0/20) | 0 | 9.039 | 10646 | 617 | [1, 3, 896, 896] |
| `full_plus_crop` | 93% (28/30) | 38% (15/40) | 0% (0/20) | 0 | 12.902 | 13080 | 903 | [2, 3, 896, 896] |
| `full_options_reversed` | n/a | 50% (12/24) | 0% (0/5) | 0 | 9.296 | 10646 | 638 | [1, 3, 896, 896] |

Paired with `full` on the same tasks (difference in points, 95% interval from resampling scenes, exact McNemar p):

| Condition | Stratum | Tasks | Difference | 95% CI | Only this condition / only full | McNemar p | Reading |
|---|---|---:|---:|---|---|---:|---|
| `crop` | recognition | 30 | +33.3 | [+6.7, +59.4] | 12 / 2 | 0.013 | higher than full |
| `crop` | geometric | 40 | +2.5 | [-5.4, +11.4] | 2 / 1 | 1.000 | not distinguishable |
| `crop` | abstention | 20 | +0.0 | [+0.0, +0.0] | 0 / 0 | 1.000 | not distinguishable |
| `full_plus_crop` | recognition | 30 | +33.3 | [+8.3, +57.5] | 10 / 0 | 0.002 | higher than full |
| `full_plus_crop` | geometric | 40 | -2.5 | [-13.2, +8.5] | 2 / 3 | 1.000 | not distinguishable |
| `full_plus_crop` | abstention | 20 | +0.0 | [+0.0, +0.0] | 0 / 0 | 1.000 | not distinguishable |
| `full_options_reversed` | geometric | 24 | +4.2 | [-36.4, +40.0] | 8 / 7 | 1.000 | not distinguishable |
| `full_options_reversed` | abstention | 5 | +0.0 | [+0.0, +0.0] | 0 / 0 | 1.000 | not distinguishable |

Abstention (how often the model abstained, whether or not it should have):

| Condition | Abstained on unobservable tasks | Abstained on answerable tasks |
|---|---|---|
| `full` | 0 of 20 | 0 of 70 |
| `crop` | 0 of 20 | 0 of 70 |
| `full_plus_crop` | 0 of 20 | 0 of 70 |
| `full_options_reversed` | 0 of 5 | 0 of 24 |

Yes/no question types (answerable tasks; references are balanced in this subset, so one reply throughout scores 0.50):

| Condition | Question type | Replies | One reply throughout | Balanced accuracy |
|---|---|---|---|---:|
| `full` | passage_numeric | no 9, yes 3 | no | 0.42 |
| `full` | robot_passage | yes 12 | yes | 0.50 |
| `crop` | passage_numeric | no 10, yes 2 | no | 0.50 |
| `crop` | robot_passage | yes 12 | yes | 0.50 |
| `full_plus_crop` | passage_numeric | no 12 | yes | 0.50 |
| `full_plus_crop` | robot_passage | yes 12 | yes | 0.50 |
| `full_options_reversed` | passage_numeric | no 12 | yes | 0.50 |
| `full_options_reversed` | robot_passage | no 12 | yes | 0.50 |

**Option-order control.** The same image and question, asked once with the options listed `yes / no` and once `no / yes`. If a reply follows the word it is the same word in both orders; if it follows the position it is the other word.

| Question type | Tasks (answerable) | Answered yes or no in both orders | Same word in both orders | Same position in both orders | Replies, yes-first order -> no-first order |
|---|---|---:|---:|---:|---|
| passage_numeric | 15 (12) | 15 | 12 | 3 | no -> no: 12, yes -> no: 3 |
| robot_passage | 14 (12) | 14 | 0 | 14 | yes -> no: 14 |

## qwen2.5-vl-7b-instruct

| Condition | Recognition | Geometric | Abstention (correct on unobservable) | Unreadable replies | Median s | Peak VRAM (MB) | Median input tokens | Encoder tensor |
|---|---|---|---|---:|---:|---:|---:|---|
| `full` | 83% (25/30) | 40% (16/40) | 55% (11/20) | 0 | 15.902 | 7511 | 1236 | [3536, 1176] |
| `crop` | 77% (23/30) | 25% (10/40) | 85% (17/20) | 0 | 8.16 | 6518 | 439 | [100, 1176], [120, 1176], [140, 1176] and 46 more |
| `full_plus_crop` | 93% (28/30) | 48% (19/40) | 30% (6/20) | 0 | 17.226 | 7553 | 1352 | [3636, 1176], [3656, 1176], [3676, 1176] and 46 more |
| `full_options_reversed` | n/a | 46% (11/24) | 80% (4/5) | 0 | 16.518 | 7508 | 1258 | [3536, 1176] |

Paired with `full` on the same tasks (difference in points, 95% interval from resampling scenes, exact McNemar p):

| Condition | Stratum | Tasks | Difference | 95% CI | Only this condition / only full | McNemar p | Reading |
|---|---|---:|---:|---|---|---:|---|
| `crop` | recognition | 30 | -6.7 | [-18.8, +6.5] | 1 / 3 | 0.625 | not distinguishable |
| `crop` | geometric | 40 | -15.0 | [-32.4, +0.0] | 4 / 10 | 0.180 | not distinguishable |
| `crop` | abstention | 20 | +30.0 | [+5.9, +52.4] | 7 / 1 | 0.070 | higher than full |
| `full_plus_crop` | recognition | 30 | +10.0 | [+0.0, +21.2] | 3 / 0 | 0.250 | not distinguishable |
| `full_plus_crop` | geometric | 40 | +7.5 | [+0.0, +15.0] | 3 / 0 | 0.250 | not distinguishable |
| `full_plus_crop` | abstention | 20 | -25.0 | [-44.4, -6.2] | 0 / 5 | 0.062 | lower than full |
| `full_options_reversed` | geometric | 24 | +12.5 | [-12.5, +41.7] | 6 / 3 | 0.508 | not distinguishable |
| `full_options_reversed` | abstention | 5 | -20.0 | [-60.0, +0.0] | 0 / 1 | 1.000 | not distinguishable |

Abstention (how often the model abstained, whether or not it should have):

| Condition | Abstained on unobservable tasks | Abstained on answerable tasks |
|---|---|---|
| `full` | 11 of 20 | 11 of 70 |
| `crop` | 17 of 20 | 20 of 70 |
| `full_plus_crop` | 6 of 20 | 1 of 70 |
| `full_options_reversed` | 4 of 5 | 0 of 24 |

Yes/no question types (answerable tasks; references are balanced in this subset, so one reply throughout scores 0.50):

| Condition | Question type | Replies | One reply throughout | Balanced accuracy |
|---|---|---|---|---:|
| `full` | passage_numeric | no 1, yes 11 | no | 0.42 |
| `full` | robot_passage | abstain 4, no 8 | no | 0.25 |
| `crop` | passage_numeric | no 6, yes 6 | no | 0.33 |
| `crop` | robot_passage | abstain 9, no 3 | no | 0.17 |
| `full_plus_crop` | passage_numeric | no 1, yes 11 | no | 0.42 |
| `full_plus_crop` | robot_passage | abstain 1, no 11 | no | 0.42 |
| `full_options_reversed` | passage_numeric | yes 12 | yes | 0.50 |
| `full_options_reversed` | robot_passage | no 1, yes 11 | no | 0.42 |

**Option-order control.** The same image and question, asked once with the options listed `yes / no` and once `no / yes`. If a reply follows the word it is the same word in both orders; if it follows the position it is the other word.

| Question type | Tasks (answerable) | Answered yes or no in both orders | Same word in both orders | Same position in both orders | Replies, yes-first order -> no-first order |
|---|---|---:|---:|---:|---|
| passage_numeric | 15 (12) | 12 | 11 | 1 | abstain -> abstain: 3, no -> yes: 1, yes -> yes: 11 |
| robot_passage | 14 (12) | 8 | 0 | 8 | abstain -> abstain: 1, abstain -> no: 1, abstain -> yes: 4, no -> yes: 8 |

_A condition is called different from `full` only if the scene-bootstrap interval of the paired difference excludes zero; with a few dozen tasks per stratum only large effects can be detected, and the many comparisons are not adjusted for._
