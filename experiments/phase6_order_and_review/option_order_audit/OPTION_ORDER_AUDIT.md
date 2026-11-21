# Option-order audit (Phase 6, deliverable 1)

_Reads stored files only; no model was asked anything. Independent of the pipeline: the generator's source is read as text, replies are re-scored with the scorer of `scripts/independent_audit.py`. Every number below is computed by `scripts/option_order_audit.py` from `option_order_audit.json`._

## Summary

- **Yes / no questions: the order is fixed.** All 1,307 yes/no tasks list `yes` first (1,307 of 1,307). Position and answer word cannot be told apart in any v3 result.
- **Ordered scales are fixed too** (count_occluded, gap_bin, hidden_fraction, stack_count): the options follow the scale, so position equals the answer's place on the scale.
- **Every other multiple-choice template draws a random order** (11 templates). For these the reference's position is checked below against a uniform distribution.
- Over all 3,666 answerable tasks the reference is option 1 in 1,328 (36.2%), against 35.6% expected from the number of options alone.
- Generator source agrees with the order rules listed here: True. Templates in the data with no rule: none.

## 1. How each template orders its options

| Template | Order rule | Where | How | Distinct option lists (all tasks) |
|---|---|---|---|---:|
| depth_vs_occlusion | fixed: yes, then no | `b_depth_vs_occlusion` | [YES, NO] | 1 |
| in_contact | fixed: yes, then no | `b_in_contact` | [YES, NO] | 1 |
| left_of | fixed: yes, then no | `b_left_of` | [YES, NO] | 1 |
| on_floor | fixed: yes, then no | `b_on_floor` | [YES, NO] | 1 |
| passage_numeric | fixed: yes, then no | `b_passage_numeric` | [YES, NO] | 1 |
| robot_passage | fixed: yes, then no | `b_robot_passage` | [YES, NO] | 1 |
| count_occluded | fixed: an ordered scale | `b_count_occluded` | 0 to k ascending, k = number of objects listed | 2 |
| gap_bin | fixed: an ordered scale | `b_gap_bin` | GAP_BINS, ascending width | 1 |
| hidden_fraction | fixed: an ordered scale | `b_hidden_fraction` | FRACTION_BINS, ascending hidden fraction | 1 |
| stack_count | fixed: an ordered scale | `b_stack_count` | STACK_OPTIONS: 0, 1, 2 or more | 1 |
| closest_to_robot | random: shuffled by the generator | `_propose_closest` | rng.choice without replacement (sample order) | 89 |
| nearest_to_entrance | random: shuffled by the generator | `_propose_closest` | rng.choice without replacement (sample order) | 40 |
| object_color | random: shuffled by the generator | `p_object_color` | rng.permutation | 33 |
| object_type | random: shuffled by the generator | `p_object_type` | rng.permutation | 39 |
| occluder_identity | random: shuffled by the generator | `p_occluder_identity` | rng.permutation | 145 |
| supports_which | random: shuffled by the generator | `p_supports_which` | rng.permutation of objects, a phantom tag and "the floor" | 44 |
| what_rests_on | random: shuffled by the generator | `p_what_rests_on` | rng.permutation of objects; "nothing" inserted at a random slot | 44 |
| which_is_behind | random: shuffled by the generator | `p_which_is_behind` | rng.permutation | 180 |
| which_partially_hidden | random: shuffled by the generator | `p_which_partially_hidden` | rng.permutation | 169 |
| farther_from_camera | random: in the order the question names the options | `b_farther` | the two tags in the order the question names them; the pair is drawn in random order | 203 |
| wider_gap | random: in the order the question names the options | `b_wider_gap` | the two routes in the order the question describes them; the pair is drawn in random order | 45 |

A fixed rule is visible in the data as one option list (two for `count_occluded`, whose list grows with the number of objects named). A random rule shows as many lists.

## 2. Where the reference sits, by split

### Development split (821 tasks)

| Template | Order rule | Answerable | Reference position counts (1, 2, ...) | Option 1 | Chance | Best single position | Uniform test (random orders) |
|---|---|---:|---|---:|---:|---:|---|
| closest_to_robot | random: shuffled by the generator | 56 | 10, 14, 23, 9 | 18% | 27% | 41% | 15 groups: chi2 = 3.93, df 3, p = 0.269, Holm 1.000 |
| count_occluded | fixed: an ordered scale | 42 | 15, 12, 7, 4, 4 | 36% | 20% | 36% |  |
| depth_vs_occlusion | fixed: yes, then no | 41 | 18, 23 | 44% | 50% | 56% |  |
| farther_from_camera | random: in the order the question names the options | 41 | 21, 20 | 51% | 50% | 51% | 41 groups: chi2 = 0.02, df 1, p = 0.876, Holm 1.000 |
| gap_bin | fixed: an ordered scale | 60 | 13, 21, 12, 14 | 22% | 25% | 35% |  |
| hidden_fraction | fixed: an ordered scale | 37 | 15, 15, 7 | 41% | 33% | 41% |  |
| left_of | fixed: yes, then no | 45 | 24, 21 | 53% | 50% | 53% |  |
| nearest_to_entrance | random: shuffled by the generator | 13 | 2, 4, 3, 4 | 15% | 25% | 31% | 7 groups: chi2 = 0.43, df 3, p = 0.934, Holm 1.000 |
| object_color | random: shuffled by the generator | 19 | 3, 0, 8, 8 | 16% | 25% | 42% | 6 groups: chi2 = 3.33, df 3, p = 0.343, Holm 1.000 |
| object_type | random: shuffled by the generator | 30 | 5, 4, 12, 9 | 17% | 25% | 40% | 9 groups: chi2 = 2.11, df 3, p = 0.550, Holm 1.000 |
| occluder_identity | random: shuffled by the generator | 31 | 8, 10, 6, 7 | 26% | 25% | 32% | 31 groups: chi2 = 1.13, df 3, p = 0.770, Holm 1.000 |
| passage_numeric | fixed: yes, then no | 51 | 28, 23 | 55% | 50% | 55% |  |
| robot_passage | fixed: yes, then no | 39 | 27, 12 | 69% | 50% | 69% |  |
| supports_which | random: shuffled by the generator | 45 | 1, 7, 9, 11, 17 | 2% | 20% | 38% | 14 groups: chi2 = 3.14, df 4, p = 0.534, Holm 1.000 |
| what_rests_on | random: shuffled by the generator | 113 | 28, 8, 43, 34 | 25% | 25% | 38% | 30 groups: chi2 = 7.07, df 3, p = 0.070, Holm 0.698 |
| which_is_behind | random: shuffled by the generator | 30 | 4, 4, 13, 9 | 13% | 25% | 43% | 30 groups: chi2 = 7.60, df 3, p = 0.055, Holm 0.605 |
| which_partially_hidden | random: shuffled by the generator | 29 | 8, 10, 4, 7 | 28% | 25% | 34% | 29 groups: chi2 = 2.59, df 3, p = 0.460, Holm 1.000 |
| wider_gap | random: in the order the question names the options | 22 | 15, 7 | 68% | 50% | 68% | 10 groups: chi2 = 1.60, df 1, p = 0.206, Holm 1.000 |

### Test split (3,244 tasks)

| Template | Order rule | Answerable | Reference position counts (1, 2, ...) | Option 1 | Chance | Best single position | Uniform test (random orders) |
|---|---|---:|---|---:|---:|---:|---|
| closest_to_robot | random: shuffled by the generator | 188 | 47, 63, 42, 36 | 25% | 26% | 34% | 63 groups: chi2 = 7.29, df 3, p = 0.063, Holm 0.633 |
| count_occluded | fixed: an ordered scale | 169 | 48, 51, 30, 22, 18 | 28% | 20% | 30% |  |
| depth_vs_occlusion | fixed: yes, then no | 161 | 63, 98 | 39% | 50% | 61% |  |
| farther_from_camera | random: in the order the question names the options | 162 | 77, 85 | 48% | 50% | 52% | 162 groups: chi2 = 0.40, df 1, p = 0.530, Holm 1.000 |
| gap_bin | fixed: an ordered scale | 210 | 29, 53, 49, 79 | 14% | 25% | 38% |  |
| hidden_fraction | fixed: an ordered scale | 120 | 53, 53, 14 | 44% | 33% | 44% |  |
| in_contact | fixed: yes, then no | 182 | 100, 82 | 55% | 50% | 55% |  |
| left_of | fixed: yes, then no | 180 | 89, 91 | 49% | 50% | 51% |  |
| nearest_to_entrance | random: shuffled by the generator | 54 | 16, 12, 13, 13 | 30% | 26% | 30% | 25 groups: chi2 = 0.76, df 3, p = 0.859, Holm 1.000 |
| object_color | random: shuffled by the generator | 99 | 22, 18, 31, 28 | 22% | 25% | 31% | 30 groups: chi2 = 1.73, df 3, p = 0.630, Holm 1.000 |
| object_type | random: shuffled by the generator | 104 | 35, 11, 31, 27 | 34% | 25% | 34% | 29 groups: chi2 = 3.69, df 3, p = 0.297, Holm 1.000 |
| occluder_identity | random: shuffled by the generator | 114 | 14, 30, 37, 33 | 12% | 25% | 32% | 113 groups: chi2 = 11.85, df 3, p = 0.008, Holm 0.087 |
| on_floor | fixed: yes, then no | 182 | 109, 73 | 60% | 50% | 60% |  |
| passage_numeric | fixed: yes, then no | 204 | 111, 93 | 54% | 50% | 54% |  |
| robot_passage | fixed: yes, then no | 131 | 75, 56 | 57% | 50% | 57% |  |
| stack_count | fixed: an ordered scale | 163 | 69, 67, 27 | 42% | 33% | 42% |  |
| supports_which | random: shuffled by the generator | 97 | 28, 21, 11, 11, 26 | 29% | 20% | 29% | 30 groups: chi2 = 4.00, df 4, p = 0.406, Holm 1.000 |
| what_rests_on | random: shuffled by the generator | 47 | 3, 14, 10, 20 | 6% | 25% | 43% | 14 groups: chi2 = 3.14, df 3, p = 0.370, Holm 1.000 |
| which_is_behind | random: shuffled by the generator | 150 | 36, 45, 42, 27 | 24% | 25% | 30% | 149 groups: chi2 = 4.69, df 3, p = 0.196, Holm 1.000 |
| which_partially_hidden | random: shuffled by the generator | 140 | 31, 41, 40, 28 | 22% | 25% | 29% | 134 groups: chi2 = 3.67, df 3, p = 0.299, Holm 1.000 |
| wider_gap | random: in the order the question names the options | 65 | 28, 37 | 43% | 50% | 57% | 34 groups: chi2 = 0.12, df 1, p = 0.732, Holm 1.000 |

### Held-out subset (300) (300 tasks)

| Template | Order rule | Answerable | Reference position counts (1, 2, ...) | Option 1 | Chance | Best single position | Uniform test (random orders) |
|---|---|---:|---|---:|---:|---:|---|
| closest_to_robot | random: shuffled by the generator | 20 | 4, 7, 6, 3 | 20% | 25% | 35% | 13 groups: chi2 = 0.85, df 3, p = 0.838, Holm 1.000 |
| count_occluded | fixed: an ordered scale | 11 | 7, 1, 0, 1, 2 | 64% | 20% | 64% |  |
| depth_vs_occlusion | fixed: yes, then no | 12 | 0, 12 | 0% | 50% | 100% |  |
| farther_from_camera | random: in the order the question names the options | 10 | 5, 5 | 50% | 50% | 50% | 10 groups: chi2 = 0.00, df 1, p = 1.000, Holm 1.000 |
| gap_bin | fixed: an ordered scale | 13 | 2, 5, 2, 4 | 15% | 25% | 38% |  |
| hidden_fraction | fixed: an ordered scale | 11 | 8, 3, 0 | 73% | 33% | 73% |  |
| in_contact | fixed: yes, then no | 13 | 8, 5 | 62% | 50% | 62% |  |
| left_of | fixed: yes, then no | 14 | 7, 7 | 50% | 50% | 50% |  |
| nearest_to_entrance | random: shuffled by the generator | 6 | 3, 3, 0, 0 | 50% | 26% | 50% | 3 groups: chi2 = 3.67, df 3, p = 0.300, Holm 1.000 |
| object_color | random: shuffled by the generator | 21 | 5, 4, 6, 6 | 24% | 25% | 29% | 21 groups: chi2 = 0.52, df 3, p = 0.914, Holm 1.000 |
| object_type | random: shuffled by the generator | 19 | 8, 1, 4, 6 | 42% | 25% | 42% | 19 groups: chi2 = 5.63, df 3, p = 0.131, Holm 1.000 |
| occluder_identity | random: shuffled by the generator | 6 | 0, 2, 4, 0 | 0% | 25% | 67% | 6 groups: chi2 = 7.33, df 3, p = 0.062, Holm 0.682 |
| on_floor | fixed: yes, then no | 14 | 9, 5 | 64% | 50% | 64% |  |
| passage_numeric | fixed: yes, then no | 11 | 9, 2 | 82% | 50% | 82% |  |
| robot_passage | fixed: yes, then no | 22 | 17, 5 | 77% | 50% | 77% |  |
| stack_count | fixed: an ordered scale | 15 | 12, 1, 2 | 80% | 33% | 80% |  |
| supports_which | random: shuffled by the generator | 6 | 2, 3, 0, 1, 0 | 33% | 20% | 50% | 5 groups: chi2 = 4.00, df 4, p = 0.406, Holm 1.000 |
| what_rests_on | random: shuffled by the generator | 2 | 0, 1, 0, 1 | 0% | 25% | 50% | 2 groups: chi2 = 2.00, df 3, p = 0.572, Holm 1.000 |
| which_is_behind | random: shuffled by the generator | 5 | 1, 1, 1, 2 | 20% | 25% | 40% | 5 groups: chi2 = 0.60, df 3, p = 0.896, Holm 1.000 |
| which_partially_hidden | random: shuffled by the generator | 5 | 3, 0, 0, 2 | 60% | 27% | 60% | 4 groups: chi2 = 4.00, df 3, p = 0.261, Holm 1.000 |
| wider_gap | random: in the order the question names the options | 4 | 1, 3 | 25% | 50% | 75% | 3 groups: chi2 = 0.33, df 1, p = 0.564, Holm 1.000 |

### Development ablation subset (90) (90 tasks)

| Template | Order rule | Answerable | Reference position counts (1, 2, ...) | Option 1 | Chance | Best single position | Uniform test (random orders) |
|---|---|---:|---|---:|---:|---:|---|
| closest_to_robot | random: shuffled by the generator | 0 | | | | | |
| gap_bin | fixed: an ordered scale | 12 | 3, 3, 3, 3 | 25% | 25% | 25% |  |
| nearest_to_entrance | random: shuffled by the generator | 0 | | | | | |
| object_color | random: shuffled by the generator | 15 | 2, 0, 6, 7 | 13% | 25% | 47% | 6 groups: chi2 = 3.33, df 3, p = 0.343, Holm 0.952 |
| object_type | random: shuffled by the generator | 15 | 2, 1, 8, 4 | 13% | 25% | 53% | 9 groups: chi2 = 2.11, df 3, p = 0.550, Holm 0.952 |
| passage_numeric | fixed: yes, then no | 12 | 6, 6 | 50% | 50% | 50% |  |
| robot_passage | fixed: yes, then no | 12 | 6, 6 | 50% | 50% | 50% |  |
| wider_gap | random: in the order the question names the options | 4 | 3, 1 | 75% | 50% | 75% | 4 groups: chi2 = 1.00, df 1, p = 0.317, Holm 0.952 |

The uniform test counts one question group, not one task: the generator draws an order once per group and reuses it in every view of the scene (1 to 5 tasks), so tasks of one group share their reference position. Holm's adjustment runs over the random-order templates of the table. Position counts in the table are per task.

For fixed yes/no templates the position counts are the yes / no counts. The development and held-out tables show how far a subset departs from the template's balance; section 6 of the statistical report covers what that does to scores.

## 3. Is the reference predictable from position?

A position learned on the development split (the most frequent reference position per template) and applied to every answerable task of the test split:

| Template | Order rule | Position learned on dev | Test accuracy | Chance | Gain over chance (points) |
|---|---|---:|---|---:|---:|
| closest_to_robot | random: shuffled by the generator | 3 | 42 of 188 (22%) | 26% | -3.5 |
| count_occluded | fixed: an ordered scale | 1 | 48 of 169 (28%) | 20% | +8.2 |
| depth_vs_occlusion | fixed: yes, then no | 2 | 98 of 161 (61%) | 50% | +10.9 |
| farther_from_camera | random: in the order the question names the options | 1 | 77 of 162 (48%) | 50% | -2.5 |
| gap_bin | fixed: an ordered scale | 2 | 53 of 210 (25%) | 25% | +0.2 |
| hidden_fraction | fixed: an ordered scale | 1 | 53 of 120 (44%) | 33% | +10.8 |
| left_of | fixed: yes, then no | 1 | 89 of 180 (49%) | 50% | -0.6 |
| nearest_to_entrance | random: shuffled by the generator | 2 | 12 of 54 (22%) | 26% | -3.7 |
| object_color | random: shuffled by the generator | 3 | 31 of 99 (31%) | 25% | +6.3 |
| object_type | random: shuffled by the generator | 3 | 31 of 104 (30%) | 25% | +4.8 |
| occluder_identity | random: shuffled by the generator | 2 | 30 of 114 (26%) | 25% | +1.2 |
| passage_numeric | fixed: yes, then no | 1 | 111 of 204 (54%) | 50% | +4.4 |
| robot_passage | fixed: yes, then no | 1 | 75 of 131 (57%) | 50% | +7.3 |
| supports_which | random: shuffled by the generator | 5 | 26 of 97 (27%) | 20% | +6.8 |
| what_rests_on | random: shuffled by the generator | 3 | 10 of 47 (21%) | 25% | -3.7 |
| which_is_behind | random: shuffled by the generator | 3 | 42 of 150 (28%) | 25% | +2.9 |
| which_partially_hidden | random: shuffled by the generator | 2 | 41 of 140 (29%) | 25% | +3.9 |
| wider_gap | random: in the order the question names the options | 1 | 28 of 65 (43%) | 50% | -6.9 |

Two lexical heuristics on random-order templates (all tasks): the reference is the alphabetically first option, or the shortest.

| Template | Alphabetically first | Shortest | Chance |
|---|---|---|---:|
| closest_to_robot | 67 of 244 (27%) | 57 of 244 (23%) | 26% |
| farther_from_camera | 98 of 203 (48%) | 98 of 203 (48%) | 50% |
| nearest_to_entrance | 16 of 67 (24%) | 18 of 67 (27%) | 26% |
| object_color | 36 of 118 (31%) | 34 of 118 (29%) | 25% |
| object_type | 67 of 134 (50%) | 47 of 134 (35%) | 25% |
| occluder_identity | 25 of 145 (17%) | 22 of 145 (15%) | 25% |
| supports_which | 25 of 142 (18%) | 25 of 142 (18%) | 20% |
| what_rests_on | 48 of 160 (30%) | 31 of 160 (19%) | 25% |
| which_is_behind | 49 of 180 (27%) | 40 of 180 (22%) | 25% |
| which_partially_hidden | 50 of 169 (30%) | 39 of 169 (23%) | 25% |
| wider_gap | 27 of 87 (31%) | 43 of 87 (49%) | 50% |

The dataset's own language-prior audit (built with v3; `dataset_v3/validation_report.json`) already tried the better of "most frequent answer" and "most frequent position", learned on half of the scenes and tested on the other half:

| Template | Held-out prior accuracy | Strategy | Chance | Gain | Flagged |
|---|---:|---|---:|---:|---|
| closest_to_robot | 27% | answer | 26% | +0.8 | False |
| count_occluded | 26% | answer | 20% | +5.9 | False |
| depth_vs_occlusion | 59% | answer | 50% | +8.8 | False |
| farther_from_camera | 50% | position | 50% | +0.0 | False |
| gap_bin | 30% | answer | 25% | +5.0 | False |
| hidden_fraction | 40% | answer | 33% | +6.7 | False |
| in_contact | 50% | answer | 50% | +0.0 | False |
| left_of | 50% | position | 50% | +0.0 | False |
| nearest_to_entrance | 26% | answer | 26% | +0.0 | False |
| object_color | 34% | answer | 25% | +8.8 | False |
| object_type | 30% | answer | 25% | +5.3 | False |
| occluder_identity | 25% | answer | 25% | +0.2 | False |
| on_floor | 56% | answer | 50% | +6.5 | False |
| passage_numeric | 50% | position | 50% | +0.0 | False |
| robot_passage | 56% | answer | 50% | +6.1 | False |
| stack_count | 36% | answer | 33% | +2.6 | False |
| supports_which | 23% | answer | 20% | +2.5 | False |
| what_rests_on | 34% | answer | 25% | +8.8 | False |
| which_is_behind | 27% | answer | 25% | +1.9 | False |
| which_partially_hidden | 27% | answer | 25% | +1.2 | False |
| wider_gap | 50% | answer | 50% | +0.0 | False |

Shortest-option rates above chance in some templates reflect what the options are (for example `the floor` and `nothing` are short constant options that are the answer by design in part of the tasks), not their order.

## 4. Could the prompt or the parser create an apparent position effect?

- The frozen prompt numbers the options (`1) yes`, `2) no`): True. It asks for the option text copied exactly: True.
- The frozen parser reads a yes/no answer by its word (`yes`, `no`, `true`, `false`), whatever its position: True. It reads a bare number as the option at that position, except for count questions, where a digit is the count: True.
- So a reply can be read by position only if it gives a number or a numbered line. The table counts every stored reply by the form of its answer (development replies with reversed options included).

| Replies | Order rule | Option text | Option number | Numbered line | Count not listed | Other | Abstain | Unreadable | Requests list options as shown to the model |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| claude-opus-5-5 | fixed: an ordered scale | 48 | 0 | 1 | 1 | 0 | 6 | 0 | yes |
| claude-opus-5-5 | fixed: yes, then no | 81 | 0 | 5 | 0 | 0 | 22 | 0 | yes |
| claude-opus-5-5 | random: in the order the question names the options | 14 | 0 | 0 | 0 | 0 | 6 | 0 | yes |
| claude-opus-5-5 | random: shuffled by the generator | 91 | 0 | 0 | 0 | 0 | 25 | 0 | yes |
| claude-opus-5-5 (image withheld) | fixed: an ordered scale | 54 | 0 | 2 | 0 | 0 | 0 | 0 | yes |
| claude-opus-5-5 (image withheld) | fixed: yes, then no | 108 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| claude-opus-5-5 (image withheld) | random: in the order the question names the options | 20 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| claude-opus-5-5 (image withheld) | random: shuffled by the generator | 115 | 0 | 1 | 0 | 0 | 0 | 0 | yes |
| qwen2.5-vl-7b-instruct | fixed: an ordered scale | 40 | 0 | 0 | 2 | 0 | 14 | 0 | yes |
| qwen2.5-vl-7b-instruct | fixed: yes, then no | 69 | 0 | 0 | 0 | 0 | 39 | 0 | yes |
| qwen2.5-vl-7b-instruct | random: in the order the question names the options | 16 | 0 | 0 | 0 | 0 | 4 | 0 | yes |
| qwen2.5-vl-7b-instruct | random: shuffled by the generator | 62 | 18 | 6 | 0 | 0 | 27 | 3 | yes |
| qwen2.5-vl-7b-instruct (image withheld) | fixed: an ordered scale | 0 | 0 | 0 | 0 | 0 | 56 | 0 | yes |
| qwen2.5-vl-7b-instruct (image withheld) | fixed: yes, then no | 20 | 0 | 0 | 0 | 0 | 88 | 0 | yes |
| qwen2.5-vl-7b-instruct (image withheld) | random: in the order the question names the options | 10 | 0 | 0 | 0 | 0 | 10 | 0 | yes |
| qwen2.5-vl-7b-instruct (image withheld) | random: shuffled by the generator | 38 | 0 | 0 | 0 | 0 | 78 | 0 | yes |
| gemma-3-4b-it | fixed: an ordered scale | 40 | 0 | 0 | 16 | 0 | 0 | 0 | yes |
| gemma-3-4b-it | fixed: yes, then no | 108 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| gemma-3-4b-it | random: in the order the question names the options | 20 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| gemma-3-4b-it | random: shuffled by the generator | 116 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| gemma-3-4b-it (image withheld) | fixed: an ordered scale | 38 | 0 | 0 | 18 | 0 | 0 | 0 | yes |
| gemma-3-4b-it (image withheld) | fixed: yes, then no | 108 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| gemma-3-4b-it (image withheld) | random: in the order the question names the options | 12 | 0 | 8 | 0 | 0 | 0 | 0 | yes |
| gemma-3-4b-it (image withheld) | random: shuffled by the generator | 116 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| gemma-3-4b-it-unquantized | fixed: an ordered scale | 39 | 0 | 0 | 17 | 0 | 0 | 0 | yes |
| gemma-3-4b-it-unquantized | fixed: yes, then no | 108 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| gemma-3-4b-it-unquantized | random: in the order the question names the options | 20 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| gemma-3-4b-it-unquantized | random: shuffled by the generator | 105 | 9 | 0 | 0 | 1 | 1 | 0 | yes |
| gemma-3-4b-it-unquantized (image withheld) | fixed: an ordered scale | 30 | 6 | 0 | 20 | 0 | 0 | 0 | yes |
| gemma-3-4b-it-unquantized (image withheld) | fixed: yes, then no | 108 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| gemma-3-4b-it-unquantized (image withheld) | random: in the order the question names the options | 18 | 2 | 0 | 0 | 0 | 0 | 0 | yes |
| gemma-3-4b-it-unquantized (image withheld) | random: shuffled by the generator | 115 | 0 | 0 | 0 | 0 | 1 | 0 | yes |
| first run: gemma-3-4b-it-unquantized / full | fixed: an ordered scale | 15 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| first run: gemma-3-4b-it-unquantized / full | fixed: yes, then no | 29 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| first run: gemma-3-4b-it-unquantized / full | random: in the order the question names the options | 6 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| first run: gemma-3-4b-it-unquantized / full | random: shuffled by the generator | 37 | 3 | 0 | 0 | 0 | 0 | 0 | yes |
| first run: gemma-3-4b-it-unquantized / full_options_reversed | fixed: yes, then no | 29 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| first run: qwen2.5-vl-7b-instruct / full | fixed: an ordered scale | 8 | 0 | 0 | 0 | 0 | 7 | 0 | yes |
| first run: qwen2.5-vl-7b-instruct / full | fixed: yes, then no | 20 | 0 | 0 | 0 | 0 | 9 | 0 | yes |
| first run: qwen2.5-vl-7b-instruct / full | random: in the order the question names the options | 4 | 0 | 0 | 0 | 0 | 2 | 0 | yes |
| first run: qwen2.5-vl-7b-instruct / full | random: shuffled by the generator | 15 | 13 | 8 | 0 | 0 | 4 | 0 | yes |
| first run: qwen2.5-vl-7b-instruct / full_options_reversed | fixed: yes, then no | 25 | 0 | 0 | 0 | 0 | 4 | 0 | yes |
| follow-up run: gemma-3-4b-it / full | fixed: an ordered scale | 15 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| follow-up run: gemma-3-4b-it / full | fixed: yes, then no | 29 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| follow-up run: gemma-3-4b-it / full | random: in the order the question names the options | 6 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| follow-up run: gemma-3-4b-it / full | random: shuffled by the generator | 40 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| follow-up run: gemma-3-4b-it / full_options_reversed | fixed: yes, then no | 29 | 0 | 0 | 0 | 0 | 0 | 0 | yes |
| follow-up run: qwen2.5-vl-7b-instruct / full | fixed: an ordered scale | 8 | 0 | 0 | 0 | 0 | 7 | 0 | yes |
| follow-up run: qwen2.5-vl-7b-instruct / full | fixed: yes, then no | 20 | 0 | 0 | 0 | 0 | 9 | 0 | yes |
| follow-up run: qwen2.5-vl-7b-instruct / full | random: in the order the question names the options | 4 | 0 | 0 | 0 | 0 | 2 | 0 | yes |
| follow-up run: qwen2.5-vl-7b-instruct / full | random: shuffled by the generator | 15 | 13 | 8 | 0 | 0 | 4 | 0 | yes |

(For the reversed-order condition the check is that the request lists the options reversed.) A position effect in replies given as option text cannot come from the parser. Count questions are the one place where position and text can be confused: their options are `0`, `1`, ... so the text `1` is option 2; the parser reads the digit as the count.

## 5. What the stored replies already show

Each stored task was asked in one order only, so this is observational. Where the generator drew a random order the reference's position is independent of its content, which makes three measures interpretable without a new run. A raw first-option rate is not one of them: an accurate system picks option 1 as often as the reference happens to be listed first in the tasks drawn, so the table shows that share next to it.

- **Wrong answers.** On answerable tasks with three or more options whose reference is not option 1, a wrong answer that ignores position lands on option 1 with probability 1 / (k - 1).
- **Answers where abstention was expected.** An answer that ignores position lands on option 1 with probability 1 / k.
- **Accuracy by where the reference is listed** (second table).

Excess is the observed rate minus the position-blind expectation, in points; the interval resamples base scenes. For yes/no and scale templates position and answer coincide, so only the first-option rate is shown.

| Replies | Order rule | Answers | First-option rate | Reference listed first (answerable) | Wrong answers on option 1: observed / expected, excess [95% CI] | Answers on unobservable tasks on option 1: observed / expected, excess [95% CI] |
|---|---|---:|---|---|---|---|
| claude-opus-5-5 | fixed: yes, then no | 86 | 41 (48%) | position = answer | | |
| claude-opus-5-5 | fixed: an ordered scale | 49 | 29 (59%) | position = answer | | |
| claude-opus-5-5 | random: shuffled by the generator | 91 | 26 (29%) | 26 of 90 (29%) | 0 of 2 / 33% (too few for an interval) | 0 of 1 / 25% (too few for an interval) |
| claude-opus-5-5 | random: in the order the question names the options | 14 | 6 (43%) | 6 of 14 (43%) | none | none |
| claude-opus-5-5 (image withheld) | fixed: yes, then no | 108 | 37 (34%) | position = answer | | |
| claude-opus-5-5 (image withheld) | fixed: an ordered scale | 56 | 1 (2%) | position = answer | | |
| claude-opus-5-5 (image withheld) | random: shuffled by the generator | 116 | 59 (51%) | 26 of 90 (29%) | 33 of 52 / 33%, +30.8 [+16.5, +43.6] | 15 of 26 / 25%, +32.3 [+13.1, +51.2] |
| claude-opus-5-5 (image withheld) | random: in the order the question names the options | 20 | 20 (100%) | 6 of 14 (43%) | none | 6 of 6 / 50%, +50.0 [+50.0, +50.0] |
| qwen2.5-vl-7b-instruct | fixed: yes, then no | 69 | 45 (65%) | position = answer | | |
| qwen2.5-vl-7b-instruct | fixed: an ordered scale | 42 | 6 (14%) | position = answer | | |
| qwen2.5-vl-7b-instruct | random: shuffled by the generator | 86 | 20 (23%) | 23 of 77 (30%) | 3 of 9 / 33%, +0.0 [-25.0, +41.7] | 2 of 9 / 23%, -1.1 [-23.9, +31.7] |
| qwen2.5-vl-7b-instruct | random: in the order the question names the options | 16 | 8 (50%) | 6 of 14 (43%) | none | 1 of 2 / 50% (too few for an interval) |
| qwen2.5-vl-7b-instruct (image withheld) | fixed: yes, then no | 20 | 18 (90%) | position = answer | | |
| qwen2.5-vl-7b-instruct (image withheld) | random: shuffled by the generator | 38 | 15 (39%) | 7 of 22 (32%) | 4 of 14 / 32%, -3.6 [-34.7, +30.8] | 6 of 16 / 26%, +11.9 [-13.0, +37.5] |
| qwen2.5-vl-7b-instruct (image withheld) | random: in the order the question names the options | 10 | 1 (10%) | 5 of 10 (50%) | none | none |
| gemma-3-4b-it | fixed: yes, then no | 108 | 84 (78%) | position = answer | | |
| gemma-3-4b-it | fixed: an ordered scale | 56 | 5 (9%) | position = answer | | |
| gemma-3-4b-it | random: shuffled by the generator | 116 | 45 (39%) | 26 of 90 (29%) | 17 of 33 / 33%, +18.7 [-1.3, +39.5] | 10 of 26 / 25%, +13.1 [-5.6, +32.6] |
| gemma-3-4b-it | random: in the order the question names the options | 20 | 14 (70%) | 6 of 14 (43%) | none | 5 of 6 / 50%, +33.3 [-10.0, +50.0] |
| gemma-3-4b-it (image withheld) | fixed: yes, then no | 108 | 98 (91%) | position = answer | | |
| gemma-3-4b-it (image withheld) | fixed: an ordered scale | 56 | 14 (25%) | position = answer | | |
| gemma-3-4b-it (image withheld) | random: shuffled by the generator | 116 | 66 (57%) | 26 of 90 (29%) | 36 of 50 / 33%, +39.0 [+25.7, +50.8] | 14 of 26 / 25%, +28.5 [+9.4, +47.5] |
| gemma-3-4b-it (image withheld) | random: in the order the question names the options | 20 | 9 (45%) | 6 of 14 (43%) | none | 5 of 6 / 50%, +33.3 [-10.0, +50.0] |
| gemma-3-4b-it-unquantized | fixed: yes, then no | 108 | 67 (62%) | position = answer | | |
| gemma-3-4b-it-unquantized | fixed: an ordered scale | 56 | 1 (2%) | position = answer | | |
| gemma-3-4b-it-unquantized | random: shuffled by the generator | 114 | 40 (35%) | 26 of 89 (29%) | 14 of 31 / 33%, +12.4 [-6.5, +31.9] | 10 of 25 / 25%, +14.6 [-4.5, +34.4] |
| gemma-3-4b-it-unquantized | random: in the order the question names the options | 20 | 11 (55%) | 6 of 14 (43%) | none | 3 of 6 / 50%, +0.0 [-33.3, +33.3] |
| gemma-3-4b-it-unquantized (image withheld) | fixed: yes, then no | 108 | 71 (66%) | position = answer | | |
| gemma-3-4b-it-unquantized (image withheld) | fixed: an ordered scale | 56 | 0 (0%) | position = answer | | |
| gemma-3-4b-it-unquantized (image withheld) | random: shuffled by the generator | 115 | 49 (43%) | 26 of 89 (29%) | 25 of 45 / 33%, +22.6 [+6.2, +37.1] | 12 of 26 / 25%, +20.8 [+2.1, +39.6] |
| gemma-3-4b-it-unquantized (image withheld) | random: in the order the question names the options | 20 | 13 (65%) | 6 of 14 (43%) | none | 6 of 6 / 50%, +50.0 [+50.0, +50.0] |
| first run: gemma-3-4b-it-unquantized / full | fixed: yes, then no | 29 | 17 (59%) | position = answer | | |
| first run: gemma-3-4b-it-unquantized / full | fixed: an ordered scale | 15 | 0 (0%) | position = answer | | |
| first run: gemma-3-4b-it-unquantized / full | random: shuffled by the generator | 40 | 5 (12%) | 4 of 30 (13%) | 2 of 11 / 33%, -15.2 [-33.3, +33.3] | 0 of 10 / 26%, -25.8 [-27.5, -25.0] |
| first run: gemma-3-4b-it-unquantized / full | random: in the order the question names the options | 6 | 1 (17%) | 3 of 4 (75%) | none | 0 of 2 / 50% (too few for an interval) |
| first run: gemma-3-4b-it-unquantized / full_options_reversed | fixed: yes, then no | 29 | 29 (100%) | position = answer | | |
| first run: qwen2.5-vl-7b-instruct / full | fixed: yes, then no | 20 | 11 (55%) | position = answer | | |
| first run: qwen2.5-vl-7b-instruct / full | fixed: an ordered scale | 8 | 0 (0%) | position = answer | | |
| first run: qwen2.5-vl-7b-instruct / full | random: shuffled by the generator | 36 | 3 (8%) | 3 of 27 (11%) | 0 of 2 / 33% (too few for an interval) | 0 of 9 / 26%, -25.9 [-27.8, -25.0] |
| first run: qwen2.5-vl-7b-instruct / full | random: in the order the question names the options | 4 | 4 (100%) | 3 of 4 (75%) | none | none |
| first run: qwen2.5-vl-7b-instruct / full_options_reversed | fixed: yes, then no | 25 | 1 (4%) | position = answer | | |
| follow-up run: gemma-3-4b-it / full | fixed: yes, then no | 29 | 14 (48%) | position = answer | | |
| follow-up run: gemma-3-4b-it / full | fixed: an ordered scale | 15 | 2 (13%) | position = answer | | |
| follow-up run: gemma-3-4b-it / full | random: shuffled by the generator | 40 | 7 (18%) | 4 of 30 (13%) | 4 of 13 / 33%, -2.6 [-25.6, +23.8] | 1 of 10 / 26%, -15.8 [-27.5, +5.0] |
| follow-up run: gemma-3-4b-it / full | random: in the order the question names the options | 6 | 2 (33%) | 3 of 4 (75%) | none | 0 of 2 / 50% (too few for an interval) |
| follow-up run: gemma-3-4b-it / full_options_reversed | fixed: yes, then no | 29 | 29 (100%) | position = answer | | |
| follow-up run: qwen2.5-vl-7b-instruct / full | fixed: yes, then no | 20 | 11 (55%) | position = answer | | |
| follow-up run: qwen2.5-vl-7b-instruct / full | fixed: an ordered scale | 8 | 0 (0%) | position = answer | | |
| follow-up run: qwen2.5-vl-7b-instruct / full | random: shuffled by the generator | 36 | 3 (8%) | 3 of 27 (11%) | 0 of 2 / 33% (too few for an interval) | 0 of 9 / 26%, -25.9 [-27.8, -25.0] |
| follow-up run: qwen2.5-vl-7b-instruct / full | random: in the order the question names the options | 4 | 4 (100%) | 3 of 4 (75%) | none | none |

Accuracy on answerable random-order tasks by where the reference was listed (every reply counts; abstentions are not correct):

| Replies | Reference listed first | Reference listed elsewhere | Difference (points) [95% CI] |
|---|---|---|---|
| claude-opus-5-5 | 32 of 32 (100%) | 70 of 72 (97%) | +2.8 [+0.0, +7.1] |
| claude-opus-5-5 (image withheld) | 17 of 32 (53%) | 12 of 72 (17%) | +36.5 [+17.8, +54.4] |
| qwen2.5-vl-7b-instruct | 17 of 32 (53%) | 48 of 72 (67%) | -13.5 [-35.7, +9.5] |
| qwen2.5-vl-7b-instruct (image withheld) | 6 of 32 (19%) | 6 of 72 (8%) | +10.4 [-5.8, +27.3] |
| gemma-3-4b-it | 22 of 32 (69%) | 34 of 72 (47%) | +21.5 [-0.3, +42.3] |
| gemma-3-4b-it (image withheld) | 17 of 32 (53%) | 19 of 72 (26%) | +26.7 [+5.1, +48.5] |
| gemma-3-4b-it-unquantized | 21 of 32 (66%) | 37 of 72 (51%) | +14.2 [-5.9, +34.2] |
| gemma-3-4b-it-unquantized (image withheld) | 13 of 32 (41%) | 20 of 72 (28%) | +12.8 [-8.1, +32.8] |
| first run: gemma-3-4b-it-unquantized / full | 4 of 7 (57%) | 16 of 27 (59%) | -2.1 [-50.9, +43.2] |
| first run: qwen2.5-vl-7b-instruct / full | 6 of 7 (86%) | 22 of 27 (81%) | +4.2 [-32.9, +28.0] |
| follow-up run: gemma-3-4b-it / full | 4 of 7 (57%) | 14 of 27 (52%) | +5.3 [-38.1, +45.7] |
| follow-up run: qwen2.5-vl-7b-instruct / full | 6 of 7 (86%) | 22 of 27 (81%) | +4.2 [-32.8, +28.6] |

These are observational: each task is asked in one order only. They can show a position effect in random-order templates; they cannot show one in yes/no or scale templates, where only a changed order can (section 6 and the permutation experiment).

## 6. What this means for the permutation experiment

- Yes/no and ordered-scale templates need a changed order to separate position from answer. Random-order templates already vary the position, but each task is seen in one order; asking the same task in every order gives a paired test with the content held fixed.
- Replies are almost all given as option text (section 4), so a position effect found by permuting the options is a property of the replies, not of the parser.
- The design is in `experiments/phase6_order_and_review/permutation/DESIGN.md`.

