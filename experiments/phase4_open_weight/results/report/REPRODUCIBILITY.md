# Evaluation reproducibility report

| Run | Kind | Status | Model id | Version reported by API | Tasks | Scored | Failed | Subset | Task-list hash | Prompt | Finished |
|---|---|---|---|---|---:|---:|---:|---|---|---|---|
| gemma-3-4b-it-unquantized | real | completed | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T10:01:48 |
| gemma-3-4b-it-unquantized__blind | real (image withheld) | completed | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T10:24:58 |
| gemma-3-4b-it | real | completed | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T07:23:29 |
| gemma-3-4b-it__blind | real (image withheld) | completed | `google/gemma-3-4b-it` | google/gemma-3-4b-it@093f9f388b31de276ce2de164bdc2081324b9767 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T07:48:25 |
| qwen2.5-vl-7b-instruct | real | completed | `Qwen/Qwen2.5-VL-7B-Instruct` | Qwen/Qwen2.5-VL-7B-Instruct@cc594898137f460bfe9f0759e9844b3ce807cfb5 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-20T22:51:45 |
| qwen2.5-vl-7b-instruct__blind | real (image withheld) | completed | `Qwen/Qwen2.5-VL-7B-Instruct` | Qwen/Qwen2.5-VL-7B-Instruct@cc594898137f460bfe9f0759e9844b3ce807cfb5 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-20T23:32:16 |

Frozen protocol `protocol/eval_protocol_v3_open_weight.json` (sha256 `b098716b3daa4f84`, frozen 2026-11-21T02:46:00, VisiProbe 1.2.0): models qwen2.5-vl-7b-instruct; prompt v1 `4a048bd5b1a2`; subset test_pilot_300_seed7. Request, parsing, scoring and metric code at report time: **identical to the frozen hashes**.

Pre-specified primary analysis: per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, both corrected for chance, answerable tasks only, 95% bootstrap interval clustered by base scene. Everything else is exploratory.

Frozen protocol `protocol/eval_protocol_v4_gemma-3-4b-it.json` (sha256 `ec43153323f3f666`, frozen 2026-11-21T06:41:12, VisiProbe 1.2.0): models gemma-3-4b-it; prompt v1 `4a048bd5b1a2`; subset test_pilot_300_seed7. Request, parsing, scoring and metric code at report time: **identical to the frozen hashes**.

Pre-specified primary analysis: per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, both corrected for chance, answerable tasks only, 95% bootstrap interval clustered by base scene. Everything else is exploratory.

Frozen protocol `protocol/eval_protocol_v5_gemma-3-4b-it-unquantized.json` (sha256 `1ee44466ad8e2f0e`, frozen 2026-11-21T09:16:59, VisiProbe 1.2.1): models gemma-3-4b-it-unquantized; prompt v1 `4a048bd5b1a2`; subset test_pilot_300_seed7. Request, parsing, scoring and metric code at report time: **identical to the frozen hashes**.

Pre-specified primary analysis: per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, both corrected for chance, answerable tasks only, 95% bootstrap interval clustered by base scene. Everything else is exploratory.

Provider smoke checks: qwen2.5-vl-7b-instruct: passed; gemma-3-4b-it: passed; gemma-3-4b-it-unquantized: passed.

Dataset: version 1.0, config hash `ee01acc36cef`, 4065 tasks. Raw responses: `experiments/phase4_open_weight/results/raw_responses/<run>/<task_id>.json`; parsed predictions: `experiments/phase4_open_weight/results/predictions/<run>.jsonl`; failed calls: `experiments/phase4_open_weight/results/logs/api_failures.jsonl`.
