# Evaluation reproducibility report

| Run | Kind | Status | Model id | Version reported by API | Tasks | Scored | Failed | Subset | Task-list hash | Prompt | Finished |
|---|---|---|---|---|---:|---:|---:|---|---|---|---|
| claude-opus-5-5 | real | completed | `claude-opus-5-5` | claude-opus-5-5 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T01:02:40 |
| claude-opus-5-5__blind | real (image withheld) | completed | `claude-opus-5-5` | claude-opus-5-5 | 300 | 300 | 0  | test_pilot_300_seed7 | `e63e4133fe249880` | v1 `4a048bd5b1a2` | 2026-11-21T01:10:12 |

Frozen protocol `protocol/eval_protocol_v1.json` (sha256 `fe6dd7fd89d33b7c`, frozen 2026-11-21T00:54:31, VisiProbe 1.1.0): models claude-opus-5-5; prompt v1 `4a048bd5b1a2`; subset test_pilot_300_seed7. Request, parsing, scoring and metric code at report time: **identical to the frozen hashes**.

Pre-specified primary analysis: per model: accuracy on the recognition control minus accuracy on the four reasoning capabilities, both corrected for chance, answerable tasks only, 95% bootstrap interval clustered by base scene. Everything else is exploratory.

Provider smoke checks: claude-opus-5-5: passed; gpt-6.2-astra: NOT passed (credentials); gemini-4-carbon: NOT passed (credentials).

Dataset: version 1.0, config hash `ee01acc36cef`, 4065 tasks. Raw responses: `results_real/raw_responses/<run>/<task_id>.json`; parsed predictions: `results_real/predictions/<run>.jsonl`; failed calls: `results_real/logs/api_failures.jsonl`.
