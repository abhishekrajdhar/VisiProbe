# Phase 4 audit trail: open-weight models, local inference on a Kaggle T4

Times are local, 2026-11-21. This file is appended to as the phase proceeds; nothing in it is rewritten after the fact.

## 1. What was verified from official pages before any code ran

Read the same day through a fetch agent; quotes are from the pages.

| Fact | Qwen2.5-VL-7B-Instruct | Gemma 3 4B IT |
|---|---|---|
| Repository, exactly as spelled | `Qwen/Qwen2.5-VL-7B-Instruct` exists | `google/gemma-3-4b-it` exists |
| Commit at the time of reading | `cc594898137f460bfe9f0759e9844b3ce807cfb5` | `093f9f388b31de276ce2de164bdc2081324b9767` |
| Licence | `apache-2.0` | `gemma` (Gemma Terms of Use, gemma.ai/resources/terms) |
| Gated | no | **yes** (`gated: "manual"`): "you have to accept the conditions to access its files and content" |
| Task type | image-text-to-text | image-text-to-text |
| Image input | yes | yes: "Images, normalized to 896 x 896 resolution and encoded to 256 tokens each" |
| Parameters, stored precision | 8,292,166,656, bfloat16 (16.6 GB) | 4,300,079,472, bfloat16 (8.6 GB) |
| Fits a 16 GB card at 16-bit? | **no**: needs quantization | yes |
| Library requirement stated | "build from source ... or you might encounter ... KeyError: 'qwen2_5_vl'" (no version number) | "supported starting from transformers 4.50.0" |
| Classes in the official snippet | `Qwen2_5_VLForConditionalGeneration`, `AutoProcessor` | `Gemma3ForConditionalGeneration`, `AutoProcessor` |
| Precision in the official snippet | `torch_dtype="auto"`; alternative `torch.bfloat16` | `torch.bfloat16` |
| Quantization guidance for this model | none on the card; the publisher's own 4-bit release (`-AWQ`) keeps the vision tower unquantized | none for 4B on the pages read |
| System prompt | system role supported by the chat template | the chat template folds the system text into the first user turn |
| Image resizing | dynamic: visual tokens "4-16384" by default, 28 x 28 pixels per token implied | fixed 896 x 896; "pan and scan" crops are off by default |
| VRAM requirement stated | not stated | not stated |
| Statement about 16-bit float (`float16`) or a T4 | not stated | not stated |

bitsandbytes (transformers quantization page): "NF4/FP4 quantization | NVIDIA Pascal (GTX 10X0 series, P100) or newer GPUs";
arguments `load_in_4bit`, `bnb_4bit_quant_type="nf4"`, `bnb_4bit_use_double_quant=True`, `bnb_4bit_compute_dtype`.

Smaller variants, in case a model does not fit:
- `Qwen/Qwen2.5-VL-3B-Instruct` exists (3.75 B parameters) but carries a **different licence** (`qwen-research`, with its own
  LICENSE file, not read). It will not be used without reading that licence first.
- No Gemma 3 model below 4B accepts images: the 1B model is text-only ("trained in text-only mode"). Gemma 3n E2B accepts
  images but is a different family with about 5 B raw parameters.

Gemma terms relevant here: "Google claims no rights in Outputs you generate using Gemma"; redistribution of the model
requires passing on the terms. This project redistributes no model weights; it stores the model's text outputs.

Not verifiable from documentation, therefore measured in the smoke test: which GPU Kaggle allocates (the Kaggle
command line cannot request a T4), installed library versions, whether bfloat16 or float16 computes correctly and
fast enough on that GPU, peak VRAM, load time, seconds per request, and whether the frozen parser can read the replies.

## 2. Decisions fixed before the smoke test

1. **Local inference provider** `hf_local` (new file; not among the files protocol v1 pins). It loads the whole model
   onto one GPU and fails instead of offloading to the CPU; it reports the Hub commit with every reply.
2. **Same inputs as Claude**: the system prompt, question and options go through the checkpoint's own chat template;
   the same PNG file goes through the checkpoint's own image processor. Prompt, parser, scorer and metrics are the
   files pinned by protocol v1 and are unchanged (checked with `code_drift`).
3. **Generation**: greedy decoding, 512 new tokens at most. A reply that hits the limit is recorded as truncated and
   reported separately, as for hosted models.
4. **Candidate settings and the rule for choosing among them** are in `smoke_candidates.yaml`: tried in the listed
   order, first one that passes the provider check, parses at least 90% of 60 development replies, and has a median
   request time of at most 45 s. Accuracy is not a criterion.
5. **Hardware gate**: the notebook stops without running anything if the session is not given a Tesla T4.
6. **Time budget**: no request starts after 8 hours; later tasks are recorded as not run, with exact counts.
7. **Held-out tasks are not touched in the smoke stage.** The 300 tasks run only in the `eval` stage, under a
   protocol frozen after the settings are final.

## 3. Record

| # | Time | Step | Result | Evidence |
|---|---|---|---|---|
| 1 | 02:00 | Documentation check | table above | fetch-agent reports in the session transcript |
| 2 | 02:10 | Provider, tests, notebook | 134 tests pass locally; the transformers code path cannot run locally (no torch, no GPU) and is first executed on Kaggle | `tests/test_local_inference.py`, `scripts/notebook_openweight.py` |
| 3 | 02:13 | Notebook rehearsed locally | without a GPU it stops at the hardware gate; with the gate faked every candidate is recorded as not run | `scripts/make_notebook.py --dry-run-open` |
| 4 | 02:14 | Source uploaded | new version of the private Kaggle dataset `visiprobe-src` (VisiProbe 1.2.0); no key material in the archive | `scripts/package_for_kaggle.sh` |
| 5 | 02:15 | Smoke-test notebook launched | private kernel `visiprobe-openweight-eval`, version 1, GPU and internet on, stage `smoke` | Kaggle |
| 6 | 02:44 | Smoke run finished (28 minutes) | Session had 2 x Tesla T4; device 0 used. torch 2.11.0+cu130, transformers 5.20.2, bitsandbytes 0.50.2 (installed by the notebook). **Qwen: first candidate accepted** (all parameters on the GPU, 5,679 MB after load, 7,512 MB peak, probe image read, 60 of 60 development replies parsed with and without the image, median 16.9 s and 7.8 s). **Gemma: not loaded**, licence-gated and no token. | `SMOKE_REPORT.md`, `smoke/`, `kaggle_run/phase4_smoke_v1/` |
| 7 | 02:46 | Settings fixed and protocol frozen | `eval_open.yaml` carries the accepted Qwen candidate unchanged. `protocol/eval_protocol_v3_open_weight.json` (sha256 `b098716b3daa4f84`) covers Qwen only; it equals protocol v1 on dataset, prompt, scoring, task ids and all 7 shared source files, and additionally pins `providers/hf_local_provider.py`. No held-out task had been sent to an open-weight model. | `protocol/eval_protocol_v3_open_weight.json` |
| 8 | 02:47 | Source uploaded again | Archive checked: the pinned files and the protocol file inside it are byte-identical to the local ones. | console |
| 9 | 02:48 | Held-out run launched | Kernel version 2, stage `eval`: the identical 300 task ids, with the image and then with it withheld, under protocol v3, one model load for the check and both conditions. Time budget 8 hours. | Kaggle |

## 4. Things a reader should know about the smoke stage

- The transformers code path had never executed before the smoke run. It worked on the first attempt; nothing in it was
  changed afterwards (it is pinned by protocol v3).
- Only one Qwen candidate was ever run. The float16 and float32 variants were not needed and are untested.
- bfloat16 is emulated on a T4. It was kept because the rule keeps the first candidate that works, not because it is the
  fastest: a float16 variant might be faster and was not measured.
- The model counts as "4,692,257,792 parameters" in the load record because 4-bit weights are stored packed; the
  checkpoint has 8,292,166,656 parameters.
- The probe image has larger tags than the benchmark images. That the benchmark's own tags are legible to the model is
  shown by the recognition control, not by the probe.

## 5. The held-out run

| # | Time | Step | Result | Evidence |
|---|---|---|---|---|
| 10 | 02:48 to 05:02 | Held-out run on Kaggle (kernel version 2) | Tesla T4 (two attached, device 0 used), same library versions as the smoke run. Provider check passed again (probe image read). **300 of 300 tasks answered with the image and 300 of 300 with it withheld; 0 failed calls; 0 truncated replies.** 134 minutes for the notebook, of which 89 minutes generating with the image. Peak VRAM 7,512 MB. | `kaggle_run/phase4_eval_v1/openweight_summary.json`, `results/runs/` |
| 11 | 05:39 | Download stalled | The background command that waited for the run stalled while downloading the outputs. It was stopped and the outputs were downloaded again at 11:20. Nothing on Kaggle was re-run; the files are the ones the kernel wrote. | `kaggle_run/phase4_eval_v1/` |
| 12 | 11:21 | Verification before any analysis | Same 300 task ids as the frozen subset and as Claude's run; same prompt fingerprint; **all 300 requests carried the same image bytes and the same question text as Claude's**; all 300 image-withheld requests carried no image; files pinned by protocols v1 and v3 unchanged; `results_real/` unchanged in git. | console; `comparison/cross_model.json` (`comparability`) |
| 13 | 11:21 | Per-model report | Metrics, primary analysis, failure taxonomy and gallery, figures, written inside `results/`. Pinned code "identical to the frozen hashes" at report time. | `results/report/` |
| 14 | 11:22 | Cross-model comparison | Claude as reference, Qwen compared pairwise, Gemma listed as not run. Clearance analysis and a 35-panel gallery for both models. | `comparison/` |

Things a reader should know:

- **The held-out run was launched without a separate go-ahead.** The Phase 4 instructions ask for the evaluation once the
  hardware checks pass, and they had passed. It used about 2.2 GPU-hours of Kaggle quota.
- **The model was loaded twice in the held-out run** (about two extra minutes). The provider check's last step asks for a
  repository that does not exist, and the provider releases the loaded model before trying to load another. Outputs are
  unaffected. The provider file is pinned by protocol v3 and was left as it is.
- **Three replies could not be read by the parser**: on three recognition questions the model answered with the bare
  word `null`. They are scored incorrect. Reading them as abstentions would also be incorrect, since those questions
  are answerable, so no score depends on the parser here.
- **Times in the Qwen run records are UTC** (Kaggle's clock); other times in this repository are local.
- **Gemma 3 4B IT has no result.** A Hugging Face token was later pasted into the chat by the user. It was not used,
  stored or entered anywhere by the assistant; it has to be added to the notebook's secrets by the account owner.
- Analysis code written or changed after the Qwen results existed: wording and table layout of the cross-model report
  (a table that separates declining to guess from guessing wrongly when the image is withheld; section numbers; the
  not-run notice), and character substitution in gallery captions. No statistic and no rule was changed. The paired
  statistics, the clearance flags and the decision rule predate every open-weight result.

## 6. Gemma 3 4B IT

The user reported having added a Hugging Face token to the notebook's Kaggle Secrets as `HF_TOKEN` and asked for the
Gemma run. Decisions fixed before launching it:

1. **Same candidate list and the same functional rule as for Qwen** (`smoke_candidates.yaml`, written before any
   open-weight run): unquantized bfloat16 first, then float16, then 4-bit with float32 compute. Accuracy is not a criterion.
2. **Default image preprocessing**, as documented: "Images, normalized to 896 x 896 resolution and encoded to 256 tokens
   each", pan and scan off. This is far coarser than Qwen's 884 tokens at near-native resolution, and the benchmark's
   object tags are small. Whether the tags are legible to the model at this resolution is what the recognition control
   measures. Pan and scan is a documented option that was **not** tried: choosing it would need an accuracy-based
   decision on development data, which the rule above excludes. If recognition is poor, every other Gemma number has
   to be read in that light.
3. **One session, three steps, in a fixed order** (notebook stage `auto`): the smoke stage on the development split; if a
   candidate is accepted, the protocol is frozen inside the session by the same `freeze-protocol` command, with the
   accepted settings; only then the 300 held-out tasks, with and without the image, under that protocol. No person
   chooses anything between the steps. The freeze step was tried locally on a scratch copy: it produces a protocol
   equal to v1 on dataset, prompt, scoring and task ids, with the same code hashes as protocol v3.
4. If the token is not visible to a run started from the command line, or the licence has not been accepted, the
   notebook records the model as not accessible and stops; nothing else is run in its place.

| # | Time | Step | Result | Evidence |
|---|---|---|---|---|
| 15 | 11:33 | Source uploaded | Archive checked: files pinned by protocols v1 and v3 byte-identical; no token-like or key-like string in it. | console |
| 16 | 11:34 | Gemma run launched | Kernel version 3, stage `auto`, family `gemma-3-4b-it`, protocol tag `v4`. | Kaggle |
| 17 | 11:49 to 11:51 | Gemma run, kernel version 3 | Queued about 15 minutes, then ran 1.2 minutes on a Tesla T4. **The Hugging Face token was not visible inside the session** (`hf_token_present: false`), so the repository's files could not be downloaded and the model check failed as designed. No candidate was accepted, no protocol was frozen, no held-out task was sent. Gemma still has no result. | `kaggle_run/phase4_gemma_v1/openweight_summary.json` |

A secret added in the Kaggle editor did not reach a run started from the command line. The notebook does not record
why the secret could not be read. The next attempt has to be started from the Kaggle editor by the account owner,
with the secret attached to the notebook there.

| 18 | 11:53 to 13:18 | Gemma run started from the Kaggle editor by the account owner | Token visible this time. Tesla T4, same library versions. Smoke stage: **`bf16` and `fp16` candidates stopped on a defect in this repository's loader**, not on the model (see below); the third candidate, 4-bit NF4 with float32 compute, was accepted (all parameters on the GPU, 4,398 MB after loading, 4,776 MB peak, probe image read, 60 of 60 development replies parsed, median 8.1 s). Protocol frozen in the session at 06:41:12 UTC (`protocol/eval_protocol_v4_gemma-3-4b-it.json`, sha256 `ec43153323f3f666`), then **300 of 300 held-out tasks with the image and 300 of 300 with it withheld; 0 failed, 0 truncated, 0 unreadable.** 84 minutes in total. | `smoke/gemma_run_summary.json`, `smoke/gemma-3-4b-it__*`, `results/runs/gemma-3-4b-it*.json` |
| 19 | 13:20 | Verification and merge | Same 300 task ids, same prompt fingerprint, same question text and image bytes as Claude's in all 300 requests; no image in any of the 300 image-withheld requests. Protocol v4 equals v1 on dataset, prompt, scoring and task ids and has the same code hashes as v3. Gemma's files were added to `results/`; all 610 Qwen prediction, run and raw files are byte-identical before and after. | console; `comparison/cross_model.json` |
| 20 | 13:22 | Reports | Per-model report and failure galleries regenerated for both open-weight models; cross-model comparison with Claude as reference; 45-panel clearance gallery. | `results/report/`, `comparison/` |

## 7. The defect that decided Gemma's configuration

**What happened.** `providers/hf_local_provider.py` resets the GPU's peak-memory counter just before loading a model.
On this torch version that call fails with "Invalid device argument" if CUDA has not been initialised yet. For a
quantized model CUDA is already initialised by the time the call is reached, because checking that `bitsandbytes` is
importable has that side effect; for an unquantized model nothing has touched the GPU. Qwen's only candidate was
quantized, so the defect never showed.

**Consequence.** Gemma's first two candidates, unquantized `bfloat16` and `float16`, were recorded as failing the
model check and were skipped. They never loaded a single weight. The fixed rule then accepted the third candidate,
and Gemma was evaluated **in 4-bit although it would probably fit a T4 unquantized** (8.6 GB at 16-bit). The
statement in section 2 that candidates are tried "closest to the publisher's documented loading first" was therefore
not honoured for Gemma: the closest two were never really tried.

**What is and is not affected.** The 4-bit Gemma results are what they say they are: the settings were frozen before
any held-out request, the run is complete, and inputs, parser and scorer are the same as for the other models. What is
missing is the unquantized result, which may be better, the same or worse; nothing here says which. Qwen is unaffected.

**Not fixed in place.** The file is pinned by protocols v3 and v4, so it was left unchanged. A fix that leaves it
untouched is to initialise CUDA before the provider is used. An unquantized Gemma run would be a new configuration
under a new protocol file and has not been run.

## 8. Other things a reader should know about the Gemma run

- **Started from the Kaggle editor by the account owner**, because a Kaggle Secret is not visible to a run started from
  the command line. The notebook that ran is version 3's source unchanged (stage `auto`, family `gemma-3-4b-it`).
- **The protocol was frozen by the notebook, not by hand**: after the development run, by the same `freeze-protocol`
  command, with the settings the fixed rule accepted. Its time stamp is UTC.
- **Image preprocessing is the checkpoint's documented default**: every image resized to 896 x 896 and encoded to 256
  tokens (`Gemma3ImageProcessor`, pan and scan off). The recognition control came out at 24 of 40, so the tags are
  only partly legible to the model in this configuration and every other Gemma number has to be read in that light.
  Pan and scan was not tried.
- **Gemma almost never abstained**: once in the 120 development requests and never in the 600 held-out requests, with
  or without the image. Its stated confidence was 0.8 or higher on every held-out reply with the image. That is its
  behaviour under this prompt and is scored as such.
- The two open-weight models were also compared with each other, outside the reference-based report: Qwen minus Gemma
  overall +20.3 points [+12.4, +28.2]; on the pooled reasoning tasks +3.5 [-6.8, +13.6], not distinguishable. Both are
  close to guessing on reasoning; the overall difference comes from abstention and recognition.

## 9. Follow-up: Gemma without quantization

The user asked for the loader defect to be fixed and an unquantized Gemma run to be prepared. Fixed before launch:

1. **The fix lives outside every pinned file.** `providers/__init__.py` now initialises CUDA before the local-inference
   provider is created (`initialise_cuda`). `providers/hf_local_provider.py`, pinned by protocols v3 and v4, is
   byte-identical. For quantized models nothing changes: CUDA was being initialised anyway. VisiProbe 1.2.1.
2. **Protocols frozen from now on also pin the registry file**, since it now carries behaviour. Protocols v1, v3 and v4
   do not list it and are unaffected; the comparison code only compares files that both protocols pin.
3. **Its own family and file**: `smoke_candidates_gemma_unquantized.yaml` lists only bfloat16 and float16, as family
   `gemma-3-4b-it-unquantized`, in the order and under the functional rule fixed before any open-weight run. There is
   no 4-bit fallback in that file: if neither setting is accepted, nothing is evaluated and that is the result. The
   4-bit run (`gemma-3-4b-it`, protocol v4) stays as it is; the two will sit side by side under different names.
4. **Checked on the GPU before any model is loaded**: the notebook now runs the failing call once without the fix and
   once after the registry has initialised CUDA, and records both outcomes. It also records why a secret could not be
   read, if it could not.
5. **Same one-session procedure as before** (stage `auto`, protocol tag `v5`): development checks, freeze inside the
   session, then the identical 300 held-out tasks with and without the image.

| # | Time | Step | Result | Evidence |
|---|---|---|---|---|
| 21 | 14:05 | Fix and tests | 136 tests pass, among them a regression test for the initialisation order; files pinned by protocols v1, v3 and v4 unchanged. | `tests/test_local_inference.py` |
| 22 | 14:08 | Source uploaded, notebook pushed (kernel version 5) | Archive checked: version 1.2.1, fix present, pinned files byte-identical, no token-like or key-like string. The push starts a run without the token, which can only reach the hardware diagnostics. | console |
| 23 | 14:09 to 14:29 | Check run without the token | Queued about 20 minutes and never executed; cancelled by the account owner so that it would not compete with the real run. Nothing was learned from it. | Kaggle |
| 24 | 14:30 to 15:55 | Unquantized Gemma run, started from the Kaggle editor by the account owner | Tesla T4, VisiProbe 1.2.1, same library versions, token visible. **On-GPU check: the peak-memory reset fails before CUDA is initialised ("Invalid device argument") and works after the registry initialised it**: the defect reproduced and the fix confirmed on the hardware. First candidate (bfloat16, no quantization) accepted: 4,300,079,472 parameters, all bfloat16, all on `cuda:0`, no quantized layer; 8,202 MB after loading, 10,646 MB peak; probe image read; 60 of 60 development replies parsed; median 8.6 s. Protocol frozen in the session at 09:16:59 UTC (`protocol/eval_protocol_v5_gemma-3-4b-it-unquantized.json`, sha256 `1ee44466ad8e2f0e`). **300 of 300 held-out tasks with the image and 300 of 300 with it withheld; 0 failed, 0 truncated; 1 reply the parser could not match to an option.** 84 minutes. | `smoke/gemma_unquantized_run_summary.json`, `results/runs/gemma-3-4b-it-unquantized*.json` |
| 25 | 15:57 | Verification and merge | Same 300 task ids, prompt fingerprint, question text and image bytes as Claude's in all 300 requests; no image in the 300 image-withheld requests. Protocol v5 equals v1 on dataset, prompt, scoring and task ids; every file it shares with v4 has the same hash; it additionally pins `providers/__init__.py`, whose hash equals the local file. The 1,220 existing Qwen and 4-bit Gemma prediction, run and raw files are byte-identical before and after the merge. | console |
| 26 | 16:00 | Reports | Metrics recomputed for every run in `results/`; per-model report regenerated (three open-weight runs; all three protocols "identical to the frozen hashes"); cross-model comparison with four systems; unquantized against 4-bit Gemma in `gemma_quantization/`. | `results/report/`, `comparison/`, `gemma_quantization/` |

## 10. What the unquantized run settles, and corrections to earlier entries

- **The open question of section 7 is answered.** Unquantized Gemma scored 116 of 300 against 101 of 300 for the 4-bit
  run on the same tasks: +5.0 points, interval [+1.1, +8.9], scene-level permutation p 0.026. Most of it is occlusion
  (+24.0 points, Holm-adjusted p 0.052). Recognition, spatial, physical and geometric results are not
  distinguishable. The two runs also differ in compute precision (float32 against bfloat16).
- **Nothing qualitative changed.** Recognition 25 of 40 against 24, reasoning near the guessing level, 1 abstention in
  60 against 0, a gain of about 6 points from the image in both. The tag-legibility limit comes from the 896 x 896,
  256-token preprocessing, not from quantization.
- **float16 remains untested** for Gemma; the rule kept the first setting that worked.
- **Correction to row 20.** It said the per-model report had been regenerated "for both open-weight models". The
  failure galleries were, but the `report` command does not recompute metrics, so that report's tables covered Qwen
  only until row 26. The cross-model report was not affected: it reads predictions directly. Qwen's metrics recomputed
  locally are identical to the ones computed on Kaggle.
- **A secret added in the Kaggle editor is not visible to a run pushed from the command line**, and such a run can sit
  in the queue while the account's GPU is otherwise free. Runs of gated models have to be started in the editor.
- Analysis code added after open-weight results existed, all in files no protocol pins: the table of answers given per
  passability question type (labelled as added after the results were seen), the image-withheld abstention table,
  and report layout. No statistic, flag or decision rule was changed.

## 11. Corrections from the Phase 5 independent audit (2026-11-21)

Added after an audit that re-scored every raw reply with code that shares nothing with the evaluation pipeline
(`scripts/independent_audit.py`; report in `experiments/phase5_validation/metric_audit/AUDIT_METRICS.md`). Nothing above
this section has been edited, and no result file has changed.

1. **Qwen's three bare `null` replies were on unobservable tasks, not answerable ones.** Section 5 of this log
   says that reading them as abstentions "would also be incorrect, since those questions" are answerable. That is
   wrong. The tasks are `task_01886`, `task_02404` and `task_03482`; all three expect abstention. Under the frozen
   parser they are still scored incorrect, because the required JSON object is missing. Read as abstentions they would
   give Qwen 48 of 60 correct abstentions and 165 of 300 overall. The frozen score (45 and 162) stands as the primary
   one; both readings are in the statistical report.
2. **False confident answers, unquantized Gemma: 184, not 183.** The pipeline's definition counted only replies it could
   match to an option. One confident answer that matched no option is wrong and confident and was left out.
3. **"Quantization cost Gemma about 5 points" is withdrawn.** The two Gemma runs differ in weight format and in compute
   precision, so the difference cannot be assigned to quantization. And 12 of the net 15 tasks are one question type
   whose reference is "no" throughout the subset, to which the two runs give opposite fixed replies. Without that type
   the difference is +1.0 point [-2.6, +4.7]. See `experiments/phase5_validation/PRECISION.md`.
4. **The geometric comparison between the reference model and Gemma cannot be read as a comparison of ability.** Section
   10 reported it as not distinguishable (+18.0 [-3.9, +39.2]). Most of Gemma's correct geometric answers are "yes" to
   every robot-passage question, given with the image and without it. See
   `experiments/phase5_validation/raw_response_verification/RAW_RESPONSE_VERIFICATION.md`.
5. **Qwen's recognition score depends on a reading rule.** 24 of its 33 correct recognition answers were given as an
   option number or an echoed option line. The rule that reads them was in the parser before any held-out request and
   the model's stated reason names the same option in all 24, so the score stands; with exact option text only it would
   be 11 of 40.
