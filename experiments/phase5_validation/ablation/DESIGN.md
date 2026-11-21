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
  peaks at 10.6 GB and two at 13.1 GB on a card with 14.6 GB usable. The smoke step showed the failure on its three tasks
  and the run went on, as designed: only a failure of the plain `full` request stops a model. The 90 failures are
  stored and counted, and the report gives the condition no accuracy.
- **What would fit, not run:** pan-and-scan under the 4-bit Gemma configuration (4.8 GB at one view), paired with its
  own full-image baseline under that configuration; a smaller upsampling factor for Qwen. Either is a new run.
- Software on the session: torch 2.11.0+cu130, transformers 5.20.2, bitsandbytes 0.50.2 (`results/kaggle_run_record.json`).
