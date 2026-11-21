# Phase 4: open-weight vision-language models, local inference on a Kaggle T4

**Status, 2026-11-21.** Two open-weight models were evaluated on the identical 300 held-out task ids of Claude's
protocol v1, with and without the image, by local inference on one Kaggle Tesla T4. Both runs are complete: **300 of
300 tasks in both conditions, no failed calls, for each model.**

- `Qwen/Qwen2.5-VL-7B-Instruct`, 4-bit (needed to fit the card), protocol v3.
- `google/gemma-3-4b-it`, **4-bit, although it would probably fit unquantized**: its two unquantized settings stopped on
  a defect in this repository's loader and were never actually tested (see "The Gemma configuration" below), protocol v4.

The Claude pilot (`results_real/`, `protocol/eval_protocol_v1.json`) is read-only here and unchanged.

| Path | Content |
|---|---|
| [`comparison/CROSS_MODEL_REPORT.md`](comparison/CROSS_MODEL_REPORT.md) | **The cross-model report**: provenance, results, paired comparisons, clearance analysis, limits |
| `comparison/geometric_gallery/` | 45 panels: every clearance item at least one model misjudged, measured gap drawn |
| `results/` | Raw replies, predictions, run records and failure galleries (`results/failures/<model>/`) of both open-weight models; per-model report |
| [`SMOKE_REPORT.md`](SMOKE_REPORT.md), `smoke/` | Hardware and compatibility smoke test on the development split |
| `smoke_candidates.yaml`, `eval_open.yaml` | Candidate settings and the rule for choosing; the settings that were evaluated |
| [`AUDIT.md`](AUDIT.md) | What was verified from documentation, every step taken, and what a reader should know |
| `../../protocol/eval_protocol_v3_open_weight.json` | Frozen protocol for the Qwen run (sha256 `b098716b3daa4f84`) |
| `../../protocol/eval_protocol_v4_gemma-3-4b-it.json` | Frozen protocol for the Gemma run (sha256 `ec43153323f3f666`), frozen inside the Kaggle session |

## How each model was run

| Item | Qwen2.5-VL-7B-Instruct | Gemma 3 4B IT |
|---|---|---|
| Checkpoint | `Qwen/Qwen2.5-VL-7B-Instruct`, commit `cc594898137f460bfe9f0759e9844b3ce807cfb5` | `google/gemma-3-4b-it`, commit `093f9f388b31de276ce2de164bdc2081324b9767` |
| Licence | Apache-2.0, not gated | Gemma Terms of Use, gated (accepted by the account owner) |
| Quantization | 4-bit bitsandbytes NF4, double quantization, bfloat16 compute; vision tower and output head unquantized; 358 layers quantized | 4-bit bitsandbytes NF4, double quantization, float32 compute; 400 layers quantized |
| Why this setting | 16.6 GB at 16-bit does not fit a 16 GB card | the unquantized settings were never tested because of a loader defect; see below |
| Hardware | Tesla T4, one GPU, every parameter on the GPU | Tesla T4, one GPU, every parameter on the GPU |
| Memory | 5,679 MB after loading, 7,512 MB peak | 4,398 MB after loading, 4,776 MB peak |
| Speed | median 17.8 s per request with the image, 8.0 s without; 134 minutes in all | median 8.2 s with the image, 4.7 s without; 84 minutes in all, development stage included |
| Image preprocessing (the checkpoint's own) | near-native resolution: 960 x 720 becomes a 52 x 68 patch grid, 884 visual tokens | every image resized to 896 x 896 and encoded to 256 tokens; pan and scan off |
| Generation | greedy, at most 512 new tokens; checkpoint's repetition penalty 1.05 in effect | greedy, at most 512 new tokens |
| Libraries | transformers 5.20.2, torch 2.11.0+cu130, bitsandbytes 0.50.2, accelerate 1.15.0, Python 3.13.16 | the same |
| Inputs | same system prompt, question, options and PNG bytes as Claude in all 300 requests (verified per request) | the same |
| Parser, scorer, metrics | the files pinned by protocol v1, byte-identical | the same |

## The Gemma configuration: what was and was not tested

The settings to try were fixed in advance, least modified first: unquantized bfloat16, unquantized float16, then 4-bit.
The first two **stopped inside this repository's loader with "Invalid device argument", before any weight was loaded**:
the loader reset a GPU memory counter before the GPU had been initialised, which only happens when no quantization
library has been loaded. That is a defect in the loader, not a property of Gemma or of the T4. The fixed rule then
accepted the third setting.

So the Gemma numbers below are for **4-bit Gemma 3 4B IT**. The unquantized model, which would probably fit the card
(8.6 GB at 16-bit), has not been run; it may score better, the same or worse. The loader file is pinned by protocols
v3 and v4 and was left unchanged. Details: `AUDIT.md`, section 7.

## Results on the 300 held-out tasks

Brackets are Wilson 95% intervals. Differences are paired with Claude (same tasks), with intervals that resample
whole scenes; every model was scored on all 300 tasks.

| Measure | Claude Opus 5.5 | Qwen2.5-VL-7B (4-bit) | Gemma 3 4B (4-bit) |
|---|---|---|---|
| **Overall** (primary) | 93.0% (279/300) | 54.0% [48.4, 59.6] (162/300) | 33.7% [28.6, 39.2] (101/300) |
| Recognition control | 100% (40/40) | 82.5% [68.0, 91.2] (33/40) | 60.0% [44.6, 73.7] (24/40) |
| Spatial | 100% (50/50) | 62.0% (31/50) | 58.0% (29/50) |
| Physical | 98.0% (49/50) | 52.0% (26/50) | 36.0% (18/50) |
| Occlusion | 92.0% (46/50) | 24.0% (12/50) | 14.0% (7/50) |
| Geometric clearance | 72.0% (36/50) | 30.0% (15/50) | 46.0% (23/50) |
| Reasoning, pooled (guessing gives about 38%) | 90.5% (181/200) | 42.0% (84/200) | 38.5% (77/200) |
| Correct abstention (unobservable) | 96.7% (58/60) | 75.0% (45/60) | 0% (0/60) |
| False confident answers (lower is better) | 1.0% (3/300) | 31.7% (95/300) | 66.3% (199/300) |
| Abstained on answerable tasks | 0.4% (1/240) | 16.2% (39/240) | 0% (0/240) |
| Image withheld, answerable tasks correct | 31.2% (75/240) | 8.8% (21/240), abstained on 193 | 35.8% (86/240) |

Paired with Claude (difference in points, 95% interval, scene-level permutation p):

| Measure | Claude minus Qwen | Claude minus Gemma |
|---|---|---|
| **Overall** (primary) | +39.0 [+32.8, +45.0], p <0.0001 | +59.3 [+53.3, +65.5], p <0.0001 |
| Recognition control | +17.5 [+7.5, +30.0], p 0.015 | +40.0 [+25.0, +55.0], p <0.0001 |
| Spatial | +38.0 [+23.6, +53.2], p 0.0001 | +42.0 [+26.5, +57.7], p <0.0001 |
| Physical | +46.0 [+30.8, +62.0], p <0.0001 | +62.0 [+46.8, +76.9], p <0.0001 |
| Occlusion | +68.0 [+54.0, +82.0], p <0.0001 | +78.0 [+66.0, +90.0], p <0.0001 |
| Geometric clearance | +42.0 [+21.1, +60.0], p 0.0008 | +26.0 [+4.0, +48.1], p 0.048 |
| Correct abstention | +21.7 [+11.7, +32.2], p 0.0004 | +96.7 [+91.5, +100], p <0.0001 |
| False confident answers | -30.7 [-35.7, -25.4], p <0.0001 | -65.3 [-71.2, -59.7], p <0.0001 |

Every interval excludes zero; Claude minus Gemma on geometric clearance is the one borderline row (interval from +4
points, Holm-adjusted p 0.048).

What the comparison shows, and how far it goes:

- **On these tasks, as configured, Claude Opus 5.5 scored higher than both open-weight models on every measure.**
- **Recognition without reasoning, in both open-weight models.** Qwen recognised 33 of 40 tagged objects and Gemma 24
  of 40, both well above the 25% that guessing gives; on the reasoning questions both are at about the guessing level
  (Qwen 84 of 200, Gemma 77 of 200, guessing about 77). Chance-corrected recognition minus reasoning: Qwen +0.71
  [+0.50, +0.89], Gemma +0.46 [+0.22, +0.70], Claude +0.15 [+0.10, +0.22]. The benchmark's hypothesis holds for all
  three and far more strongly for the two open-weight models.
- **Gemma's answers barely depend on the image.** With the image it answered 101 of 240 answerable tasks correctly,
  without it 86 (+6.2 points, interval [+0.4, +12.6]). Claude gains 61 points from the image and Qwen 40.
- **Gemma did not abstain**: 0 of 60 unobservable tasks, and none of the 600 held-out requests, although the prompt
  describes when to abstain. Every one of its replies with the image carried a stated confidence of 0.8 or more, so
  two thirds of all its replies are confident wrong answers.
- **Gemma's recognition result limits how its other numbers can be read.** Its processor reduces every image to 896 x
  896 pixels and 256 tokens, and it identified the tagged object in only 24 of 40 control questions. A reasoning
  question about an object whose tag the model cannot read cannot be answered by reasoning. For Gemma the benchmark is
  partly measuring whether the tags are legible in this configuration.
- **The two open-weight models against each other** (outside the reference-based report): Qwen minus Gemma overall +20.3
  points [+12.4, +28.2], but on the pooled reasoning tasks +3.5 [-6.8, +13.6], not distinguishable. The overall
  difference comes from abstention (45 against 0) and recognition (+22.5 [+5.0, +40.0]).
- **Without the image the models behave differently.** The control prompt says the image is withheld on purpose and asks
  for a best guess "and do not abstain". Claude and Gemma guessed on every task; Qwen abstained on 193 of 240 answerable
  tasks despite that instruction, and was right 21 times in the 47 it did answer.
- **Not a statement about model size.** The three systems differ in training, architecture, parameter count, numerical
  precision and quantization, image preprocessing and reasoning budget at once. Both open-weight models ran in 4-bit.
  Nothing here attributes a difference to any one of those properties.

## Geometric clearance (exploratory)

33 answerable passability questions and 13 clearance-bin questions. Counts are small.

| | Claude Opus 5.5 | Qwen2.5-VL-7B (4-bit) | Gemma 3 4B (4-bit) |
|---|---|---|---|
| Passability correct | 22 of 33 | 12 of 33 | 19 of 33 |
| False fail (gap wide enough, answered "no") | 10 of 26 | 11 of 26 | 9 of 26 |
| False pass (gap too narrow, answered "yes") | 0 of 7 | 2 of 7 | 5 of 7 |
| Abstained on a passability question | 1 | 8 | 0 |
| Answered "yes" | 16 of 33 | 11 of 33 | 22 of 33 |
| Robot in the scene defines the width (`robot_passage`) | 14 of 22 | 3 of 22 | 17 of 22 |
| Width stated in the question (`passage_numeric`) | 8 of 11 | 9 of 11 | 2 of 11 |
| Gap up to 20% above the requirement | 0 of 3 | 1 of 3 | 2 of 3 |
| 20 to 50% above | 5 of 11 | 5 of 11 | 6 of 11 |
| 50 to 100% above | 7 of 8 | 3 of 8 | 5 of 8 |
| More than double | 4 of 4 | 0 of 4 | 4 of 4 |
| Gap too narrow (below the requirement) | 6 of 7 | 3 of 7 | 2 of 7 |
| Gap runs across the image | 10 of 11 | 7 of 11 | 2 of 11 |
| Gap at an intermediate angle | 8 of 11 | 2 of 11 | 9 of 11 |
| Gap points away from the camera | 4 of 11 | 3 of 11 | 8 of 11 |
| Both objects at least 90% visible | 9 of 15 | 5 of 15 | 8 of 15 |
| One object 50 to 90% visible | 11 of 16 | 7 of 16 | 9 of 16 |
| Error rate near the threshold / away from it | 6 of 12 / 5 of 21 | 5 of 12 / 16 of 21 | 9 of 12 / 5 of 21 |
| Clearance bins correct | 10 of 13 | 3 of 10 answered | 2 of 13 |
| Bin errors: narrower / wider than the truth | 3 / 0 | 4 / 3 | 9 / 2 |
| Same gap asked twice, answered differently | 3 of 9 | 3 of 9 | 0 of 9 |

- **The two open-weight models do not judge the gap at all.** Each gives one answer per question type, whatever the gap:

  | Question type (reference yes / no) | Claude | Qwen | Gemma |
  |---|---|---|---|
  | Width read from the robot in the image (17 / 5) | 10 yes, 11 no, 1 abstained | 0 yes, 14 no, 8 abstained | 22 yes, 0 no |
  | Width stated in the question (9 / 2) | 6 yes, 5 no | 11 yes, 0 no | 0 yes, 11 no |

  Their passability scores (12 and 19 of 33) are therefore the share of questions for which that constant answer
  happens to be right, and **every row of the table above that breaks Qwen's or Gemma's score down by margin, angle or
  visibility reflects the answer key, not the model.** Only Claude's rows describe a judgement.
- **Claude judges the gap, with a one-sided error.** It never passes a gap that is too narrow; its errors are refusals
  of passable gaps near the threshold or seen end-on.
- **Passability accuracy alone hides all of this.** Claude against Gemma on passability is not distinguishable (+9.1
  points, interval [-18.9, +38.7], permutation p 0.70), although one model measures and the other says "yes" to every
  robot question: 0 of 7 false passes against 5 of 7. For a robot the false pass is the costly error. Claude against
  Qwen: +30.3 points, interval [+3.4, +53.1], permutation p 0.063; borderline.
- **No item was missed by all three models.** Claude and Qwen both missed 7 passability items, Claude and Gemma 4 (all
  four flagged as potentially ambiguous: near the threshold or foreshortened).
- No human has answered these questions, so nothing here establishes which items are ambiguous.

## Reproduction

```bash
# 1. smoke stage on Kaggle (development split): hardware gate, candidate settings, VRAM, latency, parsing
VISIPROBE_OPEN_STAGE=smoke python scripts/make_notebook.py
scripts/package_for_kaggle.sh && cp dist/visiprobe-src.zip dist/kaggle/dataset/ && kaggle datasets version -p dist/kaggle/dataset -m "source"
mkdir -p dist/kaggle/kernel_openweight && cp notebooks/visiprobe_openweight_kaggle.ipynb dist/kaggle/kernel_openweight/ && cp notebooks/kernel-metadata.openweight.json dist/kaggle/kernel_openweight/kernel-metadata.json
kaggle kernels push -p dist/kaggle/kernel_openweight
kaggle kernels output abhishekrajdhardubey/visiprobe-openweight-eval -p kaggle_run/phase4_smoke_v1

# 2. freeze the settings the smoke stage accepted (already done; the file is never overwritten)
visiprobe freeze-protocol --config configs/v3.yaml --eval-config experiments/phase4_open_weight/eval_open.yaml --models qwen2.5-vl-7b-instruct --subset protocol/subsets/test_pilot_300_seed7.json --out protocol/eval_protocol_v3_open_weight.json

# 3. held-out stage on Kaggle: the identical 300 task ids, with and without the image
VISIPROBE_OPEN_STAGE=eval python scripts/make_notebook.py      # then package, upload and push as in step 1
kaggle kernels output abhishekrajdhardubey/visiprobe-openweight-eval -p kaggle_run/phase4_eval_v1
unzip -o kaggle_run/phase4_eval_v1/openweight_results.zip -d experiments/phase4_open_weight/results

# 3b. a licence-gated model (Gemma): one session that runs the smoke stage, freezes the accepted settings, then runs
#     the held-out tasks. It must be started from the Kaggle editor by the account owner ("Save & Run All"), with a
#     Kaggle Secret named HF_TOKEN attached to the notebook: a secret is not visible to a run pushed from the command line.
VISIPROBE_OPEN_STAGE=auto VISIPROBE_OPEN_FAMILIES=gemma-3-4b-it VISIPROBE_OPEN_PROTOCOL_TAG=v4 python scripts/make_notebook.py
#     package, upload and push as in step 1, then start the run in the editor; afterwards:
kaggle kernels output abhishekrajdhardubey/visiprobe-openweight-eval -p kaggle_run/phase4_gemma_v2
#     copy protocols/eval_protocol_v4_gemma-3-4b-it.json to protocol/ and add the files of openweight_results.zip to results/

# 4. analysis (CPU only)
visiprobe report --config configs/v3.yaml --eval-config experiments/phase4_open_weight/eval_open.yaml
visiprobe cross-model --config configs/v3.yaml --reference "claude-opus-5-5=results_real:claude-opus-5-5" \
    --model "qwen2.5-vl-7b-instruct=experiments/phase4_open_weight/results:qwen2.5-vl-7b-instruct" \
    --model "gemma-3-4b-it=experiments/phase4_open_weight/results:gemma-3-4b-it" --out experiments/phase4_open_weight/comparison
visiprobe dashboard --config configs/v3.yaml                  # page "Model Comparison"
```

On any machine with a 16 GB CUDA GPU, step 3 is one command:

```bash
visiprobe evaluate --config configs/v3.yaml --eval-config experiments/phase4_open_weight/eval_open.yaml --models qwen2.5-vl-7b-instruct --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v3_open_weight.json --check-first --also-blind
```

The Kaggle command line cannot request a specific GPU; the notebook stops without running anything if the session is
not given a Tesla T4.
