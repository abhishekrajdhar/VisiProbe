# Image ablation, follow-up run: higher resolution in configurations that fit

_Development tasks only (90 tasks, subset `dev_ablation_90_seed11`). Exploratory. Nothing here is a benchmark score: the crop uses the annotation to find the objects, and one condition adds a sentence to the prompt. One run per model. See `DESIGN.md`._

| Condition | What the model is shown |
|---|---|
| `full` | the image as in the frozen protocols, with the checkpoint's default preprocessing |
| `full_hires` | the same full image given more encoder pixels (pan-and-scan, or upsampling before the encoder) |
| `crop` | only the region holding the objects named in the question (oracle position from the annotation) |
| `full_plus_crop` | the full image followed by that region as a second image, with one added sentence in the prompt |
| `full_options_reversed` | the full image with the two options listed as no / yes instead of yes / no |

## What the tables show

**gemma-3-4b-it**

- Recognition under `full_hires`: 21 of 30 against 15 of 30 under `full`, +20.0 points [+3.2, +38.2]: higher than with the full image.
- Geometric under `full_hires`: 17 of 40 against 19 of 40 under `full`: no detectable change (-5.0 points [-13.2, +0.0]).
- Abstention, unobservable / answerable tasks: `full` 0 of 20 / 0 of 70; `full_hires` 0 of 20 / 0 of 70.
- `passage_numeric` (answerable tasks): one reply to every question under `full` (no), `full_hires` (no).
- `robot_passage` (answerable tasks): one reply to every question under `full` (yes), `full_hires` (yes).
- Option-order control, `passage_numeric`: of 15 tasks answered yes or no in both orders, the reply kept its position in 0 and kept its word in 15.
- Option-order control, `robot_passage`: of 14 tasks answered yes or no in both orders, the reply kept its position in 14 (the first-listed option) and kept its word in 0.

**qwen2.5-vl-7b-instruct**

- Recognition under `full_hires`: 28 of 30 against 25 of 30 under `full`: no detectable change (+10.0 points [-3.3, +25.9]).
- Geometric under `full_hires`: 13 of 40 against 16 of 40 under `full`: no detectable change (-7.5 points [-23.1, +5.9]).
- Abstention, unobservable / answerable tasks: `full` 11 of 20 / 11 of 70; `full_hires` 12 of 20 / 14 of 70.
- `full_hires` upsampling factor: 1.4 (tried in order: 1.4: completed), chosen by memory alone.
- Same configuration in two sessions (`full`): of 90 tasks answered in both, the reply text is identical in 90 and the scored answer is the same in 90.

These are statements about 90 development tasks under one prompt and one run per model. They are not benchmark scores, and with 12 to 40 tasks per cell only large effects are visible.

## What was completed

| Model | Condition | Requests | Answered | Failed | Why |
|---|---|---:|---:|---:|---|
| gemma-3-4b-it | `full` | 90 | 90 | 0 |  |
| gemma-3-4b-it | `full_hires` | 90 | 90 | 0 |  |
| gemma-3-4b-it | `full_options_reversed` | 29 | 29 | 0 |  |
| qwen2.5-vl-7b-instruct | `full` | 90 | 90 | 0 |  |
| qwen2.5-vl-7b-instruct | `full_hires` | 90 | 90 | 0 |  |

## gemma-3-4b-it

| Condition | Recognition | Geometric | Abstention (correct on unobservable) | Unreadable replies | Median s | Peak VRAM (MB) | Median input tokens | Encoder tensor |
|---|---|---|---|---:|---:|---:|---:|---|
| `full` | 50% (15/30) | 48% (19/40) | 0% (0/20) | 0 | 9.021 | 4772 | 617 | [1, 3, 896, 896] |
| `full_hires` | 70% (21/30) | 42% (17/40) | 0% (0/20) | 0 | 14.604 | 5041 | 1156 | [3, 3, 896, 896] |
| `full_options_reversed` | n/a | 50% (12/24) | 0% (0/5) | 0 | 9.072 | 4772 | 638 | [1, 3, 896, 896] |

Paired with `full` on the same tasks (difference in points, 95% interval from resampling scenes, exact McNemar p):

| Condition | Stratum | Tasks | Difference | 95% CI | Only this condition / only full | McNemar p | Reading |
|---|---|---:|---:|---|---|---:|---|
| `full_hires` | recognition | 30 | +20.0 | [+3.2, +38.2] | 7 / 1 | 0.070 | higher than full |
| `full_hires` | geometric | 40 | -5.0 | [-13.2, +0.0] | 0 / 2 | 0.500 | not distinguishable |
| `full_hires` | abstention | 20 | +0.0 | [+0.0, +0.0] | 0 / 0 | 1.000 | not distinguishable |
| `full_options_reversed` | geometric | 24 | +0.0 | [-35.0, +31.0] | 6 / 6 | 1.000 | not distinguishable |
| `full_options_reversed` | abstention | 5 | +0.0 | [+0.0, +0.0] | 0 / 0 | 1.000 | not distinguishable |

Abstention (how often the model abstained, whether or not it should have):

| Condition | Abstained on unobservable tasks | Abstained on answerable tasks |
|---|---|---|
| `full` | 0 of 20 | 0 of 70 |
| `full_hires` | 0 of 20 | 0 of 70 |
| `full_options_reversed` | 0 of 5 | 0 of 24 |

Yes/no question types (answerable tasks; references are balanced in this subset, so one reply throughout scores 0.50):

| Condition | Question type | Replies | One reply throughout | Balanced accuracy |
|---|---|---|---|---:|
| `full` | passage_numeric | no 12 | yes | 0.50 |
| `full` | robot_passage | yes 12 | yes | 0.50 |
| `full_hires` | passage_numeric | no 12 | yes | 0.50 |
| `full_hires` | robot_passage | yes 12 | yes | 0.50 |
| `full_options_reversed` | passage_numeric | no 12 | yes | 0.50 |
| `full_options_reversed` | robot_passage | no 12 | yes | 0.50 |

**Option-order control.** The same image and question, asked once with the options listed `yes / no` and once `no / yes`. If a reply follows the word it is the same word in both orders; if it follows the position it is the other word.

| Question type | Tasks (answerable) | Answered yes or no in both orders | Same word in both orders | Same position in both orders | Replies, yes-first order -> no-first order |
|---|---|---:|---:|---:|---|
| passage_numeric | 15 (12) | 15 | 15 | 0 | no -> no: 15 |
| robot_passage | 14 (12) | 14 | 0 | 14 | yes -> no: 14 |

## qwen2.5-vl-7b-instruct

| Condition | Recognition | Geometric | Abstention (correct on unobservable) | Unreadable replies | Median s | Peak VRAM (MB) | Median input tokens | Encoder tensor |
|---|---|---|---|---:|---:|---:|---:|---|
| `full` | 83% (25/30) | 40% (16/40) | 55% (11/20) | 0 | 16.824 | 7511 | 1236 | [3536, 1176] |
| `full_hires` | 93% (28/30) | 32% (13/40) | 60% (12/20) | 0 | 26.499 | 12481 | 2080 | [6912, 1176] |

Paired with `full` on the same tasks (difference in points, 95% interval from resampling scenes, exact McNemar p):

| Condition | Stratum | Tasks | Difference | 95% CI | Only this condition / only full | McNemar p | Reading |
|---|---|---:|---:|---|---|---:|---|
| `full_hires` | recognition | 30 | +10.0 | [-3.3, +25.9] | 4 / 1 | 0.375 | not distinguishable |
| `full_hires` | geometric | 40 | -7.5 | [-23.1, +5.9] | 2 / 5 | 0.453 | not distinguishable |
| `full_hires` | abstention | 20 | +5.0 | [-11.1, +21.7] | 2 / 1 | 1.000 | not distinguishable |

Abstention (how often the model abstained, whether or not it should have):

| Condition | Abstained on unobservable tasks | Abstained on answerable tasks |
|---|---|---|
| `full` | 11 of 20 | 11 of 70 |
| `full_hires` | 12 of 20 | 14 of 70 |

Yes/no question types (answerable tasks; references are balanced in this subset, so one reply throughout scores 0.50):

| Condition | Question type | Replies | One reply throughout | Balanced accuracy |
|---|---|---|---|---:|
| `full` | passage_numeric | no 1, yes 11 | no | 0.42 |
| `full` | robot_passage | abstain 4, no 8 | no | 0.25 |
| `full_hires` | passage_numeric | no 1, yes 11 | no | 0.42 |
| `full_hires` | robot_passage | abstain 6, no 6 | no | 0.17 |

**The same configuration in two sessions.** `full` was also run in an earlier session (`experiments/phase5_validation/ablation/results`). Of 90 tasks answered in both: identical reply text in 90, the same scored answer in 90, the same correctness in 90.

**Upsampling factor for `full_hires`.** Listed: [1.4, 1.25]. 1.4: completed. Used: 1.4. Rule: the first listed factor whose request completed on the first task; memory only, the reply was not read.

_A condition is called different from `full` only if the scene-bootstrap interval of the paired difference excludes zero; with a few dozen tasks per stratum only large effects can be detected, and the many comparisons are not adjusted for._
