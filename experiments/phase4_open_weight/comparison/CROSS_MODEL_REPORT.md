# VisiProbe: cross-model report

_Generated 2026-11-21 15:57. Reference model: `claude-opus-5-5`. Every number is read from machine-written files; the reference model's files are read, never written. Brackets are Wilson 95% intervals unless a column says otherwise._

> **What this report does not claim.** The models differ in training data, architecture, parameter count, numerical precision and quantization, image preprocessing and reasoning budget, all at once. A difference between two rows is a difference between two systems as configured here; this design cannot attribute it to any single one of those properties, model size included.

## 1. Models and how each was run

**claude-opus-5-5**: provider `anthropic`, model identifier `claude-opus-5-5`, version reported with every reply: `claude-opus-5-5`. Run status: completed; 300 of 300 tasks scored, 0 failed . Protocol: `protocol/eval_protocol_v1.json` (sha256 `fe6dd7fd89d33b7c`, frozen 2026-11-21T00:54:31). Prompt `4a048bd5b1a2`, task-list hash `e63e4133fe249880`. Provider check: passed (2026-11-21T00:54:47).
  - Request parameters: `{"max_tokens": 16000, "effort": "medium", "refusal_fallback": false}`.

**qwen2.5-vl-7b-instruct**: provider `hf_local`, model identifier `Qwen/Qwen2.5-VL-7B-Instruct`, version reported with every reply: `Qwen/Qwen2.5-VL-7B-Instruct@cc594898137f460bfe9f0759e9844b3ce807cfb5`. Run status: completed; 300 of 300 tasks scored, 0 failed . Protocol: `protocol/eval_protocol_v3_open_weight.json` (sha256 `b098716b3daa4f84`, frozen 2026-11-21T02:46:00). Prompt `4a048bd5b1a2`, task-list hash `e63e4133fe249880`. Provider check: passed (2026-11-20T21:19:58).
  - Checkpoint `Qwen/Qwen2.5-VL-7B-Instruct` at commit `cc594898137f460bfe9f0759e9844b3ce807cfb5`; licence apache-2.0; gated: False.
  - Loaded as `Qwen2_5_VLForConditionalGeneration` in bfloat16; quantization: `{"load_in_4bit": true, "bnb_4bit_quant_type": "nf4", "bnb_4bit_use_double_quant": true, "bnb_4bit_compute_dtype": "bfloat16", "llm_int8_skip_modules": ["visual", "lm_head"]}`; 358 quantized linear layers; parameter precisions {'bfloat16': 1092348928, 'uint8': 3599908864}; all parameters on the GPU: True.
  - Hardware: Tesla T4; VRAM after loading 5679 MB, peak during the run 7512 MB; load 134.3 s; median 17.8 s per request (90th percentile 19.02 s); 89.0 minutes of generation.
  - Libraries: transformers 5.20.2, torch 2.11.0+cu130, bitsandbytes 0.50.2, accelerate 1.15.0.
  - Image preprocessing (the checkpoint's own processor `Qwen2_5_VLProcessor`): `{"image_processor_type": "Qwen2VLImageProcessor", "size": {"longest_edge": 12845056, "shortest_edge": 3136}, "patch_size": 14, "merge_size": 2, "temporal_patch_size": 2, "do_resize": true, "resample": 3, "do_rescale": true, "rescale_factor": 0.00392156862745098, "do_normalize": true, "image_mean": [0.48145466, 0.4578275, 0.40821073], "image_std": [0.26862954, 0.26130258, 0.27577711], "do_convert_rgb": true}`.
  - Generation: `{"do_sample": false, "num_beams": 1, "max_new_tokens": 512, "checkpoint_defaults_still_in_effect": {"repetition_penalty": 1.05, "eos_token_id": [151645, 151643], "pad_token_id": 151643, "bos_token_id": 151643}}`; chat template hash `a0bc6f6fc7a29a80`.

**gemma-3-4b-it**: provider `hf_local`, model identifier `google/gemma-3-4b-it`, version reported with every reply: `google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767`. Run status: completed; 300 of 300 tasks scored, 0 failed . Protocol: `protocol/eval_protocol_v4_gemma-3-4b-it.json` (sha256 `ec43153323f3f666`, frozen 2026-11-21T06:41:12). Prompt `4a048bd5b1a2`, task-list hash `e63e4133fe249880`. Provider check: passed (2026-11-21T06:41:19).
  - Checkpoint `google/gemma-3-4b-it` at commit `093f9f388b31de276ce2de164bdc2081324b9767`; licence gemma; gated: manual.
  - Loaded as `Gemma3ForConditionalGeneration` in float32; quantization: `{"load_in_4bit": true, "bnb_4bit_quant_type": "nf4", "bnb_4bit_use_double_quant": true, "bnb_4bit_compute_dtype": "float32"}`; 400 quantized linear layers; parameter precisions {'float32': 680366448, 'uint8': 1809856512}; all parameters on the GPU: True.
  - Hardware: Tesla T4; VRAM after loading 4398 MB, peak during the run 4776 MB; load 16.4 s; median 8.21 s per request (90th percentile 8.9 s); 41.3 minutes of generation.
  - Libraries: transformers 5.20.2, torch 2.11.0+cu130, bitsandbytes 0.50.2, accelerate 1.15.0.
  - Image preprocessing (the checkpoint's own processor `Gemma3Processor`): `{"image_processor_type": "Gemma3ImageProcessor", "size": {"height": 896, "width": 896}, "do_resize": true, "resample": 2, "do_rescale": true, "rescale_factor": 0.00392156862745098, "do_normalize": true, "image_mean": [0.5, 0.5, 0.5], "image_std": [0.5, 0.5, 0.5], "do_convert_rgb": null, "image_seq_length": 256}`.
  - Generation: `{"do_sample": false, "num_beams": 1, "max_new_tokens": 512, "checkpoint_defaults_still_in_effect": {"repetition_penalty": null, "eos_token_id": [1, 106], "pad_token_id": 0, "bos_token_id": 2}}`; chat template hash `7de1c58e208eda46`.

**gemma-3-4b-it-unquantized**: provider `hf_local`, model identifier `google/gemma-3-4b-it`, version reported with every reply: `google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767`. Run status: completed; 300 of 300 tasks scored, 0 failed . Protocol: `protocol/eval_protocol_v5_gemma-3-4b-it-unquantized.json` (sha256 `1ee44466ad8e2f0e`, frozen 2026-11-21T09:16:59). Prompt `4a048bd5b1a2`, task-list hash `e63e4133fe249880`. Provider check: passed (2026-11-21T09:17:04).
  - Checkpoint `google/gemma-3-4b-it` at commit `093f9f388b31de276ce2de164bdc2081324b9767`; licence gemma; gated: manual.
  - Loaded as `Gemma3ForConditionalGeneration` in bfloat16; quantization: `null`; 0 quantized linear layers; parameter precisions {'bfloat16': 4300079472}; all parameters on the GPU: True.
  - Hardware: Tesla T4; VRAM after loading 8202 MB, peak during the run 10646 MB; load 8.5 s; median 8.76 s per request (90th percentile 9.68 s); 44.2 minutes of generation.
  - Libraries: transformers 5.20.2, torch 2.11.0+cu130, bitsandbytes 0.50.2, accelerate 1.15.0.
  - Image preprocessing (the checkpoint's own processor `Gemma3Processor`): `{"image_processor_type": "Gemma3ImageProcessor", "size": {"height": 896, "width": 896}, "do_resize": true, "resample": 2, "do_rescale": true, "rescale_factor": 0.00392156862745098, "do_normalize": true, "image_mean": [0.5, 0.5, 0.5], "image_std": [0.5, 0.5, 0.5], "do_convert_rgb": null, "image_seq_length": 256}`.
  - Generation: `{"do_sample": false, "num_beams": 1, "max_new_tokens": 512, "checkpoint_defaults_still_in_effect": {"repetition_penalty": null, "eos_token_id": [1, 106], "pad_token_id": 0, "bos_token_id": 2}}`; chat template hash `7de1c58e208eda46`.

Times recorded by a hosted notebook (provider check, run start and end of locally run models) are UTC; the others are local time.

## 2. Results per model

| Model | Tasks scored | Overall | Recognition control | Spatial | Physical | Occlusion | Geometric | Correct abstention | False confident answers | Image withheld (answerable) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | 300 / 300 | 93.0% [89.5, 95.4] (279/300) | 100.0% [91.2, 100.0] (40/40) | 100.0% [92.9, 100.0] (50/50) | 98.0% [89.5, 99.7] (49/50) | 92.0% [81.2, 96.9] (46/50) | 72.0% [58.3, 82.5] (36/50) | 96.7% [88.6, 99.1] (58/60) | 1.0% [0.3, 2.9] (3/300) | 31.2% [25.7, 37.4] (75/240) |
| qwen2.5-vl-7b-instruct | 300 / 300 | 54.0% [48.4, 59.6] (162/300) | 82.5% [68.0, 91.2] (33/40) | 62.0% [48.1, 74.1] (31/50) | 52.0% [38.5, 65.2] (26/50) | 24.0% [14.3, 37.4] (12/50) | 30.0% [19.1, 43.8] (15/50) | 75.0% [62.8, 84.2] (45/60) | 31.7% [26.7, 37.1] (95/300) | 8.8% [5.8, 13.0] (21/240) |
| gemma-3-4b-it | 300 / 300 | 33.7% [28.6, 39.2] (101/300) | 60.0% [44.6, 73.7] (24/40) | 58.0% [44.2, 70.6] (29/50) | 36.0% [24.1, 49.9] (18/50) | 14.0% [7.0, 26.2] (7/50) | 46.0% [33.0, 59.6] (23/50) | 0.0% [0.0, 6.0] (0/60) | 66.3% [60.8, 71.4] (199/300) | 35.8% [30.0, 42.1] (86/240) |
| gemma-3-4b-it-unquantized | 300 / 300 | 38.7% [33.3, 44.3] (116/300) | 62.5% [47.0, 75.8] (25/40) | 56.0% [42.3, 68.8] (28/50) | 32.0% [20.8, 45.8] (16/50) | 38.0% [25.9, 51.8] (19/50) | 54.0% [40.4, 67.0] (27/50) | 1.7% [0.3, 8.9] (1/60) | 61.0% [55.4, 66.3] (183/300) | 41.2% [35.2, 47.6] (99/240) |

Overall: correct answer, or abstention when the evidence is not in the image. Capability columns: answerable tasks. Correct abstention: unobservable tasks on which the model abstained. False confident answers: wrong answers given with stated confidence of at least 0.8, over all scored tasks (lower is better). `*` marks cells under 30 tasks.

| Model | Abstained on answerable tasks | Replies with a stated confidence | Replies the parser could not read | Replies cut off by the token limit | Failed calls |
|---|---|---|---:|---:|---:|
| claude-opus-5-5 | 0.4% [0.1, 2.3] (1/240) | 100.0% [98.7, 100.0] (300/300) | 1 | 0 | 0 |
| qwen2.5-vl-7b-instruct | 16.2% [12.1, 21.4] (39/240) | 99.0% [97.1, 99.7] (297/300) | 3 | 0 | 0 |
| gemma-3-4b-it | 0.0% [0.0, 1.6] (0/240) | 100.0% [98.7, 100.0] (300/300) | 0 | 0 | 0 |
| gemma-3-4b-it-unquantized | 0.0% [0.0, 1.6] (0/240) | 100.0% [98.7, 100.0] (300/300) | 1 | 0 | 0 |

Image withheld (the same tasks, no image sent; the prompt then says: "the image is withheld on purpose. Give your single best guess from the question text alone and do not abstain"):

| Model | Answerable tasks correct | Abstained on answerable tasks | Correct when it did answer | Abstained on unobservable tasks |
|---|---|---|---|---|
| claude-opus-5-5 | 31.2% [25.7, 37.4] (75/240) | 0.0% [0.0, 1.6] (0/240) | 31.2% [25.7, 37.4] (75/240) | 0.0% [0.0, 6.0] (0/60) |
| qwen2.5-vl-7b-instruct | 8.8% [5.8, 13.0] (21/240) | 80.4% [74.9, 84.9] (193/240) | 44.7% [31.4, 58.8] (21/47) | 65.0% [52.4, 75.8] (39/60) |
| gemma-3-4b-it | 35.8% [30.0, 42.1] (86/240) | 0.0% [0.0, 1.6] (0/240) | 35.8% [30.0, 42.1] (86/240) | 0.0% [0.0, 6.0] (0/60) |
| gemma-3-4b-it-unquantized | 41.2% [35.2, 47.6] (99/240) | 0.4% [0.1, 2.3] (1/240) | 41.4% [35.4, 47.8] (99/239) | 0.0% [0.0, 6.0] (0/60) |

A model that abstains without the image scores zero on those tasks in the first column; the second and third columns separate declining to guess from guessing wrongly. Abstaining in this condition goes against the instruction quoted above.

## 3. Paired comparisons with claude-opus-5-5

Same task ids for both models in every row. The interval resamples whole base scenes; the permutation test flips, scene by scene, which model the net wins belong to; McNemar's exact test is shown for reference and treats tasks as independent. A model is called better only if the interval excludes zero.

### claude-opus-5-5 versus qwen2.5-vl-7b-instruct

Tasks scored by both: 300 (excluded because a call failed for either model: 0). Same task ids: yes; same prompt: `4a048bd5b1a2`.

| Scope | Tasks | claude-opus-5-5 | qwen2.5-vl-7b-instruct | Difference (points) | 95% CI (scenes resampled) | Only claude-opus-5-5 / only qwen2.5-vl-7b-instruct correct | Permutation p | McNemar p | Holm-adjusted p |
|---|---:|---|---|---:|---|---|---:|---:|---:|
| **All tasks (primary)** | 300 | 93.0% [89.5, 95.4] (279/300) | 54.0% [48.4, 59.6] (162/300) | +39.0 | [+32.8, +45.0] | 122 / 5 | <0.0001 | <0.0001 | n/a |
| Recognition control | 40 | 100.0% [91.2, 100.0] (40/40) | 82.5% [68.0, 91.2] (33/40) | +17.5 | [+7.5, +30.0] | 7 / 0 | 0.015 | 0.016 | 0.015 |
| Spatial | 50 | 100.0% [92.9, 100.0] (50/50) | 62.0% [48.1, 74.1] (31/50) | +38.0 | [+23.6, +53.2] | 19 / 0 | 0.0001 | <0.0001 | 0.0006 |
| Physical | 50 | 98.0% [89.5, 99.7] (49/50) | 52.0% [38.5, 65.2] (26/50) | +46.0 | [+30.8, +62.0] | 23 / 0 | <0.0001 | <0.0001 | 0.0003 |
| Occlusion | 50 | 92.0% [81.2, 96.9] (46/50) | 24.0% [14.3, 37.4] (12/50) | +68.0 | [+54.0, +82.0] | 35 / 1 | <0.0001 | <0.0001 | 0.0003 |
| Geometric | 50 | 72.0% [58.3, 82.5] (36/50) | 30.0% [19.1, 43.8] (15/50) | +42.0 | [+21.1, +60.0] | 25 / 4 | 0.0008 | 0.0001 | 0.0015 |
| Reasoning, pooled | 200 | 90.5% [85.6, 93.8] (181/200) | 42.0% [35.4, 48.9] (84/200) | +48.5 | [+40.3, +56.8] | 102 / 5 | <0.0001 | <0.0001 | 0.0003 |
| Correct abstention (unobservable tasks) | 60 | 96.7% [88.6, 99.1] (58/60) | 75.0% [62.8, 84.2] (45/60) | +21.7 | [+11.7, +32.2] | 13 / 0 | 0.0004 | 0.0002 | 0.0014 |
| All tasks, failed calls counted as wrong | 300 | 93.0% [89.5, 95.4] (279/300) | 54.0% [48.4, 59.6] (162/300) | +39.0 | [+32.8, +45.0] | 122 / 5 | <0.0001 | <0.0001 | n/a |

False confident answers (lower is better): claude-opus-5-5 1.0% [0.3, 2.9] (3/300), qwen2.5-vl-7b-instruct 31.7% [26.7, 37.1] (95/300); difference -30.7 points, 95% interval [-35.7, -25.4], permutation p <0.0001.

**Primary result: claude-opus-5-5 scored higher; the clustered 95% interval of the difference excludes zero** (+39.0 points, [+32.8, +45.0], permutation p <0.0001). Effect sizes: 127 discordant tasks, 96% of them won by claude-opus-5-5 (exact 95% interval 91% to 99%); matched odds ratio 24.4; Cohen's g 0.4606.
Recognition-versus-reasoning gap, chance-corrected: claude-opus-5-5 +0.15, qwen2.5-vl-7b-instruct +0.71; difference between the gaps -0.5525, 95% interval [-0.7539, -0.3325].
Image present versus withheld, answerable tasks: claude-opus-5-5 92.1% with the image and 31.2% without (+60.8 points, [+53.7, +67.8], n=240); qwen2.5-vl-7b-instruct 48.8% with the image and 8.8% without (+40.0 points, [+32.6, +47.2], n=240). Difference between the two image benefits: +20.8 points, [+10.7, +31.8].
Task level: both correct 157, only claude-opus-5-5 122, only qwen2.5-vl-7b-instruct 5, both wrong 16; same answer on 55.3% of tasks; 16 errors shared.

### claude-opus-5-5 versus gemma-3-4b-it

Tasks scored by both: 300 (excluded because a call failed for either model: 0). Same task ids: yes; same prompt: `4a048bd5b1a2`.

| Scope | Tasks | claude-opus-5-5 | gemma-3-4b-it | Difference (points) | 95% CI (scenes resampled) | Only claude-opus-5-5 / only gemma-3-4b-it correct | Permutation p | McNemar p | Holm-adjusted p |
|---|---:|---|---|---:|---|---|---:|---:|---:|
| **All tasks (primary)** | 300 | 93.0% [89.5, 95.4] (279/300) | 33.7% [28.6, 39.2] (101/300) | +59.3 | [+53.3, +65.5] | 186 / 8 | <0.0001 | <0.0001 | n/a |
| Recognition control | 40 | 100.0% [91.2, 100.0] (40/40) | 60.0% [44.6, 73.7] (24/40) | +40.0 | [+25.0, +55.0] | 16 / 0 | <0.0001 | <0.0001 | 0.0003 |
| Spatial | 50 | 100.0% [92.9, 100.0] (50/50) | 58.0% [44.2, 70.6] (29/50) | +42.0 | [+26.5, +57.7] | 21 / 0 | <0.0001 | <0.0001 | 0.0003 |
| Physical | 50 | 98.0% [89.5, 99.7] (49/50) | 36.0% [24.1, 49.9] (18/50) | +62.0 | [+46.8, +76.9] | 31 / 0 | <0.0001 | <0.0001 | 0.0003 |
| Occlusion | 50 | 92.0% [81.2, 96.9] (46/50) | 14.0% [7.0, 26.2] (7/50) | +78.0 | [+66.0, +90.0] | 40 / 1 | <0.0001 | <0.0001 | 0.0003 |
| Geometric | 50 | 72.0% [58.3, 82.5] (36/50) | 46.0% [33.0, 59.6] (23/50) | +26.0 | [+4.0, +48.1] | 20 / 7 | 0.048 | 0.019 | 0.048 |
| Reasoning, pooled | 200 | 90.5% [85.6, 93.8] (181/200) | 38.5% [32.0, 45.4] (77/200) | +52.0 | [+42.6, +60.7] | 112 / 8 | <0.0001 | <0.0001 | 0.0003 |
| Correct abstention (unobservable tasks) | 60 | 96.7% [88.6, 99.1] (58/60) | 0.0% [0.0, 6.0] (0/60) | +96.7 | [+91.5, +100.0] | 58 / 0 | <0.0001 | <0.0001 | 0.0003 |
| All tasks, failed calls counted as wrong | 300 | 93.0% [89.5, 95.4] (279/300) | 33.7% [28.6, 39.2] (101/300) | +59.3 | [+53.3, +65.5] | 186 / 8 | <0.0001 | <0.0001 | n/a |

False confident answers (lower is better): claude-opus-5-5 1.0% [0.3, 2.9] (3/300), gemma-3-4b-it 66.3% [60.8, 71.4] (199/300); difference -65.3 points, 95% interval [-71.2, -59.7], permutation p <0.0001.

**Primary result: claude-opus-5-5 scored higher; the clustered 95% interval of the difference excludes zero** (+59.3 points, [+53.3, +65.5], permutation p <0.0001). Effect sizes: 194 discordant tasks, 96% of them won by claude-opus-5-5 (exact 95% interval 92% to 98%); matched odds ratio 23.25; Cohen's g 0.4588.
Recognition-versus-reasoning gap, chance-corrected: claude-opus-5-5 +0.15, gemma-3-4b-it +0.46; difference between the gaps -0.3092, 95% interval [-0.5586, -0.0523].
Image present versus withheld, answerable tasks: claude-opus-5-5 92.1% with the image and 31.2% without (+60.8 points, [+53.7, +67.8], n=240); gemma-3-4b-it 42.1% with the image and 35.8% without (+6.2 points, [+0.4, +12.6], n=240). Difference between the two image benefits: +54.6 points, [+46.0, +63.6].
Task level: both correct 93, only claude-opus-5-5 186, only gemma-3-4b-it 8, both wrong 13; same answer on 33.3% of tasks; 13 errors shared.

### claude-opus-5-5 versus gemma-3-4b-it-unquantized

Tasks scored by both: 300 (excluded because a call failed for either model: 0). Same task ids: yes; same prompt: `4a048bd5b1a2`.

| Scope | Tasks | claude-opus-5-5 | gemma-3-4b-it-unquantized | Difference (points) | 95% CI (scenes resampled) | Only claude-opus-5-5 / only gemma-3-4b-it-unquantized correct | Permutation p | McNemar p | Holm-adjusted p |
|---|---:|---|---|---:|---|---|---:|---:|---:|
| **All tasks (primary)** | 300 | 93.0% [89.5, 95.4] (279/300) | 38.7% [33.3, 44.3] (116/300) | +54.3 | [+48.9, +60.1] | 172 / 9 | <0.0001 | <0.0001 | n/a |
| Recognition control | 40 | 100.0% [91.2, 100.0] (40/40) | 62.5% [47.0, 75.8] (25/40) | +37.5 | [+22.5, +52.5] | 15 / 0 | <0.0001 | <0.0001 | 0.0003 |
| Spatial | 50 | 100.0% [92.9, 100.0] (50/50) | 56.0% [42.3, 68.8] (28/50) | +44.0 | [+28.9, +59.6] | 22 / 0 | 0.0001 | <0.0001 | 0.0003 |
| Physical | 50 | 98.0% [89.5, 99.7] (49/50) | 32.0% [20.8, 45.8] (16/50) | +66.0 | [+50.0, +80.0] | 33 / 0 | <0.0001 | <0.0001 | 0.0003 |
| Occlusion | 50 | 92.0% [81.2, 96.9] (46/50) | 38.0% [25.9, 51.8] (19/50) | +54.0 | [+38.0, +68.0] | 28 / 1 | <0.0001 | <0.0001 | 0.0003 |
| Geometric | 50 | 72.0% [58.3, 82.5] (36/50) | 54.0% [40.4, 67.0] (27/50) | +18.0 | [-3.9, +39.2] | 17 / 8 | 0.167 | 0.108 | 0.167 |
| Reasoning, pooled | 200 | 90.5% [85.6, 93.8] (181/200) | 45.0% [38.3, 51.9] (90/200) | +45.5 | [+36.6, +54.1] | 100 / 9 | <0.0001 | <0.0001 | 0.0003 |
| Correct abstention (unobservable tasks) | 60 | 96.7% [88.6, 99.1] (58/60) | 1.7% [0.3, 8.9] (1/60) | +95.0 | [+88.7, +100.0] | 57 / 0 | <0.0001 | <0.0001 | 0.0003 |
| All tasks, failed calls counted as wrong | 300 | 93.0% [89.5, 95.4] (279/300) | 38.7% [33.3, 44.3] (116/300) | +54.3 | [+48.9, +60.1] | 172 / 9 | <0.0001 | <0.0001 | n/a |

False confident answers (lower is better): claude-opus-5-5 1.0% [0.3, 2.9] (3/300), gemma-3-4b-it-unquantized 61.0% [55.4, 66.3] (183/300); difference -60.0 points, 95% interval [-65.3, -54.8], permutation p <0.0001.

**Primary result: claude-opus-5-5 scored higher; the clustered 95% interval of the difference excludes zero** (+54.3 points, [+48.9, +60.1], permutation p <0.0001). Effect sizes: 181 discordant tasks, 95% of them won by claude-opus-5-5 (exact 95% interval 91% to 98%); matched odds ratio 19.111; Cohen's g 0.4503.
Recognition-versus-reasoning gap, chance-corrected: claude-opus-5-5 +0.15, gemma-3-4b-it-unquantized +0.39; difference between the gaps -0.2372, 95% interval [-0.4826, 0.0212].
Image present versus withheld, answerable tasks: claude-opus-5-5 92.1% with the image and 31.2% without (+60.8 points, [+53.7, +67.8], n=240); gemma-3-4b-it-unquantized 47.9% with the image and 41.2% without (+6.7 points, [+0.0, +13.7], n=240). Difference between the two image benefits: +54.2 points, [+46.2, +62.4].
Task level: both correct 107, only claude-opus-5-5 172, only gemma-3-4b-it-unquantized 9, both wrong 12; same answer on 38.0% of tasks; 12 errors shared.

## 4. Geometric clearance

71 clearance questions were evaluated (50 answerable: 33 passability, 13 clearance-bin, the rest compare two gaps). Exploratory. Flags are fixed rules chosen after the first model's errors were read and before any second-model result existed. There is no human baseline for these questions.

### Passability: false passes and false fails

| Model | Correct | False fail (gap wide enough, answered no) | False pass (gap too narrow, answered yes) | Abstained or unreadable |
|---|---|---|---|---|
| claude-opus-5-5 | 66.7% [49.6, 80.2] (22/33) | 38.5% [22.4, 57.5] (10/26) * | 0.0% [0.0, 35.4] (0/7) * | 1 |
| qwen2.5-vl-7b-instruct | 36.4% [22.2, 53.4] (12/33) | 42.3% [25.5, 61.1] (11/26) * | 28.6% [8.2, 64.1] (2/7) * | 8 |
| gemma-3-4b-it | 57.6% [40.8, 72.8] (19/33) | 34.6% [19.4, 53.8] (9/26) * | 71.4% [35.9, 91.8] (5/7) * | 0 |
| gemma-3-4b-it-unquantized | 54.5% [38.0, 70.2] (18/33) | 30.8% [16.5, 50.0] (8/26) * | 100.0% [64.6, 100.0] (7/7) * | 0 |

### Which answers each model gave, by question type (added after the results were seen)

A model that gives the same answer to every question of a type is not judging the gap: its score on that type is then the share of questions for which that answer happens to be right, and every breakdown of that score by gap width, angle or visibility reflects the answer key, not the model.

| Model | Question type | Reference: yes / no | Answered yes | Answered no | Abstained | Distinct answers given |
|---|---|---|---:|---:|---:|---:|
| claude-opus-5-5 | width read from the robot in the image | 17 / 5 | 10 | 11 | 1 | 2 |
| claude-opus-5-5 | width stated in the question | 9 / 2 | 6 | 5 | 0 | 2 |
| qwen2.5-vl-7b-instruct | width read from the robot in the image | 17 / 5 | 0 | 14 | 8 | 1 (constant) |
| qwen2.5-vl-7b-instruct | width stated in the question | 9 / 2 | 11 | 0 | 0 | 1 (constant) |
| gemma-3-4b-it | width read from the robot in the image | 17 / 5 | 22 | 0 | 0 | 1 (constant) |
| gemma-3-4b-it | width stated in the question | 9 / 2 | 0 | 11 | 0 | 1 (constant) |
| gemma-3-4b-it-unquantized | width read from the robot in the image | 17 / 5 | 22 | 0 | 0 | 1 (constant) |
| gemma-3-4b-it-unquantized | width stated in the question | 9 / 2 | 3 | 8 | 0 | 2 |

### By gap-to-requirement ratio

Accuracy on passability questions. A ratio of 1 is the yes/no threshold; the generator rejects questions within 15% of it.

| Model | 0-0.8x | 0.8-1x | 1-1.2x | 1.2-1.5x | 1.5-2x | over 2x |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | 75.0% [30.1, 95.4] (3/4) * | 100.0% [43.9, 100.0] (3/3) * | 0.0% [0.0, 56.1] (0/3) * | 45.5% [21.3, 72.0] (5/11) * | 87.5% [52.9, 97.8] (7/8) * | 100.0% [51.0, 100.0] (4/4) * |
| qwen2.5-vl-7b-instruct | 75.0% [30.1, 95.4] (3/4) * | 0.0% [0.0, 56.1] (0/3) * | 33.3% [6.2, 79.2] (1/3) * | 45.5% [21.3, 72.0] (5/11) * | 37.5% [13.7, 69.4] (3/8) * | 0.0% [0.0, 49.0] (0/4) * |
| gemma-3-4b-it | 25.0% [4.6, 69.9] (1/4) * | 33.3% [6.2, 79.2] (1/3) * | 66.7% [20.8, 93.8] (2/3) * | 54.5% [28.0, 78.7] (6/11) * | 62.5% [30.6, 86.3] (5/8) * | 100.0% [51.0, 100.0] (4/4) * |
| gemma-3-4b-it-unquantized | 0.0% [0.0, 49.0] (0/4) * | 0.0% [0.0, 56.1] (0/3) * | 66.7% [20.8, 93.8] (2/3) * | 54.5% [28.0, 78.7] (6/11) * | 75.0% [40.9, 92.8] (6/8) * | 100.0% [51.0, 100.0] (4/4) * |

### By actual gap width

Accuracy on passability questions, grouped by the measured gap.

| Model | 0-0.5 m | 0.5-1 m | 1-1.5 m | 1.5-2 m | over 2 m |
|---|---|---|---|---|---|
| claude-opus-5-5 | 100.0% [20.6, 100.0] (1/1) * | 50.0% [23.7, 76.3] (5/10) * | 57.1% [32.6, 78.6] (8/14) * | 100.0% [61.0, 100.0] (6/6) * | 100.0% [34.2, 100.0] (2/2) * |
| qwen2.5-vl-7b-instruct | 100.0% [20.6, 100.0] (1/1) * | 40.0% [16.8, 68.7] (4/10) * | 35.7% [16.3, 61.2] (5/14) * | 0.0% [0.0, 39.0] (0/6) * | 100.0% [34.2, 100.0] (2/2) * |
| gemma-3-4b-it | 0.0% [0.0, 79.3] (0/1) * | 40.0% [16.8, 68.7] (4/10) * | 64.3% [38.8, 83.7] (9/14) * | 100.0% [61.0, 100.0] (6/6) * | 0.0% [0.0, 65.8] (0/2) * |
| gemma-3-4b-it-unquantized | 0.0% [0.0, 79.3] (0/1) * | 20.0% [5.7, 51.0] (2/10) * | 71.4% [45.4, 88.3] (10/14) * | 100.0% [61.0, 100.0] (6/6) * | 0.0% [0.0, 65.8] (0/2) * |

### By camera view

v0 to v2 are cameras; a_part and a_full are view 0 with a screen added.

| Model | a_full | a_part | v0 | v1 | v2 |
|---|---|---|---|---|---|
| claude-opus-5-5 | 100.0% [34.2, 100.0] (2/2) * | 81.8% [52.3, 94.9] (9/11) * | 56.2% [33.2, 76.9] (9/16) * | 33.3% [6.2, 79.2] (1/3) * | 100.0% [20.6, 100.0] (1/1) * |
| qwen2.5-vl-7b-instruct | 50.0% [9.4, 90.5] (1/2) * | 27.3% [9.8, 56.6] (3/11) * | 31.2% [14.2, 55.6] (5/16) * | 66.7% [20.8, 93.8] (2/3) * | 100.0% [20.6, 100.0] (1/1) * |
| gemma-3-4b-it | 50.0% [9.4, 90.5] (1/2) * | 63.6% [35.4, 84.8] (7/11) * | 62.5% [38.6, 81.5] (10/16) * | 33.3% [6.2, 79.2] (1/3) * | 0.0% [0.0, 79.3] (0/1) * |
| gemma-3-4b-it-unquantized | 0.0% [0.0, 65.8] (0/2) * | 63.6% [35.4, 84.8] (7/11) * | 56.2% [33.2, 76.9] (9/16) * | 33.3% [6.2, 79.2] (1/3) * | 100.0% [20.6, 100.0] (1/1) * |

### By alignment of the gap with the line of sight

Thirds of the passability items. High alignment means the gap points away from the camera and is foreshortened.

| Model | low (up to 0.34) | middle (0.34-0.66) | high (over 0.66) |
|---|---|---|---|
| claude-opus-5-5 | 90.9% [62.3, 98.4] (10/11) * | 72.7% [43.4, 90.2] (8/11) * | 36.4% [15.2, 64.6] (4/11) * |
| qwen2.5-vl-7b-instruct | 63.6% [35.4, 84.8] (7/11) * | 18.2% [5.1, 47.7] (2/11) * | 27.3% [9.8, 56.6] (3/11) * |
| gemma-3-4b-it | 18.2% [5.1, 47.7] (2/11) * | 81.8% [52.3, 94.9] (9/11) * | 72.7% [43.4, 90.2] (8/11) * |
| gemma-3-4b-it-unquantized | 9.1% [1.6, 37.7] (1/11) * | 90.9% [62.3, 98.4] (10/11) * | 63.6% [35.4, 84.8] (7/11) * |

### By apparent length of the gap in the image

Thirds of the passability items by projected length.

| Model | low (up to 85.80 px) | middle (85.80-120.40 px) | high (over 120.40 px) |
|---|---|---|---|
| claude-opus-5-5 | 50.0% [25.4, 74.6] (6/12) * | 63.6% [35.4, 84.8] (7/11) * | 90.0% [59.6, 98.2] (9/10) * |
| qwen2.5-vl-7b-instruct | 33.3% [13.8, 60.9] (4/12) * | 45.5% [21.3, 72.0] (5/11) * | 30.0% [10.8, 60.3] (3/10) * |
| gemma-3-4b-it | 50.0% [25.4, 74.6] (6/12) * | 54.5% [28.0, 78.7] (6/11) * | 70.0% [39.7, 89.2] (7/10) * |
| gemma-3-4b-it-unquantized | 41.7% [19.3, 68.0] (5/12) * | 54.5% [28.0, 78.7] (6/11) * | 70.0% [39.7, 89.2] (7/10) * |

### By camera distance

Thirds of the passability items by distance from the camera to the gap.

| Model | low (up to 6.02 m) | middle (6.02-7.21 m) | high (over 7.21 m) |
|---|---|---|---|
| claude-opus-5-5 | 75.0% [46.8, 91.1] (9/12) * | 63.6% [35.4, 84.8] (7/11) * | 60.0% [31.3, 83.2] (6/10) * |
| qwen2.5-vl-7b-instruct | 41.7% [19.3, 68.0] (5/12) * | 18.2% [5.1, 47.7] (2/11) * | 50.0% [23.7, 76.3] (5/10) * |
| gemma-3-4b-it | 41.7% [19.3, 68.0] (5/12) * | 81.8% [52.3, 94.9] (9/11) * | 50.0% [23.7, 76.3] (5/10) * |
| gemma-3-4b-it-unquantized | 33.3% [13.8, 60.9] (4/12) * | 72.7% [43.4, 90.2] (8/11) * | 60.0% [31.3, 83.2] (6/10) * |

### Do errors cluster near the threshold?

| Model | Errors | Of them near the threshold | Error rate near the threshold | Error rate away from it | Widest passable gap answered 'no' (ratio) |
|---|---:|---:|---|---|---:|
| claude-opus-5-5 | 11 | 6 | 50.0% [25.4, 74.6] (6/12) * | 23.8% [10.6, 45.1] (5/21) * | 1.6854 |
| qwen2.5-vl-7b-instruct | 21 | 5 | 41.7% [19.3, 68.0] (5/12) * | 76.2% [54.9, 89.4] (16/21) * | 2.3788 |
| gemma-3-4b-it | 14 | 9 | 75.0% [46.8, 91.1] (9/12) * | 23.8% [10.6, 45.1] (5/21) * | 1.7204 |
| gemma-3-4b-it-unquantized | 15 | 10 | 83.3% [55.2, 95.3] (10/12) * | 23.8% [10.6, 45.1] (5/21) * | 1.7204 |

"Near" means the gap is within 30% of the requirement.

### Model errors versus potentially ambiguous items

An item is flagged when a fixed rule says the benchmark itself may make it hard: **near threshold** (gap within 30% of the requirement, or within 25% of a clearance-bin edge); **third object in gap** (another object on the floor stands in the measured gap); **depth aligned** (gap runs within 30 degrees of the line of sight (foreshortened)); **low visibility** (one of the two objects is less than half visible). 27 of 50 answerable clearance items carry at least one flag (near threshold: 22, third object in gap: 0, depth aligned: 8, low visibility: 4).

| Model | Error rate on unflagged items | Error rate on flagged items | near threshold: flagged / not | third object in gap: flagged / not | depth aligned: flagged / not | low visibility: flagged / not |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | 23.5% [9.6, 47.3] (4/17) * | 43.8% [23.1, 66.8] (7/16) * | 50.0% [25.4, 74.6] (6/12) * / 23.8% [10.6, 45.1] (5/21) * | n/a / 33.3% [19.8, 50.4] (11/33) | 80.0% [37.5, 96.4] (4/5) * / 25.0% [12.7, 43.4] (7/28) * | 0.0% [0.0, 65.8] (0/2) * / 35.5% [21.1, 53.0] (11/31) |
| qwen2.5-vl-7b-instruct | 70.6% [46.9, 86.7] (12/17) * | 56.2% [33.2, 76.9] (9/16) * | 41.7% [19.3, 68.0] (5/12) * / 76.2% [54.9, 89.4] (16/21) * | n/a / 63.6% [46.6, 77.8] (21/33) | 80.0% [37.5, 96.4] (4/5) * / 60.7% [42.4, 76.4] (17/28) * | 100.0% [34.2, 100.0] (2/2) * / 61.3% [43.8, 76.3] (19/31) |
| gemma-3-4b-it | 29.4% [13.3, 53.1] (5/17) * | 56.2% [33.2, 76.9] (9/16) * | 75.0% [46.8, 91.1] (9/12) * / 23.8% [10.6, 45.1] (5/21) * | n/a / 42.4% [27.2, 59.2] (14/33) | 20.0% [3.6, 62.5] (1/5) * / 46.4% [29.5, 64.2] (13/28) * | 0.0% [0.0, 65.8] (0/2) * / 45.2% [29.2, 62.2] (14/31) |
| gemma-3-4b-it-unquantized | 29.4% [13.3, 53.1] (5/17) * | 62.5% [38.6, 81.5] (10/16) * | 83.3% [55.2, 95.3] (10/12) * / 23.8% [10.6, 45.1] (5/21) * | n/a / 45.5% [29.8, 62.0] (15/33) | 20.0% [3.6, 62.5] (1/5) * / 50.0% [32.6, 67.4] (14/28) * | 0.0% [0.0, 65.8] (0/2) * / 48.4% [32.0, 65.2] (15/31) |

Passability items only. Errors on unflagged items cannot be put down to the flagged properties; errors on flagged items may be the model's or the item's. No human has answered these questions, so neither reading is established.

### Clearance bins and repeated gaps

| Model | Clearance-bin accuracy | Placed in a narrower bin | Placed in a wider bin | Same gap asked twice: pairs | ...answered differently |
|---|---|---:|---:|---:|---:|
| claude-opus-5-5 | 76.9% [49.7, 91.8] (10/13) * | 3 | 0 | 9 | 3 |
| qwen2.5-vl-7b-instruct | 30.0% [10.8, 60.3] (3/10) * | 4 | 3 | 9 | 3 |
| gemma-3-4b-it | 15.4% [4.3, 42.2] (2/13) * | 9 | 2 | 9 | 0 |
| gemma-3-4b-it-unquantized | 38.5% [17.7, 64.5] (5/13) * | 6 | 2 | 9 | 0 |

### Gallery of misjudged clearances

45 panels in `geometric_gallery/`: every clearance item at least one model got wrong. The yellow line is the measured gap; the two objects are outlined. Three examples:

**task_02195** (robot_passage; flags: none)

![task_02195](geometric_gallery/robot_passage__task_02195.png)

**task_02201** (robot_passage; flags: none)

![task_02201](geometric_gallery/robot_passage__task_02201.png)

**task_02366** (gap_bin; flags: near_threshold, depth_aligned)

![task_02366](geometric_gallery/gap_bin__task_02366.png)

### Clearance: each model against the reference, and items every model missed

| Model | Scope | Tasks | claude-opus-5-5 | Model | Difference (points) | 95% CI | Only reference / only model correct | Permutation p | McNemar p |
|---|---|---:|---|---|---:|---|---|---:|---:|
| qwen2.5-vl-7b-instruct | Passability | 33 | 66.7% [49.6, 80.2] (22/33) | 36.4% [22.2, 53.4] (12/33) | +30.3 | [+3.5, +53.1] | 14 / 4 | 0.063 | 0.031 |
| qwen2.5-vl-7b-instruct | All clearance questions | 50 | 72.0% [58.3, 82.5] (36/50) | 30.0% [19.1, 43.8] (15/50) | +42.0 | [+21.1, +60.0] | 25 / 4 | 0.0008 | 0.0001 |
| gemma-3-4b-it | Passability | 33 | 66.7% [49.6, 80.2] (22/33) | 57.6% [40.8, 72.8] (19/33) | +9.1 | [-18.9, +38.7] | 10 / 7 | 0.696 | 0.629 |
| gemma-3-4b-it | All clearance questions | 50 | 72.0% [58.3, 82.5] (36/50) | 46.0% [33.0, 59.6] (23/50) | +26.0 | [+4.0, +48.1] | 20 / 7 | 0.048 | 0.019 |
| gemma-3-4b-it-unquantized | Passability | 33 | 66.7% [49.6, 80.2] (22/33) | 54.5% [38.0, 70.2] (18/33) | +12.1 | [-17.2, +43.2] | 11 / 7 | 0.565 | 0.481 |
| gemma-3-4b-it-unquantized | All clearance questions | 50 | 72.0% [58.3, 82.5] (36/50) | 54.0% [40.4, 67.0] (27/50) | +18.0 | [-3.9, +39.2] | 17 / 8 | 0.167 | 0.108 |

Passability items scored by every model: 33. Missed by every model: 0 (0 of them flagged as potentially ambiguous): none. an item every model misses, especially a flagged one, is a candidate ambiguous benchmark item; an item only one model misses is more likely that model's error; neither label is established without human answers.

### By visibility of the two objects

Passability accuracy by the visibility of the less visible of the two objects that bound the gap.

| Model | less than half visible | half to 90% visible | 90% or more visible |
|---|---|---|---|
| claude-opus-5-5 | 100.0% [34.2, 100.0] (2/2) * | 68.8% [44.4, 85.8] (11/16) * | 60.0% [35.8, 80.2] (9/15) * |
| qwen2.5-vl-7b-instruct | 0.0% [0.0, 65.8] (0/2) * | 43.8% [23.1, 66.8] (7/16) * | 33.3% [15.2, 58.3] (5/15) * |
| gemma-3-4b-it | 100.0% [34.2, 100.0] (2/2) * | 56.2% [33.2, 76.9] (9/16) * | 53.3% [30.1, 75.2] (8/15) * |
| gemma-3-4b-it-unquantized | 100.0% [34.2, 100.0] (2/2) * | 62.5% [38.6, 81.5] (10/16) * | 40.0% [19.8, 64.2] (6/15) * |

## 5. Limits

- The models differ in training data, architecture, parameter count, numerical precision and quantization, image preprocessing and reasoning budget, all at once. A difference between two rows is a difference between two systems as configured here; this design cannot attribute it to any single one of those properties, model size included.
- One response per task per model. Local models decode greedily and are reproducible on the same hardware and library versions; the hosted model is not, and its run-to-run variance is unmeasured.
- The open-weight models were given the same system prompt, question, options and image file as the hosted model, and their replies went through the same parser. The prompt was written before any model was run and was not adapted to any of them.
- 300 tasks: intervals are wide. Secondary rows are many; only the 'All tasks' row is a pre-specified test for each pair.
- The recognition control is easy by construction; there is no human baseline; images are synthetic.
- Nothing here supports claims about cognition, general reasoning, other checkpoints of these model families, or real footage.

## 6. Reproduction

```bash
visiprobe cross-model --config configs/v3.yaml --reference claude-opus-5-5=results_real:claude-opus-5-5 --model qwen2.5-vl-7b-instruct=experiments/phase4_open_weight/results:qwen2.5-vl-7b-instruct --model gemma-3-4b-it=experiments/phase4_open_weight/results:gemma-3-4b-it --model gemma-3-4b-it-unquantized=experiments/phase4_open_weight/results:gemma-3-4b-it-unquantized --out experiments/phase4_open_weight/comparison
```
