# Revised statistical report

_Written by `scripts/phase5_statistics.py` from the raw replies, with the independent audit's scorer and tests. It replaces no earlier file: the frozen protocols, predictions and Phase 2 to 4 reports are unchanged._

## 1. Design

- **Unit of comparison:** the same 300 held-out task ids for every system (verified in the metric audit), from 113 base scenes.
- **What a "system" is:** a model run under one inference configuration. Differences between systems are differences between these configurations as run, not between architectures, sizes or training methods.

| Label | Configuration |
|---|---|
| claude-opus-5-5 | Claude Opus 5.5, hosted API, protocol v1 |
| qwen2.5-vl-7b-instruct | Qwen2.5-VL-7B-Instruct, local, NF4 4-bit weights, bfloat16 compute, protocol v3 |
| gemma-3-4b-it | Gemma 3 4B IT, local, NF4 4-bit weights, float32 compute, protocol v4 |
| gemma-3-4b-it-unquantized | Gemma 3 4B IT, local, bfloat16 weights and compute (no quantization), protocol v5 |

- **Interval:** 95% percentile interval from resampling base scenes with replacement (5,000 draws), so tasks from one scene stay together.
- **Tests:** exact McNemar on discordant tasks; sign-flip permutation over scenes (50,000 draws), which respects the clustering.
- **Effect sizes:** difference in percentage points; matched odds ratio (tasks only the first got right over tasks only the second got right) with an exact interval; Cohen's g.
- **Decision rule, fixed before the held-out replies were read:** one system is called higher only if the scene-bootstrap interval of the paired difference excludes zero.
- **Added here:** Holm adjustment of the permutation p-values over the six capability-level comparisons within each pair (recognition control, spatial reasoning, physical reasoning, occlusion reasoning, geometric reasoning, abstention on unobservable). A capability-level difference whose adjusted p is 0.05 or more is reported as not distinguishable even if its interval excludes zero.

## 1a. What this revision changes

1. **The reference model scores higher than each open-weight configuration, overall and on pooled reasoning, under every reading and with any one question type left out.** Smallest overall difference across all sensitivity analyses: 37.1 points.
2. **The two Gemma configurations are not shown to differ in any stable way.** The overall difference is +5.0 points [+1.0, +9.2] for the unquantized run, a net of 15 tasks, of which 12 are one question type (depth_vs_occlusion) in which every reference answer is the same and each configuration gives one reply throughout. Without that type the difference is +1.0 [-2.6, +4.7]. The earlier statement that the unquantized run was better "mostly on occlusion" described this one flipped reply. The pair also differs in more than quantization (section 1), so it is an inference-configuration comparison.
3. **Geometric accuracy is not a usable basis for comparing systems that give one reply per question type.** The reference model against unquantized Gemma on the geometric category is +18.0 [-3.8, +40.0], not distinguishable; but most of Gemma's correct geometric answers are "yes" to every robot-passage question. On yes/no questions scored so that one reply throughout earns nothing (section 4), the reference model reaches 0.88 and no open-weight configuration is above 0.50.
4. **The pre-specified recognition-minus-reasoning difference is positive in all four systems, but for Qwen it rests on a reading rule.** With answers accepted only as exact option text, Qwen's difference is -0.02 [-0.24, +0.22], because it gave most recognition answers as option numbers. The rule was in the parser before any held-out task was run and the model's own stated reasons agree with it in every such reply, so the frozen reading stands; the dependence is reported.
5. **One reported count was off by one** (false confident answers, unquantized Gemma: 184, not 183), and **three Qwen replies of a bare `null` were on unobservable tasks**, not answerable ones as an earlier note said. Neither changes a conclusion; both are corrected here.

## 2. Pre-specified primary result: recognition against reasoning, per system

Accuracy is rescaled so that guessing among the listed options scores 0 and a perfect score is 1, then recognition minus pooled reasoning is taken.

| System | Recognition | Reasoning | Difference | 95% CI | Interval excludes zero |
|---|---:|---:|---:|---|---|
| claude-opus-5-5 | 1.00 | 0.85 | +0.15 | [+0.09, +0.22] | yes |
| qwen2.5-vl-7b-instruct | 0.77 | 0.06 | +0.71 | [+0.52, +0.89] | yes |
| gemma-3-4b-it | 0.47 | 0.00 | +0.46 | [+0.22, +0.70] | yes |
| gemma-3-4b-it-unquantized | 0.50 | 0.11 | +0.39 | [+0.16, +0.63] | yes |

The hypothesis this benchmark was built to test is that recognition does not imply reliable reasoning. In every system the difference is positive and its interval excludes zero. Two cautions follow from the audit: the recognition score of a system that answers with option numbers depends on the reading rule (section 5), and the reasoning score of a system that gives one reply per question type is partly a base rate (section 6).

## 3. Paired comparisons

### claude-opus-5-5 against qwen2.5-vl-7b-instruct

| Scope | Tasks (scenes) | First | Second | Difference (points) | 95% CI | Only first / only second | McNemar p | Permutation p | Holm p | Odds ratio (95% CI) | Cohen's g | Reading |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---|
| overall | 300 (113) | 279 | 162 | +39.0 | [+33.0, +45.0] | 122 / 5 | <0.0001 | <0.0001 |  | 24.4 (10.2 to 76.5) | 0.46 | first higher |
| answerable | 240 (111) | 221 | 117 | +43.3 | [+36.5, +50.5] | 109 / 5 | <0.0001 | <0.0001 |  | 21.8 (9.1 to 68.5) | 0.46 | first higher |
| reasoning pooled | 200 (103) | 181 | 84 | +48.5 | [+40.1, +56.5] | 102 / 5 | <0.0001 | <0.0001 |  | 20.4 (8.5 to 64.2) | 0.45 | first higher |
| recognition control | 40 (40) | 40 | 33 | +17.5 | [+7.5, +30.0] | 7 / 0 | 0.016 | 0.015 | 0.015 | inf (1.4 to inf) | 0.50 | first higher |
| spatial reasoning | 50 (42) | 50 | 31 | +38.0 | [+23.5, +53.3] | 19 / 0 | <0.0001 | <0.0001 | 0.0002 | inf (4.7 to inf) | 0.50 | first higher |
| physical reasoning | 50 (42) | 49 | 26 | +46.0 | [+30.6, +62.0] | 23 / 0 | <0.0001 | <0.0001 | 0.0002 | inf (5.7 to inf) | 0.50 | first higher |
| occlusion reasoning | 50 (50) | 46 | 12 | +68.0 | [+54.0, +80.0] | 35 / 1 | <0.0001 | <0.0001 | 0.0001 | 35.0 (5.9 to 1421.4) | 0.47 | first higher |
| geometric reasoning | 50 (39) | 36 | 15 | +42.0 | [+22.4, +60.0] | 25 / 4 | 0.0001 | 0.0008 | 0.0015 | 6.2 (2.2 to 24.7) | 0.36 | first higher |
| abstention on unobservable | 60 (53) | 58 | 45 | +21.7 | [+11.7, +32.8] | 13 / 0 | 0.0002 | 0.0002 | 0.0007 | inf (3.0 to inf) | 0.50 | first higher |

### claude-opus-5-5 against gemma-3-4b-it

| Scope | Tasks (scenes) | First | Second | Difference (points) | 95% CI | Only first / only second | McNemar p | Permutation p | Holm p | Odds ratio (95% CI) | Cohen's g | Reading |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---|
| overall | 300 (113) | 279 | 101 | +59.3 | [+53.2, +65.4] | 186 / 8 | <0.0001 | <0.0001 |  | 23.2 (11.6 to 54.7) | 0.46 | first higher |
| answerable | 240 (111) | 221 | 101 | +50.0 | [+42.4, +57.6] | 128 / 8 | <0.0001 | <0.0001 |  | 16.0 (7.9 to 37.9) | 0.44 | first higher |
| reasoning pooled | 200 (103) | 181 | 77 | +52.0 | [+43.2, +60.5] | 112 / 8 | <0.0001 | <0.0001 |  | 14.0 (6.9 to 33.2) | 0.43 | first higher |
| recognition control | 40 (40) | 40 | 24 | +40.0 | [+25.0, +55.0] | 16 / 0 | <0.0001 | <0.0001 | 0.0001 | inf (3.9 to inf) | 0.50 | first higher |
| spatial reasoning | 50 (42) | 50 | 29 | +42.0 | [+27.1, +57.4] | 21 / 0 | <0.0001 | <0.0001 | 0.0001 | inf (5.2 to inf) | 0.50 | first higher |
| physical reasoning | 50 (42) | 49 | 18 | +62.0 | [+45.8, +76.5] | 31 / 0 | <0.0001 | <0.0001 | 0.0001 | inf (7.9 to inf) | 0.50 | first higher |
| occlusion reasoning | 50 (50) | 46 | 7 | +78.0 | [+64.0, +90.0] | 40 / 1 | <0.0001 | <0.0001 | 0.0001 | 40.0 (6.8 to 1618.9) | 0.48 | first higher |
| geometric reasoning | 50 (39) | 36 | 23 | +26.0 | [+3.6, +48.1] | 20 / 7 | 0.019 | 0.046 | 0.046 | 2.9 (1.2 to 8.0) | 0.24 | first higher |
| abstention on unobservable | 60 (53) | 58 | 0 | +96.7 | [+91.7, +100.0] | 58 / 0 | <0.0001 | <0.0001 | 0.0001 | inf (15.2 to inf) | 0.50 | first higher |

### claude-opus-5-5 against gemma-3-4b-it-unquantized

| Scope | Tasks (scenes) | First | Second | Difference (points) | 95% CI | Only first / only second | McNemar p | Permutation p | Holm p | Odds ratio (95% CI) | Cohen's g | Reading |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---|
| overall | 300 (113) | 279 | 116 | +54.3 | [+48.7, +59.9] | 172 / 9 | <0.0001 | <0.0001 |  | 19.1 (9.8 to 42.5) | 0.45 | first higher |
| answerable | 240 (111) | 221 | 115 | +44.2 | [+37.2, +51.1] | 115 / 9 | <0.0001 | <0.0001 |  | 12.8 (6.5 to 28.7) | 0.43 | first higher |
| reasoning pooled | 200 (103) | 181 | 90 | +45.5 | [+36.9, +53.8] | 100 / 9 | <0.0001 | <0.0001 |  | 11.1 (5.6 to 25.0) | 0.42 | first higher |
| recognition control | 40 (40) | 40 | 25 | +37.5 | [+22.5, +52.5] | 15 / 0 | <0.0001 | <0.0001 | 0.0001 | inf (3.6 to inf) | 0.50 | first higher |
| spatial reasoning | 50 (42) | 50 | 28 | +44.0 | [+28.6, +59.6] | 22 / 0 | <0.0001 | <0.0001 | 0.0001 | inf (5.5 to inf) | 0.50 | first higher |
| physical reasoning | 50 (42) | 49 | 16 | +66.0 | [+51.0, +80.4] | 33 / 0 | <0.0001 | <0.0001 | 0.0001 | inf (8.5 to inf) | 0.50 | first higher |
| occlusion reasoning | 50 (50) | 46 | 19 | +54.0 | [+40.0, +68.0] | 28 / 1 | <0.0001 | <0.0001 | 0.0001 | 28.0 (4.6 to 1144.9) | 0.47 | first higher |
| geometric reasoning | 50 (39) | 36 | 27 | +18.0 | [-3.8, +40.0] | 17 / 8 | 0.108 | 0.166 | 0.166 | 2.1 (0.9 to 5.7) | 0.18 | not distinguishable |
| abstention on unobservable | 60 (53) | 58 | 1 | +95.0 | [+88.7, +100.0] | 57 / 0 | <0.0001 | <0.0001 | 0.0001 | inf (15.0 to inf) | 0.50 | first higher |

### qwen2.5-vl-7b-instruct against gemma-3-4b-it

| Scope | Tasks (scenes) | First | Second | Difference (points) | 95% CI | Only first / only second | McNemar p | Permutation p | Holm p | Odds ratio (95% CI) | Cohen's g | Reading |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---|
| overall | 300 (113) | 162 | 101 | +20.3 | [+12.1, +28.3] | 103 / 42 | <0.0001 | <0.0001 |  | 2.5 (1.7 to 3.6) | 0.21 | first higher |
| answerable | 240 (111) | 117 | 101 | +6.7 | [-3.0, +16.4] | 58 / 42 | 0.133 | 0.205 |  | 1.4 (0.9 to 2.1) | 0.08 | not distinguishable |
| reasoning pooled | 200 (103) | 84 | 77 | +3.5 | [-6.9, +13.5] | 46 / 39 | 0.515 | 0.569 |  | 1.2 (0.8 to 1.9) | 0.04 | not distinguishable |
| recognition control | 40 (40) | 33 | 24 | +22.5 | [+5.0, +40.0] | 12 / 3 | 0.035 | 0.035 | 0.174 | 4.0 (1.1 to 22.1) | 0.30 | not distinguishable after adjustment |
| spatial reasoning | 50 (42) | 31 | 29 | +4.0 | [-12.2, +20.8] | 8 / 6 | 0.791 | 0.819 | 1.000 | 1.3 (0.4 to 4.7) | 0.07 | not distinguishable |
| physical reasoning | 50 (42) | 26 | 18 | +16.0 | [-2.1, +34.0] | 13 / 5 | 0.096 | 0.155 | 0.619 | 2.6 (0.9 to 9.3) | 0.22 | not distinguishable |
| occlusion reasoning | 50 (50) | 12 | 7 | +10.0 | [-6.0, +26.0] | 11 / 6 | 0.332 | 0.334 | 1.000 | 1.8 (0.6 to 6.0) | 0.15 | not distinguishable |
| geometric reasoning | 50 (39) | 15 | 23 | -16.0 | [-42.3, +12.5] | 14 / 22 | 0.243 | 0.334 | 1.000 | 0.6 (0.3 to 1.3) | 0.11 | not distinguishable |
| abstention on unobservable | 60 (53) | 45 | 0 | +75.0 | [+63.9, +85.2] | 45 / 0 | <0.0001 | <0.0001 | 0.0001 | inf (11.7 to inf) | 0.50 | first higher |

### qwen2.5-vl-7b-instruct against gemma-3-4b-it-unquantized

| Scope | Tasks (scenes) | First | Second | Difference (points) | 95% CI | Only first / only second | McNemar p | Permutation p | Holm p | Odds ratio (95% CI) | Cohen's g | Reading |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---|
| overall | 300 (113) | 162 | 116 | +15.3 | [+7.6, +22.9] | 100 / 54 | 0.0003 | 0.0004 |  | 1.9 (1.3 to 2.6) | 0.15 | first higher |
| answerable | 240 (111) | 117 | 115 | +0.8 | [-8.1, +9.9] | 56 / 54 | 0.924 | 0.931 |  | 1.0 (0.7 to 1.5) | 0.01 | not distinguishable |
| reasoning pooled | 200 (103) | 84 | 90 | -3.0 | [-13.6, +7.5] | 45 / 51 | 0.610 | 0.644 |  | 0.9 (0.6 to 1.3) | 0.03 | not distinguishable |
| recognition control | 40 (40) | 33 | 25 | +20.0 | [+2.5, +37.5] | 11 / 3 | 0.057 | 0.058 | 0.291 | 3.7 (1.0 to 20.5) | 0.29 | not distinguishable after adjustment |
| spatial reasoning | 50 (42) | 31 | 28 | +6.0 | [-10.6, +22.7] | 9 / 6 | 0.607 | 0.656 | 0.656 | 1.5 (0.5 to 5.1) | 0.10 | not distinguishable |
| physical reasoning | 50 (42) | 26 | 16 | +20.0 | [+1.9, +39.6] | 16 / 6 | 0.052 | 0.086 | 0.342 | 2.7 (1.0 to 8.3) | 0.23 | not distinguishable after adjustment |
| occlusion reasoning | 50 (50) | 12 | 19 | -14.0 | [-32.0, +4.0] | 7 / 14 | 0.189 | 0.190 | 0.453 | 0.5 (0.2 to 1.3) | 0.17 | not distinguishable |
| geometric reasoning | 50 (39) | 15 | 27 | -24.0 | [-50.9, +4.7] | 13 / 25 | 0.073 | 0.151 | 0.453 | 0.5 (0.2 to 1.1) | 0.16 | not distinguishable |
| abstention on unobservable | 60 (53) | 45 | 1 | +73.3 | [+62.1, +83.9] | 44 / 0 | <0.0001 | <0.0001 | 0.0001 | inf (11.4 to inf) | 0.50 | first higher |

### gemma-3-4b-it against gemma-3-4b-it-unquantized

| Scope | Tasks (scenes) | First | Second | Difference (points) | 95% CI | Only first / only second | McNemar p | Permutation p | Holm p | Odds ratio (95% CI) | Cohen's g | Reading |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---|
| overall | 300 (113) | 101 | 116 | -5.0 | [-9.2, -1.0] | 13 / 28 | 0.028 | 0.027 |  | 0.5 (0.2 to 0.9) | 0.18 | second higher |
| answerable | 240 (111) | 101 | 115 | -5.8 | [-10.7, -0.9] | 13 / 27 | 0.038 | 0.033 |  | 0.5 (0.2 to 1.0) | 0.17 | second higher |
| reasoning pooled | 200 (103) | 77 | 90 | -6.5 | [-12.1, -1.0] | 11 / 24 | 0.041 | 0.034 |  | 0.5 (0.2 to 1.0) | 0.19 | second higher |
| recognition control | 40 (40) | 24 | 25 | -2.5 | [-12.5, +7.5] | 2 / 3 | 1.000 | 1.000 | 1.000 | 0.7 (0.1 to 5.8) | 0.10 | not distinguishable |
| spatial reasoning | 50 (42) | 29 | 28 | +2.0 | [-4.2, +9.1] | 2 / 1 | 1.000 | 1.000 | 1.000 | 2.0 (0.1 to 118.0) | 0.17 | not distinguishable |
| physical reasoning | 50 (42) | 18 | 16 | +4.0 | [-6.0, +14.3] | 4 / 2 | 0.688 | 0.689 | 1.000 | 2.0 (0.3 to 22.1) | 0.17 | not distinguishable |
| occlusion reasoning | 50 (50) | 7 | 19 | -24.0 | [-38.0, -8.0] | 3 / 15 | 0.0075 | 0.0074 | 0.044 | 0.2 (0.0 to 0.7) | 0.33 | second higher |
| geometric reasoning | 50 (39) | 23 | 27 | -8.0 | [-20.0, +3.9] | 2 / 6 | 0.289 | 0.361 | 1.000 | 0.3 (0.0 to 1.9) | 0.25 | not distinguishable |
| abstention on unobservable | 60 (53) | 0 | 1 | -1.7 | [-5.3, +0.0] | 0 / 1 | 1.000 | 1.000 | 1.000 | 0.0 (0.0 to 39.0) | 0.50 | not distinguishable |

## 4. Yes/no questions scored so that one reply throughout earns nothing (exploratory)

Balanced accuracy over the answerable yes/no question types in which both references occur (in_contact, left_of, on_floor, passage_numeric, robot_passage): the mean of accuracy on reference-yes tasks and accuracy on reference-no tasks. A system that always says "yes", or always "no", scores 0.50. Abstaining on an answerable task counts as wrong.

| System | Tasks (reference yes / no) | Correct when yes | Correct when no | Plain accuracy | Balanced accuracy | 95% CI | Above 0.50 |
|---|---|---:|---:|---:|---:|---|---|
| claude-opus-5-5 | 74 (50 / 24) | 40 | 23 | 0.85 | 0.88 | [0.81, 0.95] | yes |
| qwen2.5-vl-7b-instruct | 74 (50 / 24) | 31 | 8 | 0.53 | 0.48 | [0.35, 0.60] | no |
| gemma-3-4b-it | 74 (50 / 24) | 38 | 2 | 0.54 | 0.42 | [0.32, 0.51] | no |
| gemma-3-4b-it-unquantized | 74 (50 / 24) | 35 | 2 | 0.50 | 0.39 | [0.30, 0.48] | no |

Geometric category split by kind of question:

| System | Passability, yes/no (robot_passage, passage_numeric) | Gap size and comparison (gap_bin, wider_gap) |
|---|---|---|
| claude-opus-5-5 | 22 of 33 | 14 of 17 |
| qwen2.5-vl-7b-instruct | 12 of 33 | 3 of 17 |
| gemma-3-4b-it | 19 of 33 | 4 of 17 |
| gemma-3-4b-it-unquantized | 18 of 33 | 9 of 17 |

Reference answers per yes/no question type in the subset (answerable tasks): depth_vs_occlusion: no 12; in_contact: no 5, yes 8; left_of: no 7, yes 7; on_floor: no 5, yes 9; passage_numeric: no 2, yes 9; robot_passage: no 5, yes 17.

## 5. Sensitivity to how replies are read (exploratory)

| System | Overall correct, as frozen | Exact option text only | Bare `null` read as abstention | Recognition, as frozen / exact only | Correct abstention, as frozen / `null` as abstention | Primary difference, as frozen / exact only |
|---|---:|---:|---:|---|---|---|
| claude-opus-5-5 | 279 | 273 | 279 | 40 / 40 | 58 / 58 | +0.15 / +0.20 [+0.13, +0.28] |
| qwen2.5-vl-7b-instruct | 162 | 139 | 165 | 33 / 11 | 45 / 48 | +0.71 / -0.02 [-0.24, +0.22] |
| gemma-3-4b-it | 101 | 100 | 101 | 24 / 24 | 0 / 0 | +0.46 / +0.47 [+0.22, +0.70] |
| gemma-3-4b-it-unquantized | 116 | 110 | 116 | 25 / 23 | 1 / 1 | +0.39 / +0.36 [+0.12, +0.61] |

Overall paired differences under each reading:

| Pair | As frozen | Exact option text only | Bare `null` as abstention |
|---|---|---|---|
| claude-opus-5-5 against qwen2.5-vl-7b-instruct | +39.0 [+33.0, +45.0], first higher | +44.7 [+38.9, +50.6], first higher | +38.0 [+32.1, +44.3], first higher |
| claude-opus-5-5 against gemma-3-4b-it | +59.3 [+53.2, +65.4], first higher | +57.7 [+51.4, +63.6], first higher | +59.3 [+53.2, +65.4], first higher |
| claude-opus-5-5 against gemma-3-4b-it-unquantized | +54.3 [+48.7, +59.9], first higher | +54.3 [+48.3, +60.3], first higher | +54.3 [+48.7, +60.1], first higher |
| qwen2.5-vl-7b-instruct against gemma-3-4b-it | +20.3 [+12.1, +28.3], first higher | +13.0 [+4.6, +21.0], first higher | +21.3 [+13.2, +29.4], first higher |
| qwen2.5-vl-7b-instruct against gemma-3-4b-it-unquantized | +15.3 [+7.6, +22.9], first higher | +9.7 [+1.8, +17.9], first higher | +16.3 [+8.3, +24.3], first higher |
| gemma-3-4b-it against gemma-3-4b-it-unquantized | -5.0 [-9.2, -1.0], second higher | -3.3 [-7.7, +1.0], not distinguishable | -5.0 [-9.1, -1.0], second higher |

The frozen reading is the primary one. The alternatives are shown so that a reader can see which conclusions depend on it.

## 6. Sensitivity to one question type at a time (exploratory)

For each pair, the overall difference was recomputed 22 times, each time leaving out one question type. This removes nothing from the benchmark; it shows how much of a difference rests on a single type.

| Pair | Overall difference, net tasks | Range when one type is left out | Type that moves it most (net tasks) | Difference without that type | 95% CI | Reading |
|---|---|---|---|---:|---|---|
| claude-opus-5-5 against qwen2.5-vl-7b-instruct | +39.0, +117 | +37.1 to +41.4 | stack_count (+13) | +37.1 | [+31.0, +43.5] | first higher |
| claude-opus-5-5 against gemma-3-4b-it | +59.3, +178 | +57.1 to +63.8 | closest_to_robot (+18) | +59.5 | [+52.9, +66.2] | first higher |
| claude-opus-5-5 against gemma-3-4b-it-unquantized | +54.3, +163 | +51.8 to +58.2 | closest_to_robot (+20) | +53.2 | [+46.8, +59.3] | first higher |
| qwen2.5-vl-7b-instruct against gemma-3-4b-it | +20.3, +61 | +17.5 to +24.3 | passage_numeric (+11) | +17.5 | [+10.1, +25.4] | first higher |
| qwen2.5-vl-7b-instruct against gemma-3-4b-it-unquantized | +15.3, +46 | +11.9 to +19.1 | closest_to_robot (+12) | +12.6 | [+4.4, +20.9] | first higher |
| gemma-3-4b-it against gemma-3-4b-it-unquantized | -5.0, -15 | -6.3 to -1.0 | depth_vs_occlusion (-12) | -1.0 | [-4.7, +2.6] | not distinguishable |

## 7. Clustering by scene

| System | Wilson 95% (tasks independent) | Scene-bootstrap 95% | Within-scene correlation |
|---|---|---|---:|
| claude-opus-5-5 | [89.5, 95.4] | [90.3, 95.6] | -0.20 |
| qwen2.5-vl-7b-instruct | [48.3, 59.6] | [47.8, 60.0] | +0.06 |
| gemma-3-4b-it | [28.6, 39.2] | [28.4, 39.2] | +0.03 |
| gemma-3-4b-it-unquantized | [33.3, 44.3] | [33.7, 43.5] | -0.09 |

With a median of two tasks per scene and little within-scene correlation, the two kinds of interval nearly coincide. All comparisons above use the scene-level procedure regardless.
