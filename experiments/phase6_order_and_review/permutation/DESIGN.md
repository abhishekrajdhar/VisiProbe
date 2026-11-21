# Option-permutation experiment (Phase 6, deliverable 2)

**Status: designed, implemented and tested with stand-in backends; not run. Written before any request was sent.**
Results, when they exist, will be in `results/PERMUTATION_RESULTS.md`.

## Question

With the scene, the image, the question and the set of options held fixed, does the position at which an option is
listed change which option a model chooses? Separately for each model, and separately for four kinds of option list.

## Why

- In v3 every yes/no task lists `yes` first (1,307 of 1,307) and every ordered scale is listed in scale order, so for
  these templates no v3 result can separate a preference for a position from a preference for an answer
  (`../option_order_audit/OPTION_ORDER_AUDIT.md`, section 1).
- The Phase 5 option-order control reversed the two options of 29 yes/no development tasks: both Gemma configurations
  then gave the first-listed option on every robot-passage task they answered both ways (14 of 14), Qwen the
  second-listed (8 of 8), while on stated-width passage questions the word was kept. That control covered yes/no
  questions only, two orders, and a few dozen tasks; this experiment covers every kind of option list with a balanced
  design.
- The stored held-out replies suggest a first-option preference in randomly ordered templates for some systems when
  the image is withheld, and possibly for Gemma with the image (option-order audit, section 5). That is
  observational: each task was seen in one order.

## Design

**Tasks.** 188 development tasks (`dev_permutation_subset.json`, `dev_permutation_188_seed23`, ids SHA-256
`9ea40eab03e5e44d…`), drawn by `python -m visiprobe.evaluation.permutation select` with seed 23 before any request:

| Kind of option list (v3 order) | Templates | Tasks |
|---|---|---:|
| yes/no (`yes`, `no`) | left_of, depth_vs_occlusion, passage_numeric, robot_passage: 10 with reference `yes` and 10 with `no` each | 80 + 4 unobservable |
| ordered scale (scale order) | gap_bin, hidden_fraction, count_occluded: 8 each, spread over the reference values | 24 |
| shuffled by the generator | closest_to_robot, nearest_to_entrance, which_partially_hidden, occluder_identity, which_is_behind, supports_which, what_rests_on, object_type, object_color: 6 each | 54 + 8 unobservable |
| two options named in the question | farther_from_camera, wider_gap: 8 each | 16 + 2 unobservable |

- None is in the held-out subset of 300; none is in `dev_debug_60_seed7` (the tasks used to develop the prompt). 32
  are also in the Phase 5 ablation subset; every result is also given without them.
- The development split has **no** `on_floor`, `in_contact` or `stack_count` task: all of them are in the test split.
  Those three templates (two yes/no, one scale) are therefore not part of this experiment. This is not filled in
  from test tasks.
- Tasks expecting abstention are included where the development split has them: an answer given there has no correct
  option, so its position shows a position preference without any accuracy involved.

**Orders.** Each task is asked once in every cyclic rotation of its option list: k requests for k options. The first
rotation is the dataset order, i.e. the request of the frozen protocols. Across the rotations every option is listed
at every position exactly once. For yes/no this is `yes / no` and `no / yes`. For ordered scales a rotation breaks the
scale's order (for example `more than 2 m` listed first and `less than 0.5 m` second); that is part of what is tested,
and scales are reported separately. For count questions the options are the digits `0` to `4`; the frozen parser reads
a digit as the count, never as a position, so a listed order cannot change how a reply is read.

**Held fixed.** Image file (hash recorded per request), question text, the set of options, the system prompt, the
user-prompt template (`build_user_prompt`), the parser and the scorer (imported unchanged from the pinned files), and
model settings, which the runner reads from each model's frozen protocol file. Greedy decoding throughout.

**Models.** The three open-weight configurations of the held-out runs, each exactly as frozen: Gemma 3 4B 4-bit
(protocol v4), Gemma 3 4B bfloat16 (protocol v5), Qwen2.5-VL-7B 4-bit (protocol v3). 555 requests each. Claude
(protocol v1 settings) is in the configuration and switched off: it costs API credit (roughly $6 for 555 requests at
the token counts measured in the held-out run and list prices of $4 / $20 per million) and runs only if the user says
so.

## Analysis (fixed here, before any reply exists)

Per model and per kind of option list; never pooled across models.

1. **Primary: first-option rate against 1/k.** On tasks the model answered (an option, not an abstention) in every
   order. A choice that ignores position lands on option 1 in exactly one of a task's k requests, so the expected rate
   is exactly the mean of 1/k. Reported: the rate with its Wilson interval, the excess over 1/k in points with a 95%
   interval from resampling base scenes (5,000 draws), and a two-sided sign-flip p over scenes. A position effect is
   stated only where the interval excludes zero; a negative excess (for two options: a preference for the second) is
   reported as such.
2. **Consistency across orders.** Share of those tasks on which the same option was chosen in every order, and on
   which the same position was chosen in every order, each with a Wilson interval and the value expected for a random
   choice, (1/k)^(k-1).
3. **Accuracy by where the reference is listed.** Answerable tasks with all k requests answered by the system
   (abstentions and unmatched answers count as not correct): accuracy with the reference at position 1, 2, ..., k, and
   per task the accuracy with the reference first minus the mean accuracy with it elsewhere, averaged, with a
   scene-resampled interval and sign-flip p.
4. **What the dataset order alone scores** against the mean over all orders (descriptive): how much a v3 score in
   one fixed order can differ from a balanced one, on these tasks.
5. **Counts:** requests, answered, failed, not sent for lack of time, abstentions, unmatched answers, answer forms
   (option text, option number, numbered line). A failed request is stored and counted, never scored as wrong; a task
   with a failed request leaves the primary measure.

**Sensitivity analyses** (also fixed now): (a) without the 32 tasks of the Phase 5 ablation subset; (b) without
`count_occluded`; (c) without replies that gave an option number or a numbered line, which the parser reads by
position. **Also reported:** for tasks shared with the Phase 5 ablation, whether the dataset-order reply is identical to
the reply stored there for the same configuration.

**Not adjusted** for the four kinds of option list per model; with 16 to 84 tasks per cell only large effects are
detectable. Everything is exploratory, on development tasks, with one prompt and one run per model.

## What it can and cannot show

- It can show, per model, whether listing an option first makes it more likely to be chosen, with content fixed, and
  whether this differs between yes/no, scale, shuffled and question-named option lists.
- It cannot say why. It does not test the held-out tasks, other prompts, or Claude unless the Claude arm is enabled.
  It cannot test `on_floor`, `in_contact` or `stack_count`. Effects that depend on the question type (as the Phase 5
  control found for robot-passage against stated-width questions) are reported per template, where cells are small.
- No v3 task, protocol or held-out result changes. If a position effect is found, it bears on proposal A1 of
  `../../phase5_validation/PROPOSED_V4.md` (randomise yes/no order), not on any frozen number.

## Running it

On Kaggle, one T4 per worker, both workers at once: Gemma 4-bit then Gemma bfloat16 on the first GPU, Qwen on the
second. Started from the Kaggle editor (accelerator GPU T4 x2, `HF_TOKEN` secret attached, Save & Run All). A smoke
step first asks two tasks of each kind under every order.

```bash
python -m visiprobe.evaluation.permutation select
```

```bash
python scripts/make_permutation_notebook.py
```

After the run, from the stored replies:

```bash
python -m visiprobe.evaluation.permutation report
```

**Cost (an estimate, not a measurement).** At the per-request times of Phase 5 (about 9 s for Gemma 4-bit, 8 s for
Gemma bfloat16, 17 s for Qwen), about 2.6 hours per worker plus loading, so about 3 hours of wall time.
