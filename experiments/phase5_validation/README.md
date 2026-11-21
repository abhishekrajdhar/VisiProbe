# Phase 5: independent validation and final research audit

The task of this phase was not to add models or tasks. It was to find out whether the findings so far are valid and
defensible. Nothing frozen was changed: v3, protocols v1 to v5, every prediction, raw reply and earlier report are as
they were. Corrections are in new files or appended sections.

The audit itself used stored replies only. One new run was made afterwards, on **development tasks only**: the image
ablation (two open-weight configurations, one Kaggle T4 session, 2026-11-21). No held-out task was sent to any model in
this phase. The blinded human review is built and has not been run: it needs people.

## Deliverables

| # | Deliverable | Where | Status |
|---|---|---|---|
| 1 | Independent metric audit | `metric_audit/AUDIT_METRICS.md`, `independent_audit.json` | done |
| 2 | Raw-response verification | `raw_response_verification/RAW_RESPONSE_VERIFICATION.md`, `verification.json` | done |
| 3 | Image-resolution and crop ablation | `ablation/results/ABLATION_RESULTS.md`, `ablation/DESIGN.md`, `ablation.yaml`, `dev_ablation_subset.json`; code in `src/visiprobe/evaluation/ablation*.py` | **run on 90 development tasks, in two sessions.** First run: crop, full plus crop and the option-order control completed for both models; the higher-resolution condition ran out of GPU memory on every request. Follow-up run (`ablation/results_hires/ABLATION_RESULTS.md`, `ablation_hires.yaml`): higher resolution evaluated for 4-bit Gemma (pan-and-scan) and for Qwen (upsampled 1.4x), all 389 requests answered |
| 4 | Geometric clearance validation | `clearance/CLEARANCE_VALIDATION.md`, `clearance_validation.json`, `visual_inspection.json`, `panels/` | done; inspection is unblinded and by an AI model |
| 4b | Blinded human review | `human_review/README.md`, `kit/`, `key/` | kit built; **not run**; superseded by version 2 in `../phase6_order_and_review/human_review_v2/` |
| 5 | Revised statistical report | `statistics/STATISTICAL_REPORT.md`, `statistics.json` | done |
| 5b | Precision caveat and controlled design | `PRECISION.md` | done; controlled run not recommended |
| 6 | Updated dashboard | `visiprobe dashboard`, page "Independent Audit" | done |
| 7 | Final research report | `../../docs/FINAL_REPORT.md` | done |
| 8 | Reproduction commands | this file | done |
| | Proposed benchmark version 4 | `PROPOSED_V4.md` | proposal; v3 unchanged |

## Findings in brief

1. Every reported number reproduces from the raw replies (137 of 139 checks; the two misses are one count off by one). All
   systems saw the same 300 task ids, question text and image files, under protocols with identical prompt, parser and
   metric code.
2. The pre-specified result stands: recognition exceeds reasoning in every system, beyond chance variation.
3. The reference model scores higher than each open-weight configuration under every sensitivity analysis.
4. Corrected: the difference between the two Gemma runs is not a quantization effect (two things differ at once, and
   12 of the net 15 tasks are one flipped fixed reply); the open-weight geometric scores are mostly base rates of a
   repeated reply; three Qwen `null` replies were on unobservable tasks; one false-confident count was 184, not 183.
5. Gemma did answer "yes" to every robot-passage question. The parser and the prompt are excluded as causes. The reply
   is the same without the image, so it is a failure to use the image, not a demonstrated error of geometric reasoning.
6. The ablation (development tasks, exploratory) adds three things. Gemma's recognition rises from 18 to 28 of 30 when
   the named object is enlarged, while its geometric answers do not change. With the options listed in the other order,
   Gemma's reply to all 14 robot-passage tasks changes from "yes" to "no": it gives the first-listed option. Qwen gives
   the second-listed option in all 8 tasks it answered in both orders. So for that question type the reply follows the
   option's position, not the picture.
   The follow-up run adds: the 4-bit Gemma configuration, the one behind the held-out observation, shows the same habit
   (first-listed option in 14 of 14). With pan-and-scan its recognition is 21 against 15 of 30 (+20.0 points
   [+3.2, +38.2], exact McNemar p = 0.070): a difference worth testing again, not an established one. Its geometric
   answers and Qwen's results under 1.4x upsampling show no detectable change. Qwen's full-image replies are identical
   in the two sessions on all 90 tasks.
7. All 71 geometric references are correct as geometry. Of the reference model's 11 passability errors, an unblinded
   inspection finds 5 on references the image supports, 2 borderline, 3 ambiguous and 1 where the reference is not
   defensible. A blinded human review is needed to settle these and has not been run.

## Reproduce

Everything below reads stored replies. No model, GPU or network is needed, and the whole set takes about two minutes.

```bash
python scripts/independent_audit.py
```

```bash
python scripts/verify_passage_answers.py
```

```bash
python scripts/phase5_statistics.py
```

```bash
python scripts/validate_clearance.py --panels
```

```bash
python scripts/build_human_review_kit.py
```

```bash
python scripts/phase5_report.py
```

```bash
python -m pytest -q
```

```bash
visiprobe dashboard --config configs/v3.yaml
```

The scripts `independent_audit.py`, `verify_passage_answers.py`, `phase5_statistics.py`, `validate_clearance.py`,
`build_human_review_kit.py` and `score_human_review.py` import nothing from the `visiprobe` package. They need the v3
dataset in `dataset_v3/` and the stored replies in `results_real/` and `experiments/phase4_open_weight/results/`.
Bootstrap and permutation draws use fixed seeds; intervals can differ from the pipeline's in the last digit because the
draws are different ones.

### Steps that have not been run

Blinded human review (needs at least two people who have not seen the results):

```bash
python scripts/score_human_review.py experiments/phase5_validation/human_review/responses/*.json
```

### The image ablation (run; development tasks only)

It ran in the Kaggle notebook `abhishekrajdhardubey/visiprobe-image-ablation` with the 1.3.0 source attached, started
from the Kaggle editor (accelerator GPU T4 x2, `HF_TOKEN` secret attached, Save & Run All). A run pushed through the
API cannot read the secret and stops before loading anything. To rebuild what was uploaded:

```bash
python -m visiprobe.evaluation.ablation select
```

```bash
python scripts/make_ablation_notebook.py
```

```bash
bash scripts/package_for_kaggle.sh
```

The run's `ablation_results.zip` is unpacked in `ablation/results/` (raw replies, crops, predictions). To regenerate
the report from it, run the `report` command below.

**Follow-up run (run; development tasks only).** The higher-resolution condition had no result, so it was run again in
configurations that fit: pan-and-scan under 4-bit Gemma with its own full-image baseline and the option-order control,
and Qwen upsampled at 1.4x (the first of the listed factors 1.4 and 1.25 that fitted in memory) with its full-image
baseline repeated in the same session (`ablation/ablation_hires.yaml`; design and outcome in `ablation/DESIGN.md`,
sections "Follow-up run" and "Outcome of the follow-up run"). It ran in the Kaggle notebook
`abhishekrajdhardubey/visiprobe-image-ablation-hires` with the 1.3.1 source, started from the Kaggle editor like the
first run, in 1.94 hours. All 389 requests were answered. Its `ablation_results.zip` is unpacked in
`ablation/results_hires/`; the upsampled copies of the images in `image_cache/` are not kept in git (each request
records the SHA-256 of the file it used). To rebuild the notebook that was uploaded:

```bash
VISIPROBE_ABLATION_CONFIG=ablation_hires.yaml python scripts/make_ablation_notebook.py
```

Report for the follow-up run (it also compares Qwen's full-image replies across the two sessions):

```bash
python -m visiprobe.evaluation.ablation report --config experiments/phase5_validation/ablation/ablation_hires.yaml
```

Report for the first run:

```bash
python -m visiprobe.evaluation.ablation report
```

## Rules this phase kept

- The metric audit came first. The only inference launched afterwards was the ablation, on development tasks, after the
  audit was reported and with an explicit go-ahead; it was started by hand from the Kaggle editor.
- No frozen protocol, prediction or report was edited. No v3 task was removed, re-keyed or re-scored.
- The held-out set was not used to tune anything. The ablation and its subset use development tasks only, and a test
  checks that no ablation task is in the held-out 300.
- Exploratory analyses are labelled as such wherever they appear. Rules written after results were known say so.
- Nothing simulated is presented as a result. The ablation's stand-in backend marks its replies as simulated and writes
  them to a scratch folder only.
- No statement attributes a difference to model size, architecture, training or quantization.
