# Phase 4 smoke test: open-weight models on a Kaggle T4

_Written from `kaggle_run/phase4_smoke_v1/openweight_summary.json` (Kaggle kernel `visiprobe-openweight-eval`, version 1, 2026-11-21). Development split only: no held-out task was used. Per-candidate files are in `smoke/`._

## Hardware and libraries the session actually had

| Item | Value |
|---|---|
| GPU(s) | 0, Tesla T4, 15360 MiB, 580.178.04; 1, Tesla T4, 15360 MiB, 580.178.04 |
| GPU used | device 0 only (Tesla T4, 14912 MB visible to torch, compute capability 7.5) |
| bfloat16 | native support: False; usable (emulated): True |
| CPU cores / RAM / free disk | 4 / 31.3 GB / 2514.1 GB |
| Python | 3.13.16 |
| torch | 2.11.0+cu130 (CUDA runtime 13.0) |
| transformers | 5.20.2 |
| bitsandbytes | 0.50.2 (installed by the notebook: bitsandbytes) |
| accelerate / huggingface_hub / tokenizers | 1.15.0 / 1.33.0 / 0.23.3 |
| Hugging Face token in the session | no |
| Whole notebook | 28.4 minutes |

Acceptance rule, fixed before the run: provider check passed; one probe request no slower than 40 s; at least 90% of development replies readable by the frozen parser; median request no slower than 45 s. Candidates are tried in the order listed in `smoke_candidates.yaml` and the first accepted one is kept. Accuracy is not a criterion.

## qwen2.5-vl-7b-instruct

**Selected: qwen2.5-vl-7b-instruct__nf4-bf16.**

### `qwen2.5-vl-7b-instruct__nf4-bf16`: accepted

| Check | Result |
|---|---|
| Checkpoint | `Qwen/Qwen2.5-VL-7B-Instruct` at commit `cc594898137f460bfe9f0759e9844b3ce807cfb5`; licence apache-2.0; gated: False |
| Loaded as | `Qwen2_5_VLForConditionalGeneration` with `Qwen2_5_VLProcessor`; requested precision bfloat16 |
| Quantization | `{"load_in_4bit": true, "bnb_4bit_quant_type": "nf4", "bnb_4bit_use_double_quant": true, "bnb_4bit_compute_dtype": "bfloat16", "llm_int8_skip_modules": ["visual", "lm_head"]}`; 358 linear layers quantized |
| Where the parameters are | {'cuda:0': 4692257792}; all on the GPU: **True** (no CPU fallback) |
| Stored precisions (element counts) | {'bfloat16': 1092348928, 'uint8': 3599908864} |
| Load time | 118.4 s (includes the download of the weights) |
| VRAM | 5679 MB after loading; **7512 MB peak** during the development run (of 14912 MB) |
| Probe image-question | answered in 11.887 s; expected `P32`, got `P32`: image read correctly: **True** |
| Development tasks with the image | 60 of 60 answered; status completed; failed calls 0 |
| ...parsing | parse status {'ok': 60}; finish reasons {'stop': 60} |
| ...speed | median 16.91 s per request, 90th percentile 18.31 s, slowest 18.72 s; median 2.81 generated tokens per second |
| ...tokens | 73102 input, 2864 output |
| Development tasks, image withheld | 60 of 60 answered; parse status {'ok': 60}; median 7.8 s per request |
| Image preprocessing | the checkpoint's own processor: `{"image_processor_type": "Qwen2VLImageProcessor", "size": {"longest_edge": 12845056, "shortest_edge": 3136}, "patch_size": 14, "merge_size": 2, "temporal_patch_size": 2, "do_resize": true, "resample": 3, "do_rescale": true, "rescale_factor": 0.00392156862745098, "do_normalize": true, "image_mean": [0.48145466, 0.4578275, 0.40821073], "image_std": [0.26862954, 0.26130258, 0.27577711], "do_convert_rgb": true}` |
| Generation | `{"do_sample": false, "num_beams": 1, "max_new_tokens": 512, "checkpoint_defaults_still_in_effect": {"repetition_penalty": 1.05, "eos_token_id": [151645, 151643], "pad_token_id": 151643, "bos_token_id": 151643}}` |
| Chat template hash | `a0bc6f6fc7a29a80` |

## gemma-3-4b-it

**Selected: none.** Blocked: licence-gated repository: accept the licence on the model page and supply HF_TOKEN.

### `gemma-3-4b-it__bf16`: rejected

Reason: provider check failed at: model_identifier ('google/gemma-3-4b-it' is licence-gated (gated=manual) and its files are not accessible: accept the licence on the model page with a Hugging Face account and supply that account's token in HF_TOKEN)

Model check: 'google/gemma-3-4b-it' is licence-gated (gated=manual) and its files are not accessible: accept the licence on the model page with a Hugging Face account and supply that account's token in HF_TOKEN

## What follows from this

- **Qwen2.5-VL-7B-Instruct runs on one T4 in 4-bit**, entirely on the GPU, with about half of the card's memory to spare. At the measured medians the 300 held-out tasks should take about 85 minutes with the image and 39 minutes without. Its settings are copied unchanged to `eval_open.yaml` and frozen in `protocol/eval_protocol_v3_open_weight.json`.
- bfloat16 is not native on a T4 and is emulated; it computed correctly here (probe read, all replies parsed), which is why the first candidate was kept. The float16 and float32 candidates were therefore never run.
- **Gemma 3 4B IT was not loaded in this first run.** Its repository is licence-gated and the session had no token. It was run later; see the section at the end.
- On the development tasks the model's replies were single JSON objects with a stated confidence in all 120 cases. With the image withheld it abstained on 38 of 60 tasks, where the hosted model guessed on all of them; that behaviour is recorded as it is.
- Development accuracy is not reported here: these 60 tasks exist to test the plumbing.

## Gemma 3 4B IT (second run, started from the Kaggle editor, 2026-11-21)

_From `smoke/gemma_run_summary.json`. Session: 0, Tesla T4, 15360 MiB, 580.178.04; torch 2.11.0+cu130, transformers 5.20.2, bitsandbytes 0.50.2; Hugging Face token present: True._

**Selected: gemma-3-4b-it__nf4-fp32.**

### `gemma-3-4b-it__bf16`: rejected

Stopped at the model check with `RuntimeError: Invalid device argument` raised by `torch.cuda.reset_peak_memory_stats`, inside this repository's loader, before any weight was loaded. **This is a defect in the loader, not a property of the model or of the T4**; see `AUDIT.md`, section 7. The setting is untested.

### `gemma-3-4b-it__fp16`: rejected

Stopped at the model check with `RuntimeError: Invalid device argument` raised by `torch.cuda.reset_peak_memory_stats`, inside this repository's loader, before any weight was loaded. **This is a defect in the loader, not a property of the model or of the T4**; see `AUDIT.md`, section 7. The setting is untested.

### `gemma-3-4b-it__nf4-fp32`: accepted

| Check | Result |
|---|---|
| Checkpoint | `google/gemma-3-4b-it` at commit `093f9f388b31de276ce2de164bdc2081324b9767`; licence gemma; gated: manual |
| Loaded as | `Gemma3ForConditionalGeneration` with `Gemma3Processor`; requested precision float32 |
| Quantization | `{"load_in_4bit": true, "bnb_4bit_quant_type": "nf4", "bnb_4bit_use_double_quant": true, "bnb_4bit_compute_dtype": "float32"}`; 400 linear layers quantized |
| Where the parameters are | {'cuda:0': 2490222960}; all on the GPU: **True** (no CPU fallback) |
| Load time | 61.0 s |
| VRAM | 4398 MB after loading; **4776 MB peak** |
| Probe image-question | answered in 17.167 s; expected `A73`, got `A73`: image read correctly: **True** |
| Development tasks with the image | 60 of 60 answered; parse status {'ok': 60}; median 8.12 s, 90th percentile 8.96 s |
| Development tasks, image withheld | 60 of 60 answered; parse status {'ok': 60}; median 4.86 s |
| Image preprocessing | `{"image_processor_type": "Gemma3ImageProcessor", "size": {"height": 896, "width": 896}, "do_resize": true, "resample": 2, "do_rescale": true, "rescale_factor": 0.00392156862745098, "do_normalize": true, "image_mean": [0.5, 0.5, 0.5], "image_std": [0.5, 0.5, 0.5], "do_convert_rgb": null, "image_seq_length": 256}` |
| Generation | `{"do_sample": false, "num_beams": 1, "max_new_tokens": 512, "checkpoint_defaults_still_in_effect": {"repetition_penalty": null, "eos_token_id": [1, 106], "pad_token_id": 0, "bos_token_id": 2}}` |

Held-out stage in the same session, under `protocol/eval_protocol_v4_gemma-3-4b-it.json`: 300 of 300 tasks with the image (median 8.21 s), 300 of 300 with it withheld (median 4.72 s); peak VRAM 4776 MB; 84.2 minutes for the whole notebook.

## Gemma 3 4B IT without quantization (third run, 2026-11-21, after the loader fix)

_From `smoke/gemma_unquantized_run_summary.json`. VisiProbe 1.2.1; 0, Tesla T4, 15360 MiB, 580.178.04; torch 2.11.0+cu130, transformers 5.20.2._

On-GPU check of the defect, before any model is loaded: peak-memory reset before CUDA initialisation **fails: RuntimeError: Invalid device argument**; after the provider registry initialised CUDA **works**.

### `gemma-3-4b-it-unquantized__bf16`: accepted

| Check | Result |
|---|---|
| Checkpoint | `google/gemma-3-4b-it` at commit `093f9f388b31de276ce2de164bdc2081324b9767` |
| Loaded as | `Gemma3ForConditionalGeneration`; precision bfloat16; quantized layers: 0 |
| Parameters | 4,300,079,472; precisions {'bfloat16': 4300079472}; devices {'cuda:0': 4300079472}; all on the GPU: **True** |
| Load time | 56.4 s |
| VRAM | 8202 MB after loading; **10646 MB peak** |
| Probe image-question | 9.304 s; image read correctly: **True** |
| Development tasks with the image | 60 of 60 answered; parse status {'ok': 60}; median 8.62 s, 90th percentile 9.74 s |
| Development tasks, image withheld | 60 of 60 answered; parse status {'ok': 60}; median 4.28 s |

Held-out stage in the same session, under `protocol/eval_protocol_v5_gemma-3-4b-it-unquantized.json`: 300 of 300 tasks with the image (median 8.76 s), 300 of 300 with it withheld (median 4.37 s); peak VRAM 10646 MB; 84.0 minutes for the whole notebook. bfloat16 is emulated on a T4 and was fast enough here; float16 was not run.
