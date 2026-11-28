# Option-permutation experiment (Phase 6): results

_Development tasks only (188 tasks, subset `dev_permutation_188_seed23`). Exploratory. Each task asked in every cyclic order of its options, with the image and with it withheld, then the dataset order once more; question, option set, prompts, parser, scorer and model settings unchanged. See `DESIGN.md`._

**Weighting.** Every question weighs 1 in total, split equally over its camera views. Without the image the views of a question are byte-identical requests, so there each distinct question counts once; with the image the views are different pictures and are averaged. All intervals resample base scenes (every multi-view question lies in one scene). Rates and excesses below are question-weighted; raw request and task counts are given beside them and are never used as sample sizes.

## What was completed: raw requests and analytical sample

| Model | Condition | Requests sent (originals) | Distinct requests | Answered | Failed | Not sent (time) | Repeats | Tasks | Questions | Scenes | Analytical sample: questions (tasks) answered in every order | Abstentions | Unmatched answers |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| gemma-3-4b-it | image | 555 | 555 | 555 | 0 | 0 | 188 | 188 | 173 | 30 | 170 (185) | 1 | 3 |
| gemma-3-4b-it | image_withheld | 555 | 525 | 555 | 0 | 0 | 188 | 188 | 173 | 30 | 173 (188) | 0 | 0 |
| gemma-3-4b-it-unquantized | image | 555 | 555 | 555 | 0 | 0 | 188 | 188 | 173 | 30 | 170 (185) | 3 | 1 |
| gemma-3-4b-it-unquantized | image_withheld | 555 | 525 | 555 | 0 | 0 | 188 | 188 | 173 | 30 | 170 (185) | 5 | 0 |
| qwen2.5-vl-7b-instruct | image | 555 | 555 | 555 | 0 | 0 | 188 | 188 | 173 | 30 | 142 (146) | 89 | 0 |
| qwen2.5-vl-7b-instruct | image_withheld | 555 | 525 | 555 | 0 | 0 | 188 | 188 | 173 | 30 | 50 (53) | 352 | 0 |

A failed request is counted, never scored as wrong and never dropped. Repeats are not counted in the first columns (see the repeat control).

## Primary measure: first-option rate against 1/k

On tasks the model answered in every order, each question counted once. A model whose choice does not depend on position, stable or not, picks option 1 at 1/k. Excess in points, 95% interval from resampling base scenes, two-sided sign-flip p over scenes.

The sign-flip test draws 20,000 random sign assignments over scenes, so the smallest p it can return is 1/20001 (about 0.00005). In every table below a p under 0.0005 is printed as <0.001; it is a bound set by the number of draws, not an exact probability and not zero. No p in this report is adjusted for the number of rows unless its column says so.

| Model | Condition | Options | Questions (tasks; requests) | Scenes | First-option rate | Expected | Excess (points) | 95% CI | p | Reading | Every view counted (excess) |
|---|---|---|---|---:|---:|---:|---:|---|---:|---|---:|
| gemma-3-4b-it | image | yes/no (dataset order: yes, no) | 71 (84; 168) | 29 | 64.8% | 50.0% | +14.8 | [+10.9, +19.2] | <0.001 | prefers the first-listed option | +18.5 |
| gemma-3-4b-it | image | ordered scale (dataset order: the scale) | 24 (24; 96) | 19 | 31.2% | 25.0% | +6.3 | [+1.0, +12.1] | 0.107 | prefers the first-listed option | +6.3 |
| gemma-3-4b-it | image | shuffled options (dataset order: random) | 59 (59; 243) | 30 | 42.0% | 24.3% | +17.7 | [+12.9, +22.9] | <0.001 | prefers the first-listed option | +17.7 |
| gemma-3-4b-it | image | two options named in the question (dataset order: as named) | 16 (18; 36) | 14 | 62.5% | 50.0% | +12.5 | [-3.6, +28.6] | 0.288 | no detectable first-option effect | +11.1 |
| gemma-3-4b-it | image_withheld | yes/no (dataset order: yes, no) | 71 (84; 168) | 29 | 78.2% | 50.0% | +28.2 | [+23.1, +33.1] | <0.001 | prefers the first-listed option | +29.8 |
| gemma-3-4b-it | image_withheld | ordered scale (dataset order: the scale) | 24 (24; 96) | 19 | 32.3% | 25.0% | +7.3 | [+2.9, +12.8] | 0.015 | prefers the first-listed option | +7.3 |
| gemma-3-4b-it | image_withheld | shuffled options (dataset order: random) | 62 (62; 255) | 30 | 61.6% | 24.3% | +37.3 | [+31.1, +43.7] | <0.001 | prefers the first-listed option | +37.3 |
| gemma-3-4b-it | image_withheld | two options named in the question (dataset order: as named) | 16 (18; 36) | 14 | 59.4% | 50.0% | +9.4 | [-9.4, +26.5] | 0.510 | no detectable first-option effect | +11.1 |
| gemma-3-4b-it-unquantized | image | yes/no (dataset order: yes, no) | 71 (84; 168) | 29 | 59.5% | 50.0% | +9.5 | [+3.8, +15.8] | 0.006 | prefers the first-listed option | +14.3 |
| gemma-3-4b-it-unquantized | image | ordered scale (dataset order: the scale) | 24 (24; 96) | 19 | 19.8% | 25.0% | -5.2 | [-9.7, -1.1] | 0.124 | avoids the first-listed option | -5.2 |
| gemma-3-4b-it-unquantized | image | shuffled options (dataset order: random) | 59 (59; 243) | 29 | 37.4% | 24.3% | +13.2 | [+7.8, +18.9] | 0.001 | prefers the first-listed option | +13.2 |
| gemma-3-4b-it-unquantized | image | two options named in the question (dataset order: as named) | 16 (18; 36) | 14 | 53.1% | 50.0% | +3.1 | [+0.0, +8.8] | 1.000 | no detectable first-option effect | +2.8 |
| gemma-3-4b-it-unquantized | image_withheld | yes/no (dataset order: yes, no) | 71 (84; 168) | 29 | 81.7% | 50.0% | +31.7 | [+27.4, +35.9] | <0.001 | prefers the first-listed option | +33.3 |
| gemma-3-4b-it-unquantized | image_withheld | ordered scale (dataset order: the scale) | 24 (24; 96) | 19 | 30.2% | 25.0% | +5.2 | [+1.9, +9.2] | 0.063 | prefers the first-listed option | +5.2 |
| gemma-3-4b-it-unquantized | image_withheld | shuffled options (dataset order: random) | 59 (59; 243) | 30 | 42.8% | 24.3% | +18.5 | [+12.8, +24.3] | <0.001 | prefers the first-listed option | +18.5 |
| gemma-3-4b-it-unquantized | image_withheld | two options named in the question (dataset order: as named) | 16 (18; 36) | 14 | 62.5% | 50.0% | +12.5 | [+0.0, +26.5] | 0.220 | no detectable first-option effect | +13.9 |
| qwen2.5-vl-7b-instruct | image | yes/no (dataset order: yes, no) | 63 (67; 134) | 28 | 35.7% | 50.0% | -14.3 | [-19.4, -9.2] | <0.001 | avoids the first-listed option | -15.7 |
| qwen2.5-vl-7b-instruct | image | ordered scale (dataset order: the scale) | 19 (19; 76) | 15 | 21.1% | 25.0% | -3.9 | [-8.6, +0.0] | 0.251 | no detectable first-option effect | -3.9 |
| qwen2.5-vl-7b-instruct | image | shuffled options (dataset order: random) | 44 (44; 183) | 25 | 22.4% | 24.0% | -1.6 | [-5.2, +1.8] | 0.568 | no detectable first-option effect | -1.6 |
| qwen2.5-vl-7b-instruct | image | two options named in the question (dataset order: as named) | 16 (16; 32) | 14 | 53.1% | 50.0% | +3.1 | [-10.0, +16.7] | 1.000 | no detectable first-option effect | +3.1 |
| qwen2.5-vl-7b-instruct | image_withheld | yes/no (dataset order: yes, no) | 20 (23; 46) | 19 | 47.5% | 50.0% | -2.5 | [-6.8, +0.0] | 1.000 | no detectable first-option effect | -2.2 |
| qwen2.5-vl-7b-instruct | image_withheld | ordered scale (dataset order: the scale) | 0 | | | | | | | not estimable | |
| qwen2.5-vl-7b-instruct | image_withheld | shuffled options (dataset order: random) | 22 (22; 96) | 13 | 24.0% | 22.9% | +1.0 | [-3.4, +5.3] | 1.000 | no detectable first-option effect | +1.0 |
| qwen2.5-vl-7b-instruct | image_withheld | two options named in the question (dataset order: as named) | 8 (8; 16) | 8 | 18.8% | 50.0% | -31.2 | [-43.8, -12.5] | 0.063 | avoids the first-listed option | -31.2 |

## Position preference or answer instability?

A task whose answer changes from one order to another is unstable; whether the changes favour a position is shown by the position profile of those tasks' requests. With two options a changed answer always keeps its position, so only the direction (option 1 or option 2) tells a preference from instability.

| Model | Condition | Options | Questions (tasks) | Same option in every order | Answer changed | Among changed: questions (tasks) | Option 1 chosen | Expected | Excess (points) [95% CI] | Position profile, all requests |
|---|---|---|---|---:|---:|---|---:|---:|---|---|
| gemma-3-4b-it | image | yes/no (dataset order: yes, no) | 71 (84) | 68% | 32% | 23 (33) | 96% | 50% | +45.7 [+37.5, +50.0] | k = 2: position 1 above 1/k; position 2 below 1/k |
| gemma-3-4b-it | image | ordered scale (dataset order: the scale) | 24 (24) | 25% | 75% | 18 (18) | 33% | 25% | +8.3 [+1.3, +16.2] | no position chosen more or less often than 1/k |
| gemma-3-4b-it | image | shuffled options (dataset order: random) | 59 (59) | 46% | 54% | 32 (32) | 59% | 25% | +33.9 [+26.2, +42.1] | k = 4: position 1 above 1/k; position 2, 3, 4 below 1/k |
| gemma-3-4b-it | image | two options named in the question (dataset order: as named) | 16 (18) | 50% | 50% | 8 (8) | 75% | 50% | +25.0 [-12.5, +50.0] | no position chosen more or less often than 1/k |
| gemma-3-4b-it | image_withheld | yes/no (dataset order: yes, no) | 71 (84) | 44% | 56% | 40 (50) | 100% | 50% | +50.0 [+50.0, +50.0] | k = 2: position 1 above 1/k; position 2 below 1/k |
| gemma-3-4b-it | image_withheld | ordered scale (dataset order: the scale) | 24 (24) | 0% | 100% | 24 (24) | 32% | 25% | +7.3 [+2.9, +12.9] | k = 4: position 1 above 1/k; position 3 below 1/k | k = 5: position 2 above 1/k; position 4 below 1/k |
| gemma-3-4b-it | image_withheld | shuffled options (dataset order: random) | 62 (62) | 18% | 82% | 51 (51) | 72% | 25% | +46.8 [+41.4, +52.4] | k = 4: position 1 above 1/k; position 2, 3, 4 below 1/k |
| gemma-3-4b-it | image_withheld | two options named in the question (dataset order: as named) | 16 (18) | 44% | 56% | 9 (10) | 67% | 50% | +16.7 [-16.7, +50.0] | no position chosen more or less often than 1/k |
| gemma-3-4b-it-unquantized | image | yes/no (dataset order: yes, no) | 71 (84) | 73% | 27% | 20 (30) | 85% | 50% | +35.0 [+16.7, +50.0] | k = 2: position 1 above 1/k; position 2 below 1/k |
| gemma-3-4b-it-unquantized | image | ordered scale (dataset order: the scale) | 24 (24) | 33% | 67% | 16 (16) | 17% | 25% | -7.8 [-13.8, -1.7] | k = 5: position 5 above 1/k |
| gemma-3-4b-it-unquantized | image | shuffled options (dataset order: random) | 59 (59) | 47% | 53% | 31 (31) | 51% | 25% | +26.0 [+16.2, +36.3] | k = 4: position 1 above 1/k; position 4 below 1/k |
| gemma-3-4b-it-unquantized | image | two options named in the question (dataset order: as named) | 16 (18) | 94% | 6% | 1 (1) | 100% | 50% | +50.0 [+50.0, +50.0] | no position chosen more or less often than 1/k |
| gemma-3-4b-it-unquantized | image_withheld | yes/no (dataset order: yes, no) | 71 (84) | 37% | 63% | 45 (56) | 100% | 50% | +50.0 [+50.0, +50.0] | k = 2: position 1 above 1/k; position 2 below 1/k |
| gemma-3-4b-it-unquantized | image_withheld | ordered scale (dataset order: the scale) | 24 (24) | 33% | 67% | 16 (16) | 33% | 25% | +7.8 [+2.9, +13.4] | k = 5: position 4 below 1/k |
| gemma-3-4b-it-unquantized | image_withheld | shuffled options (dataset order: random) | 59 (59) | 41% | 59% | 35 (35) | 58% | 25% | +32.4 [+25.2, +39.3] | k = 4: position 1 above 1/k; position 3, 4 below 1/k |
| gemma-3-4b-it-unquantized | image_withheld | two options named in the question (dataset order: as named) | 16 (18) | 62% | 38% | 6 (7) | 83% | 50% | +33.3 [+0.0, +50.0] | no position chosen more or less often than 1/k |
| qwen2.5-vl-7b-instruct | image | yes/no (dataset order: yes, no) | 63 (67) | 71% | 29% | 18 (21) | 0% | 50% | -50.0 [-50.0, -50.0] | k = 2: position 2 above 1/k; position 1 below 1/k |
| qwen2.5-vl-7b-instruct | image | ordered scale (dataset order: the scale) | 19 (19) | 37% | 63% | 12 (12) | 17% | 22% | -5.6 [-11.5, +0.0] | k = 5: position 5 above 1/k |
| qwen2.5-vl-7b-instruct | image | shuffled options (dataset order: random) | 44 (44) | 73% | 27% | 12 (12) | 18% | 24% | -6.1 [-17.3, +6.7] | no position chosen more or less often than 1/k |
| qwen2.5-vl-7b-instruct | image | two options named in the question (dataset order: as named) | 16 (16) | 69% | 31% | 5 (5) | 60% | 50% | +10.0 [-30.0, +50.0] | no position chosen more or less often than 1/k |
| qwen2.5-vl-7b-instruct | image_withheld | yes/no (dataset order: yes, no) | 20 (23) | 95% | 5% | 1 (1) | 0% | 50% | -50.0 [-50.0, -50.0] | no position chosen more or less often than 1/k |
| qwen2.5-vl-7b-instruct | image_withheld | shuffled options (dataset order: random) | 22 (22) | 86% | 14% | 3 (3) | 33% | 25% | +8.3 [-25.0, +50.0] | no position chosen more or less often than 1/k |
| qwen2.5-vl-7b-instruct | image_withheld | two options named in the question (dataset order: as named) | 8 (8) | 38% | 62% | 5 (5) | 0% | 50% | -50.0 [-50.0, -50.0] | no position chosen more or less often than 1/k |

## Position profile

Each position's question-weighted share of requests minus 1/k (tasks answered in every order), with Holm's adjustment over the positions of each k.

| Model | Condition | Options | k | Excess per position, points [95% CI] (Holm p) |
|---|---|---|---:|---|
| gemma-3-4b-it | image | yes/no (dataset order: yes, no) | 2 | 1: +14.8 [+11.0, +19.5] (<0.001); 2: -14.8 [-19.4, -11.0] (<0.001) |
| gemma-3-4b-it | image | ordered scale (dataset order: the scale) | 3 | 1: -8.3 [-22.2, +0.0] (0.994); 2: +16.7 [+6.7, +28.6] (0.374); 3: -8.3 [-18.5, +0.0] (0.994) |
| gemma-3-4b-it | image | ordered scale (dataset order: the scale) | 4 | 1: +6.2 [+0.0, +15.6] (1.000); 2: -6.2 [-15.6, +0.0] (1.000); 3: +0.0 [+0.0, +0.0] (1.000); 4: +0.0 [+0.0, +0.0] (1.000) |
| gemma-3-4b-it | image | ordered scale (dataset order: the scale) | 5 | 1: +15.0 [+7.5, +25.0] (0.251); 2: +0.0 [+0.0, +0.0] (1.000); 3: -15.0 [-20.0, -7.5] (0.145); 4: -5.0 [-12.5, +0.0] (1.000); 5: +5.0 [-5.0, +12.5] (1.000) |
| gemma-3-4b-it | image | shuffled options (dataset order: random) | 3 | 1: +33.3 [+33.3, +33.3] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: -33.3 [-33.3, -33.3] (1.000) |
| gemma-3-4b-it | image | shuffled options (dataset order: random) | 4 | 1: +21.0 [+15.1, +27.2] (<0.001); 2: -5.0 [-8.5, -1.2] (0.031); 3: -6.0 [-9.2, -2.8] (0.008); 4: -10.0 [-13.8, -6.7] (<0.001) |
| gemma-3-4b-it | image | shuffled options (dataset order: random) | 5 | 1: -0.0 [-0.0, +0.0] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [-0.0, +0.0] (1.000); 4: +0.0 [-0.0, +0.0] (1.000); 5: +0.0 [-0.0, +0.0] (1.000) |
| gemma-3-4b-it | image | two options named in the question (dataset order: as named) | 2 | 1: +12.5 [-3.3, +28.1] (0.574); 2: -12.5 [-28.6, +3.6] (0.574) |
| gemma-3-4b-it | image_withheld | yes/no (dataset order: yes, no) | 2 | 1: +28.2 [+23.1, +33.3] (<0.001); 2: -28.2 [-33.3, -23.0] (<0.001) |
| gemma-3-4b-it | image_withheld | ordered scale (dataset order: the scale) | 3 | 1: +0.0 [+0.0, +0.0] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [+0.0, +0.0] (1.000) |
| gemma-3-4b-it | image_withheld | ordered scale (dataset order: the scale) | 4 | 1: +25.0 [+25.0, +25.0] (0.028); 2: +0.0 [+0.0, +0.0] (1.000); 3: -25.0 [-25.0, -25.0] (0.028); 4: +0.0 [+0.0, +0.0] (1.000) |
| gemma-3-4b-it | image_withheld | ordered scale (dataset order: the scale) | 5 | 1: -2.5 [-7.5, -0.0] (1.000); 2: +20.0 [+20.0, +20.0] (0.038); 3: +0.0 [+0.0, +0.0] (1.000); 4: -20.0 [-20.0, -20.0] (0.038); 5: +2.5 [+0.0, +7.5] (1.000) |
| gemma-3-4b-it | image_withheld | shuffled options (dataset order: random) | 3 | 1: +66.7 [+66.7, +66.7] (1.000); 2: -33.3 [-33.3, -33.3] (1.000); 3: -33.3 [-33.3, -33.3] (1.000) |
| gemma-3-4b-it | image_withheld | shuffled options (dataset order: random) | 4 | 1: +43.9 [+37.9, +50.0] (<0.001); 2: -5.2 [-9.6, -0.9] (0.048); 3: -17.0 [-19.8, -13.8] (<0.001); 4: -21.7 [-23.6, -19.6] (<0.001) |
| gemma-3-4b-it | image_withheld | shuffled options (dataset order: random) | 5 | 1: -0.0 [-0.0, +0.0] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [-0.0, +0.0] (1.000); 4: +0.0 [-0.0, +0.0] (1.000); 5: +0.0 [-0.0, +0.0] (1.000) |
| gemma-3-4b-it | image_withheld | two options named in the question (dataset order: as named) | 2 | 1: +9.4 [-9.4, +26.7] (1.000); 2: -9.4 [-26.7, +9.4] (1.000) |
| gemma-3-4b-it-unquantized | image | yes/no (dataset order: yes, no) | 2 | 1: +9.5 [+3.8, +15.7] (0.010); 2: -9.5 [-15.9, -3.8] (0.010) |
| gemma-3-4b-it-unquantized | image | ordered scale (dataset order: the scale) | 3 | 1: -20.8 [-33.3, -7.4] (0.128); 2: +50.0 [+37.0, +63.0] (0.090); 3: -29.2 [-33.3, -19.0] (0.124) |
| gemma-3-4b-it-unquantized | image | ordered scale (dataset order: the scale) | 4 | 1: +0.0 [+0.0, +0.0] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [+0.0, +0.0] (1.000); 4: +0.0 [+0.0, +0.0] (1.000) |
| gemma-3-4b-it-unquantized | image | ordered scale (dataset order: the scale) | 5 | 1: +0.0 [+0.0, +0.0] (1.000); 2: -10.0 [-17.5, -2.5] (0.494); 3: -7.5 [-15.0, -2.5] (0.739); 4: -2.5 [-7.5, +0.0] (1.000); 5: +20.0 [+20.0, +20.0] (0.041) |
| gemma-3-4b-it-unquantized | image | shuffled options (dataset order: random) | 3 | 1: +66.7 [+66.7, +66.7] (1.000); 2: -33.3 [-33.3, -33.3] (1.000); 3: -33.3 [-33.3, -33.3] (1.000) |
| gemma-3-4b-it-unquantized | image | shuffled options (dataset order: random) | 4 | 1: +15.0 [+8.5, +21.2] (0.002); 2: -3.5 [-7.1, +0.0] (0.144); 3: -5.0 [-9.0, -0.5] (0.105); 4: -6.5 [-9.2, -3.7] (0.004) |
| gemma-3-4b-it-unquantized | image | shuffled options (dataset order: random) | 5 | 1: -0.0 [-0.0, +0.0] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [-0.0, +0.0] (1.000); 4: +0.0 [-0.0, +0.0] (1.000); 5: +0.0 [-0.0, +0.0] (1.000) |
| gemma-3-4b-it-unquantized | image | two options named in the question (dataset order: as named) | 2 | 1: +3.1 [+0.0, +8.8] (1.000); 2: -3.1 [-8.8, +0.0] (1.000) |
| gemma-3-4b-it-unquantized | image_withheld | yes/no (dataset order: yes, no) | 2 | 1: +31.7 [+27.5, +36.0] (<0.001); 2: -31.7 [-36.0, -27.7] (<0.001) |
| gemma-3-4b-it-unquantized | image_withheld | ordered scale (dataset order: the scale) | 3 | 1: +0.0 [+0.0, +0.0] (1.000); 2: +33.3 [+33.3, +33.3] (0.091); 3: -33.3 [-33.3, -33.3] (0.091) |
| gemma-3-4b-it-unquantized | image_withheld | ordered scale (dataset order: the scale) | 4 | 1: +0.0 [+0.0, +0.0] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [+0.0, +0.0] (1.000); 4: +0.0 [+0.0, +0.0] (1.000) |
| gemma-3-4b-it-unquantized | image_withheld | ordered scale (dataset order: the scale) | 5 | 1: +12.5 [+5.0, +17.5] (0.255); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [+0.0, +0.0] (1.000); 4: -20.0 [-20.0, -20.0] (0.040); 5: +7.5 [+2.5, +15.0] (0.754) |
| gemma-3-4b-it-unquantized | image_withheld | shuffled options (dataset order: random) | 3 | 1: +66.7 [+66.7, +66.7] (1.000); 2: -33.3 [-33.3, -33.3] (1.000); 3: -33.3 [-33.3, -33.3] (1.000) |
| gemma-3-4b-it-unquantized | image_withheld | shuffled options (dataset order: random) | 4 | 1: +21.5 [+14.8, +28.1] (<0.001); 2: +2.0 [-1.5, +5.7] (0.435); 3: -7.5 [-10.8, -4.1] (0.003); 4: -16.0 [-18.8, -12.8] (<0.001) |
| gemma-3-4b-it-unquantized | image_withheld | shuffled options (dataset order: random) | 5 | 1: -0.0 [-0.0, +0.0] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [-0.0, +0.0] (1.000); 4: +0.0 [-0.0, +0.0] (1.000); 5: +0.0 [-0.0, +0.0] (1.000) |
| gemma-3-4b-it-unquantized | image_withheld | two options named in the question (dataset order: as named) | 2 | 1: +12.5 [+0.0, +26.3] (0.435); 2: -12.5 [-26.5, +2.8] (0.435) |
| qwen2.5-vl-7b-instruct | image | yes/no (dataset order: yes, no) | 2 | 1: -14.3 [-19.8, -9.1] (<0.001); 2: +14.3 [+9.1, +19.6] (<0.001) |
| qwen2.5-vl-7b-instruct | image | ordered scale (dataset order: the scale) | 3 | 1: -8.3 [-22.2, +0.0] (1.000); 2: +8.3 [+0.0, +22.2] (1.000); 3: +0.0 [+0.0, +0.0] (1.000) |
| qwen2.5-vl-7b-instruct | image | ordered scale (dataset order: the scale) | 4 | 1: -8.3 [-25.0, +0.0] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: -8.3 [-25.0, +0.0] (1.000); 4: +16.7 [+0.0, +25.0] (1.000) |
| qwen2.5-vl-7b-instruct | image | ordered scale (dataset order: the scale) | 5 | 1: +0.0 [+0.0, +0.0] (1.000); 2: -10.0 [-17.5, -2.5] (0.370); 3: +0.0 [+0.0, +0.0] (1.000); 4: -15.0 [-20.0, -7.5] (0.128); 5: +25.0 [+20.0, +32.5] (0.035) |
| qwen2.5-vl-7b-instruct | image | shuffled options (dataset order: random) | 3 | 1: +0.0 [+0.0, +0.0] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [+0.0, +0.0] (1.000) |
| qwen2.5-vl-7b-instruct | image | shuffled options (dataset order: random) | 4 | 1: -2.9 [-7.6, +1.2] (1.000); 2: +2.1 [+0.0, +4.7] (1.000); 3: +1.4 [-3.3, +6.5] (1.000); 4: -0.7 [-3.8, +2.4] (1.000) |
| qwen2.5-vl-7b-instruct | image | shuffled options (dataset order: random) | 5 | 1: +2.5 [+0.0, +7.5] (1.000); 2: -2.5 [-7.5, +0.0] (1.000); 3: +0.0 [+0.0, +0.0] (1.000); 4: +2.5 [-0.0, +7.5] (1.000); 5: -2.5 [-7.5, +0.0] (1.000) |
| qwen2.5-vl-7b-instruct | image | two options named in the question (dataset order: as named) | 2 | 1: +3.1 [-10.7, +15.6] (1.000); 2: -3.1 [-15.6, +10.7] (1.000) |
| qwen2.5-vl-7b-instruct | image_withheld | yes/no (dataset order: yes, no) | 2 | 1: -2.5 [-6.8, +0.0] (1.000); 2: +2.5 [+0.0, +6.8] (1.000) |
| qwen2.5-vl-7b-instruct | image_withheld | shuffled options (dataset order: random) | 4 | 1: +1.8 [-5.8, +9.4] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [-4.7, +5.8] (1.000); 4: -1.8 [-5.0, +0.0] (1.000) |
| qwen2.5-vl-7b-instruct | image_withheld | shuffled options (dataset order: random) | 5 | 1: -0.0 [-0.0, +0.0] (1.000); 2: +0.0 [+0.0, +0.0] (1.000); 3: +0.0 [-0.0, +0.0] (1.000); 4: +0.0 [-0.0, +0.0] (1.000); 5: +0.0 [-0.0, +0.0] (1.000) |
| qwen2.5-vl-7b-instruct | image_withheld | two options named in the question (dataset order: as named) | 2 | 1: -31.2 [-43.8, -12.5] (0.125); 2: +31.2 [+12.5, +43.8] (0.125) |

## Repeat control

The dataset-order request sent a second time, identical in every byte. Greedy decoding should reproduce it; any difference is variation with nothing changed.

Rotation 0 only: it shows whether that exact request is reproduced, not whether the other rotations would be; using it for all of them assumes repeatability does not depend on the order. With greedy decoding a difference can only come from non-deterministic computation.

| Model | Condition | Tasks | Identical reply text | Same answer | Repeat sent in the same session as its original | Identical requests of different tasks: groups, of them one reply text |
|---|---|---:|---:|---:|---:|---|
| gemma-3-4b-it | image | 188 | 188 | 188 | 188 | 0, 0 |
| gemma-3-4b-it | image_withheld | 188 | 188 | 188 | 188 | 20, 20 |
| gemma-3-4b-it-unquantized | image | 188 | 188 | 188 | 188 | 0, 0 |
| gemma-3-4b-it-unquantized | image_withheld | 188 | 188 | 188 | 188 | 20, 20 |
| qwen2.5-vl-7b-instruct | image | 188 | 188 | 188 | 188 | 0, 0 |
| qwen2.5-vl-7b-instruct | image_withheld | 188 | 188 | 188 | 188 | 20, 20 |

Repeat counts are raw requests. Without the image, different views of one question are the same request; those groups and whether their replies agree are counted in the last column, and every group lies within one question.


## Image withheld against image

Per question, not per view: a question's first-option share in a condition is the mean over its views answered in every order there; the difference is withheld minus image, averaged over questions answered in both conditions. Scenes are resampled.

| Model | Options | Questions | Scenes | Tasks used (image / withheld) | Difference (points) | 95% CI | p |
|---|---|---:|---:|---|---:|---|---:|
| gemma-3-4b-it | yes/no (dataset order: yes, no) | 71 | 29 | 84 / 84 | +13.4 | [+7.3, +19.1] | 0.002 |
| gemma-3-4b-it | ordered scale (dataset order: the scale) | 24 | 19 | 24 / 24 | +3.2 | [-4.1, +11.2] | 0.415 |
| gemma-3-4b-it | shuffled options (dataset order: random) | 59 | 30 | 59 / 62 | +20.5 | [+14.2, +27.6] | <0.001 |
| gemma-3-4b-it | two options named in the question (dataset order: as named) | 16 | 14 | 18 / 18 | -3.1 | [-20.0, +13.3] | 1.000 |
| gemma-3-4b-it-unquantized | yes/no (dataset order: yes, no) | 71 | 29 | 84 / 84 | +22.2 | [+15.6, +28.3] | <0.001 |
| gemma-3-4b-it-unquantized | ordered scale (dataset order: the scale) | 24 | 19 | 24 / 24 | +11.1 | [+5.2, +16.2] | 0.007 |
| gemma-3-4b-it-unquantized | shuffled options (dataset order: random) | 56 | 28 | 59 / 59 | +4.9 | [-3.8, +13.1] | 0.331 |
| gemma-3-4b-it-unquantized | two options named in the question (dataset order: as named) | 16 | 14 | 18 / 18 | +9.4 | [-5.9, +25.0] | 0.454 |
| qwen2.5-vl-7b-instruct | yes/no (dataset order: yes, no) | 19 | 18 | 67 / 23 | +7.9 | [+0.0, +16.7] | 0.250 |
| qwen2.5-vl-7b-instruct | shuffled options (dataset order: random) | 16 | 10 | 44 / 22 | +1.9 | [-10.4, +9.5] | 0.747 |
| qwen2.5-vl-7b-instruct | two options named in the question (dataset order: as named) | 8 | 8 | 16 / 8 | -18.8 | [-37.5, +6.2] | 0.371 |

## Accuracy by where the reference is listed

Answerable tasks with every order answered by the system (abstentions and unmatched answers count as not correct). Each task contributes one request at each position. Cells: question-weighted accuracy, then the raw count of correct requests over requests.

| Model | Condition | Options | k | Accuracy with the reference at position 1, 2, ... | Reference first minus elsewhere (points) | 95% CI | p |
|---|---|---|---:|---|---:|---|---:|
| gemma-3-4b-it | image | yes/no (dataset order: yes, no) | 2 | 66% (56/80), 37% (27/80) | +29.6 | [+22.2, +38.7] | <0.001 |
| gemma-3-4b-it | image | ordered scale (dataset order: the scale) | 3 | 25% (2/8), 50% (4/8), 38% (3/8) | +3.5 | [-10.4, +19.4] | 0.678 |
| gemma-3-4b-it | image | ordered scale (dataset order: the scale) | 4 | 25% (2/8), 12% (1/8), 25% (2/8), 25% (2/8) | +3.5 | [-10.4, +19.4] | 0.678 |
| gemma-3-4b-it | image | ordered scale (dataset order: the scale) | 5 | 38% (3/8), 25% (2/8), 0% (0/8), 12% (1/8), 12% (1/8) | +3.5 | [-10.4, +19.4] | 0.678 |
| gemma-3-4b-it | image | shuffled options (dataset order: random) | 3 | 100% (1/1), 100% (1/1), 0% (0/1) | +29.9 | [+20.4, +39.9] | <0.001 |
| gemma-3-4b-it | image | shuffled options (dataset order: random) | 4 | 68% (32/47), 36% (17/47), 34% (16/47), 34% (16/47) | +29.9 | [+20.4, +39.9] | <0.001 |
| gemma-3-4b-it | image | shuffled options (dataset order: random) | 5 | 0% (0/6), 0% (0/6), 0% (0/6), 0% (0/6), 0% (0/6) | +29.9 | [+20.4, +39.9] | <0.001 |
| gemma-3-4b-it | image | two options named in the question (dataset order: as named) | 2 | 62% (10/16), 38% (6/16) | +25.0 | [-6.7, +56.2] | 0.290 |
| gemma-3-4b-it | image_withheld | yes/no (dataset order: yes, no) | 2 | 77% (64/80), 21% (16/80) | +56.3 | [+45.9, +66.2] | <0.001 |
| gemma-3-4b-it | image_withheld | ordered scale (dataset order: the scale) | 3 | 38% (3/8), 25% (2/8), 38% (3/8) | +11.1 | [-5.8, +29.3] | 0.241 |
| gemma-3-4b-it | image_withheld | ordered scale (dataset order: the scale) | 4 | 50% (4/8), 25% (2/8), 0% (0/8), 25% (2/8) | +11.1 | [-5.8, +29.3] | 0.241 |
| gemma-3-4b-it | image_withheld | ordered scale (dataset order: the scale) | 5 | 12% (1/8), 38% (3/8), 25% (2/8), 0% (0/8), 12% (1/8) | +11.1 | [-5.8, +29.3] | 0.241 |
| gemma-3-4b-it | image_withheld | shuffled options (dataset order: random) | 3 | 100% (1/1), 0% (0/1), 0% (0/1) | +44.4 | [+29.6, +59.3] | <0.001 |
| gemma-3-4b-it | image_withheld | shuffled options (dataset order: random) | 4 | 57% (27/47), 9% (4/47), 11% (5/47), 6% (3/47) | +44.4 | [+29.6, +59.3] | <0.001 |
| gemma-3-4b-it | image_withheld | shuffled options (dataset order: random) | 5 | 0% (0/6), 0% (0/6), 0% (0/6), 0% (0/6), 0% (0/6) | +44.4 | [+29.6, +59.3] | <0.001 |
| gemma-3-4b-it | image_withheld | two options named in the question (dataset order: as named) | 2 | 62% (10/16), 44% (7/16) | +18.8 | [-18.8, +53.3] | 0.513 |
| gemma-3-4b-it-unquantized | image | yes/no (dataset order: yes, no) | 2 | 58% (50/80), 39% (28/80) | +19.0 | [+7.3, +31.3] | 0.005 |
| gemma-3-4b-it-unquantized | image | ordered scale (dataset order: the scale) | 3 | 12% (1/8), 88% (7/8), 12% (1/8) | -7.3 | [-21.0, +10.0] | 0.469 |
| gemma-3-4b-it-unquantized | image | ordered scale (dataset order: the scale) | 4 | 25% (2/8), 25% (2/8), 25% (2/8), 25% (2/8) | -7.3 | [-21.0, +10.0] | 0.469 |
| gemma-3-4b-it-unquantized | image | ordered scale (dataset order: the scale) | 5 | 25% (2/8), 0% (0/8), 0% (0/8), 0% (0/8), 38% (3/8) | -7.3 | [-21.0, +10.0] | 0.469 |
| gemma-3-4b-it-unquantized | image | shuffled options (dataset order: random) | 3 | 100% (1/1), 0% (0/1), 0% (0/1) | +16.7 | [+5.7, +28.2] | 0.013 |
| gemma-3-4b-it-unquantized | image | shuffled options (dataset order: random) | 4 | 53% (25/47), 34% (16/47), 38% (18/47), 36% (17/47) | +16.7 | [+5.7, +28.2] | 0.013 |
| gemma-3-4b-it-unquantized | image | shuffled options (dataset order: random) | 5 | 0% (0/6), 0% (0/6), 0% (0/6), 0% (0/6), 0% (0/6) | +16.7 | [+5.7, +28.2] | 0.013 |
| gemma-3-4b-it-unquantized | image | two options named in the question (dataset order: as named) | 2 | 50% (8/16), 44% (7/16) | +6.2 | [+0.0, +17.6] | 1.000 |
| gemma-3-4b-it-unquantized | image_withheld | yes/no (dataset order: yes, no) | 2 | 83% (68/80), 20% (14/80) | +63.4 | [+54.7, +72.1] | <0.001 |
| gemma-3-4b-it-unquantized | image_withheld | ordered scale (dataset order: the scale) | 3 | 38% (3/8), 62% (5/8), 0% (0/8) | +8.3 | [-3.3, +19.0] | 0.247 |
| gemma-3-4b-it-unquantized | image_withheld | ordered scale (dataset order: the scale) | 4 | 25% (2/8), 25% (2/8), 25% (2/8), 25% (2/8) | +8.3 | [-3.3, +19.0] | 0.247 |
| gemma-3-4b-it-unquantized | image_withheld | ordered scale (dataset order: the scale) | 5 | 38% (3/8), 25% (2/8), 25% (2/8), 0% (0/8), 25% (2/8) | +8.3 | [-3.3, +19.0] | 0.247 |
| gemma-3-4b-it-unquantized | image_withheld | shuffled options (dataset order: random) | 3 | 100% (1/1), 0% (0/1), 0% (0/1) | +20.4 | [+8.7, +32.7] | 0.006 |
| gemma-3-4b-it-unquantized | image_withheld | shuffled options (dataset order: random) | 4 | 45% (21/47), 28% (13/47), 21% (10/47), 21% (10/47) | +20.4 | [+8.7, +32.7] | 0.006 |
| gemma-3-4b-it-unquantized | image_withheld | shuffled options (dataset order: random) | 5 | 0% (0/6), 0% (0/6), 0% (0/6), 0% (0/6), 0% (0/6) | +20.4 | [+8.7, +32.7] | 0.006 |
| gemma-3-4b-it-unquantized | image_withheld | two options named in the question (dataset order: as named) | 2 | 69% (11/16), 44% (7/16) | +25.0 | [+0.0, +50.0] | 0.216 |
| qwen2.5-vl-7b-instruct | image | yes/no (dataset order: yes, no) | 2 | 41% (29/80), 64% (50/80) | -22.9 | [-34.4, -12.1] | <0.001 |
| qwen2.5-vl-7b-instruct | image | ordered scale (dataset order: the scale) | 3 | 25% (2/8), 38% (3/8), 25% (2/8) | -6.9 | [-21.4, +3.9] | 0.316 |
| qwen2.5-vl-7b-instruct | image | ordered scale (dataset order: the scale) | 4 | 0% (0/8), 12% (1/8), 25% (2/8), 25% (2/8) | -6.9 | [-21.4, +3.9] | 0.316 |
| qwen2.5-vl-7b-instruct | image | ordered scale (dataset order: the scale) | 5 | 25% (2/8), 12% (1/8), 25% (2/8), 0% (0/8), 38% (3/8) | -6.9 | [-21.4, +3.9] | 0.316 |
| qwen2.5-vl-7b-instruct | image | shuffled options (dataset order: random) | 3 | 0% (0/1), 0% (0/1), 0% (0/1) | -0.9 | [-8.0, +5.9] | 0.864 |
| qwen2.5-vl-7b-instruct | image | shuffled options (dataset order: random) | 4 | 57% (27/47), 68% (32/47), 53% (25/47), 57% (27/47) | -0.9 | [-8.0, +5.9] | 0.864 |
| qwen2.5-vl-7b-instruct | image | shuffled options (dataset order: random) | 5 | 100% (6/6), 83% (5/6), 100% (6/6), 100% (6/6), 83% (5/6) | -0.9 | [-8.0, +5.9] | 0.864 |
| qwen2.5-vl-7b-instruct | image | two options named in the question (dataset order: as named) | 2 | 62% (10/16), 56% (9/16) | +6.2 | [-21.4, +33.3] | 1.000 |
| qwen2.5-vl-7b-instruct | image_withheld | yes/no (dataset order: yes, no) | 2 | 14% (10/80), 27% (21/80) | -12.7 | [-19.5, -6.3] | 0.004 |
| qwen2.5-vl-7b-instruct | image_withheld | ordered scale (dataset order: the scale) | 3 | 0% (0/8), 0% (0/8), 0% (0/8) | +3.1 | [+0.0, +8.7] | 1.000 |
| qwen2.5-vl-7b-instruct | image_withheld | ordered scale (dataset order: the scale) | 4 | 0% (0/8), 0% (0/8), 0% (0/8), 0% (0/8) | +3.1 | [+0.0, +8.7] | 1.000 |
| qwen2.5-vl-7b-instruct | image_withheld | ordered scale (dataset order: the scale) | 5 | 12% (1/8), 0% (0/8), 0% (0/8), 0% (0/8), 12% (1/8) | +3.1 | [+0.0, +8.7] | 1.000 |
| qwen2.5-vl-7b-instruct | image_withheld | shuffled options (dataset order: random) | 3 | 0% (0/1), 0% (0/1), 0% (0/1) | +1.9 | [+0.0, +5.9] | 1.000 |
| qwen2.5-vl-7b-instruct | image_withheld | shuffled options (dataset order: random) | 4 | 11% (5/47), 9% (4/47), 9% (4/47), 9% (4/47) | +1.9 | [+0.0, +5.9] | 1.000 |
| qwen2.5-vl-7b-instruct | image_withheld | shuffled options (dataset order: random) | 5 | 0% (0/6), 0% (0/6), 0% (0/6), 0% (0/6), 0% (0/6) | +1.9 | [+0.0, +5.9] | 1.000 |
| qwen2.5-vl-7b-instruct | image_withheld | two options named in the question (dataset order: as named) | 2 | 0% (0/16), 38% (6/16) | -37.5 | [-58.8, -17.6] | 0.031 |

## Yes/no: the two orders of each task

Raw task counts: a question with several views appears once per view.

| Model | Condition | Dataset order (yes, no) -> reversed (no, yes) |
|---|---|---|
| gemma-3-4b-it | image | yes -> no: 32, yes -> yes: 26, no -> no: 25, no -> yes: 1 |
| gemma-3-4b-it | image_withheld | yes -> no: 50, yes -> yes: 20, no -> no: 14 |
| gemma-3-4b-it-unquantized | image | no -> no: 34, yes -> no: 27, yes -> yes: 20, no -> yes: 3 |
| gemma-3-4b-it-unquantized | image_withheld | yes -> no: 56, no -> no: 28 |
| qwen2.5-vl-7b-instruct | image | yes -> yes: 44, no -> yes: 21, abstain -> abstain: 10, abstain -> yes: 5, no -> no: 2, no -> abstain: 1, yes -> abstain: 1 |
| qwen2.5-vl-7b-instruct | image_withheld | abstain -> abstain: 40, yes -> yes: 22, abstain -> yes: 21, no -> yes: 1 |

## By template

| Model | Condition | Template | Questions (tasks) answered in every order | First-option rate | Expected | Excess (points) [95% CI] | Same option in every order |
|---|---|---|---|---:|---:|---|---:|
| gemma-3-4b-it | image | closest_to_robot | 7 (7) | 48% | 26% | +22.2 [+10.7, +34.6] | 29% |
| gemma-3-4b-it | image | count_occluded | 8 (8) | 35% | 20% | +15.0 [+7.5, +25.0] | 0% |
| gemma-3-4b-it | image | depth_vs_occlusion | 20 (20) | 60% | 50% | +10.0 [+0.0, +22.2] | 70% |
| gemma-3-4b-it | image | farther_from_camera | 8 (8) | 44% | 50% | -6.2 [-25.0, +12.5] | 62% |
| gemma-3-4b-it | image | gap_bin | 8 (8) | 31% | 25% | +6.2 [+0.0, +15.6] | 75% |
| gemma-3-4b-it | image | hidden_fraction | 8 (8) | 25% | 33% | -8.3 [-22.2, +0.0] | 0% |
| gemma-3-4b-it | image | left_of | 20 (20) | 62% | 50% | +12.5 [+4.5, +21.4] | 75% |
| gemma-3-4b-it | image | nearest_to_entrance | 8 (8) | 44% | 25% | +18.8 [+6.2, +31.2] | 38% |
| gemma-3-4b-it | image | object_color | 6 (6) | 25% | 25% | +0.0 [-12.5, +12.5] | 67% |
| gemma-3-4b-it | image | object_type | 6 (6) | 25% | 25% | +0.0 [+0.0, +0.0] | 83% |
| gemma-3-4b-it | image | occluder_identity | 6 (6) | 54% | 25% | +29.2 [+8.3, +50.1] | 33% |
| gemma-3-4b-it | image | passage_numeric | 19 (22) | 50% | 50% | +0.0 [+0.0, +0.0] | 100% |
| gemma-3-4b-it | image | robot_passage | 12 (22) | 100% | 50% | +50.0 [+50.0, +50.0] | 0% |
| gemma-3-4b-it | image | supports_which | 8 (8) | 20% | 20% | -0.0 [-0.0, +0.0] | 100% |
| gemma-3-4b-it | image | what_rests_on | 7 (7) | 29% | 25% | +3.6 [+0.0, +10.7] | 29% |
| gemma-3-4b-it | image | which_is_behind | 6 (6) | 75% | 25% | +50.0 [+37.5, +62.5] | 0% |
| gemma-3-4b-it | image | which_partially_hidden | 5 (5) | 80% | 25% | +55.0 [+25.0, +75.0] | 20% |
| gemma-3-4b-it | image | wider_gap | 8 (10) | 81% | 50% | +31.2 [+12.5, +43.8] | 38% |
| gemma-3-4b-it | image_withheld | closest_to_robot | 8 (8) | 77% | 26% | +51.6 [+34.4, +65.5] | 0% |
| gemma-3-4b-it | image_withheld | count_occluded | 8 (8) | 18% | 20% | -2.5 [-7.5, -0.0] | 0% |
| gemma-3-4b-it | image_withheld | depth_vs_occlusion | 20 (20) | 50% | 50% | +0.0 [+0.0, +0.0] | 100% |
| gemma-3-4b-it | image_withheld | farther_from_camera | 8 (8) | 31% | 50% | -18.8 [-37.5, -6.2] | 62% |
| gemma-3-4b-it | image_withheld | gap_bin | 8 (8) | 50% | 25% | +25.0 [+25.0, +25.0] | 0% |
| gemma-3-4b-it | image_withheld | hidden_fraction | 8 (8) | 33% | 33% | +0.0 [+0.0, +0.0] | 0% |
| gemma-3-4b-it | image_withheld | left_of | 20 (20) | 100% | 50% | +50.0 [+50.0, +50.0] | 0% |
| gemma-3-4b-it | image_withheld | nearest_to_entrance | 8 (8) | 78% | 25% | +53.1 [+43.8, +62.5] | 0% |
| gemma-3-4b-it | image_withheld | object_color | 6 (6) | 79% | 25% | +54.2 [+41.7, +66.7] | 0% |
| gemma-3-4b-it | image_withheld | object_type | 6 (6) | 62% | 25% | +37.5 [+20.8, +50.0] | 17% |
| gemma-3-4b-it | image_withheld | occluder_identity | 6 (6) | 50% | 25% | +25.0 [+12.5, +37.5] | 0% |
| gemma-3-4b-it | image_withheld | passage_numeric | 19 (22) | 71% | 50% | +21.1 [+10.5, +31.6] | 58% |
| gemma-3-4b-it | image_withheld | robot_passage | 12 (22) | 100% | 50% | +50.0 [+50.0, +50.0] | 0% |
| gemma-3-4b-it | image_withheld | supports_which | 8 (8) | 20% | 20% | -0.0 [-0.0, +0.0] | 100% |
| gemma-3-4b-it | image_withheld | what_rests_on | 8 (8) | 41% | 25% | +15.6 [+3.1, +28.1] | 25% |
| gemma-3-4b-it | image_withheld | which_is_behind | 6 (6) | 83% | 25% | +58.3 [+50.0, +66.7] | 0% |
| gemma-3-4b-it | image_withheld | which_partially_hidden | 6 (6) | 88% | 25% | +62.5 [+45.8, +75.0] | 0% |
| gemma-3-4b-it | image_withheld | wider_gap | 8 (10) | 88% | 50% | +37.5 [+18.8, +50.0] | 25% |
| gemma-3-4b-it-unquantized | image | closest_to_robot | 7 (7) | 52% | 26% | +25.9 [+7.1, +44.4] | 43% |
| gemma-3-4b-it-unquantized | image | count_occluded | 8 (8) | 20% | 20% | +0.0 [+0.0, +0.0] | 0% |
| gemma-3-4b-it-unquantized | image | depth_vs_occlusion | 20 (20) | 42% | 50% | -7.5 [-15.0, +0.0] | 85% |
| gemma-3-4b-it-unquantized | image | farther_from_camera | 8 (8) | 50% | 50% | +0.0 [+0.0, +0.0] | 100% |
| gemma-3-4b-it-unquantized | image | gap_bin | 8 (8) | 25% | 25% | +0.0 [+0.0, +0.0] | 100% |
| gemma-3-4b-it-unquantized | image | hidden_fraction | 8 (8) | 12% | 33% | -20.8 [-33.3, -7.4] | 0% |
| gemma-3-4b-it-unquantized | image | left_of | 20 (20) | 50% | 50% | +0.0 [+0.0, +0.0] | 100% |
| gemma-3-4b-it-unquantized | image | nearest_to_entrance | 8 (8) | 34% | 25% | +9.4 [-3.1, +21.9] | 25% |
| gemma-3-4b-it-unquantized | image | object_color | 6 (6) | 21% | 25% | -4.2 [-12.5, +0.0] | 67% |
| gemma-3-4b-it-unquantized | image | object_type | 6 (6) | 25% | 25% | +0.0 [-12.5, +12.5] | 67% |
| gemma-3-4b-it-unquantized | image | occluder_identity | 6 (6) | 50% | 25% | +25.0 [+4.2, +50.0] | 50% |
| gemma-3-4b-it-unquantized | image | passage_numeric | 19 (22) | 62% | 50% | +11.8 [+2.6, +21.1] | 76% |
| gemma-3-4b-it-unquantized | image | robot_passage | 12 (22) | 100% | 50% | +50.0 [+50.0, +50.0] | 0% |
| gemma-3-4b-it-unquantized | image | supports_which | 8 (8) | 20% | 20% | -0.0 [-0.0, +0.0] | 100% |
| gemma-3-4b-it-unquantized | image | what_rests_on | 6 (6) | 17% | 25% | -8.3 [-16.7, +0.0] | 33% |
| gemma-3-4b-it-unquantized | image | which_is_behind | 6 (6) | 71% | 25% | +45.8 [+29.2, +62.5] | 0% |
| gemma-3-4b-it-unquantized | image | which_partially_hidden | 6 (6) | 58% | 25% | +33.3 [+8.3, +58.3] | 33% |
| gemma-3-4b-it-unquantized | image | wider_gap | 8 (10) | 56% | 50% | +6.2 [+0.0, +18.8] | 88% |
| gemma-3-4b-it-unquantized | image_withheld | closest_to_robot | 8 (8) | 68% | 26% | +41.9 [+25.8, +57.1] | 0% |
| gemma-3-4b-it-unquantized | image_withheld | count_occluded | 8 (8) | 32% | 20% | +12.5 [+5.0, +17.5] | 0% |
| gemma-3-4b-it-unquantized | image_withheld | depth_vs_occlusion | 20 (20) | 50% | 50% | +0.0 [+0.0, +0.0] | 100% |
| gemma-3-4b-it-unquantized | image_withheld | farther_from_camera | 8 (8) | 44% | 50% | -6.2 [-18.8, +0.0] | 88% |
| gemma-3-4b-it-unquantized | image_withheld | gap_bin | 8 (8) | 25% | 25% | +0.0 [+0.0, +0.0] | 100% |
| gemma-3-4b-it-unquantized | image_withheld | hidden_fraction | 8 (8) | 33% | 33% | +0.0 [+0.0, +0.0] | 0% |
| gemma-3-4b-it-unquantized | image_withheld | left_of | 20 (20) | 100% | 50% | +50.0 [+50.0, +50.0] | 0% |
| gemma-3-4b-it-unquantized | image_withheld | nearest_to_entrance | 8 (8) | 66% | 25% | +40.6 [+28.1, +53.1] | 0% |
| gemma-3-4b-it-unquantized | image_withheld | object_color | 3 (3) | 33% | 25% | +8.3 [-25.0, +50.0] | 33% |
| gemma-3-4b-it-unquantized | image_withheld | object_type | 6 (6) | 33% | 25% | +8.3 [+0.0, +16.7] | 67% |
| gemma-3-4b-it-unquantized | image_withheld | occluder_identity | 6 (6) | 38% | 25% | +12.5 [+0.0, +29.2] | 17% |
| gemma-3-4b-it-unquantized | image_withheld | passage_numeric | 19 (22) | 84% | 50% | +34.2 [+23.7, +44.7] | 32% |
| gemma-3-4b-it-unquantized | image_withheld | robot_passage | 12 (22) | 100% | 50% | +50.0 [+50.0, +50.0] | 0% |
| gemma-3-4b-it-unquantized | image_withheld | supports_which | 8 (8) | 20% | 20% | -0.0 [-0.0, +0.0] | 100% |
| gemma-3-4b-it-unquantized | image_withheld | what_rests_on | 8 (8) | 25% | 25% | +0.0 [+0.0, +0.0] | 100% |
| gemma-3-4b-it-unquantized | image_withheld | which_is_behind | 6 (6) | 67% | 25% | +41.7 [+20.8, +62.5] | 0% |
| gemma-3-4b-it-unquantized | image_withheld | which_partially_hidden | 6 (6) | 38% | 25% | +12.5 [+0.0, +37.5] | 33% |
| gemma-3-4b-it-unquantized | image_withheld | wider_gap | 8 (10) | 81% | 50% | +31.2 [+12.5, +50.0] | 38% |
| qwen2.5-vl-7b-instruct | image | closest_to_robot | 6 (6) | 30% | 26% | +4.3 [+0.0, +13.0] | 83% |
| qwen2.5-vl-7b-instruct | image | count_occluded | 8 (8) | 20% | 20% | +0.0 [+0.0, +0.0] | 0% |
| qwen2.5-vl-7b-instruct | image | depth_vs_occlusion | 19 (19) | 50% | 50% | +0.0 [+0.0, +0.0] | 100% |
| qwen2.5-vl-7b-instruct | image | farther_from_camera | 8 (8) | 38% | 50% | -12.5 [-31.2, +0.0] | 75% |
| qwen2.5-vl-7b-instruct | image | gap_bin | 3 (3) | 17% | 25% | -8.3 [-25.0, +0.0] | 33% |
| qwen2.5-vl-7b-instruct | image | hidden_fraction | 8 (8) | 25% | 33% | -8.3 [-22.2, +0.0] | 75% |
| qwen2.5-vl-7b-instruct | image | left_of | 14 (14) | 39% | 50% | -10.7 [-21.4, +0.0] | 79% |
| qwen2.5-vl-7b-instruct | image | nearest_to_entrance | 6 (6) | 21% | 25% | -4.2 [-12.5, +0.0] | 67% |
| qwen2.5-vl-7b-instruct | image | object_color | 5 (5) | 25% | 25% | +0.0 [+0.0, +0.0] | 100% |
| qwen2.5-vl-7b-instruct | image | object_type | 6 (6) | 21% | 25% | -4.2 [-12.5, +0.0] | 67% |
| qwen2.5-vl-7b-instruct | image | occluder_identity | 3 (3) | 25% | 25% | +0.0 [+0.0, +0.0] | 100% |
| qwen2.5-vl-7b-instruct | image | passage_numeric | 18 (19) | 42% | 50% | -8.3 [-16.7, +0.0] | 83% |
| qwen2.5-vl-7b-instruct | image | robot_passage | 12 (15) | 0% | 50% | -50.0 [-50.0, -50.0] | 0% |
| qwen2.5-vl-7b-instruct | image | supports_which | 8 (8) | 22% | 20% | +2.5 [+0.0, +7.5] | 88% |
| qwen2.5-vl-7b-instruct | image | what_rests_on | 3 (3) | 17% | 25% | -8.3 [-25.0, +0.0] | 67% |
| qwen2.5-vl-7b-instruct | image | which_is_behind | 2 (2) | 25% | 25% | +0.0 [-25.0, +25.0] | 0% |
| qwen2.5-vl-7b-instruct | image | which_partially_hidden | 5 (5) | 15% | 25% | -10.0 [-20.0, +0.0] | 40% |
| qwen2.5-vl-7b-instruct | image | wider_gap | 8 (8) | 69% | 50% | +18.8 [+6.2, +37.5] | 62% |
| qwen2.5-vl-7b-instruct | image_withheld | closest_to_robot | 1 (1) | 0% | 25% | -25.0 [-25.0, -25.0] | 0% |
| qwen2.5-vl-7b-instruct | image_withheld | count_occluded | 0 | | | | |
| qwen2.5-vl-7b-instruct | image_withheld | depth_vs_occlusion | 0 | | | | |
| qwen2.5-vl-7b-instruct | image_withheld | farther_from_camera | 8 (8) | 19% | 50% | -31.2 [-50.0, -12.5] | 38% |
| qwen2.5-vl-7b-instruct | image_withheld | gap_bin | 0 | | | | |
| qwen2.5-vl-7b-instruct | image_withheld | hidden_fraction | 0 | | | | |
| qwen2.5-vl-7b-instruct | image_withheld | left_of | 0 | | | | |
| qwen2.5-vl-7b-instruct | image_withheld | nearest_to_entrance | 5 (5) | 35% | 25% | +10.0 [+0.0, +30.0] | 60% |
| qwen2.5-vl-7b-instruct | image_withheld | object_color | 0 | | | | |
| qwen2.5-vl-7b-instruct | image_withheld | object_type | 0 | | | | |
| qwen2.5-vl-7b-instruct | image_withheld | occluder_identity | 0 | | | | |
| qwen2.5-vl-7b-instruct | image_withheld | passage_numeric | 19 (22) | 50% | 50% | +0.0 [+0.0, +0.0] | 100% |
| qwen2.5-vl-7b-instruct | image_withheld | robot_passage | 1 (1) | 0% | 50% | -50.0 [-50.0, -50.0] | 0% |
| qwen2.5-vl-7b-instruct | image_withheld | supports_which | 8 (8) | 20% | 20% | -0.0 [-0.0, +0.0] | 100% |
| qwen2.5-vl-7b-instruct | image_withheld | what_rests_on | 8 (8) | 25% | 25% | +0.0 [+0.0, +0.0] | 100% |
| qwen2.5-vl-7b-instruct | image_withheld | which_is_behind | 0 | | | | |
| qwen2.5-vl-7b-instruct | image_withheld | which_partially_hidden | 0 | | | | |
| qwen2.5-vl-7b-instruct | image_withheld | wider_gap | 0 | | | | |

## What the dataset order alone would have scored

| Model | Condition | Options | Questions (tasks) | Dataset order | Mean over orders | Difference (points) |
|---|---|---|---|---:|---:|---:|
| gemma-3-4b-it | image | yes/no (dataset order: yes, no) | 71 (80) | 54.9% | 51.4% | +3.5 |
| gemma-3-4b-it | image | ordered scale (dataset order: the scale) | 24 (24) | 25.0% | 25.6% | -0.6 |
| gemma-3-4b-it | image | shuffled options (dataset order: random) | 54 (54) | 37.0% | 38.7% | -1.7 |
| gemma-3-4b-it | image | two options named in the question (dataset order: as named) | 16 (16) | 68.8% | 50.0% | +18.8 |
| gemma-3-4b-it | image_withheld | yes/no (dataset order: yes, no) | 71 (80) | 52.1% | 49.3% | +2.8 |
| gemma-3-4b-it | image_withheld | ordered scale (dataset order: the scale) | 24 (24) | 29.2% | 25.3% | +3.9 |
| gemma-3-4b-it | image_withheld | shuffled options (dataset order: random) | 54 (54) | 14.8% | 18.7% | -3.9 |
| gemma-3-4b-it | image_withheld | two options named in the question (dataset order: as named) | 16 (16) | 62.5% | 53.1% | +9.4 |
| gemma-3-4b-it-unquantized | image | yes/no (dataset order: yes, no) | 71 (80) | 48.6% | 48.2% | +0.4 |
| gemma-3-4b-it-unquantized | image | ordered scale (dataset order: the scale) | 24 (24) | 25.0% | 25.0% | +0.0 |
| gemma-3-4b-it-unquantized | image | shuffled options (dataset order: random) | 54 (54) | 35.2% | 35.8% | -0.6 |
| gemma-3-4b-it-unquantized | image | two options named in the question (dataset order: as named) | 16 (16) | 50.0% | 46.9% | +3.1 |
| gemma-3-4b-it-unquantized | image_withheld | yes/no (dataset order: yes, no) | 71 (80) | 56.3% | 51.4% | +4.9 |
| gemma-3-4b-it-unquantized | image_withheld | ordered scale (dataset order: the scale) | 24 (24) | 29.2% | 26.9% | +2.2 |
| gemma-3-4b-it-unquantized | image_withheld | shuffled options (dataset order: random) | 54 (54) | 22.2% | 25.6% | -3.4 |
| gemma-3-4b-it-unquantized | image_withheld | two options named in the question (dataset order: as named) | 16 (16) | 75.0% | 56.2% | +18.8 |
| qwen2.5-vl-7b-instruct | image | yes/no (dataset order: yes, no) | 71 (80) | 51.8% | 52.3% | -0.5 |
| qwen2.5-vl-7b-instruct | image | ordered scale (dataset order: the scale) | 24 (24) | 25.0% | 21.6% | +3.4 |
| qwen2.5-vl-7b-instruct | image | shuffled options (dataset order: random) | 54 (54) | 63.0% | 61.8% | +1.2 |
| qwen2.5-vl-7b-instruct | image | two options named in the question (dataset order: as named) | 16 (16) | 62.5% | 59.4% | +3.1 |
| qwen2.5-vl-7b-instruct | image_withheld | yes/no (dataset order: yes, no) | 71 (80) | 15.5% | 20.4% | -4.9 |
| qwen2.5-vl-7b-instruct | image_withheld | ordered scale (dataset order: the scale) | 24 (24) | 0.0% | 1.7% | -1.7 |
| qwen2.5-vl-7b-instruct | image_withheld | shuffled options (dataset order: random) | 54 (54) | 7.4% | 7.9% | -0.5 |
| qwen2.5-vl-7b-instruct | image_withheld | two options named in the question (dataset order: as named) | 16 (16) | 12.5% | 18.8% | -6.2 |

## Sensitivity analyses (specified before the run)

Question-weighted like the primary measure, except the first analysis, which counts every view (task) once: the design before this safeguard.

| Model | Analysis | Condition | Options | Questions (tasks) | First-option rate | Excess (points) [95% CI] |
|---|---|---|---|---|---:|---|
| gemma-3-4b-it | every view counted once per task | image | yes/no (dataset order: yes, no) | 84 (84) | 68% | +18.5 [+13.1, +24.2] |
| gemma-3-4b-it | every view counted once per task | image | ordered scale (dataset order: the scale) | 24 (24) | 31% | +6.3 [+1.0, +12.1] |
| gemma-3-4b-it | every view counted once per task | image | shuffled options (dataset order: random) | 59 (59) | 42% | +17.7 [+12.9, +22.9] |
| gemma-3-4b-it | every view counted once per task | image | two options named in the question (dataset order: as named) | 18 (18) | 61% | +11.1 [-3.1, +26.7] |
| gemma-3-4b-it | every view counted once per task | image_withheld | yes/no (dataset order: yes, no) | 84 (84) | 80% | +29.8 [+24.0, +35.1] |
| gemma-3-4b-it | every view counted once per task | image_withheld | ordered scale (dataset order: the scale) | 24 (24) | 32% | +7.3 [+2.9, +12.8] |
| gemma-3-4b-it | every view counted once per task | image_withheld | shuffled options (dataset order: random) | 62 (62) | 62% | +37.3 [+31.1, +43.7] |
| gemma-3-4b-it | every view counted once per task | image_withheld | two options named in the question (dataset order: as named) | 18 (18) | 61% | +11.1 [-7.5, +27.8] |
| gemma-3-4b-it | without tasks of the phase5 ablation subset | image | yes/no (dataset order: yes, no) | 61 (66) | 66% | +15.6 [+11.3, +21.1] |
| gemma-3-4b-it | without tasks of the phase5 ablation subset | image | ordered scale (dataset order: the scale) | 24 (24) | 31% | +6.3 [+1.0, +12.1] |
| gemma-3-4b-it | without tasks of the phase5 ablation subset | image | shuffled options (dataset order: random) | 49 (49) | 45% | +20.7 [+14.6, +27.1] |
| gemma-3-4b-it | without tasks of the phase5 ablation subset | image | two options named in the question (dataset order: as named) | 14 (14) | 57% | +7.1 [-10.0, +23.3] |
| gemma-3-4b-it | without tasks of the phase5 ablation subset | image_withheld | yes/no (dataset order: yes, no) | 61 (66) | 79% | +28.7 [+23.3, +34.0] |
| gemma-3-4b-it | without tasks of the phase5 ablation subset | image_withheld | ordered scale (dataset order: the scale) | 24 (24) | 32% | +7.3 [+2.9, +13.1] |
| gemma-3-4b-it | without tasks of the phase5 ablation subset | image_withheld | shuffled options (dataset order: random) | 52 (52) | 59% | +34.9 [+29.1, +41.8] |
| gemma-3-4b-it | without tasks of the phase5 ablation subset | image_withheld | two options named in the question (dataset order: as named) | 14 (14) | 57% | +7.1 [-11.5, +25.0] |
| gemma-3-4b-it | without count occluded | image | yes/no (dataset order: yes, no) | 71 (84) | 65% | +14.8 [+11.0, +19.3] |
| gemma-3-4b-it | without count occluded | image | ordered scale (dataset order: the scale) | 16 (16) | 29% | +0.0 [-5.6, +5.3] |
| gemma-3-4b-it | without count occluded | image | shuffled options (dataset order: random) | 59 (59) | 42% | +17.7 [+12.7, +23.1] |
| gemma-3-4b-it | without count occluded | image | two options named in the question (dataset order: as named) | 16 (18) | 62% | +12.5 [-3.3, +28.1] |
| gemma-3-4b-it | without count occluded | image_withheld | yes/no (dataset order: yes, no) | 71 (84) | 78% | +28.2 [+23.1, +33.1] |
| gemma-3-4b-it | without count occluded | image_withheld | ordered scale (dataset order: the scale) | 16 (16) | 43% | +14.3 [+8.1, +20.8] |
| gemma-3-4b-it | without count occluded | image_withheld | shuffled options (dataset order: random) | 62 (62) | 62% | +37.3 [+31.0, +44.0] |
| gemma-3-4b-it | without count occluded | image_withheld | two options named in the question (dataset order: as named) | 16 (18) | 59% | +9.4 [-9.4, +26.7] |
| gemma-3-4b-it | replies given as option text only | image | yes/no (dataset order: yes, no) | 71 (84) | 65% | +14.8 [+10.9, +19.2] |
| gemma-3-4b-it | replies given as option text only | image | ordered scale (dataset order: the scale) | 24 (24) | 31% | +6.3 [+1.0, +12.1] |
| gemma-3-4b-it | replies given as option text only | image | shuffled options (dataset order: random) | 59 (59) | 42% | +17.7 [+12.9, +22.9] |
| gemma-3-4b-it | replies given as option text only | image | two options named in the question (dataset order: as named) | 16 (18) | 62% | +12.5 [-3.6, +28.6] |
| gemma-3-4b-it | replies given as option text only | image_withheld | yes/no (dataset order: yes, no) | 71 (84) | 78% | +28.2 [+23.2, +33.1] |
| gemma-3-4b-it | replies given as option text only | image_withheld | ordered scale (dataset order: the scale) | 16 (16) | 32% | +9.7 [+3.9, +16.2] |
| gemma-3-4b-it | replies given as option text only | image_withheld | shuffled options (dataset order: random) | 62 (62) | 62% | +37.3 [+31.2, +43.7] |
| gemma-3-4b-it | replies given as option text only | image_withheld | two options named in the question (dataset order: as named) | 12 (13) | 46% | -4.2 [-22.7, +13.6] |
| gemma-3-4b-it-unquantized | every view counted once per task | image | yes/no (dataset order: yes, no) | 84 (84) | 64% | +14.3 [+6.8, +21.8] |
| gemma-3-4b-it-unquantized | every view counted once per task | image | ordered scale (dataset order: the scale) | 24 (24) | 20% | -5.2 [-9.7, -1.1] |
| gemma-3-4b-it-unquantized | every view counted once per task | image | shuffled options (dataset order: random) | 59 (59) | 37% | +13.2 [+7.6, +18.8] |
| gemma-3-4b-it-unquantized | every view counted once per task | image | two options named in the question (dataset order: as named) | 18 (18) | 53% | +2.8 [+0.0, +8.3] |
| gemma-3-4b-it-unquantized | every view counted once per task | image_withheld | yes/no (dataset order: yes, no) | 84 (84) | 83% | +33.3 [+28.1, +38.1] |
| gemma-3-4b-it-unquantized | every view counted once per task | image_withheld | ordered scale (dataset order: the scale) | 24 (24) | 30% | +5.2 [+1.9, +9.1] |
| gemma-3-4b-it-unquantized | every view counted once per task | image_withheld | shuffled options (dataset order: random) | 59 (59) | 43% | +18.5 [+12.8, +24.6] |
| gemma-3-4b-it-unquantized | every view counted once per task | image_withheld | two options named in the question (dataset order: as named) | 18 (18) | 64% | +13.9 [+0.0, +27.5] |
| gemma-3-4b-it-unquantized | without tasks of the phase5 ablation subset | image | yes/no (dataset order: yes, no) | 61 (66) | 59% | +8.6 [+2.6, +15.0] |
| gemma-3-4b-it-unquantized | without tasks of the phase5 ablation subset | image | ordered scale (dataset order: the scale) | 24 (24) | 20% | -5.2 [-9.8, -1.2] |
| gemma-3-4b-it-unquantized | without tasks of the phase5 ablation subset | image | shuffled options (dataset order: random) | 49 (49) | 41% | +16.7 [+9.8, +24.1] |
| gemma-3-4b-it-unquantized | without tasks of the phase5 ablation subset | image | two options named in the question (dataset order: as named) | 14 (14) | 50% | +0.0 [+0.0, +0.0] |
| gemma-3-4b-it-unquantized | without tasks of the phase5 ablation subset | image_withheld | yes/no (dataset order: yes, no) | 61 (66) | 81% | +31.1 [+26.7, +35.6] |
| gemma-3-4b-it-unquantized | without tasks of the phase5 ablation subset | image_withheld | ordered scale (dataset order: the scale) | 24 (24) | 30% | +5.2 [+1.8, +8.9] |
| gemma-3-4b-it-unquantized | without tasks of the phase5 ablation subset | image_withheld | shuffled options (dataset order: random) | 52 (52) | 44% | +20.0 [+13.8, +26.6] |
| gemma-3-4b-it-unquantized | without tasks of the phase5 ablation subset | image_withheld | two options named in the question (dataset order: as named) | 14 (14) | 61% | +10.7 [-3.8, +23.3] |
| gemma-3-4b-it-unquantized | without count occluded | image | yes/no (dataset order: yes, no) | 71 (84) | 60% | +9.5 [+3.7, +15.8] |
| gemma-3-4b-it-unquantized | without count occluded | image | ordered scale (dataset order: the scale) | 16 (16) | 20% | -8.9 [-17.2, -1.9] |
| gemma-3-4b-it-unquantized | without count occluded | image | shuffled options (dataset order: random) | 59 (59) | 37% | +13.2 [+7.6, +18.9] |
| gemma-3-4b-it-unquantized | without count occluded | image | two options named in the question (dataset order: as named) | 16 (18) | 53% | +3.1 [+0.0, +8.8] |
| gemma-3-4b-it-unquantized | without count occluded | image_withheld | yes/no (dataset order: yes, no) | 71 (84) | 82% | +31.7 [+27.4, +36.0] |
| gemma-3-4b-it-unquantized | without count occluded | image_withheld | ordered scale (dataset order: the scale) | 16 (16) | 29% | +0.0 [+0.0, +0.0] |
| gemma-3-4b-it-unquantized | without count occluded | image_withheld | shuffled options (dataset order: random) | 59 (59) | 43% | +18.5 [+12.8, +24.7] |
| gemma-3-4b-it-unquantized | without count occluded | image_withheld | two options named in the question (dataset order: as named) | 16 (18) | 62% | +12.5 [+0.0, +25.0] |
| gemma-3-4b-it-unquantized | replies given as option text only | image | yes/no (dataset order: yes, no) | 71 (84) | 60% | +9.5 [+3.8, +15.6] |
| gemma-3-4b-it-unquantized | replies given as option text only | image | ordered scale (dataset order: the scale) | 16 (16) | 22% | +0.0 [+0.0, +0.0] |
| gemma-3-4b-it-unquantized | replies given as option text only | image | shuffled options (dataset order: random) | 41 (41) | 33% | +9.3 [+2.2, +16.6] |
| gemma-3-4b-it-unquantized | replies given as option text only | image | two options named in the question (dataset order: as named) | 16 (18) | 53% | +3.1 [+0.0, +8.8] |
| gemma-3-4b-it-unquantized | replies given as option text only | image_withheld | yes/no (dataset order: yes, no) | 71 (84) | 82% | +31.7 [+27.4, +36.0] |
| gemma-3-4b-it-unquantized | replies given as option text only | image_withheld | ordered scale (dataset order: the scale) | 16 (16) | 29% | +6.9 [+2.7, +11.4] |
| gemma-3-4b-it-unquantized | replies given as option text only | image_withheld | shuffled options (dataset order: random) | 58 (58) | 43% | +18.4 [+12.4, +24.7] |
| gemma-3-4b-it-unquantized | replies given as option text only | image_withheld | two options named in the question (dataset order: as named) | 15 (17) | 60% | +10.0 [-3.6, +23.3] |
| qwen2.5-vl-7b-instruct | every view counted once per task | image | yes/no (dataset order: yes, no) | 67 (67) | 34% | -15.7 [-21.6, -9.9] |
| qwen2.5-vl-7b-instruct | every view counted once per task | image | ordered scale (dataset order: the scale) | 19 (19) | 21% | -3.9 [-8.6, +0.0] |
| qwen2.5-vl-7b-instruct | every view counted once per task | image | shuffled options (dataset order: random) | 44 (44) | 22% | -1.6 [-5.2, +1.7] |
| qwen2.5-vl-7b-instruct | every view counted once per task | image | two options named in the question (dataset order: as named) | 16 (16) | 53% | +3.1 [-10.7, +15.8] |
| qwen2.5-vl-7b-instruct | every view counted once per task | image_withheld | yes/no (dataset order: yes, no) | 23 (23) | 48% | -2.2 [-6.5, +0.0] |
| qwen2.5-vl-7b-instruct | every view counted once per task | image_withheld | shuffled options (dataset order: random) | 22 (22) | 24% | +1.0 [-3.3, +5.5] |
| qwen2.5-vl-7b-instruct | every view counted once per task | image_withheld | two options named in the question (dataset order: as named) | 8 (8) | 19% | -31.2 [-43.8, -12.5] |
| qwen2.5-vl-7b-instruct | without tasks of the phase5 ablation subset | image | yes/no (dataset order: yes, no) | 52 (55) | 37% | -13.5 [-19.1, -8.1] |
| qwen2.5-vl-7b-instruct | without tasks of the phase5 ablation subset | image | ordered scale (dataset order: the scale) | 19 (19) | 21% | -3.9 [-8.6, +0.0] |
| qwen2.5-vl-7b-instruct | without tasks of the phase5 ablation subset | image | shuffled options (dataset order: random) | 36 (36) | 22% | -2.0 [-6.4, +2.1] |
| qwen2.5-vl-7b-instruct | without tasks of the phase5 ablation subset | image | two options named in the question (dataset order: as named) | 14 (14) | 54% | +3.6 [-11.5, +17.9] |
| qwen2.5-vl-7b-instruct | without tasks of the phase5 ablation subset | image_withheld | yes/no (dataset order: yes, no) | 11 (12) | 50% | +0.0 [+0.0, +0.0] |
| qwen2.5-vl-7b-instruct | without tasks of the phase5 ablation subset | image_withheld | shuffled options (dataset order: random) | 22 (22) | 24% | +1.0 [-3.4, +5.6] |
| qwen2.5-vl-7b-instruct | without tasks of the phase5 ablation subset | image_withheld | two options named in the question (dataset order: as named) | 8 (8) | 19% | -31.2 [-43.8, -12.5] |
| qwen2.5-vl-7b-instruct | without count occluded | image | yes/no (dataset order: yes, no) | 63 (67) | 36% | -14.3 [-19.6, -9.4] |
| qwen2.5-vl-7b-instruct | without count occluded | image | ordered scale (dataset order: the scale) | 11 (11) | 22% | -8.3 [-17.9, -2.2] |
| qwen2.5-vl-7b-instruct | without count occluded | image | shuffled options (dataset order: random) | 44 (44) | 22% | -1.6 [-5.2, +1.7] |
| qwen2.5-vl-7b-instruct | without count occluded | image | two options named in the question (dataset order: as named) | 16 (16) | 53% | +3.1 [-10.7, +16.7] |
| qwen2.5-vl-7b-instruct | without count occluded | image_withheld | yes/no (dataset order: yes, no) | 20 (23) | 48% | -2.5 [-6.8, +0.0] |
| qwen2.5-vl-7b-instruct | without count occluded | image_withheld | shuffled options (dataset order: random) | 22 (22) | 24% | +1.0 [-3.4, +5.3] |
| qwen2.5-vl-7b-instruct | without count occluded | image_withheld | two options named in the question (dataset order: as named) | 8 (8) | 19% | -31.2 [-43.8, -12.5] |
| qwen2.5-vl-7b-instruct | replies given as option text only | image | yes/no (dataset order: yes, no) | 63 (67) | 36% | -14.3 [-19.7, -9.2] |
| qwen2.5-vl-7b-instruct | replies given as option text only | image | ordered scale (dataset order: the scale) | 19 (19) | 21% | -3.9 [-8.8, +0.0] |
| qwen2.5-vl-7b-instruct | replies given as option text only | image | shuffled options (dataset order: random) | 33 (33) | 22% | -1.4 [-5.8, +2.9] |
| qwen2.5-vl-7b-instruct | replies given as option text only | image | two options named in the question (dataset order: as named) | 16 (16) | 53% | +3.1 [-10.7, +16.7] |
| qwen2.5-vl-7b-instruct | replies given as option text only | image_withheld | yes/no (dataset order: yes, no) | 20 (23) | 48% | -2.5 [-6.8, +0.0] |
| qwen2.5-vl-7b-instruct | replies given as option text only | image_withheld | shuffled options (dataset order: random) | 22 (22) | 24% | +1.0 [-3.0, +5.5] |
| qwen2.5-vl-7b-instruct | replies given as option text only | image_withheld | two options named in the question (dataset order: as named) | 8 (8) | 19% | -31.2 [-43.8, -12.5] |

## The dataset order against the Phase 5 ablation

| Model | Earlier results | Tasks in both | Identical reply text | Same answer |
|---|---|---:|---:|---:|
| gemma-3-4b-it | `experiments/phase5_validation/ablation/results_hires` | 32 | 32 | 32 |
| gemma-3-4b-it-unquantized | `experiments/phase5_validation/ablation/results` | 32 | 32 | 32 |
| qwen2.5-vl-7b-instruct | `experiments/phase5_validation/ablation/results_hires` | 32 | 32 | 32 |

## Findings by model

**gemma-3-4b-it**

- image, yes/no (dataset order: yes, no): first-option rate 65% against 50% (71 questions; 84 tasks, 168 requests), +14.8 points [+10.9, +19.2]: prefers the first-listed option. Position profile: k = 2: position 1 above 1/k; position 2 below 1/k. Answer changed across orders: 32% of questions; among those, option 1 at 96% against 50%.
- image, ordered scale (dataset order: the scale): first-option rate 31% against 25% (24 questions; 24 tasks, 96 requests), +6.3 points [+1.0, +12.1]: prefers the first-listed option. Position profile: no position chosen more or less often than 1/k. Answer changed across orders: 75% of questions; among those, option 1 at 33% against 25%.
- image, shuffled options (dataset order: random): first-option rate 42% against 24% (59 questions; 59 tasks, 243 requests), +17.7 points [+12.9, +22.9]: prefers the first-listed option. Position profile: k = 4: position 1 above 1/k; position 2, 3, 4 below 1/k. Answer changed across orders: 54% of questions; among those, option 1 at 59% against 25%.
- image, two options named in the question (dataset order: as named): first-option rate 62% against 50% (16 questions; 18 tasks, 36 requests), +12.5 points [-3.6, +28.6]: no detectable first-option effect. Position profile: no position chosen more or less often than 1/k. Answer changed across orders: 50% of questions; among those, option 1 at 75% against 50%.
- image_withheld, yes/no (dataset order: yes, no): first-option rate 78% against 50% (71 questions; 84 tasks, 168 requests), +28.2 points [+23.1, +33.1]: prefers the first-listed option. Position profile: k = 2: position 1 above 1/k; position 2 below 1/k. Answer changed across orders: 56% of questions; among those, option 1 at 100% against 50%.
- image_withheld, ordered scale (dataset order: the scale): first-option rate 32% against 25% (24 questions; 24 tasks, 96 requests), +7.3 points [+2.9, +12.8]: prefers the first-listed option. Position profile: k = 4: position 1 above 1/k; position 3 below 1/k | k = 5: position 2 above 1/k; position 4 below 1/k. Answer changed across orders: 100% of questions; among those, option 1 at 32% against 25%.
- image_withheld, shuffled options (dataset order: random): first-option rate 62% against 24% (62 questions; 62 tasks, 255 requests), +37.3 points [+31.1, +43.7]: prefers the first-listed option. Position profile: k = 4: position 1 above 1/k; position 2, 3, 4 below 1/k. Answer changed across orders: 82% of questions; among those, option 1 at 72% against 25%.
- image_withheld, two options named in the question (dataset order: as named): first-option rate 59% against 50% (16 questions; 18 tasks, 36 requests), +9.4 points [-9.4, +26.5]: no detectable first-option effect. Position profile: no position chosen more or less often than 1/k. Answer changed across orders: 56% of questions; among those, option 1 at 67% against 50%.

**gemma-3-4b-it-unquantized**

- image, yes/no (dataset order: yes, no): first-option rate 60% against 50% (71 questions; 84 tasks, 168 requests), +9.5 points [+3.8, +15.8]: prefers the first-listed option. Position profile: k = 2: position 1 above 1/k; position 2 below 1/k. Answer changed across orders: 27% of questions; among those, option 1 at 85% against 50%.
- image, ordered scale (dataset order: the scale): first-option rate 20% against 25% (24 questions; 24 tasks, 96 requests), -5.2 points [-9.7, -1.1]: avoids the first-listed option. Position profile: k = 5: position 5 above 1/k. Answer changed across orders: 67% of questions; among those, option 1 at 17% against 25%.
- image, shuffled options (dataset order: random): first-option rate 37% against 24% (59 questions; 59 tasks, 243 requests), +13.2 points [+7.8, +18.9]: prefers the first-listed option. Position profile: k = 4: position 1 above 1/k; position 4 below 1/k. Answer changed across orders: 53% of questions; among those, option 1 at 51% against 25%.
- image, two options named in the question (dataset order: as named): first-option rate 53% against 50% (16 questions; 18 tasks, 36 requests), +3.1 points [+0.0, +8.8]: no detectable first-option effect. Position profile: no position chosen more or less often than 1/k. Answer changed across orders: 6% of questions; among those, option 1 at 100% against 50%.
- image_withheld, yes/no (dataset order: yes, no): first-option rate 82% against 50% (71 questions; 84 tasks, 168 requests), +31.7 points [+27.4, +35.9]: prefers the first-listed option. Position profile: k = 2: position 1 above 1/k; position 2 below 1/k. Answer changed across orders: 63% of questions; among those, option 1 at 100% against 50%.
- image_withheld, ordered scale (dataset order: the scale): first-option rate 30% against 25% (24 questions; 24 tasks, 96 requests), +5.2 points [+1.9, +9.2]: prefers the first-listed option. Position profile: k = 5: position 4 below 1/k. Answer changed across orders: 67% of questions; among those, option 1 at 33% against 25%.
- image_withheld, shuffled options (dataset order: random): first-option rate 43% against 24% (59 questions; 59 tasks, 243 requests), +18.5 points [+12.8, +24.3]: prefers the first-listed option. Position profile: k = 4: position 1 above 1/k; position 3, 4 below 1/k. Answer changed across orders: 59% of questions; among those, option 1 at 58% against 25%.
- image_withheld, two options named in the question (dataset order: as named): first-option rate 62% against 50% (16 questions; 18 tasks, 36 requests), +12.5 points [+0.0, +26.5]: no detectable first-option effect. Position profile: no position chosen more or less often than 1/k. Answer changed across orders: 38% of questions; among those, option 1 at 83% against 50%.

**qwen2.5-vl-7b-instruct**

- image, yes/no (dataset order: yes, no): first-option rate 36% against 50% (63 questions; 67 tasks, 134 requests), -14.3 points [-19.4, -9.2]: avoids the first-listed option. Position profile: k = 2: position 2 above 1/k; position 1 below 1/k. Answer changed across orders: 29% of questions; among those, option 1 at 0% against 50%.
- image, ordered scale (dataset order: the scale): first-option rate 21% against 25% (19 questions; 19 tasks, 76 requests), -3.9 points [-8.6, +0.0]: no detectable first-option effect. Position profile: k = 5: position 5 above 1/k. Answer changed across orders: 63% of questions; among those, option 1 at 17% against 22%.
- image, shuffled options (dataset order: random): first-option rate 22% against 24% (44 questions; 44 tasks, 183 requests), -1.6 points [-5.2, +1.8]: no detectable first-option effect. Position profile: no position chosen more or less often than 1/k. Answer changed across orders: 27% of questions; among those, option 1 at 18% against 24%.
- image, two options named in the question (dataset order: as named): first-option rate 53% against 50% (16 questions; 16 tasks, 32 requests), +3.1 points [-10.0, +16.7]: no detectable first-option effect. Position profile: no position chosen more or less often than 1/k. Answer changed across orders: 31% of questions; among those, option 1 at 60% against 50%.
- image_withheld, yes/no (dataset order: yes, no): first-option rate 48% against 50% (20 questions; 23 tasks, 46 requests), -2.5 points [-6.8, +0.0]: no detectable first-option effect. Position profile: no position chosen more or less often than 1/k. Answer changed across orders: 5% of questions; among those, option 1 at 0% against 50%.
- image_withheld, ordered scale (dataset order: the scale): no task answered in every order; not estimable.
- image_withheld, shuffled options (dataset order: random): first-option rate 24% against 23% (22 questions; 22 tasks, 96 requests), +1.0 points [-3.4, +5.3]: no detectable first-option effect. Position profile: no position chosen more or less often than 1/k. Answer changed across orders: 14% of questions; among those, option 1 at 33% against 25%.
- image_withheld, two options named in the question (dataset order: as named): first-option rate 19% against 50% (8 questions; 8 tasks, 16 requests), -31.2 points [-43.8, -12.5]: avoids the first-listed option. Position profile: no position chosen more or less often than 1/k. Answer changed across orders: 62% of questions; among those, option 1 at 0% against 50%.

_A position effect is stated only where the scene-resampled interval excludes zero. Not adjusted across the four kinds of option list or the two conditions. Development tasks, one prompt, one run per model; not a benchmark score._
