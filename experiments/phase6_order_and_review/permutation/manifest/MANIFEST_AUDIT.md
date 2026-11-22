# Request-accounting audit of the permutation experiment

_No model was asked anything. The manifest is built three ways and compared: derived independently from the subset and the task file, taken from the experiment's own plan, and recorded from the runner itself with a stand-in backend that answers instantly (its replies were written to a temporary folder and deleted). Produced by `scripts/permutation_manifest.py`._

## How the numbers are derived

| Quantity | Value | Derivation |
|---|---:|---|
| Tasks | 188 | design quotas: fixed_scale 24, shuffled 62, fixed_yes_no 84, question_order 18; of which unobservable 14 |
| Tasks by number of options k | k=2: 102, k=3: 9, k=4: 61, k=5: 16 | | 
| Original requests per condition | 555 | one per cyclic rotation, so k per task: 102 x 2 + 9 x 3 + 61 x 4 + 16 x 5 |
| Repeats per condition | 188 | one per task: the dataset-order request again |
| Requests per condition | 743 | 555 + 188 |
| Conditions | 2 | image, image_withheld |
| Requests per model | 1486 | 2 x 743; of which repeats 376 |
| Requests, all models | 4458 | 3 x 1486 (gemma-3-4b-it, gemma-3-4b-it-unquantized, qwen2.5-vl-7b-instruct) |

So the repeats are 188 per condition and 376 per model, not 376 per condition.

## Checks

| # | Check | Result | Evidence |
|---|---|---|---|
| 0 | plan equals independent expectation | **pass** | 1486 planned requests equal the 1486 derived independently, in the same order |
| 1 | every rotation present | **pass** | rotations missing: 0; listed order = intended rotation: True; each option at each position once: True; rotation 0 = dataset order: True |
| 2 | repeats byte identical | **pass** | 1128 of 1128 repeats have the same payload hash, prompt strings and image bytes as their original; 1128 have an identical stored request record |
| 3 | no unintended duplicates | **FINDING** | gemma-3-4b-it/image: 555 distinct of 555; gemma-3-4b-it/image_withheld: 525 distinct of 555; gemma-3-4b-it-unquantized/image: 555 distinct of 555; gemma-3-4b-it-unquantized/image_withheld: 525 distinct of 555; qwen2.5-vl-7b-instruct/image: 555 distinct of 555; qwen2.5-vl-7b-instruct/image_withheld: 525 distinct of 555 |
| 4 | requests per task | **pass** | k originals and 1 repeat per task, per condition, per model; tasks with another count: 0 |
| 5 | arms match | **pass** | combinations in one arm only: gemma-3-4b-it 0, gemma-3-4b-it-unquantized 0, qwen2.5-vl-7b-instruct 0; image arm one image per request, withheld arm none, frozen system prompts, same user prompts in both arms |
| 6 | totals | **pass** | 4458 manifest rows = 4458 expected = runner calls recorded; per model gemma-3-4b-it 1486, gemma-3-4b-it-unquantized 1486, qwen2.5-vl-7b-instruct 1486 |
| 7 | resume | **pass** | session 1: 480 replies, 20 failures, then a crash; session 2 sent 1006 (expected 1006); completed replies unchanged: True; failures retried 20, earlier attempt kept in 20; session 3 sent 0; 1486 prediction rows, at most 1 per request |

## Finding: identical requests in the image-withheld arm

10 groups of tasks are different views of one question (same question group, same question text, same options). With the image their requests differ (different pictures); with the image withheld they are byte-identical. In each model's withheld arm 50 of 555 original requests fall in such groups, 30 of them redundant.

| Tasks | Views | Template | Question group |
|---|---|---|---|
| task_00131, task_00139 | v1, v2 | robot_passage | `s0004:robot_passage:1d5a142c8b` |
| task_00526, task_00530 | a_full, a_part | passage_numeric | `s0019:passage_numeric:218caf4809` |
| task_00665, task_00674, task_00689 | a_full, v0, v2 | robot_passage | `s0024:robot_passage:8e8d6e826b` |
| task_01069, task_01079 | a_full, v0 | passage_numeric | `s0039:passage_numeric:aaad2a4f0d` |
| task_01225, task_01231 | v1, v2 | passage_numeric | `s0044:passage_numeric:db8b026d00` |
| task_01355, task_01361 | v0, v1 | robot_passage | `s0049:robot_passage:969cf7563b` |
| task_01751, task_01754, task_01761, task_01768, task_01775 | a_full, a_part, v0, v1, v2 | robot_passage | `s0064:robot_passage:06f47e95e7` |
| task_02165, task_02187 | a_full, v2 | wider_gap | `s0079:wider_gap:23d8e55c47` |
| task_02700, task_02718 | a_full, v1 | wider_gap | `s0099:wider_gap:e45076f831` |
| task_04045, task_04050, task_04058 | a_part, v0, v1 | robot_passage | `s0149:robot_passage:a1ba008928` |

They are not a mistake in the accounting, but they are not independent observations either: greedy decoding should return the same reply to each copy. All copies come from one base scene, and every interval resamples base scenes, so the intervals already treat them as one cluster; point estimates count those questions more than once. See the report for how this is handled.

## What the repeat can and cannot show

- One repeat per task, of the dataset-order request only (rotation 0), in each condition: 188 requests per condition.
- It measures whether that exact request returns the same reply a second time. It says nothing directly about the other rotations: a reply that would change on re-asking, but only for some orders, is not detected. Using it as an estimate for all requests assumes that repeatability does not depend on the order in which the options are listed.
- With greedy decoding a difference can come only from non-deterministic computation (for example GPU kernels), not from sampling. The repeat estimates how often that happens for these prompts; it is not a measure of sampling stochasticity, of which there is none by design.
- The repeats are sent after all originals of the model. If a run is interrupted and resumed, an original and its repeat can come from different sessions; each stored record carries a session id, so the report can say which repeats were within one session.
- On Kaggle a new session starts with an empty output folder, so resuming works within one session (for example after a model process fails) or where the earlier outputs are attached; it never re-sends a request whose reply is stored.
- Differences between rotations are a separate quantity (instability across orders), measured on every task; the repeat only sets the floor below which a change across orders cannot be told from re-asking noise.

## Manifest files

| File | Rows | Expected | Originals | Repeats |
|---|---:|---:|---:|---:|
| `gemma-3-4b-it__image.csv` | 743 | 743 | 555 | 188 |
| `gemma-3-4b-it__image_withheld.csv` | 743 | 743 | 555 | 188 |
| `gemma-3-4b-it-unquantized__image.csv` | 743 | 743 | 555 | 188 |
| `gemma-3-4b-it-unquantized__image_withheld.csv` | 743 | 743 | 555 | 188 |
| `qwen2.5-vl-7b-instruct__image.csv` | 743 | 743 | 555 | 188 |
| `qwen2.5-vl-7b-instruct__image_withheld.csv` | 743 | 743 | 555 | 188 |

Columns: `request_id`, `model`, `condition`, `task_id`, `template`, `order_class`, `expected_behavior`, `k`, `expected_requests_for_task_in_condition`, `shift`, `options_as_listed`, `kind`, `original_request_id`, `image`, `image_sha256`, `system_prompt_sha256`, `user_prompt_sha256`, `payload_sha256`, `raw_reply_file`. `payload_sha256` hashes the model id, the model settings, the system prompt, the user prompt, the SHA-256 of every image file and the processor arguments: everything the backend turns into the model's input.

