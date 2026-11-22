# Phase 6: answer-order bias and independent human validation

Nothing in this phase changes the v3 dataset (`tasks.jsonl` sha256 `e047b38b…e51d`), the frozen protocols v1 and v3
to v5, or any held-out result. New experiments run on development tasks only.

## Deliverables

| # | Deliverable | Where | Status |
|---|---|---|---|
| 1 | Option-order audit | `option_order_audit/OPTION_ORDER_AUDIT.md`, `option_order_audit.json`; `scripts/option_order_audit.py` | done, from stored files |
| 2 | Development-only permutation experiment | `permutation/DESIGN.md`, `permutation.yaml`, `dev_permutation_subset.json`; `src/visiprobe/evaluation/permutation.py`; notebook `notebooks/visiprobe_permutation_kaggle.ipynb` | **designed, amended before any request (image-withheld condition, repeat control, position profile), tested, prepared on Kaggle; not run** |
| 3 | Blinded human review package | `human_review_v2/README.md`, `kit/`, `key/`; `scripts/build_human_review_kit_v2.py`, `scripts/score_human_review_v2.py` | **built, not run** (needs at least two people) |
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
   post-hoc finding and a validity threat for the yes/no and scale results; geometric clearance failure is specific but
   not established until people review the items.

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

The notebook `abhishekrajdhardubey/visiprobe-option-permutation` (version 5) is on Kaggle with the 1.4.3 source, pushed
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

## The human review

Give each reviewer `human_review_v2/kit/` only (never `key/`). After collecting `review_v2_<code>.json` files in
`human_review_v2/responses/`:

```bash
python scripts/score_human_review_v2.py experiments/phase6_order_and_review/human_review_v2/responses/*.json
```

Without response files the scorer writes nothing: there are no human results until people have reviewed the items.

## Rules this phase kept

- The audit of existing option-order distributions came first; the permutation experiment was designed afterwards and
  written down before any request.
- No held-out task was used for any new experiment, and no frozen protocol, held-out reply or score was changed.
- No human-review result exists or is reported; the scorer was tested only with synthetic files inside test folders.
- The local rehearsal of the notebook used a stand-in backend that always abstains; its replies were never kept.
