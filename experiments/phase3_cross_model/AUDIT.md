# Phase 3 audit trail: cross-model comparison

All times are local, 2026-11-21. Files named here are in this folder unless a path says otherwise.

## Outcome in one paragraph

The second model, `gemini-4-carbon`, **was not evaluated**. Its identifier is real and visible to the account, and the
request reaches the service, but the Google project behind the supplied key is on the free tier and that tier's quota
for this model is zero. The run was stopped at the provider smoke test. No other model was substituted, no held-out
task was sent to Gemini, and nothing belonging to the Claude pilot was changed. What could be built without Gemini
output was built and tested: quota-aware Gemini client, paired-comparison code with a fixed analysis plan, the
geometric clearance investigation (run on the Claude results), a gallery, a dashboard page and the report generator.

## Record

| # | Time | Step | Result | Evidence |
|---|---|---|---|---|
| 1 | 01:28 | Key present? | `GEMINI_API_KEY` set in `.env` (value never printed, logged or stored) | console |
| 2 | 01:28 | First experiment intact? | Protocol v1 pinned files unchanged; working tree clean at commit `68b9ed5` | `visiprobe.evaluation.protocol.code_drift` |
| 3 | 01:29 | Model identifier against the account | `GET /v1beta/models` lists 65 models, among them `models/gemini-4-carbon` ("Gemini 4 Carbon", `generateContent` supported, thinking supported) | `gemini_dev/provider_checks.json`, step `model_identifier` |
| 4 | 01:30 | Model identifier against documentation | aistudio.google.com/docs/models: "Our strongest reasoning model ..."; modalities include Image; default thinking level medium. Pricing page: "Gemini 4 Carbon is not available on the Free tier." Rate-limit numbers are shown only in AI Studio. | documentation read through a fetch agent; quotes in `eval_gemini.yaml` |
| 5 | 01:31 | Smoke test, attempt 1 | **Failed at the request step: HTTP 429.** The client did not yet tell quota kinds apart, so it retried: 10 requests in total (5 attempts in each of two steps), all rejected. One further request with a deliberately invalid model id returned 404, as intended. | `audit/smoke_attempt_1_before_quota_handling/` |
| 6 | 01:33 | Diagnostic request | One text-only request to record the complete error. `RESOURCE_EXHAUSTED`; four quota violations, all `limit: 0` for `gemini-4-carbon` on the free tier (requests per minute and per day, input tokens per minute and per day). | `audit/gemini_4_carbon_quota_error.json` |
| 7 | 01:34 | Client change | `providers/gemini_provider.py` now reads the quota detail: zero quota and exhausted daily quota are not retried and stop further requests for that model; per-minute limits are retried after the delay the service gives. Tested against the error body from step 6. This file is not pinned by protocol v1. | `tests/test_real_eval_stack.py` (4 tests) |
| 8 | 01:35 | Smoke test, attempt 2 | Failed at the same step, cleanly: **one** request, classified `no_quota`, the follow-up step refused locally without sending. | `gemini_dev/provider_checks.json`, `gemini_dev/provider_check/gemini-4-carbon/logs/api_failures.jsonl` |
| 9 | 01:35 | Decision | Evaluation stopped. No substitution, no protocol change. | this file |
| 10 | 01:36 to 01:46 | Analysis code written before any Gemini result | `evaluation/compare.py`, `clearance.py`, `compare_report.py`, `cli compare`, dashboard page; 14 new tests; file hashes recorded | `audit/analysis_code_before_second_model.json` |
| 11 | 01:43 | Comparison command run | Status `not_comparable`; report states that Gemini has no results. Clearance investigation and 14-panel gallery produced for Claude alone. | `comparison/` |

Requests sent to Google in total: 1 model-list call, 3 model lookups, 12 rejected `generateContent` calls for
`gemini-4-carbon` (10 in row 5, 1 in row 6, 1 in row 8) and 2 calls with a deliberately invalid model id. No task,
image or question from the held-out or development set was sent at all: the rejected requests carried only the
generated probe image (two coloured rectangles with random tags) or a one-line text.

Pricing and tier facts read from aistudio.google.com/docs/pricing and /docs/rate-limits on the same day, for the
decision that is now open: paid price for `gemini-4-carbon` "$2.00" input and "$10.00" output per million tokens
"through November 30, 2026", then "$4.00" and "$20.00"; output "including thinking tokens". Moving a project from
Free to Tier 1 means "Set up and link an active billing account" and "will typically take effect instantly". On the
free tier, content is "used to improve our products"; on the paid tier it is not.

## What was not touched

| Item | Check |
|---|---|
| `protocol/eval_protocol_v1.json` | unchanged in git; content hash `fe6dd7fd89d33b7c...` recorded in `audit/analysis_code_before_second_model.json` |
| Files pinned by protocol v1 (`prompts.py`, `parsing.py`, `runner.py`, `metrics.py`, `failures.py`, `subsets.py`, `providers/base.py`, `providers/anthropic_provider.py`) | `code_drift` reports none changed |
| `results_real/` (Claude raw replies, predictions, metrics, report) | unchanged in git; prediction-file hashes recorded in the same audit file. A test asserts that `compare_runs` writes nothing into model A's folder. |
| Task selection | `protocol/subsets/test_pilot_300_seed7.json` unchanged; the comparison refuses to call two runs comparable unless their task ids are identical |

## Decisions made here, and why

1. **Gemini settings** (`eval_gemini.yaml`): thinking level MEDIUM (documented default for this model, and the
   counterpart of Claude's medium effort), 16,000 output tokens (the same budget as Claude), no sampling parameters,
   default media resolution. These are provisional until the model answers the development tasks; they are frozen in
   protocol v2 only after that.
2. **Throughput settings** (`rpm`, `concurrency`) are not part of any protocol and may be adjusted to the account's limits.
3. **Paired analysis plan** is written into the code (`compare.PLAN`) and printed in the report: primary comparison,
   decision rule, secondary family with Holm adjustment, exploratory items. It was fixed before any Gemini result.
4. **Clearance flags** ("potentially ambiguous" rules) were fixed after reading Claude's errors and before any
   Gemini result. With respect to Claude they are post hoc; the report says so.

## Not done

- Gemini smoke test passed: **no**. Image transmission to Gemini verified: **no** (no request was accepted).
- Gemini raw results, cross-model comparison, paired statistics on two models: **none exist**.
- Protocol v2 for Gemini: **not frozen**; it will be frozen only after the provider check and a development-split run.
