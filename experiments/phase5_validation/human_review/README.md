# Blinded human review of the geometric tasks

**Superseded, never used.** Use version 2 in `../../phase6_order_and_review/human_review_v2/`, which also asks whether the information is visible, whether the picture is ambiguous, whether the wording is precise, and (after the reviewer's own answer is locked) whether the benchmark's answer is correct. This kit is kept unchanged.

**Status: built, not yet run.** No person has reviewed these items. Nothing in the reports counts as a human baseline until responses exist.

## What it is for

The simulator's answers are correct as geometry (`../clearance/CLEARANCE_VALIDATION.md`, section 1). Whether a person can read them from the picture is a separate
question that only people can answer. This kit asks them, without showing what any model replied or which items any model got wrong.

## What reviewers get

The folder `kit/`: `index.html`, `items.js` and `images/`. 71 items, the 71 geometric tasks of the frozen 300-task subset (50 where the benchmark expects an answer,
21 where it expects abstention), in a fixed shuffled order (seed 20261122) under codes `Q001` to `Q071`. Image files are renamed to the codes. Reviewers see the same conventions
the evaluated systems were given, and can choose "Cannot be determined from this image" on any item.

The kit contains no reference answers, no model replies, no dataset ids and no marking of which items were answered wrongly by anything.

## What reviewers must not get

The folder `key/`. It maps codes to task ids, expected behaviour and reference answers. Its SHA-256 (`f65dc89842b8fdf6083af048e65e2100c8ce610079a5f4ae925125373d3be433`) is written into `kit/items.js` and into every downloaded
response file, so a key edited after the fact no longer matches.

## How to run it

1. Give each reviewer a copy of `kit/` only (zip it, or serve it). At least two reviewers, working independently, who have not seen this repository's results.
2. They open `index.html` in a browser, enter a reviewer code, answer all items and press **Download my answers**. Progress is kept in their browser, so they can stop and resume.
3. Collect the `review_<code>.json` files into `responses/`.
4. Score:

```bash
python scripts/score_human_review.py experiments/phase5_validation/human_review/responses/*.json
```

The scorer reports, per reviewer and pooled: agreement with the reference on answerable items, use of "cannot be determined" on answerable and on unobservable items,
agreement between reviewers, and the items where most reviewers disagree with the reference. Only at that point are model replies brought in, to show whether items
people find undecidable are the ones models miss.

## What the result can and cannot show

- An item most reviewers answer as the reference does is visually defensible.
- An item most reviewers mark "cannot be determined", or answer against the reference, is a candidate for change **in a new benchmark version** (`../PROPOSED_V4.md`). v3 is not edited.
- A handful of reviewers is a check on items, not a human performance baseline for the benchmark.

## Rebuild

```bash
python scripts/build_human_review_kit.py
```

The build is deterministic: same dataset, subset and seed give the same order, codes and key hash. `kit/images/` is a copy of 71 dataset images (18 MB) and can be left out of version control.
