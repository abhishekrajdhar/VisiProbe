# Claude agent probe of option order: design

Written on 2026-11-28, before any request. Results, when they exist, will be in `PROBE_RESULTS.md`.

## What this is, and what it is not

The permutation experiment (`../DESIGN.md`) ran for three open-weight configurations. Its Claude arm needs API credit
and is switched off. On the project owner's instruction, this probe asks a small part of it through **Claude Code
subagents** instead of the API.

**It is not the Claude arm of the permutation experiment and not a protocol-v1 request.** Its replies must not be
put in the benchmark's results tables, compared as equals with the held-out Claude run or the open-weight arms, or
described as "Claude Opus 5.5 under the frozen protocol". Reasons:

| | Protocol v1 (held-out run, and the switched-off arm) | This probe |
|---|---|---|
| How the model is reached | one bare Anthropic API request per task | a Claude Code subagent per request |
| System prompt | the frozen system prompt, alone | the agent harness's own system prompt and context; the frozen instructions are quoted inside the task message |
| Image | sent as image bytes in the request | read by the agent from a file with its Read tool (the tool may resize it) |
| Settings | `max_tokens` 16000, effort medium, as frozen | model `opus` and effort `medium` requested from the harness; nothing else can be set |
| Isolation | the model sees the request only | the agent has file tools and runs inside this repository, which holds the reference answers; it is told to use one Read on its image and nothing else, and its transcript is checked afterwards |
| Record | raw API reply, token counts, request hash | the structured answer the agent returns, and its transcript |
| Determinism | one request, repeatable in principle | not repeatable; no repeat control |

## Question

On the "could the tagged robot drive through this gap" question, do Claude's yes/no answers change when the two
options are listed in the other order? Both Gemma configurations answered with the first-listed option and Qwen with
the second-listed in every request of these tasks (`../results/PERMUTATION_RESULTS.md`, "By template").

## Tasks and requests

- The 22 `robot_passage` tasks of the permutation subset `dev_permutation_188_seed23`: 10 with the reference "yes",
  10 with "no", 2 unobservable. Development split only; none is in the held-out subset.
- Each task in both orders of its two options (yes, no and no, yes), with the image: **44 requests**. The image-withheld
  condition and the repeat are not part of the probe.
- The question and its numbered options are the user prompt the open-weight configurations were sent, byte for byte
  (`scripts/claude_agent_probe.py prepare` asserts this against the stored requests). The frozen system prompt is
  quoted in full.
- One fresh agent per request, so no agent sees a task in both orders. Request ids `r01` to `r44` are assigned after a
  seeded shuffle and say nothing about the task or the order. Each image is copied to its own folder outside the
  repository as `image.png`.
- Requests are listed in `requests.json` before the run.

## What is reported

Counts only; 22 tasks do not support an interval worth printing.

1. For each task, the reply in each order; the table of reply pairs.
2. Among tasks answered in both orders: the same answer in both; changed to whichever option was listed first;
   changed to whichever was listed second.
3. The first-listed option's share of answered requests.
4. Correct answers per order on the 20 answerable tasks, and abstentions on the 2 unobservable ones, as raw counts
   and not as a benchmark score.
5. The stored open-weight replies on the same 22 tasks, for orientation.
6. From the transcripts: the model that produced each agent's turns, every tool call, the files read, and whether
   the frozen instructions and the stored question appear verbatim.

**Reading rule, fixed now.** There is no repeat and an agent is not deterministic, so one changed answer can be the
order or run-to-run variation. Changes all in one direction (towards the first-listed or the second-listed option)
indicate position; changes in both directions do not. No changes means no sign of an order effect on these 22 tasks
in this harness, and nothing more: it does not show that the protocol-v1 request is free of one.

Replies are scored with the independent scorer (`scripts/independent_audit.py`), with the options as listed in the
request. A request without a reply is counted and reported, never dropped or filled in.

## Where the result may be mentioned

In this folder, and in a sentence that carries the words "exploratory" and "through Claude Code agents, not the
protocol request". It does not change the statement in the README and the application page that the option-order
experiment did not include Claude.
