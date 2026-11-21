# Image-resolution and crop ablation: design

**Status: run on 2026-11-21 on one Kaggle Tesla T4 (2.2 hours). Results: `results/ABLATION_RESULTS.md`.**
Four of the five conditions completed for both models (389 requests each, all on development tasks). The
higher-resolution condition did not: every one of its 90 requests ran out of GPU memory, for both models, so it has no
result. The design below is as written before the run; nothing in it was changed afterwards.

## Question

Does what a model is shown change its answers: more encoder pixels for the same picture, or an enlarged view of the
objects the question names? Answered separately for recognition, geometric reasoning and abstention.

Two observations from the audit motivate it:

- Gemma 3 4B received every 960 x 720 image as one 896 x 896 tensor, which changes the picture's aspect ratio; Qwen2.5-VL
  received it at about native size (52 x 68 patches).
- Both Gemma configurations gave one reply to every question of several yes/no types, with or without the image
  (`../raw_response_verification/RAW_RESPONSE_VERIFICATION.md`). If that is caused by not being able to see the relevant
  objects, a crop should change it. If it is a reply fixed by the question's wording, it should not.

## Tasks

90 **development** tasks, `dev_ablation_subset.json` (seed 11, drawn by `visiprobe.evaluation.ablation select`, which reads
task records and annotations only):

| Stratum | Tasks | How drawn |
|---|---:|---|
| Recognition | 30 | answerable recognition tasks, alternating object type and colour questions |
| Geometric | 40 | 12 robot-passage (6 yes, 6 no), 12 stated-width passage (6 yes, 6 no), 12 gap-size (3 per answer bin), 4 wider-gap |
| Abstention | 20 | unobservable tasks: 10 geometric, 10 spatial |

- No task is in the held-out 300 (checked by a test). The 60 development tasks used while settings were being chosen in
  earlier phases are excluded too.
- Yes/no references are balanced on purpose. In the held-out subset they are not, which let a single reply score well
  above chance; here a single reply scores exactly half.
- 29 development scenes. With 20 to 40 tasks per stratum, only large effects are detectable: at 40 tasks a paired
  difference needs roughly 20 points before its interval clears zero. Smaller effects will be reported as not
  distinguishable, which is not the same as absent.

## Conditions

| Condition | Image input | Prompt |
|---|---|---|
| `full` | the image file as in the frozen protocols, default preprocessing | frozen, byte for byte |
| `full_hires` | the same image with more encoder pixels (per model, below) | frozen, byte for byte |
| `crop` | the smallest padded box holding every object named in the question and its tag | frozen, byte for byte |
| `full_plus_crop` | the full image, then the crop as a second image | frozen, plus one sentence saying the second image is an enlarged part of the first |
| `full_options_reversed` (yes/no tasks only) | the full image | frozen builder, with the two options listed `no / yes` |

The last row is not an image condition. It is the control the raw-response verification asked for: "yes" is option 1 in
every yes/no task of v3, so a preference for the word cannot be told from a preference for the position. If the reply
follows the word, reversing the order leaves it unchanged; if it follows the position, it flips.

**Higher resolution, per model.** v3 images are rendered at 960 x 720 and that is all the detail there is. "Higher
resolution" can therefore only mean giving the encoder more pixels of the same picture:

| Model | Method | Source |
|---|---|---|
| Gemma 3 4B | the checkpoint's pan-and-scan (`do_pan_and_scan=True`): the processor adds enlarged sub-views to the base image | transformers documentation, `model_doc/gemma3`: by default only the base image goes to the model; pan and scan is described as an inference-time option that adds smaller patches of the image to it |
| Qwen2.5-VL-7B | bicubic upsampling to 1440 x 1080 (1.5x) before the processor, about 2,000 visual tokens | model card: default range of 4 to 16,384 visual tokens per image; images are resized within a minimum and maximum pixel count, keeping their aspect ratio |
| Claude Opus 5.5 (optional, off) | bicubic upsampling to a 1568-pixel long edge | off by default: costs API credit |

Not assumed, measured in the run: that pan-and-scan takes effect when passed to the processor call (the documented
example passes it through `apply_chat_template`), that two images per request are accepted, and that each condition
fits a 16 GB T4. The run records input tokens, the encoder tensor shape and peak memory per condition. If
`full_hires` carries no more input tokens than `full`, the report says the arm was not applied and its row is not a
result. A condition that fails (for example out of memory) is reported with its reason and counted as failed; it is not
dropped and nothing is substituted.

A real resolution ablation would re-render the scenes at a higher size. That is a new dataset artefact and belongs in a
new benchmark version (`../PROPOSED_V4.md`).

**The crop.** Position and size come from the scene annotation: the visible box of each named object, the box a hidden
object would occupy, and the tag's box, padded by 15% (at least 24 pixels) and at least 128 pixels on a side. It is cut
from the original file without resampling. In this subset the crop covers a median of 2.7% of the image for recognition,
16% for geometric and 6% for abstention tasks.

## What is held fixed

Question text, option list (except in the reversed-order control), system prompt, parser, scorer, decoding settings,
checkpoint and revision. `ablation.py` imports the frozen prompt builder, parser and scorer and changes none of them;
the local backend subclasses the frozen loader. A test checks that the ablation code is in no frozen protocol's file
list and that the prompts sent are the frozen builder's.

## Comparability

- `full` on these tasks repeats the frozen protocol's input on development tasks. It is the reference for the other
  conditions and nothing more: it is not a benchmark score.
- **The crop is an oracle.** It tells the model where to look, which the benchmark does not. A gain under `crop` shows
  that finding or resolving the objects is part of the difficulty; it is not the model's score on the task.
- A crop can also remove what a question needs: the floor grid that gives scale, or an occluder that explains why
  something cannot be seen. A loss under `crop` is therefore as informative as a gain. `full_plus_crop` keeps both.
- `full_plus_crop` changes the prompt by one sentence and the number of images. It differs from `full` in more than the
  picture.
- Upsampling adds no information. A gain under `full_hires` for Qwen would say the model uses pixels better when given
  more of them, not that the benchmark's images are too small for people.
- Nothing from this ablation may be used to change preprocessing for the held-out set under the existing protocols. A
  preprocessing change would need a new protocol, frozen before any held-out request.

## Analysis (fixed here, before any reply exists)

Per model and stratum: accuracy under each condition with a Wilson interval; each condition paired with `full` on the
same tasks, with a 95% interval from resampling scenes and an exact McNemar test. A condition is called different from
`full` only if the interval excludes zero. For yes/no question types: the replies given, whether one reply was given
throughout, and balanced accuracy. Everything is exploratory.

## Running it

Models: unquantized Gemma 3 4B (the protocol v5 configuration) and Qwen2.5-VL-7B 4-bit (protocol v3), one process each
on one T4. About 390 requests per model; at the request times measured in Phase 4 (9 s and 18 s with one image) the run
should take roughly 1 hour for Gemma and 2 to 3 hours for Qwen, more for the two conditions with larger inputs. That is
an estimate, not a measurement.

```bash
# rebuild the subset (deterministic) and the notebook
python -m visiprobe.evaluation.ablation select
python scripts/make_ablation_notebook.py
# rehearse the notebook's control flow locally with no model (replies are marked simulated and go to a scratch folder)
VISIPROBE_SRC=$PWD VISIPROBE_DATASET_V3=$PWD/dataset_v3 VISIPROBE_NB_OUT=/tmp/abl VISIPROBE_SKIP_INSTALL=1 \
  VISIPROBE_NB_FAKE_GPU=1 VISIPROBE_ABLATION_REHEARSAL=1 python scripts/make_ablation_notebook.py --dry-run
```

On Kaggle the notebook is `abhishekrajdhardubey/visiprobe-image-ablation` (private), created from
`notebooks/visiprobe_ablation_kaggle.ipynb` with the `visiprobe-src` dataset at version 1.3.0. It is pushed with the
accelerator off, so the run that Kaggle starts on every push ends at the hardware check after a preflight (attached
source version, ablation code present, the 90 task ids intact, all of them development tasks, none in the held-out
subset) and asks no model anything.

To run the ablation, in the Kaggle editor:

1. *Settings > Accelerator*: **GPU T4 x2**.
2. *Add-ons > Secrets*: attach `HF_TOKEN` (an account that accepted the Gemma licence).
3. **Save Version > Save & Run All (Commit)**.

A run pushed through the Kaggle API cannot read the secret; the notebook then stops before loading anything and says
why, so a tokenless run cannot produce a partial result.

After the run, unpack `ablation_results.zip` into `results/` and:

```bash
python -m visiprobe.evaluation.ablation report
```

## Outcome of the run (added afterwards)

- **Completed:** `full`, `crop`, `full_plus_crop` (90 tasks each) and the option-order control (29 yes/no tasks), for the
  bfloat16 Gemma configuration and the 4-bit Qwen configuration. 0 failed requests in these conditions, 0 unreadable
  replies. An independent re-scoring of all 778 replies agrees with the stored scores.
- **Not evaluated:** `full_hires`, both models. The larger inputs were built (pan-and-scan through the processor call did
  take effect: about 1,150 input tokens against 617) and generation then ran out of memory. For Gemma one 896 x 896 view
  peaks at 10,646 MB and two at 13,080 MB on a card with 14,912 MB. The smoke step showed the failure on its three tasks
  and the run went on, as designed: only a failure of the plain `full` request stops a model. The 90 failures are
  stored and counted, and the report gives the condition no accuracy.
- **What would fit, not run:** pan-and-scan under the 4-bit Gemma configuration (about 4,800 MB at one view), paired with its
  own full-image baseline under that configuration; a smaller upsampling factor for Qwen. Either is a new run.
  (Both were run afterwards: see the follow-up sections below.)
- Software on the session: torch 2.11.0+cu130, transformers 5.20.2, bitsandbytes 0.50.2 (`results/kaggle_run_record.json`).

## Follow-up run: the higher-resolution condition in configurations that fit (written before the run)

**Status: run on 2026-11-21 on one Kaggle Tesla T4 (1.94 hours). Results: `results_hires/ABLATION_RESULTS.md`.** The
design below is as written before the run; only this status line and the outcome section at the end were added
afterwards. The first run's files in `results/` are not touched.

**Why.** The higher-resolution condition is the one comparison of the four that has no result. It failed for memory,
not for anything about the models. And the option-order control was run for the bfloat16 Gemma configuration only,
while the held-out observation that started this ("yes" to all 32 robot-passage questions) came from the 4-bit one.

**What is run.** The same 90 development tasks (`dev_ablation_subset.json`), the same frozen question, system prompt,
parser and scorer. Config: `ablation_hires.yaml`.

| Model and configuration | Conditions | Requests |
|---|---|---:|
| Gemma 3 4B, 4-bit NF4 with float32 compute (the protocol v4 configuration, 4.8 GB at one view) | `full`, `full_hires` (pan-and-scan), `full_options_reversed` | 209 |
| Qwen2.5-VL-7B, 4-bit (the protocol v3 configuration, as in the first run) | `full`, `full_hires` (upsampling) | 180 |

- **Each model gets its own `full` baseline in the same session**, so every comparison is paired within one
  configuration and one session. The 4-bit Gemma baseline is new. The Qwen baseline repeats the first run's `full`
  condition, which also gives a check the precision note asked for: whether two sessions of one configuration return
  the same replies.
- **Qwen's upsampling factor is chosen by memory alone.** 1.5x did not fit. The factors 1.4 and 1.25 are tried in that
  order on the first task; the first whose request completes is used for all 90 tasks and recorded. Accuracy plays no
  part in the choice, and the factor is not changed mid-run: if a later request fails at the chosen factor it is
  recorded as failed. If neither factor completes, the condition is again reported as not evaluated.
- Nothing is assumed to fit. The smoke step asks one task per stratum under every condition first and prints tokens,
  encoder tensor and peak memory.

**What it can show.** For 4-bit Gemma: whether the checkpoint's own way of using more pixels (no annotation needed)
changes recognition, geometric answers or abstention, and whether its robot-passage reply follows option position as
the bfloat16 configuration's did. For Qwen: whether more encoder pixels of the same picture change anything.

**What it cannot show.** It does not compare pan-and-scan with the oracle crop within one configuration (the crop
conditions are not repeated for 4-bit Gemma). Upsampling adds pixels, not detail. The 4-bit and bfloat16 Gemma results
come from different configurations and are not pooled. Everything stays exploratory, on development tasks, one run.

**Analysis.** As above: each condition paired with `full` on the same tasks, interval from resampling scenes, exact
McNemar; a difference is stated only where the interval excludes zero; a condition with no answered request is "not
evaluated". Added: for the repeated Qwen baseline, the number of tasks on which the two sessions returned the same
reply text and the same scored answer.

**Cost (an estimate, not a measurement).** About 40 minutes for Gemma and 75 for Qwen on one T4, roughly two hours.

## Outcome of the follow-up run (added afterwards)

- **Completed: everything.** 389 of 389 requests answered, 0 failed, 0 unreadable replies. An independent re-scoring
  of all 389 replies agrees with the stored scores. Model commits, prompts and image hashes are as configured
  (`results_hires/kaggle_run_record.json`). No deviation from the design above.
- **What "higher resolution" was, as recorded at inference.** Gemma with pan-and-scan: three 896 x 896 views (the
  whole image and two sub-views) in place of one, about 1,156 input tokens against 617, peak memory 5,041 MB. Qwen: the
  first listed factor, 1.4, completed on the first task and was used throughout (1344 x 1008 pixels, about 2,080 input
  tokens against 1,236, peak memory 12,481 MB of the card's 14,912 MB). The factor 1.25 was not needed and not tried.
- **Gemma 3 4B, 4-bit, pan-and-scan against its own full-image baseline:**
  - Recognition 21 against 15 of 30: +20.0 points [+3.2, +38.2]; 7 tasks gained, 1 lost; exact McNemar p = 0.070. By
    the rule fixed above (interval excludes zero) this is stated as a difference. The exact test does not reach 0.05
    and the comparisons are not adjusted, so it is reported as a difference worth testing again, not an established
    one. By question type: object colour 13 against 9 of 15, object type 8 against 6 of 15.
  - Geometric 17 against 19 of 40 (none gained, 2 lost): no detectable change. Correct abstention 0 of 20 both ways.
  - One reply to every answerable robot-passage question ("yes") and every answerable stated-width question ("no"),
    with pan-and-scan and without.
- **Option order, Gemma 3 4B, 4-bit.** Robot passage: "yes" with the options listed `yes / no` and "no" with `no / yes`
  in 14 of 14 tasks, so the reply is the first-listed option, as for the bfloat16 configuration in the first run. This
  is the configuration that answered "yes" to all 32 held-out robot-passage questions. Stated-width passage: "no" in
  both orders in 15 of 15, so there the reply keeps the word.
- **Qwen2.5-VL-7B, 4-bit, upsampled 1.4x against its full-image baseline:** recognition 28 against 25 of 30
  (+10.0 points [-3.3, +25.9]), geometric 13 against 16 of 40 (-7.5 points [-23.1, +5.9]), correct abstention 12
  against 11 of 20 (+5.0 points [-11.1, +21.7]). No detectable change in any of the three.
- **Two sessions of one configuration.** Qwen's `full` condition returned identical reply text on 90 of 90 tasks in the
  first run and in this one (greedy decoding, a Tesla T4 and the same library versions in both sessions).
- **Implication for comparability.** Protocols v4 and v5 used the checkpoint's default preprocessing: pan-and-scan
  off, one 896 x 896 view. If the recognition difference is real, Gemma's recognition score depends on that setting.
  No held-out number is changed by this. A result obtained with pan-and-scan on would need its own protocol, frozen
  before any held-out request, and would not be comparable number for number with v4 or v5.
- **Still not run:** the crop conditions for the 4-bit Gemma configuration (so pan-and-scan and the oracle crop are
  not compared within one configuration); higher resolution for the bfloat16 Gemma configuration (does not fit a
  16 GB T4); any condition for the reference model; a repetition of the Gemma comparison.
- The cost estimate above was about two hours; the run took 1.94 hours (Gemma 40 minutes, Qwen 66 minutes for the
  main steps).
