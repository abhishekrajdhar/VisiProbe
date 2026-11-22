# Option-permutation experiment (Phase 6, deliverable 2)

**Status: designed, implemented and tested with stand-in backends; not run. Written before any request was sent, and amended once, also before any request (see "Amendment" at the end): an image-withheld condition, a repeat control and a position-profile analysis were added.**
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
(protocol v4), Gemma 3 4B bfloat16 (protocol v5), Qwen2.5-VL-7B 4-bit (protocol v3). 555 requests each in the original
design; 1,486 after the amendment. Claude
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

## Amendment of 2026-11-22 (before any request)

Made after a review question asked whether the 555 requests cover both the image-present and the image-withheld
conditions, and whether the analysis can tell a position preference from answer instability. At that point the notebook
had run only its CPU preflight, which sends no request (`kaggle_run/phase6_permutation_preflight/`); no reply existed.
The original text above is kept as written; this section takes precedence where they differ.

**What the original design did not do.**

1. All 555 requests carried the image. There was no image-withheld condition, although the stored held-out replies show
   the first-option preference most clearly with the image withheld (option-order audit, section 5).
2. The primary measure (first-option rate against 1/k) separates a preference for option 1 from position-blind
   instability, but nothing tested a preference for another position: a model that always picks the last option was
   reported only as "avoids the first-listed option".
3. "Same position in every order" cannot separate the two for two options: every changed answer keeps its position.
   Only the direction of the changes (option 1 or option 2) can. A stand-in model that is unstable but position-blind
   "kept the position" on 49 of 84 yes/no tasks.
4. No request was repeated unchanged, so variation with nothing changed (non-deterministic decoding) could not be
   told apart from variation caused by the new order.
5. An interval of zero width just above zero (a perfectly stable model, floating-point error) was read as a position
   preference.

**What was added.**

| Change | What it measures |
|---|---|
| Condition `image_withheld`: every task in every order again, with the frozen image-withheld system prompt and no image (as in the held-out control runs) | whether a position preference appears, grows or disappears when the model has no visual evidence; paired by task against `image` |
| Repeat control: the dataset-order request sent once more in each condition, identical in every byte | variation with nothing changed; with greedy decoding it should be none |
| Position profile: every position's share of requests minus 1/k, per number of options, interval from resampling scenes; a position is named only if its interval excludes zero and its sign-flip p, Holm-adjusted over the positions of that k, is below 0.05 | which position, if any, is favoured or avoided |
| Instability split: share of tasks whose answer changes across orders, and the position profile of those tasks' requests only | instability is answers that change; a position preference is changes that favour a position. If the changes favour no position every position stays at 1/k |
| A direction is stated only beyond a tolerance of 1e-9 and only in cells with at least 5 tasks from at least 3 base scenes | removes zero-width and one-scene intervals |

**Power floor of the position profile.** With c base scenes in a cell the smallest two-sided sign-flip p is 2^(1-c), before Holm's factor of k. A cell of 8 tasks from 6 scenes with three options cannot name a position even if every reply takes option 1 (p = 0.031, Holm 0.094). Such cells are reported with their numbers and no direction; the primary first-option measure, pooled per kind of option list, has enough scenes.

**Requests per model:** 555 with the image, 555 without, 188 + 188 repeats: **1,486**. Order sent: all orders with the
image, then all without, then the repeats, so a run cut short loses the repeats first.

**Checked before the amendment was accepted**, with seven stand-in models of known behaviour run through the whole
pipeline on the 188 tasks (no model involved): always the same option; always the first listed; always the last
listed; first listed on half the prompts; position-blind but different for each order; random on every call; and the
first listed only without the image. Each is reported as what it is: no effect; option 1 above 1/k everywhere; the last
position above 1/k and option 1 below; option 1 above 1/k; answers changing with no position favoured; repeats not
identical (77 of 188) with no position favoured; no effect with the image and option 1 above 1/k without it (+75.5
points paired difference). The tests in `tests/test_permutation.py` keep these checks.

**Cost (an estimate, not a measurement).** From the median request times of the held-out runs (Gemma 4-bit 8.2 s with
the image and 4.7 s without, Gemma bfloat16 8.8 s and 4.4 s, Qwen 17.8 s and 8.0 s): about 5.4 hours on the first GPU
(both Gemma configurations) and 5.3 hours on the second (Qwen), so roughly 5.5 to 6 hours of wall time with model
loading. The notebook starts no new request after 8 hours. For the Claude arm, if enabled: about $11 for 1,486 requests at the held-out run's measured token counts (about 1,370 input and 250 output tokens with the image, 490 and 140 without) and list prices of $4 / $20 per million tokens; an estimate.

## Request-accounting audit of 2026-11-22 (before any request)

`manifest/MANIFEST_AUDIT.md`, produced by `scripts/permutation_manifest.py` without contacting any model, lists every
request for every model and condition (`manifest/<model>__<condition>.csv`) and checks it three ways: derived
independently from the subset, taken from the code's plan, and recorded from the runner with a stand-in backend.

- **Counts.** 188 tasks; 555 original requests per condition (102 x 2 + 9 x 3 + 61 x 4 + 16 x 5, one per rotation);
  188 repeats per condition (one per task); 743 per condition; 1,486 per model; 376 repeats per model; 4,458 in all.
- **Passed:** every rotation present and as intended, each option at each position once, rotation 0 the dataset
  order; all 1,128 repeats byte-identical to their originals (payload hash over model, settings, system prompt, user
  prompt, image bytes and processor arguments, and the stored request record); k originals and one repeat per task;
  the two arms hold the same task/rotation combinations with frozen system prompts and identical user prompts; totals
  agree; a run interrupted by a crash resumes without re-sending any stored reply.
- **Finding:** without the image, 10 groups of tasks are views of one question and send byte-identical requests: 25
  tasks, 50 of 555 withheld requests per model, 30 of them redundant. Kept as designed (about two minutes per model;
  identical requests also give a second check of repeatability). Pre-specified now: the withheld-arm results are also
  reported with each such question counted once (sensitivity analysis), and the report counts the groups and whether
  their replies are identical. Intervals already resample base scenes, and every group lies in one scene.
- **Changed in the runner** (1.4.2): a failure that is retried keeps its earlier attempt in `previous_attempts`
  instead of being overwritten; an earlier failure is no longer reported as "not sent" when time runs out; every record
  carries a session id and a request hash, so the report can say whether a repeat came from the same session as its
  original and find identical requests of different tasks.
- **Scope of the repeat.** It repeats rotation 0 only. It shows whether that exact request is reproduced; it does not
  show whether other rotations would be, and using it for them assumes repeatability does not depend on the order.
  Decoding is greedy, so a difference can come only from non-deterministic computation, not from sampling.

## Analysis safeguard of 2026-11-22: one question, one weight (before any request)

Asked for after the accounting audit. The request manifest and the frozen protocols are unchanged; every raw request and
reply is kept. Only the analysis changes, and this section takes precedence over the analysis plan above.

- **Unit of analysis: the question.** 188 tasks are 173 distinct questions (question group of the dataset); 10 questions
  have two to five camera views (25 tasks). Each question weighs 1 in total, split equally over its views. Without the
  image the views of a question are byte-identical requests (the audit's identical-request groups are exactly these
  10 question groups), so the primary withheld-arm metrics count each distinct question once; with the image the views
  are different pictures and are averaged.
- **Every measure is question-weighted:** first-option rate and its excess, the position profile, the share of
  questions whose answer changes across orders and its profile, accuracy by where the reference is listed, the
  dataset order against all orders. Raw task and request counts are reported beside them and never used as sample
  sizes; a cell needs at least 5 questions from 3 scenes before a direction is stated.
- **Image withheld against image, per question:** a question's first-option share in a condition is the mean over its
  views answered in every order there; the difference (withheld minus image) is averaged over the questions answered
  in both conditions, so no question counts more for having several views.
- **Scene clustering stays:** every interval resamples base scenes and every sign-flip test flips whole scenes; all
  views of a question lie in one scene.
- **Reported separately:** requests sent, distinct requests (525 of 555 without the image), answered, failed, not sent,
  repeats, tasks, questions and scenes; then the analytical sample (questions and tasks answered in every order).
- **Kept as a sensitivity analysis:** the per-task analysis of the original plan ("every view counted").
- **Raw-request quantities stay raw:** the repeat control and the identical-request groups are about requests and are
  counted per request.
- Checked with a stand-in that takes the first option only on the 10 multi-view questions: the weighted rate equals the
  rate computed with one task per question, while counting every view inflates it. The seven earlier stand-ins give
  the same readings as before.

