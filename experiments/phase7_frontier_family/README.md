# Phase 7: the frontier Claude family on the identical 300 held-out tasks

**Status: prepared, not run.** Nothing in this folder is a result until `run.sh` has been executed; no number about
these models exists yet.

## Why

The problem statement asks to "evaluate frontier multimodal models and investigate their strengths and weaknesses".
So far one frontier model has been evaluated (Claude Opus 5.5, protocol v1), next to three open-weight configurations
(Qwen2.5-VL-7B, Gemma 3 4B in two inference configurations). Gemini was blocked by a zero free-tier quota and no OpenAI
key exists (see `experiments/phase3_cross_model/`). The configured Anthropic key reaches three more current models, so
this phase evaluates them on the same tasks:

| Model | Identifier | Confirmed by the account's model registry (2026-11-27) |
|---|---|---|
| Claude Fable 5.2 | `claude-fable-5-2` | yes |
| Claude Sonnet 5.5 | `claude-sonnet-5-5` | yes |
| Claude Haiku 5.5 | `claude-haiku-5-5` | yes |

With Claude Opus 5.5 that gives four capability tiers of one provider under identical conditions, and seven evaluated
systems in the cross-model comparison.

## Questions fixed before the run

1. **Pre-specified, as in protocol v1:** is chance-corrected accuracy on the recognition control higher than on the
   four reasoning capabilities pooled (scene-clustered 95% interval above zero), for each model?
2. Does geometric clearance remain the weakest capability for every frontier model, as it is for Claude Opus 5.5
   (36 of 50)? If a model answers it well, the benchmark's hardest family is within reach of current models; if none
   does, it is a shared limit.
3. Does abstention on unobservable tasks (Claude Opus 5.5: 58 of 60) hold across tiers, or does it fall with capability?
4. With the image withheld, do the other models also place their wrong answers on the first-listed option
   (Claude Opus 5.5: 33 of 52 where options are shuffled)? Observational only: each task is asked in one order.

Everything else read from the replies is exploratory and will be labelled so.

## What is held constant

The 300 task ids (`protocol/subsets/test_pilot_300_seed7.json`), the images, the system prompt and question format,
the parser, the scoring thresholds and the metric code (all pinned by hash in the protocol file), and the request
settings: medium reasoning effort set explicitly for every model (their defaults differ), 16,000 output tokens, no
sampling parameters, refusal fallback off so that no other model answers on a model's behalf. A refusal or a failed
call is stored and reported; it is never scored as a wrong answer.

## Procedure (`run.sh`; each step must pass before the next)

1. Provider check: one small real request per model (credentials, model id, image transmission, reply parsing).
2. 60 development tasks per model, with and without the image.
3. Gate: at least 90% of each model's development replies must be readable by the frozen parser. Otherwise the run
   stops before any held-out request. The parser is not changed for these models (it is pinned).
4. Freeze `protocol/eval_protocol_v6_frontier_family.json` (never overwritten).
5. The 300 held-out tasks per model, with the image and with it withheld (1,800 requests).
6. Metrics, failure classes and the generated report in `results/`.
7. Cross-model comparison of all seven systems against Claude Opus 5.5 in `comparison/`.

A re-run reuses every stored reply; a retried failure keeps its earlier attempt.

## Cost estimate

From the tokens measured in the Claude Opus 5.5 run on the same 600 requests (557,366 input and 117,362 output tokens)
plus 20% for the development stage, at list prices (per million tokens, cached 2026-11-03):

| Model | Input / output price | Estimate |
|---|---|---|
| Claude Fable 5.2 | $8 / $40 | about $11.0 |
| Claude Sonnet 5.5 | $2 / $10 | about $2.7 |
| Claude Haiku 5.5 | $0.10 / $0.50 | about $0.15 |
| **Total** | | **about $14** |

Output tokens include reasoning and differ by model, so the real figure can be higher: allow up to about $25. The actual
token counts are stored in each run manifest.

## Limits stated in advance

* **One provider.** Four models of one family are not a survey of frontier models; differences between providers
  cannot be read from this.
* **One run per model, one effort setting.** No variance across repeated runs is measured, and results at higher effort
  may differ.
* **The benchmark was built with a model of this family.** The pipeline, prompt and parser were written with Claude
  Fable 5.2 as the coding assistant, and the development of the prompt and parser used Claude Opus 5.5's replies on 60
  development tasks. Reference answers come from the simulator and are checked by code, never by a model, so no answer
  can leak. But the output format may suit this family better than others, which is why the readability gate and the
  per-model parse statistics are reported.
* **Ceiling.** Claude Opus 5.5 is at or near 100% on three of five task families on this subset; for models at that
  level only geometric clearance, abstention and the image-withheld control can separate them.
* The held-out 300 tasks have been read item by item during the Phase 5 audit. Nothing is tuned on them here.
