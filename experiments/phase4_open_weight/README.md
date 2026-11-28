# Phase 4: open-weight vision-language models, local inference on a Kaggle T4

**Status, 2026-11-21.** Open-weight models were evaluated on the identical 300 held-out task ids of Claude's protocol
v1, with and without the image, by local inference on one Kaggle Tesla T4. Three runs, all complete: **300 of 300
tasks in both conditions, no failed calls, in each.**

- `Qwen/Qwen2.5-VL-7B-Instruct`, 4-bit (needed to fit the card), protocol v3.
- `google/gemma-3-4b-it`, 4-bit, protocol v4. It ran in 4-bit because a defect in this repository's loader stopped its
  unquantized settings before they were tested.
- `google/gemma-3-4b-it`, **unquantized** (bfloat16), protocol v5, run after the defect was fixed. Reported under its
  own name, `gemma-3-4b-it-unquantized`, next to the 4-bit run.

The Claude pilot (`results_real/`, `protocol/eval_protocol_v1.json`) is read-only here and unchanged.

| Path | Content |
|---|---|
| [`comparison/CROSS_MODEL_REPORT.md`](comparison/CROSS_MODEL_REPORT.md) | **The cross-model report**: provenance, results, paired comparisons, clearance analysis, limits |
| `comparison/geometric_gallery/` | 45 panels: every clearance item at least one model misjudged, measured gap drawn |
| `results/` | Raw replies, predictions, run records and failure galleries (`results/failures/<model>/`) of all three open-weight runs; per-model report |
| [`SMOKE_REPORT.md`](SMOKE_REPORT.md), `smoke/` | Hardware and compatibility smoke test on the development split |
| `smoke_candidates.yaml`, `eval_open.yaml` | Candidate settings and the rule for choosing; the settings that were evaluated |
| [`AUDIT.md`](AUDIT.md) | What was verified from documentation, every step taken, and what a reader should know |
| `../../protocol/eval_protocol_v3_open_weight.json` | Frozen protocol for the Qwen run (sha256 `b098716b3daa4f84`) |
| `../../protocol/eval_protocol_v4_gemma-3-4b-it.json` | Frozen protocol for the 4-bit Gemma run (sha256 `ec43153323f3f666`), frozen inside the Kaggle session |
| `../../protocol/eval_protocol_v5_gemma-3-4b-it-unquantized.json` | Frozen protocol for the unquantized Gemma run (sha256 `1ee44466ad8e2f0e`), frozen inside the Kaggle session |
| [`gemma_quantization/COMPARISON_REPORT.md`](gemma_quantization/COMPARISON_REPORT.md) | Unquantized against 4-bit Gemma on the same tasks |

## How each model was run

| Item | Qwen2.5-VL-7B-Instruct | Gemma 3 4B IT (4-bit) | Gemma 3 4B IT (unquantized) |
|---|---|---|---|
| Checkpoint and commit | `Qwen/Qwen2.5-VL-7B-Instruct` @ `cc594898137f460bfe9f0759e9844b3ce807cfb5` | `google/gemma-3-4b-it` @ `093f9f388b31de276ce2de164bdc2081324b9767` | the same checkpoint and commit |
| Licence | Apache-2.0, not gated | Gemma Terms of Use, gated (accepted by the account owner) | the same |
| Precision | 4-bit bitsandbytes NF4, double quantization, bfloat16 compute; vision tower and output head unquantized (358 layers quantized) | 4-bit bitsandbytes NF4, double quantization, float32 compute (400 layers quantized) | bfloat16 throughout, no quantized layer (4,300,079,472 parameters) |
| Hardware | Tesla T4, one GPU, every parameter on the GPU | the same | the same |
| Memory | 5,679 MB after loading, 7,512 MB peak | 4,398 MB after loading, 4,776 MB peak | 8,202 MB after loading, 10,646 MB peak |
| Median time per request, with / without the image | 17.8 s / 8.0 s | 8.2 s / 4.7 s | 8.8 s / 4.4 s |
| Whole notebook | 134 minutes | 84 minutes, development stage included | 84 minutes, development stage included |
| Image preprocessing (the checkpoint's own) | near-native: 960 x 720 becomes a 52 x 68 patch grid, 884 visual tokens | resized to 896 x 896, 256 tokens; pan and scan off | the same |
| Generation | greedy, at most 512 new tokens; checkpoint's repetition penalty 1.05 in effect | greedy, at most 512 new tokens | the same |
| Libraries | transformers 5.20.2, torch 2.11.0+cu130, bitsandbytes 0.50.2, accelerate 1.15.0, Python 3.13.16 | the same | the same |
| VisiProbe version / protocol | 1.2.0 / v3 | 1.2.0 / v4 | 1.2.1 / v5 |
| Inputs | same system prompt, question, options and PNG bytes as Claude in all 300 requests (verified per request) | the same | the same |
| Parser, scorer, metrics | the files pinned by protocol v1, byte-identical | the same | the same |

## The Gemma configurations: what happened

The settings to try were fixed in advance, least modified first: unquantized bfloat16, unquantized float16, then 4-bit.
In the first Gemma run the first two **stopped inside this repository's loader with "Invalid device argument", before
any weight was loaded**: the loader reset a GPU memory counter before the GPU had been initialised, which only happens
when no quantization library has been loaded. That was a defect in the loader, not a property of Gemma or of the T4.
The fixed rule accepted the third setting, and Gemma was evaluated in 4-bit (protocol v4).

The defect was then fixed without touching any file a protocol pins (CUDA is initialised before the provider is used,
VisiProbe 1.2.1). The follow-up notebook first checks this on the GPU itself: the same call **fails before CUDA is
initialised and works afterwards**. The unquantized bfloat16 setting then loaded, passed the same acceptance rule on
the development tasks, and was evaluated under protocol v5. float16 was never needed and is untested.

**Unquantized against 4-bit, same checkpoint, same 300 tasks** (`gemma_quantization/`): the unquantized run scored
5.0 points higher overall (interval [+1.1, +8.9], scene-level permutation p 0.026; 28 tasks only it got right, 13
only the 4-bit run got right). Almost all of that is occlusion (+24.0 points [+10.0, +40.0], Holm-adjusted p 0.052);
recognition (+2.5 [-7.5, +12.5]), spatial, physical and geometric results are not distinguishable, and the two runs
gave the same answer on 79% of tasks. The picture described below is the same for both: quantization did not create it.
The two runs also differ in compute precision (float32 against bfloat16), so this is 4-bit-with-float32 against
unquantized-bfloat16, not quantization alone.

## Results on the 300 held-out tasks

Every model was scored on all 300 tasks. Differences are paired with Claude (same tasks), in points, with 95%
intervals that resample whole scenes and scene-level permutation p-values.

| Measure | Claude Opus 5.5 | Qwen2.5-VL-7B (4-bit) | Gemma 3 4B (4-bit) | Gemma 3 4B (unquantized) |
|---|---|---|---|---|
| **Overall** (primary) | 93.0% (279/300) | 54.0% (162/300) | 33.7% (101/300) | 38.7% (116/300) |
| Recognition control | 100.0% (40/40) | 82.5% (33/40) | 60.0% (24/40) | 62.5% (25/40) |
| Spatial | 100.0% (50/50) | 62.0% (31/50) | 58.0% (29/50) | 56.0% (28/50) |
| Physical | 98.0% (49/50) | 52.0% (26/50) | 36.0% (18/50) | 32.0% (16/50) |
| Occlusion | 92.0% (46/50) | 24.0% (12/50) | 14.0% (7/50) | 38.0% (19/50) |
| Geometric clearance | 72.0% (36/50) | 30.0% (15/50) | 46.0% (23/50) | 54.0% (27/50) |
| Reasoning, pooled (guessing gives about 38%) | 90.5% (181/200) | 42.0% (84/200) | 38.5% (77/200) | 45.0% (90/200) |
| Correct abstention (unobservable) | 96.7% (58/60) | 75.0% (45/60) | 0.0% (0/60) | 1.7% (1/60) |
| False confident answers (lower is better) | 1.0% (3/300) | 31.7% (95/300) | 66.3% (199/300) | 61.0% (183/300) |
| Abstained on answerable tasks | 0.4% (1/240) | 16.2% (39/240) | 0.0% (0/240) | 0.0% (0/240) |
| Image withheld, answerable tasks correct | 31.2% (75/240) | 8.8% (21/240) | 35.8% (86/240) | 41.2% (99/240) |

Paired with Claude:

| Measure | Claude minus Qwen | Claude minus Gemma (4-bit) | Claude minus Gemma (unquantized) |
|---|---|---|---|
| **Overall** (primary) | +39.0 [+32.8, +45.0], p <0.0001 | +59.3 [+53.3, +65.5], p <0.0001 | +54.3 [+48.9, +60.1], p <0.0001 |
| Recognition control | +17.5 [+7.5, +30.0], p 0.015 | +40.0 [+25.0, +55.0], p <0.0001 | +37.5 [+22.5, +52.5], p <0.0001 |
| Spatial | +38.0 [+23.6, +53.2], p 0.0001 | +42.0 [+26.5, +57.7], p <0.0001 | +44.0 [+28.9, +59.6], p 0.0001 |
| Physical | +46.0 [+30.8, +62.0], p <0.0001 | +62.0 [+46.8, +76.9], p <0.0001 | +66.0 [+50.0, +80.0], p <0.0001 |
| Occlusion | +68.0 [+54.0, +82.0], p <0.0001 | +78.0 [+66.0, +90.0], p <0.0001 | +54.0 [+38.0, +68.0], p <0.0001 |
| Geometric clearance | +42.0 [+21.1, +60.0], p 0.0008 | +26.0 [+4.0, +48.1], p 0.048 | +18.0 [-3.9, +39.2], p 0.167 |
| Correct abstention | +21.7 [+11.7, +32.2], p 0.0004 | +96.7 [+91.5, +100.0], p <0.0001 | +95.0 [+88.7, +100.0], p <0.0001 |
| False confident answers | -30.7 [-35.7, -25.4], p <0.0001 | -65.3 [-71.2, -59.7], p <0.0001 | -60.0 [-65.3, -54.8], p <0.0001 |

Every interval excludes zero except one: **Claude against unquantized Gemma on geometric clearance is not
distinguishable** (+18.0 [-3.9, +39.2]). The clearance section explains why that number should not be read as Gemma
judging clearances nearly as well as Claude.

What the comparison shows, and how far it goes:

- **On these tasks, as configured, Claude Opus 5.5 scored higher than every open-weight run overall and on every
  capability except the one row above.**
- **Recognition without reasoning.** Qwen recognised 33 of 40 tagged objects and Gemma 24 or 25 of 40, all well above
  the 25% that guessing gives; on the reasoning questions all three runs are at or near the guessing level of about
  77 of 200 (Qwen 84, Gemma 4-bit 77, Gemma unquantized 90). Chance-corrected recognition minus reasoning: Qwen +0.71
  [+0.50, +0.89], Gemma 4-bit +0.46 [+0.22, +0.70], Gemma unquantized +0.39 [+0.15, +0.62], Claude +0.15
  [+0.10, +0.22]. The benchmark's hypothesis holds for every system and far more strongly for the open-weight ones.
- **Gemma's answers barely depend on the image**, quantized or not: with the image 101 and 115 of 240 answerable tasks
  correct, without it 86 and 99 (+6.2 and +6.7 points). Claude gains 61 points from the image and Qwen 40.
- **Gemma does not abstain**: 0 and 1 of 60 unobservable tasks, although the prompt describes when to abstain. About
  two thirds of all its replies are wrong answers stated with confidence of 0.8 or more.
- **Gemma's recognition result limits how its other numbers can be read, and it is not a quantization effect.** Its
  processor reduces every image to 896 x 896 pixels and 256 tokens, and it identified the tagged object in 24 (4-bit)
  and 25 (unquantized) of 40 control questions. A reasoning question about an object whose tag the model cannot read
  cannot be answered by reasoning; for Gemma the benchmark partly measures tag legibility in this configuration.
- **Qwen against Gemma** (outside the reference-based report, 4-bit against 4-bit): Qwen overall +20.3 points
  [+12.4, +28.2], but on the pooled reasoning tasks +3.5 [-6.8, +13.6], not distinguishable. The overall difference
  comes from abstention (45 against 0) and recognition.
- **Without the image the models behave differently.** The control prompt says the image is withheld on purpose and asks
  for a best guess "and do not abstain". Claude and Gemma guessed; Qwen abstained on 193 of 240 answerable tasks
  despite that instruction, and was right 21 times in the 47 it did answer.
- **Not a statement about model size.** The systems differ in training, architecture, parameter count, numerical
  precision and quantization, image preprocessing and reasoning budget at once. The one controlled contrast here is
  Gemma against itself, and it concerns precision, not size.

## Geometric clearance (exploratory)

33 answerable passability questions and 13 clearance-bin questions. Counts are small.

| | Claude Opus 5.5 | Qwen2.5-VL-7B (4-bit) | Gemma 3 4B (4-bit) | Gemma 3 4B (unquantized) |
|---|---|---|---|---|
| Passability correct | 22 of 33 | 12 of 33 | 19 of 33 | 18 of 33 |
| False fail (gap wide enough, answered "no") | 10 of 26 | 11 of 26 | 9 of 26 | 8 of 26 |
| False pass (gap too narrow, answered "yes") | 0 of 7 | 2 of 7 | 5 of 7 | 7 of 7 |
| Answers where the width is read from the robot in the image (reference 17 yes, 5 no) | 10 yes, 11 no, 1 abstained | 0 yes, 14 no, 8 abstained | 22 yes, 0 no | 22 yes, 0 no |
| Answers where the width is stated in the question (reference 9 yes, 2 no) | 6 yes, 5 no | 11 yes, 0 no | 0 yes, 11 no | 3 yes, 8 no |
| Gap up to 50% above the requirement | 5 of 14 | 6 of 14 | 8 of 14 | 8 of 14 |
| Gap more than 50% above the requirement | 11 of 12 | 3 of 12 | 9 of 12 | 10 of 12 |
| Gap runs across the image / points away from the camera | 10 of 11 / 4 of 11 | 7 of 11 / 3 of 11 | 2 of 11 / 8 of 11 | 1 of 11 / 7 of 11 |
| Both objects at least 90% visible / one 50 to 90% visible | 9 of 15 / 11 of 16 | 5 of 15 / 7 of 16 | 8 of 15 / 9 of 16 | 6 of 15 / 10 of 16 |
| Clearance bins correct (of those answered) | 10 of 13 | 3 of 10 | 2 of 13 | 5 of 13 |
| Bin errors: narrower / wider than the truth | 3 / 0 | 4 / 3 | 9 / 2 | 6 / 2 |
| Same gap asked twice, answered differently | 3 of 9 | 3 of 9 | 0 of 9 | 0 of 9 |

> **Historical interpretation note (28 November 2026):** Subsequent controlled option-permutation testing found that
> Gemma and Qwen responses on tagged-robot questions were sensitive to answer position. The original results
> therefore do not establish that these models were or were not judging geometric clearance. See
> `docs/PHASE6_CLAIM_AUDIT.md` for the revised interpretation.

- **The open-weight models do not judge the gap.** Qwen and 4-bit Gemma give one constant answer per question type
  whatever the gap, and unquantized Gemma nearly so: "yes" to all 22 robot-passage questions, and "no" to 8 of the 11
  stated-width questions. Their passability scores are therefore the share of questions for which the habitual answer
  happens to be right, and **every row above that breaks an open-weight score down by margin, angle or visibility
  reflects the answer key, not the model.** Only Claude's rows describe a judgement.
- **Claude judges the gap, with a one-sided error.** It never passes a gap that is too narrow; its errors are refusals
  of passable gaps near the threshold or seen end-on.
- **Accuracy hides all of this.** Unquantized Gemma passes all seven gaps that are too narrow, Claude none, yet on
  passability the two are not distinguishable by accuracy, and on geometric clearance as a whole the paired interval
  includes zero. For a robot the false pass is the costly error.
- **No item was missed by every model.**
- No human has answered these questions, so nothing here establishes which items are ambiguous.
  *Note added 29 November 2026:* two reviewers have since checked the 71 geometric items of the held-out subset
  (`experiments/phase6_order_and_review/human_review_v2/results/HUMAN_REVIEW_RESULTS.md`). The line above is kept as
  it was written on 21 November.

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

# 3c. the same checkpoint without quantization (needs VisiProbe 1.2.1 or later, where CUDA is initialised first):
VISIPROBE_OPEN_STAGE=auto VISIPROBE_OPEN_FAMILIES=gemma-3-4b-it-unquantized VISIPROBE_OPEN_PROTOCOL_TAG=v5 \
    VISIPROBE_OPEN_CANDIDATES=smoke_candidates_gemma_unquantized.yaml python scripts/make_notebook.py
#     package, upload, push, start in the editor and collect the outputs as in step 3b

# 4. analysis (CPU only)
visiprobe metrics --eval-config experiments/phase4_open_weight/eval_open.yaml       # report does not recompute metrics
visiprobe report --config configs/v3.yaml --eval-config experiments/phase4_open_weight/eval_open.yaml
visiprobe cross-model --config configs/v3.yaml --reference "claude-opus-5-5=results_real:claude-opus-5-5" \
    --model "qwen2.5-vl-7b-instruct=experiments/phase4_open_weight/results:qwen2.5-vl-7b-instruct" \
    --model "gemma-3-4b-it=experiments/phase4_open_weight/results:gemma-3-4b-it" \
    --model "gemma-3-4b-it-unquantized=experiments/phase4_open_weight/results:gemma-3-4b-it-unquantized" \
    --out experiments/phase4_open_weight/comparison
visiprobe compare --config configs/v3.yaml --a experiments/phase4_open_weight/results --run-a gemma-3-4b-it-unquantized \
    --b experiments/phase4_open_weight/results --run-b gemma-3-4b-it --out experiments/phase4_open_weight/gemma_quantization
visiprobe dashboard --config configs/v3.yaml                  # page "Model Comparison"
```

On any machine with a 16 GB CUDA GPU, step 3 is one command:

```bash
visiprobe evaluate --config configs/v3.yaml --eval-config experiments/phase4_open_weight/eval_open.yaml --models qwen2.5-vl-7b-instruct --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v3_open_weight.json --check-first --also-blind
```

The Kaggle command line cannot request a specific GPU; the notebook stops without running anything if the session is
not given a Tesla T4.
