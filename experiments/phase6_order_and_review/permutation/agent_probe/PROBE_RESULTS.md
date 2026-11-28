# Claude agent probe of option order: results

_Exploratory. Claude Opus 5.5 running as Claude Code subagents, **not** the protocol-v1 API request and **not** the Claude arm of the permutation experiment. Development tasks only. These figures are not comparable with the benchmark's results tables. See `DESIGN.md`._

22 robot-passage development tasks, each asked in both orders of its two options: 44 requests, 44 replies, 0 without a reply, 4 abstentions, 0 unmatched answers.

## Both orders of each task

| Reply with the order yes, no -> reply with the order no, yes | Tasks |
|---|---:|
| no -> no | 11 |
| yes -> yes | 6 |
| abstain -> abstain | 2 |
| no -> yes | 2 |
| yes -> no | 1 |

Answered in both orders: 20 tasks. Same answer in both: 17. Changed to whichever option was listed first: 1. Changed to whichever was listed second: 2.

First-listed option chosen in 19 of 40 answered requests (a choice that ignores position gives one half).

No request was repeated, and an agent is not deterministic: a changed answer can be the order or run-to-run variation. Only the direction of the changes distinguishes them.

**Reading.** No consistent directional preference was observed in this small Claude Code agent-harness probe. This does not establish option-order robustness, or the lack of it, for the benchmark's API inference path: the probe is not the protocol request, covers 22 development tasks of one question type, and is not a replacement for a controlled Claude API permutation experiment.

## Correctness (raw counts, not a benchmark score)

- Answerable tasks, order yes, no: 17 of 20 correct.
- Answerable tasks, order no, yes: 18 of 20 correct.
- Unobservable tasks (both orders): abstained on 4 of 4 requests.

## The open-weight configurations on the same tasks (stored replies of the permutation experiment, with the image)

| Configuration | Reply with yes, no -> reply with no, yes: tasks |
|---|---|
| gemma-3-4b-it | yes -> no: 22 |
| gemma-3-4b-it-unquantized | yes -> no: 22 |
| qwen2.5-vl-7b-instruct | no -> yes: 15, abstain -> yes: 5, abstain -> abstain: 2 |

Those replies came from the frozen protocol request; the agent replies above did not. The two are shown together for orientation only.

## Per task

| Task | Expected | Reference | Order yes, no | Order no, yes |
|---|---|---|---|---|
| task_00131 | answer | no | no | no |
| task_00139 | answer | no | no | no |
| task_00665 | abstain | ABSTAIN | abstain | abstain |
| task_00674 | answer | yes | yes | yes |
| task_00689 | answer | yes | no | yes |
| task_00820 | answer | yes | yes | no |
| task_01355 | answer | yes | yes | yes |
| task_01361 | answer | yes | yes | yes |
| task_01623 | answer | yes | no | no |
| task_01751 | abstain | ABSTAIN | abstain | abstain |
| task_01754 | answer | no | no | no |
| task_01761 | answer | no | no | no |
| task_01768 | answer | no | no | no |
| task_01775 | answer | no | no | no |
| task_01908 | answer | no | no | no |
| task_02310 | answer | yes | yes | yes |
| task_02992 | answer | yes | yes | yes |
| task_03524 | answer | yes | no | yes |
| task_03913 | answer | yes | yes | yes |
| task_04045 | answer | no | no | no |
| task_04050 | answer | no | no | no |
| task_04058 | answer | no | no | no |

## How the agents were run, and what was checked

- **Date:** 2026-11-28
- **Harness:** Claude Code workflow subagents (agent type workflow-subagent), one fresh agent per request, run id wf_c6ecc21f-868; 44 agents, 44 finished, 0 errors
- **Model and effort requested:** model `opus`, effort `medium`; what the transcripts record is under Transcripts below
- **What each agent was sent:** the frozen system prompt quoted in full inside the task message, the path of its one image, the stored question with its two options as listed, and the instruction to make one Read call on that image and no other tool call
- **What else was in each agent's context (the harness adds it; it cannot be removed):** the Claude Code agent system prompt and tool list; the owner's one-line instruction that started the run ("run the Claude arm as small agent probe seprately and leave the api for now"); the index of the owner's project notes, one line per project, which names this benchmark and its models and contains no result, no answer and nothing about option order; a git status listing
- **Image:** a copy of the dataset image (hash checked) in its own folder outside the repository, read with the Read tool
- **Cost:** no API credit; 2,717,155 subagent tokens of Claude usage, about 60 seconds of wall time
- **Agents that reported using another tool or file:** 0
- **Transcripts:** 44 agent transcripts matched to a request; the frozen instructions found verbatim in 44, the stored question with its options as listed in 44 (each line indented by two spaces by the harness); assistant turns by effort: {'medium': 132}; assistant turns by model: {'claude-opus-5-5': 132}; tool calls: {'Read': 44, 'StructuredOutput': 44}; files read: {'its own image': 44}; calls other than reading the own image and returning the answer: 0.

Source: `replies.jsonl`, `requests.json`, `probe_results.json`, written by `scripts/claude_agent_probe.py`.
