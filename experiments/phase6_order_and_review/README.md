# Phase 6: answer-order bias and independent human validation

Nothing in this phase changes the v3 dataset (`tasks.jsonl` sha256 `e047b38b…e51d`), the frozen protocols v1 and v3
to v5, or any held-out result. New experiments run on development tasks only.

## Deliverables

| # | Deliverable | Where | Status |
|---|---|---|---|
| 1 | Option-order audit | `option_order_audit/OPTION_ORDER_AUDIT.md`, `option_order_audit.json`; `scripts/option_order_audit.py` | done, from stored files |
| 2 | Development-only permutation experiment | `permutation/DESIGN.md`, `permutation.yaml`, `dev_permutation_subset.json`; `src/visiprobe/evaluation/permutation.py`; notebook `notebooks/visiprobe_permutation_kaggle.ipynb` | designed, amended before any request (image-withheld condition, repeat control, position profile), tested, and **run on Kaggle on 2026-11-27**: `permutation/results/PERMUTATION_RESULTS.md`, `results/kaggle_run_record.json` |
| 3 | Blinded human review package | `human_review_v2/README.md`, `kit/`, `key/`; `scripts/build_human_review_kit_v2.py`, `scripts/score_human_review_v2.py` | built; **reviewed by two reviewers (R2, R3) and scored on 2026-11-29**: both support 54 of the 71 items, 11 are split, 4 are "reference doubtful" under the rule, 2 are ambiguous; independence is reported by the project owner (see finding 9) (`human_review_v2/results/HUMAN_REVIEW_RESULTS.md`; who the reviewers are: `human_review_v2/responses/NOTES.md`) |
| 4 | Benchmark integrity report | `integrity/INTEGRITY_REPORT.md`, `integrity_audit.json`; `scripts/integrity_audit.py` | done, from stored files |
| 5 | Updated final research report | `../../docs/FINAL_REPORT.md`, sections 10 to 12 and 14 | done; rebuilt when results arrive |
| 6 | Limitations and future work | `../../docs/FINAL_REPORT.md`, section 14 | done |

## Findings in brief

1. **Order is fixed where it matters most.** All 1,307 yes/no tasks list `yes` first and every ordered scale
   (`count_occluded`, `gap_bin`, `hidden_fraction`, `stack_count`) is listed in scale order. The other 11 templates draw
   a random order; their reference positions are uniform when counted once per question group (the generator reuses an
   order across the views of a scene, so tasks are not independent units for that test).
2. **Prompt and parser are not the cause of position effects.** Almost every stored reply gives the option text; the
   parser reads yes/no by the word and only a bare number by position.
3. **Stored held-out replies (observational).** Where the order is random, wrong answers land on option 1 more often
   than chance for Claude and both Gemma configurations when the image is withheld; for Qwen, and for every system with
   the image, the interval includes zero or there are too few wrong answers. Each task was asked in one order, so only
   the permutation experiment can test this with content held fixed.
4. **Integrity.** 21 checks pass: hashes, protocol hashes and pinned files, identical task ids, prompts and images
   across systems, no scene shared between splits, every protocol frozen before its first held-out request, the frozen
   parser reproducing all 2,400 stored outcomes, two independent derivations of the references agreeing. Five findings:
   the two fixed option orders, three templates with no development task (`on_floor`, `in_contact`, `stack_count`), the
   observability rules of clearance items, and that 57 of 60 held-out unobservable tasks are unobservable because a
   named object is missing.
5. **Positioning** (final report, section 12): the pre-specified recognition-reasoning separation should lead;
   abstention separates systems most sharply but mostly tests a missing tag; answer-order sensitivity is the most robust
   post-hoc finding and a validity threat for the yes/no and scale results; geometric clearance failure is specific,
   and the human review supports the references on part of the error items only (finding 9).

6. **The permutation experiment was amended before any request** (`permutation/DESIGN.md`, "Amendment"): it now asks
   every order with the image and with it withheld, repeats the dataset-order request once unchanged, and reports a
   position profile and an instability split. A review question showed the first version covered the image condition
   only, could not name a preferred position other than the first, and could not tell instability from a position
   preference from the "same position" count for two options. Seven stand-in models of known behaviour are now each
   reported as what they are (`docs/logs/21_phase6_permutation_standins.txt`).

7. **Request accounting** (`permutation/manifest/MANIFEST_AUDIT.md`): every request of every model and condition is
   listed and checked without contacting a model. All checks pass except one finding: without the image, 25 tasks
   that are views of 10 questions send byte-identical requests (30 redundant per model); the withheld-arm results are
   also reported with each question counted once.

8. **Analysis safeguard: one question, one weight.** 188 tasks are 173 questions; every measure weighs each question
   once, whatever its number of camera views, so the 30 identical withheld requests add no weight. Raw request counts
   and the deduplicated analytical sample are reported separately; scene clustering is unchanged (`permutation/DESIGN.md`).

9. **Blinded human review (2026-11-29).** Two reviewers (R2, R3) each reviewed the 71 geometric items of the held-out
   subset: visibility, their own answer, ambiguity and wording first, the reference only afterwards. Under the rule
   fixed before any response, both support 54 items (all 21 unobservable ones and 33 of the 50 answerable ones); 11
   are split between the two, 2 are ambiguous, and 4 are "reference doubtful" because both gave a different answer
   from the reference before seeing it (on none of the 4 did both judge the reference incorrect). Agreement on
   whether a reference is correct is low: 76% of items, Cohen's kappa 0.21. R2 judged 17 references incorrect and R3
   none, and those 17 are exactly the items not supported. Human review supports the reference answers for 6 of the
   13 items answered incorrectly by Claude. The remaining 7 involve disputed or doubted references, so their
   model-scoring outcomes should be interpreted cautiously. This is a check on items and references, not a human
   baseline and not a test of any model. The 17 items stay in v3 unchanged and no score was recomputed. That the
   reviewers are independent of the project and worked separately is the project owner's statement; the repository
   does not establish it (`human_review_v2/responses/NOTES.md`, `docs/RELEASE_INTEGRITY_AUDIT.md` section 4; results:
   `human_review_v2/results/HUMAN_REVIEW_RESULTS.md`).

## Reproduce (stored files only; no model, no GPU)

```bash
python scripts/option_order_audit.py
```

```bash
python scripts/integrity_audit.py
```

```bash
python scripts/permutation_manifest.py
```

```bash
python scripts/build_human_review_kit_v2.py
```

```bash
python scripts/phase5_report.py
```

## The permutation experiment (development tasks; Kaggle)

**Run on 2026-11-27** (notebook version 8, pushed with `kaggle kernels push`, two T4s, 6.46 hours): 4,458 of 4,458
requests answered, none failed. The replies are in `permutation/results/`, the report in
`permutation/results/PERMUTATION_RESULTS.md`, the facts of the session and the checks made after download in
`permutation/results/kaggle_run_record.json` and `docs/logs/24_phase6_permutation.txt`. After download: every stored
request equals its row in the manifest written before the run, an independent scorer agrees with the pipeline on all
4,458 replies, and the report rebuilt locally from the stored replies has the same numbers as the one made on Kaggle.
The identical repeat reproduced 188 of 188 replies for every model in both conditions: the dataset-order requests
are reproducible. The repeat does not by itself show what causes a change; the design does, because only the order
differs between the requests of a task.

What it found, in short (development tasks, one run per model, exploratory, not a benchmark score):

- With the image, both Gemma configurations chose the first-listed option more often than 1/k on yes/no questions and
  shuffled lists, and Qwen chose the second option of yes/no questions more often; Qwen shows no effect on longer
  lists. Of 23 estimable cells the interval excludes zero in 14 (the design's rule, unadjusted); the sign-flip test
  also gives p < 0.05 in 10 of them; 8 of those 10 stay below 0.05 after Holm's adjustment over all 23, which the
  claim audit added after the run. The 8 are both Gemma configurations on yes/no questions without the image and on
  shuffled lists in both conditions, Gemma 4-bit on yes/no questions with the image, and Qwen on yes/no questions
  with the image. The other 6 are weaker and exploratory. The test's smallest possible p is 1/20001 (20,000 draws);
  the report prints it as <0.001.
- Without the image the first-option share is higher for Gemma on yes/no questions (both configurations) and on
  shuffled lists (4-bit); for Qwen and the other cells the paired interval includes zero.
- It is not one rule. On `robot_passage` every reply moved with the option's position (Gemma first-listed, Qwen
  second-listed). On `passage_numeric` the replies mostly kept their word.
- Consequence: v3 lists `yes` first in every yes/no task, so the open-weight held-out answers to the tagged-robot
  question, and the clearance scores and collision counts built on them, are confounded with option position. They
  are kept as measured. The experiment does not show that these models cannot judge a gap.

Every claim in the project's documents was checked against these results in
[`docs/PHASE6_CLAIM_AUDIT.md`](../../docs/PHASE6_CLAIM_AUDIT.md); the recomputation behind it is
`scripts/phase6_claim_audit.py` -> `claim_audit/claim_audit_checks.json`.

How it was prepared and how to repeat it. The notebook `abhishekrajdhardubey/visiprobe-option-permutation` (version 5) was put on Kaggle with the 1.4.3 source, pushed
with the accelerator off; its CPU preflight passed (source 1.4.3, both conditions and the repeat configured, 188
development tasks, none held out, none from the prompt development subset, 1,486 requests per model). Version 2 ran
against the previous source before the new dataset version had propagated; its preflight failed as designed and sent
nothing. Start it in the Kaggle editor: accelerator **GPU T4 x2**, the `HF_TOKEN` secret attached,
**Save & Run All**. 188 tasks in every order with the image and without it, plus one identical repeat of the dataset
order in each condition: 1,486 requests per model. Estimated 5.5 to 6 hours (not measured). After it finishes,
download `permutation_results.zip`, unpack
it into `permutation/results/`, then:

```bash
python -m visiprobe.evaluation.permutation report
```

```bash
python scripts/integrity_audit.py
```

```bash
python scripts/phase5_report.py
```

To rebuild what was uploaded:

```bash
python -m visiprobe.evaluation.permutation select
```

```bash
python scripts/make_permutation_notebook.py
```

```bash
bash scripts/package_for_kaggle.sh
```

The Claude arm is in `permutation.yaml` and switched off (API credit, about $11 for its 1,486 requests at the held-out
run's token counts and list prices; an estimate). It would run locally with the key in `.env`, not on Kaggle.

**Exploratory agent probe (2026-11-28), kept apart.** On the owner's instruction, the 22 `robot_passage` tasks of the
subset were asked in both option orders through Claude Code agents (Opus 5.5, one fresh agent per request), not
through the protocol request: `permutation/agent_probe/DESIGN.md` (written before the first request) and
`PROBE_RESULTS.md`. 44 of 44 replied; of the 20 tasks answered in both orders 17 got the same answer, 1 changed to
the first-listed option and 2 to the second-listed. No consistent directional preference was observed in this small
agent-harness probe; with no repeat, a single changed answer may be ordinary variation. It does not establish
option-order robustness for the benchmark's API inference path and does not replace the Claude arm. Every transcript
was checked: one read of the agent's own image and nothing else. It is not part of the 4,458 requests, is not
comparable with the tables above, and appears in the final report and the applications only as a separate, labelled
note. To repeat: `python scripts/claude_agent_probe.py prepare --work <empty folder>`, run the agents, then
`python scripts/claude_agent_probe.py score --journal <journal> --transcripts <folder>`.

## The human review

Each reviewer was given `human_review_v2/kit/` only (never `key/`). Two reviewers, R2 and R3, returned
`review_v2_<code>.json` files; both are in `human_review_v2/responses/`, and the review is closed with them. They were
scored on 2026-11-29, both files together:

```bash
python scripts/score_human_review_v2.py experiments/phase6_order_and_review/human_review_v2/responses/*.json
```

The scorer counts every file it is given as a reviewer, so only reviewers' files belong in that folder. It writes
`human_review_v2/results/human_review_scores.json` and `HUMAN_REVIEW_RESULTS.md`; running it again gives the same
files. That the reviewers are independent of the project and had not seen its results is the project owner's
statement; what the files do and do not show, and the checks made on each before scoring, are in `responses/NOTES.md`.
Finding 9 above gives the result.

## Rules this phase kept

- The audit of existing option-order distributions came first; the permutation experiment was designed afterwards and
  written down before any request.
- No held-out task was used for any new experiment, and no frozen protocol, held-out reply or score was changed.
- Human-review results come only from `scripts/score_human_review_v2.py` run on the reviewers' files, under the rule
  written before any response existed; until responses existed the scorer was tested only with synthetic files inside
  test folders.
- The local rehearsal of the notebook used a stand-in backend that always abstains; its replies were never kept.
