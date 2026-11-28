# Blinded human review, version 2 (Phase 6)

**Status: reviewed and scored (2026-11-29).** Two reviewers, codes R2 and R3, each completed all 71 items. Their
files are in `responses/` and the scored results in `results/`. Who the reviewers are in relation to the project, and
the checks made on each file before scoring, are recorded in `responses/NOTES.md`. Results come only from
`scripts/score_human_review_v2.py` and must not be written by hand.

## What it asks

For each of 71 items (the 71 geometric clearance tasks of the frozen 300-task subset: 50 where the benchmark
expects an answer, 21 where it expects abstention), in this order:

| Part | Question | Answers |
|---|---|---|
| A1 | Can the information needed to answer be seen in the picture? | yes, clearly / only by estimating or inferring part of it / no |
| A2 | Your answer, and how sure you are | one of the options, or "cannot be determined from this image"; guessing / fairly sure / sure |
| A3 | Is the picture ambiguous for this question? | yes / no |
| A4 | Is the question worded precisely enough to have exactly one correct answer? | yes / no |
| | *part A is locked; then the benchmark's answer is shown* | |
| B5 | Is the benchmark's answer correct? | correct / incorrect / cannot tell from the picture |

A reviewer's own answer (A2) is given before the reference is seen, so it is an independent reading of the picture.
B5 is a judgement of the reference with the reference in view. They are reported separately.

## Blinding

The kit holds no model names, no model answers, no dataset, scene or task ids, and no mark of how any item was judged in
Phase 5 (the unblinded inspection's verdicts and the clearance tiers are not in it). Every item the reference model
answered wrongly is included, but so is every item it answered correctly and every item expecting abstention, so the
item set reveals nothing. Each reviewer sees the items in an order drawn from their reviewer code. The benchmark's
answer is stored obfuscated (not encrypted) and decoded by the page only after part A of that item is locked; the
page records both times and the scorer checks the order.

The sealed key is in `key/` (SHA-256 `1a32a55a2abf50f014e1e692544e5c3986551da0da4410fe0c4d8ea0dbc54646`, written into the kit and into every response file). Do not give
`key/` to reviewers.

## How to run it

1. Give each reviewer a copy of `kit/` only. At least two reviewers who work independently, have not seen this
   project's results, and use a reviewer code rather than their name.
2. They open `kit/index.html` in a browser, answer every item and press **Download my answers**. Progress stays in their
   browser, so they can stop and resume. Expect roughly 1.5 to 2.5 hours for 71 items (an estimate, not a measurement).
3. Put the `review_v2_<code>.json` files in `responses/`, then score:

```bash
python scripts/score_human_review_v2.py experiments/phase6_order_and_review/human_review_v2/responses/*.json
```

## What the scorer reports (fixed before any response exists)

- Completeness and blinding checks: kit id and key hash match; every item answered; every part A locked before its part
  B was answered; reviewer codes distinct.
- Per reviewer: their own answers against the reference (answerable items), use of "cannot be determined" on answerable
  and unobservable items, the A1, A3, A4 and B5 distributions.
- Between reviewers, for each of A1, A2, A3, A4 and B5: percentage agreement, Cohen's kappa (two reviewers) or Fleiss'
  kappa (more), Gwet's AC1 (less sensitive to skewed categories), Krippendorff's alpha (nominal), with item-bootstrap
  intervals; and the list of items on which reviewers disagree.
- Per item, by a rule fixed now: **supported** (a majority's own answer equals the reference and a majority judges it
  correct), **reference doubtful** (a majority judges it incorrect, or a majority's own answer is another option),
  **not decidable from the picture** (a majority answers "cannot be determined" on an answerable item or says the
  information cannot be seen), **ambiguous** (a majority marks the picture ambiguous or the wording imprecise, without
  the reference being doubtful), **split** (no majority).
- Only after that, unblinded and post hoc: the item verdicts against whether each evaluated system answered the item
  correctly, and against the Phase 5 unblinded inspection by an AI model.

With two reviewers a "majority" means both. Two people are a check on items, not a human baseline for the benchmark.

## What it can change

An item judged doubtful or not decidable is a candidate for change **in a new benchmark version**
(`../../phase5_validation/PROPOSED_V4.md`). v3 is not edited and no v3 result is re-scored.

## Rebuild

```bash
python scripts/build_human_review_kit_v2.py
```

Deterministic: the same dataset, subset and seed give the same codes, salt and key hash. `kit/images/` is a copy of 71
dataset images (18 MB) and is not kept in git. Version 1 (`../../phase5_validation/human_review/`) is kept unchanged
and was never used; use this version instead.
