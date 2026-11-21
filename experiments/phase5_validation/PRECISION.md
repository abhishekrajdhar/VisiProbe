# The two Gemma runs: an inference-configuration comparison, not a quantization effect

## What was compared

| | Run `gemma-3-4b-it` (protocol v4) | Run `gemma-3-4b-it-unquantized` (protocol v5) |
|---|---|---|
| Checkpoint and revision | `google/gemma-3-4b-it` at `093f9f38` | the same |
| Weights | 4-bit NF4, double quantization | bfloat16, no quantization |
| Compute precision | float32 | bfloat16 |
| Peak GPU memory | 4.8 GB | 10.6 GB |
| Session | Kaggle T4, one session | Kaggle T4, a different session |
| Tasks, prompt, parser, scorer, decoding | identical (metric audit, section 2) | identical |

Two things differ at once: how the weights are stored and the precision the arithmetic runs in. The observed difference
cannot be assigned to either. Earlier text that called it the cost of quantization was wrong to do so and is corrected
in the README and in the Phase 4 audit (section 11). The folder `../phase4_open_weight/gemma_quantization/` keeps its
name because other files link to it; read it as "Gemma, two inference configurations".

## What the difference is

From `statistics/STATISTICAL_REPORT.md`:

- Overall: 116 against 101 correct of 300, +5.0 points for the unquantized run, 95% interval [+1.0, +9.2]. The two runs
  give the same scored answer on 237 of the 300 tasks.
- Of the net 15 tasks, **12 are one question type** (`depth_vs_occlusion`). Every reference answer for that type in the
  300-task subset is "no". The 4-bit run answered "yes" to all 12 and the unquantized run "no" to all 12, with the image
  and without it. That is one reply that flipped, counted twelve times.
- With that question type left out the difference is +1.0 point, interval [-2.6, +4.7].
- With answers accepted only as exact option text the overall difference is +3.3 points, interval [-1.0, +7.7].

So the evidence supports this and no more: **the two configurations differ in which fixed reply they give to some
question types. A graded loss of accuracy from lower precision is not shown.** That is itself worth knowing: for a model
that answers a question type with one reply, a small numerical change can move a dozen tasks at once, and an accuracy
difference of five points can come from a single such flip.

## What a controlled experiment would need

To attribute a difference to weight quantization, compute precision must be held fixed, and the other way round.

| Configuration | Weights | Compute | Fits a 16 GB T4 | Status |
|---|---|---|---|---|
| A | NF4 4-bit | float32 | yes (4.8 GB) | run (protocol v4) |
| B | NF4 4-bit | bfloat16 | expected to, not measured | **not run** |
| C | bfloat16 | bfloat16 | yes (10.6 GB) | run (protocol v5) |
| D | float32 | float32 | no (about 17 GB of weights) | not possible on this hardware |

One further run, B, would give both contrasts that this hardware allows: B against C isolates weight quantization at
bfloat16 compute, and A against B isolates compute precision at 4-bit weights. It would be the same 300 held-out tasks
under a new protocol (v6) frozen before the run, about 600 requests and roughly an hour and a half on a T4. Two things
would have to be fixed in advance:

1. **The measure.** Plain accuracy is dominated by flips of a fixed reply. The primary measure should be one that a
   single reply cannot move: balanced accuracy on yes/no types and accuracy on the remaining types, reported side by
   side with the share of tasks on which the two configurations give the same answer.
2. **A repeat of one configuration** in a separate session, to show that two sessions of the same configuration agree
   answer for answer. Decoding is greedy, so they should; if they do not, session-to-session variation has to be
   subtracted before any precision effect is read.

## Recommendation: do not run it now

- With one question type set aside, the two existing runs are within about a point of each other. A controlled run would
  most likely confirm "no detectable graded effect", and at 300 tasks it could not detect an effect smaller than about
  five points anyway.
- The question it answers, how precision changes this model, is not one of this benchmark's research questions. The
  benchmark asks whether recognition implies reasoning, and both configurations give the same answer to that.
- The single-reply behaviour that drives the difference is better addressed at its source, by balancing references and
  randomising option order in the next benchmark version (`PROPOSED_V4.md`). Once a fixed reply scores exactly chance, a
  flip no longer moves the score, and the comparison becomes interpretable without a new run.

If a statement about quantization is ever needed, the design above is what would support it. Until then every report
labels this pair as an inference-configuration comparison.
