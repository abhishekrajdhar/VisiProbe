# Phase 3: cross-model comparison (Claude Opus 5.5 versus Gemini 4 Carbon)

**Status, 2026-11-21: the Gemini side has not been run.** The provider smoke test failed with HTTP 429 because the
Google project behind the supplied key is on the free tier, whose quota for `gemini-4-carbon` is zero. The run was
stopped there. No other model was substituted and no number for Gemini exists. See [`AUDIT.md`](AUDIT.md).

The Claude pilot (`results_real/`, `protocol/eval_protocol_v1.json`) is the first experiment and is read-only here.

## What is in this folder

| Path | Content |
|---|---|
| `eval_gemini.yaml` | Gemini evaluation settings and where the model identifier was verified. Separate from `configs/eval.yaml`. |
| `gemini_dev/` | Provider check record (not passed) and its failure log. Development-split runs go here. |
| `gemini/` | Does not exist yet. The held-out Gemini run (raw replies, predictions, run record, metrics) goes here. |
| `comparison/COMPARISON_REPORT.md` | The comparison report. Today it states that there is no comparison, and carries the clearance investigation for Claude alone. |
| `comparison/comparison.json`, `clearance.json` | Machine-readable versions. |
| `comparison/geometric_gallery/` | 14 panels: every clearance item Claude misjudged, with the measured gap drawn. |
| `audit/` | Complete quota error from the service, the first smoke attempt, hashes of the analysis code taken before any Gemini result. |
| `AUDIT.md` | Audit trail. |

## What the clearance investigation shows so far (Claude only, exploratory)

From `comparison/COMPARISON_REPORT.md`, section 10. 33 answerable passability questions, 13 clearance-bin questions.

- **Errors are one-sided.** False fail (gap wide enough, answered "no"): 10 of 26. False pass (gap too narrow,
  answered "yes"): 0 of 7.
- **They cluster near the threshold, but not only there.** Gap within 20% above the requirement: 0 of 3 correct;
  20 to 50% above: 5 of 11; 50 to 100% above: 7 of 8; more than double: 4 of 4. Six of the 11 passability errors are
  within 30% of the requirement.
- **Perspective matters.** When the gap points away from the camera (the third of items most aligned with the line
  of sight) 4 of 11 were right; when it runs across the image, 10 of 11. By apparent length on screen: shortest
  third 6 of 12, longest third 9 of 10.
- **Model error or benchmark ambiguity?** 16 of the 33 items carry a "potentially ambiguous" flag (near threshold,
  foreshortened, or low visibility); the error rate is 7 of 16 on those and 4 of 17 on unflagged items. The four
  unflagged errors have gaps 35% to 49% wider than required, are not foreshortened (44 to 66 degrees off the line of
  sight) and show both objects at least two-thirds visible: those are the clearest model errors. The flagged ones may be the model's or the items'.
- All counts are small, the flags were defined after reading these errors, and there is no human baseline.

## Reproduction

What was run:

```bash
visiprobe check-providers --eval-config experiments/phase3_cross_model/eval_gemini.yaml --results experiments/phase3_cross_model/gemini_dev
visiprobe compare --config configs/v3.yaml --a results_real --run-a claude-opus-5-5 \
    --b experiments/phase3_cross_model/gemini --run-b gemini-4-carbon \
    --b-check experiments/phase3_cross_model/gemini_dev/provider_checks.json --out experiments/phase3_cross_model/comparison
python -m pytest tests/test_comparison.py tests/test_real_eval_stack.py
```

What remains, once the project can call `gemini-4-carbon` (same key variable, `GEMINI_API_KEY`):

```bash
E=experiments/phase3_cross_model
# 1. smoke test: one real request; must pass before anything else
visiprobe check-providers --eval-config $E/eval_gemini.yaml --results $E/gemini_dev

# 2. development tasks only. Gemini-side request settings may still change here; prompt, parser and scoring may not.
visiprobe evaluate --config configs/v3.yaml --eval-config $E/eval_gemini.yaml --results $E/gemini_dev --subset protocol/subsets/dev_debug_60_seed7.json
visiprobe evaluate --config configs/v3.yaml --eval-config $E/eval_gemini.yaml --results $E/gemini_dev --subset protocol/subsets/dev_debug_60_seed7.json --blind

# 3. freeze a second protocol for Gemini. Protocol v1 is not modified; the comparison checks that both protocols agree
#    on dataset, prompt, scoring, task ids and every shared source file.
visiprobe freeze-protocol --config configs/v3.yaml --eval-config $E/eval_gemini.yaml --models gemini-4-carbon \
    --subset protocol/subsets/test_pilot_300_seed7.json --out protocol/eval_protocol_v2_gemini.json

# 4. the identical 300 held-out task ids, with and without the image. Interrupted runs resume; failed calls are logged.
visiprobe check-providers --eval-config $E/eval_gemini.yaml
visiprobe evaluate --config configs/v3.yaml --eval-config $E/eval_gemini.yaml --models gemini-4-carbon --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v2_gemini.json
visiprobe evaluate --config configs/v3.yaml --eval-config $E/eval_gemini.yaml --models gemini-4-carbon --subset protocol/subsets/test_pilot_300_seed7.json --protocol protocol/eval_protocol_v2_gemini.json --blind
visiprobe report --config configs/v3.yaml --eval-config $E/eval_gemini.yaml

# 5. paired comparison, clearance investigation for both models, gallery, report
visiprobe compare --config configs/v3.yaml --a results_real --run-a claude-opus-5-5 --b $E/gemini --run-b gemini-4-carbon \
    --b-check $E/gemini_dev/provider_checks.json --out $E/comparison
visiprobe dashboard --config configs/v3.yaml        # page "Model Comparison"
```

In zsh, write the folder out in full instead of `$E` if a command is pasted on its own.

## How the comparison will be judged (fixed before any Gemini result)

- **Primary:** paired difference in overall accuracy on the tasks both models were scored on; 95% interval from
  resampling base scenes; two-sided sign-flip permutation test over base scenes; exact McNemar test for reference.
- **Rule:** a model is called better only if that interval excludes zero. Otherwise: "no difference detected at this
  sample size".
- **Secondary:** the same analysis per capability, for the recognition control, pooled reasoning and abstention, with
  Holm-adjusted p-values; the difference between the two recognition-versus-reasoning gaps; image versus image
  withheld for each model and the difference between the two image benefits.
- **Effect sizes:** difference in accuracy, share of discordant pairs won by each model with an exact interval,
  matched odds ratio, Cohen's g.
- **Failed calls** are excluded from pairs, counted per model, and a strict row shows the result if they count as wrong.
