# VisiProbe: cross-model comparison

_Generated 2026-11-21 01:45. Model A: `claude-opus-5-5` from `results_real`. Model B: `gemini-4-carbon` from `experiments/phase3_cross_model/gemini`. Every number is read from machine-written files; model A's files are read, never written._

> ## NO COMPARISON: `gemini-4-carbon` HAS NOT BEEN EVALUATED
> The provider check for `gemini-4-carbon` did not pass (2026-11-21T01:35:06): HTTP 429 quota (no_quota): this project has no quota for gemini-4-carbon on its current tier (limit 0). Full record: `experiments/phase3_cross_model/gemini_dev/provider_checks.json`.
>
> Nothing below compares two models. No other model was substituted, and no number for `gemini-4-carbon` exists. Sections that need both models say so; the clearance analysis covers `claude-opus-5-5` alone.

## 1. What is compared

| | Model A | Model B |
|---|---|---|
| Label | claude-opus-5-5 | gemini-4-carbon |
| Provider | anthropic | none |
| Model identifier | `claude-opus-5-5` | none |
| Version reported by the API | ['claude-opus-5-5'] | none |
| Request parameters | `{'max_tokens': 16000, 'effort': 'medium', 'refusal_fallback': False}` | none |
| Results folder | `results_real` | `experiments/phase3_cross_model/gemini` |
| Run status | completed | none |
| Tasks sent | 300 | 0 |
| Replies scored | 300 | 0 |
| Failed calls | 0 | 0 |
| Failure types | none | none |
| Replies the parser could not read | 1 | 0 |

Provider check for `gemini-4-carbon` (2026-11-21T01:35:06): **not passed**; failing steps: request, response_parsing, image_transmission, caching.

## 2. Comparability

Not applicable until both models have results.

## 3. Analysis plan (fixed before any result for model B existed)

- **Primary:** paired difference in overall accuracy (correct answer, or abstention when the evidence is not in the image) on the tasks both models were scored on; 95% interval from resampling base scenes; two-sided sign-flip permutation test over base scenes.
- **Decision rule:** a model is called better only if the 95% clustered interval of the difference excludes zero; otherwise the result is reported as 'no difference detected at this sample size'.
- Secondary: the same paired analysis for each capability, the recognition control, the pooled reasoning tasks and abstention on unobservable tasks; permutation p-values adjusted with Holm's method across this family.
- Secondary: difference between the two models' recognition-versus-reasoning gaps (chance-corrected).
- Secondary: image versus image-withheld, per model, and the difference between the two image benefits.
- Exploratory: task-level agreement and the list of discordant tasks.
- Exploratory: per-template and per-difficulty tables.
- Exploratory: geometric clearance analysis (evaluation/clearance.py).
- Failed calls: a task enters a paired analysis only if both models returned a scorable reply; failed, refused and truncated calls are counted per model, and a strict analysis that counts them as wrong is reported next to it.

## 4. Primary comparison: overall accuracy

Not available: `gemini-4-carbon` has no results.

## 5. Per capability

Not available: `gemini-4-carbon` has no results.

## 6. Recognition versus reasoning

Not available: `gemini-4-carbon` has no results.

## 7. Abstention

Not available: `gemini-4-carbon` has no results.

## 8. Image present versus image withheld

Not available: `gemini-4-carbon` has no results.

## 9. Task-level view

Not available: `gemini-4-carbon` has no results.

## 10. Geometric clearance

71 clearance questions were evaluated (50 answerable: 33 passability, 13 clearance-bin, the rest compare two gaps). Exploratory. Flags are fixed rules chosen after the first model's errors were read and before any second-model result existed. There is no human baseline for these questions.

### Passability: false passes and false fails

| Model | Correct | False fail (gap wide enough, answered no) | False pass (gap too narrow, answered yes) | Abstained or unreadable |
|---|---|---|---|---|
| claude-opus-5-5 | 66.7% [49.6, 80.2] (22/33) | 38.5% [22.4, 57.5] (10/26) * | 0.0% [0.0, 35.4] (0/7) * | 1 |

### By gap-to-requirement ratio

Accuracy on passability questions. A ratio of 1 is the yes/no threshold; the generator rejects questions within 15% of it.

| Model | 0-0.8x | 0.8-1x | 1-1.2x | 1.2-1.5x | 1.5-2x | over 2x |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | 75.0% [30.1, 95.4] (3/4) * | 100.0% [43.9, 100.0] (3/3) * | 0.0% [0.0, 56.1] (0/3) * | 45.5% [21.3, 72.0] (5/11) * | 87.5% [52.9, 97.8] (7/8) * | 100.0% [51.0, 100.0] (4/4) * |

### By actual gap width

Accuracy on passability questions, grouped by the measured gap.

| Model | 0-0.5 m | 0.5-1 m | 1-1.5 m | 1.5-2 m | over 2 m |
|---|---|---|---|---|---|
| claude-opus-5-5 | 100.0% [20.6, 100.0] (1/1) * | 50.0% [23.7, 76.3] (5/10) * | 57.1% [32.6, 78.6] (8/14) * | 100.0% [61.0, 100.0] (6/6) * | 100.0% [34.2, 100.0] (2/2) * |

### By camera view

v0 to v2 are cameras; a_part and a_full are view 0 with a screen added.

| Model | a_full | a_part | v0 | v1 | v2 |
|---|---|---|---|---|---|
| claude-opus-5-5 | 100.0% [34.2, 100.0] (2/2) * | 81.8% [52.3, 94.9] (9/11) * | 56.2% [33.2, 76.9] (9/16) * | 33.3% [6.2, 79.2] (1/3) * | 100.0% [20.6, 100.0] (1/1) * |

### By alignment of the gap with the line of sight

Thirds of the passability items. High alignment means the gap points away from the camera and is foreshortened.

| Model | low (up to 0.34) | middle (0.34-0.66) | high (over 0.66) |
|---|---|---|---|
| claude-opus-5-5 | 90.9% [62.3, 98.4] (10/11) * | 72.7% [43.4, 90.2] (8/11) * | 36.4% [15.2, 64.6] (4/11) * |

### By apparent length of the gap in the image

Thirds of the passability items by projected length.

| Model | low (up to 85.80 px) | middle (85.80-120.40 px) | high (over 120.40 px) |
|---|---|---|---|
| claude-opus-5-5 | 50.0% [25.4, 74.6] (6/12) * | 63.6% [35.4, 84.8] (7/11) * | 90.0% [59.6, 98.2] (9/10) * |

### By camera distance

Thirds of the passability items by distance from the camera to the gap.

| Model | low (up to 6.02 m) | middle (6.02-7.21 m) | high (over 7.21 m) |
|---|---|---|---|
| claude-opus-5-5 | 75.0% [46.8, 91.1] (9/12) * | 63.6% [35.4, 84.8] (7/11) * | 60.0% [31.3, 83.2] (6/10) * |

### Do errors cluster near the threshold?

| Model | Errors | Of them near the threshold | Error rate near the threshold | Error rate away from it | Widest passable gap answered 'no' (ratio) |
|---|---:|---:|---|---|---:|
| claude-opus-5-5 | 11 | 6 | 50.0% [25.4, 74.6] (6/12) * | 23.8% [10.6, 45.1] (5/21) * | 1.6854 |

"Near" means the gap is within 30% of the requirement.

### Model errors versus potentially ambiguous items

An item is flagged when a fixed rule says the benchmark itself may make it hard: **near threshold** (gap within 30% of the requirement, or within 25% of a clearance-bin edge); **third object in gap** (another object on the floor stands in the measured gap); **depth aligned** (gap runs within 30 degrees of the line of sight (foreshortened)); **low visibility** (one of the two objects is less than half visible). 27 of 50 answerable clearance items carry at least one flag (near threshold: 22, third object in gap: 0, depth aligned: 8, low visibility: 4).

| Model | Error rate on unflagged items | Error rate on flagged items | near threshold: flagged / not | third object in gap: flagged / not | depth aligned: flagged / not | low visibility: flagged / not |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | 23.5% [9.6, 47.3] (4/17) * | 43.8% [23.1, 66.8] (7/16) * | 50.0% [25.4, 74.6] (6/12) * / 23.8% [10.6, 45.1] (5/21) * | n/a / 33.3% [19.8, 50.4] (11/33) | 80.0% [37.5, 96.4] (4/5) * / 25.0% [12.7, 43.4] (7/28) * | 0.0% [0.0, 65.8] (0/2) * / 35.5% [21.1, 53.0] (11/31) |

Passability items only. Errors on unflagged items cannot be put down to the flagged properties; errors on flagged items may be the model's or the item's. No human has answered these questions, so neither reading is established.

### Clearance bins and repeated gaps

| Model | Clearance-bin accuracy | Placed in a narrower bin | Placed in a wider bin | Same gap asked twice: pairs | ...answered differently |
|---|---|---:|---:|---:|---:|
| claude-opus-5-5 | 76.9% [49.7, 91.8] (10/13) * | 3 | 0 | 9 | 3 |

### Gallery of misjudged clearances

14 panels in `geometric_gallery/`: every clearance item at least one model got wrong. The yellow line is the measured gap; the two objects are outlined. Three examples:

**task_01984** (robot_passage; flags: none)

![task_01984](geometric_gallery/robot_passage__task_01984.png)

**task_02522** (robot_passage; flags: none)

![task_02522](geometric_gallery/robot_passage__task_02522.png)

**task_02366** (gap_bin; flags: near_threshold, depth_aligned)

![task_02366](geometric_gallery/gap_bin__task_02366.png)

## 11. Failed calls and exclusions

- `claude-opus-5-5`: 300 tasks sent, 300 scored, 0 failed ; 1 scored replies the parser could not read (counted as incorrect).
- `gemini-4-carbon`: 0 tasks sent, 0 scored, 0 failed ; 0 scored replies the parser could not read (counted as incorrect).

Failed calls are listed in each results folder under `logs/api_failures.jsonl` and are never scored as wrong answers in the paired analysis; the strict row in section 4 shows the result if they are.

## 12. Limits

- One response per task per model: run-to-run variance is not measured, so a small difference may be noise within a model.
- 300 tasks: the paired interval is the honest statement of what this sample can and cannot distinguish.
- Providers differ in reasoning controls and image preprocessing; each ran at its documented medium or default setting, recorded in section 1.
- The recognition control is easy by construction; there is no human baseline; images are synthetic.
- Secondary and exploratory tables are many; only the primary comparison is a pre-specified test.
- Nothing here supports claims about cognition, general reasoning, other models or real footage.

## 13. Reproduction

```bash
visiprobe compare --config configs/v3.yaml --a results_real --run-a claude-opus-5-5 --b experiments/phase3_cross_model/gemini --run-b gemini-4-carbon --b-check experiments/phase3_cross_model/gemini_dev/provider_checks.json --out experiments/phase3_cross_model/comparison
```
