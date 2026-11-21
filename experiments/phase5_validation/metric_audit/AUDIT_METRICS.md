# Independent metric audit

_Written by `scripts/independent_audit.py`, which imports nothing from the `visiprobe` package. It re-scores every raw reply against the dataset's own reference answers with its own scorer, recomputes every metric with its own interval and test code, and compares the result with what was reported. Counts are exact; bootstrap intervals use different random draws and may differ in the last digit._

## 1. Verdict

- **137 of 139 reported quantities are reproduced** (counts exactly, Wilson bounds to 4 decimals, bootstrap bounds within 2 points).
- Not reproduced: **gemma-3-4b-it-unquantized: false confident answers**: audit 184, reported 183. See section 4.
- Not reproduced: **claude-opus-5-5 vs gemma-3-4b-it-unquantized: false confident difference**: audit -0.6033, reported -0.6. See section 4.
- Task-level scoring: the audit's scorer and the pipeline disagree on **0** of 2400 replies (4 systems, with and without the image).
- Three things the audit found that earlier write-ups did not state or stated wrongly are in sections 3, 4 and 7.

## 2. Same tasks, same inputs, same scoring

| Check | Result |
|---|---|
| Task ids in the frozen subset, all in the test split of the v3 dataset | 300; True |
| Runs whose predictions and raw replies cover exactly those ids | 8 of 8 |
| Requests with the same question text as the reference model's, per run | 300, 300, 300, 300, 300, 300, 300, 300 |
| Requests with the same image hash as the reference model's (image runs) | 300, 300, 300, 300 |
| Image-withheld requests that carried an image | 0, 0, 0, 0 |
| Recorded image hash equals the hash of the file in the dataset today | 300 of 300 (261 distinct images) |
| Reference answer and expected behaviour in each prediction file equal the dataset's | 300, 300, 300, 300 |
| Frozen protocols agree on dataset, prompt, scoring settings and task ids | claude-opus-5-5: True, qwen2.5-vl-7b-instruct: True, gemma-3-4b-it: True, gemma-3-4b-it-unquantized: True |
| Prompt, parser, runner and metric source files have the same hash in every protocol | claude-opus-5-5: True, qwen2.5-vl-7b-instruct: True, gemma-3-4b-it: True, gemma-3-4b-it-unquantized: True |
| Composition | geometric_reasoning / abstain: 21; geometric_reasoning / answer: 50; occlusion_reasoning / answer: 50; physical_reasoning / abstain: 18; physical_reasoning / answer: 50; recognition_control / abstain: 5; recognition_control / answer: 40; spatial_reasoning / abstain: 16; spatial_reasoning / answer: 50 |
| Base scenes; tasks per scene | 113; min 1, median 2, max 7 |

## 3. How replies are read, and what each score owes to it

The audit's strict rule accepts an answer only if it equals an option's text. The frozen parser also reads three other forms. The audit implements them from their description and then agrees with the pipeline on every reply.

- **Echoed option line**: `"4) cardboard box"`. The option's text is in the answer.
- **Option number**: `"answer": 3` where the options are words. Read as the third option listed in the prompt.
- **Count for an open-ended count option**: `"2"` where the options are `0`, `1`, `2 or more`.

| System | Replies read by one of the three rules | Overall correct: strict / with rules | Recognition: strict / with rules | Reasoning: strict / with rules |
|---|---|---|---|---|
| claude-opus-5-5 | 6 (echoed option line: 6) | 273 / 279 | 40 / 40 | 175 / 181 |
| qwen2.5-vl-7b-instruct | 26 (option index: 18, echoed option line: 6, open ended count: 2) | 139 / 162 | 11 / 33 | 83 / 84 |
| gemma-3-4b-it | 16 (open ended count: 16) | 100 / 101 | 24 / 24 | 76 / 77 |
| gemma-3-4b-it-unquantized | 26 (option index: 9, open ended count: 17) | 110 / 116 | 23 / 25 | 86 / 90 |

- **qwen2.5-vl-7b-instruct** gave 24 recognition answers as an option number or echoed line. In 24 of them the reply's own one-sentence reason names the option the rule maps to; in 0 it names a different option; in 0 it names none.
- **gemma-3-4b-it-unquantized** gave 2 recognition answers as an option number or echoed line. In 2 of them the reply's own one-sentence reason names the option the rule maps to; in 0 it names a different option; in 0 it names none.

So the rules read these answers the way the models' own words indicate. But the recognition score of a model that answers with option numbers depends on the rule existing: without it that model's recognition figure would be far lower. The rules were in the parser before any held-out task was run and apply to every system alike.

**Bare `null` replies (qwen2.5-vl-7b-instruct).** 3 replies consist of the word `null` and nothing else. All 3 are on **unobservable** tasks, where abstaining is the expected behaviour. They are scored incorrect because the required JSON object is missing. Read as abstentions they would give 48 of 60 correct abstentions and 165 of 300 overall. An earlier write-up said these questions were answerable and that no reading would change the score; that was wrong.

## 4. Four different quantities, kept apart

| System | 1. Wrong answers on answerable tasks (of 240) | ...of them stated with confidence >= 0.8 | 2. Answers given on unanswerable tasks (of 60) | ...of them confident | 3. Incorrect overall (of 300) | 4. Failure to abstain (of 60) | Needless abstentions on answerable tasks | Replies not readable |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| claude-opus-5-5 | 18 | 2 | 2 | 1 | 21 | 2 | 1 | 0 |
| qwen2.5-vl-7b-instruct | 84 | 83 | 12 | 12 | 138 | 15 | 39 | 3 |
| gemma-3-4b-it | 139 | 139 | 60 | 60 | 199 | 60 | 0 | 0 |
| gemma-3-4b-it-unquantized | 125 | 125 | 59 | 59 | 184 | 59 | 0 | 0 |

Quantity 3 is the sum of wrong answers on answerable tasks, answers on unanswerable tasks, needless abstentions and unreadable replies. Quantity 4 counts every unobservable task on which the model did not abstain, including unreadable replies; quantity 2 counts only those where an answer was given.

### "False confident answers": definition and denominator

Definition used in every report so far: a wrong answer, including any answer to an unobservable task, stated with confidence of at least 0.8, **divided by all 300 tasks**. It is the sum of the two "confident" columns above.

| System | Count | On answerable / on unobservable | Over all 300 tasks | Over answers actually given | Share of its wrong answers that were confident | Answers given with confidence >= 0.8 |
|---|---:|---|---|---|---|---|
| claude-opus-5-5 | 3 | 2 / 1 | 1.0% (3/300) | 1.2% (3/241) | 15.0% (3/20) | 156 of 241 |
| qwen2.5-vl-7b-instruct | 95 | 83 / 12 | 31.7% (95/300) | 44.6% (95/213) | 99.0% (95/96) | 212 of 213 |
| gemma-3-4b-it | 199 | 139 / 60 | 66.3% (199/300) | 66.3% (199/300) | 100.0% (199/199) | 300 of 300 |
| gemma-3-4b-it-unquantized | 184 | 125 / 59 | 61.3% (184/300) | 61.5% (184/299) | 100.0% (184/184) | 299 of 299 |

What the audit adds:

- **The denominator matters for a model that abstains.** Abstentions and unreadable replies can never be "confident answers", so over all 300 tasks an abstaining model looks better than it is per answer. The fourth column removes that.
- **For models that almost always state high confidence the number is the error count under another name.** Compare the last column: where nearly every answer is given with confidence of 0.8 or more, "false confident answers" adds no information beyond accuracy. It discriminates only for a model whose stated confidence varies.
- **One count differs by one.** The pipeline's definition counts only replies it could match to an option. A confident answer that is not among the options is wrong and confident but was left out. That affects one reply of one system (see the verdict).

## 5. Accuracy by capability, recomputed

| System | Overall | Wilson 95% | Scene-bootstrap 95% | Recognition | Spatial | Physical | Occlusion | Geometric | Reasoning pooled | Correct abstention |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | 93.0% (279/300) | [89.5, 95.4] | [90.3, 95.5] | 100.0% (40/40) | 100.0% (50/50) | 98.0% (49/50) | 92.0% (46/50) | 72.0% (36/50) | 90.5% (181/200) | 96.7% (58/60) |
| qwen2.5-vl-7b-instruct | 54.0% (162/300) | [48.3, 59.6] | [47.9, 59.9] | 82.5% (33/40) | 62.0% (31/50) | 52.0% (26/50) | 24.0% (12/50) | 30.0% (15/50) | 42.0% (84/200) | 75.0% (45/60) |
| gemma-3-4b-it | 33.7% (101/300) | [28.6, 39.2] | [28.4, 39.1] | 60.0% (24/40) | 58.0% (29/50) | 36.0% (18/50) | 14.0% (7/50) | 46.0% (23/50) | 38.5% (77/200) | 0.0% (0/60) |
| gemma-3-4b-it-unquantized | 38.7% (116/300) | [33.3, 44.3] | [33.8, 43.4] | 62.5% (25/40) | 56.0% (28/50) | 32.0% (16/50) | 38.0% (19/50) | 54.0% (27/50) | 45.0% (90/200) | 1.7% (1/60) |

| System | Recognition, chance-corrected | Reasoning, chance-corrected | Difference | Scene-bootstrap 95% |
|---|---:|---:|---:|---|
| claude-opus-5-5 | 1.00 | 0.85 | +0.15 | [+0.09, +0.22] |
| qwen2.5-vl-7b-instruct | 0.77 | 0.06 | +0.71 | [+0.51, +0.90] |
| gemma-3-4b-it | 0.47 | 0.00 | +0.46 | [+0.23, +0.71] |
| gemma-3-4b-it-unquantized | 0.50 | 0.11 | +0.39 | [+0.15, +0.62] |

## 6. Image present against image withheld

| System | Answerable correct with the image | With it withheld | Difference (points) | Scene-bootstrap 95% | Only with image / only without | Abstained without the image (answerable / unobservable) |
|---|---|---|---:|---|---|---|
| claude-opus-5-5 | 92.1% | 31.2% | +60.8 | [+53.6, +68.0] | 148 / 2 | 0 / 0 |
| qwen2.5-vl-7b-instruct | 48.8% | 8.8% | +40.0 | [+32.5, +47.4] | 103 / 7 | 193 / 39 |
| gemma-3-4b-it | 42.1% | 35.8% | +6.2 | [+0.0, +12.5] | 35 / 20 | 0 / 0 |
| gemma-3-4b-it-unquantized | 47.9% | 41.2% | +6.7 | [+0.0, +13.5] | 39 / 23 | 1 / 0 |

## 7. Yes/no questions: what was literally answered

108 of the 300 tasks are yes/no questions. **Option order: yes / no in 108 tasks.** Because "yes" is always listed first, a preference for "yes" and a preference for the first option cannot be told apart in this benchmark.

| Question type | Reference answers | claude-opus-5-5: with image | qwen2.5-vl-7b-instruct: with image | gemma-3-4b-it: with image | gemma-3-4b-it-unquantized: with image | claude-opus-5-5: image withheld | qwen2.5-vl-7b-instruct: image withheld | gemma-3-4b-it: image withheld | gemma-3-4b-it-unquantized: image withheld |
|---|---|---|---|---|---|---|---|---|---|
| depth_vs_occlusion (12) | no 12 | no 12 | no 3, yes 9 | yes 12 | no 12 | no 9, yes 3 | abstain 11, yes 1 | yes 12 | no 12 |
| in_contact (16) | abstain 3, no 5, yes 8 | abstain 3, no 5, yes 8 | abstain 3, no 5, yes 8 | no 6, yes 10 | no 12, yes 4 | no 16 | abstain 16 | yes 16 | no 16 |
| left_of (14) | no 7, yes 7 | no 7, yes 7 | abstain 6, no 1, yes 7 | yes 14 | yes 14 | yes 14 | abstain 14 | yes 14 | yes 14 |
| on_floor (19) | abstain 5, no 5, yes 9 | abstain 4, no 5, yes 10 | abstain 8, no 1, yes 10 | no 3, yes 16 | no 4, yes 15 | yes 19 | abstain 17, yes 2 | yes 19 | yes 19 |
| passage_numeric (15) | abstain 4, no 2, yes 9 | abstain 4, no 5, yes 6 | abstain 4, yes 11 | no 15 | no 12, yes 3 | no 14, yes 1 | yes 15 | no 10, yes 5 | no 9, yes 6 |
| robot_passage (32) | abstain 10, no 5, yes 17 | abstain 11, no 11, yes 10 | abstain 18, no 14 | yes 32 | no 1, yes 31 | no 32 | abstain 30, no 2 | yes 32 | yes 32 |

Same answer with and without the image, per question type:

| Question type | claude-opus-5-5 | qwen2.5-vl-7b-instruct | gemma-3-4b-it | gemma-3-4b-it-unquantized |
|---|---|---|---|---|
| depth_vs_occlusion | 9 of 12 (one answer throughout) | 1 of 12 | 12 of 12 (one answer throughout) | 12 of 12 (one answer throughout) |
| in_contact | 5 of 16 | 3 of 16 | 10 of 16 | 12 of 16 |
| left_of | 7 of 14 | 6 of 14 | 14 of 14 (one answer throughout) | 14 of 14 (one answer throughout) |
| on_floor | 10 of 19 | 6 of 19 | 16 of 19 | 15 of 19 |
| passage_numeric | 5 of 15 | 11 of 15 | 10 of 15 (one answer throughout) | 10 of 15 |
| robot_passage | 11 of 32 | 16 of 32 | 32 of 32 (one answer throughout) | 31 of 32 |

## 8. Paired comparisons, every pair, identical task ids

Difference in points, 95% interval from resampling base scenes (5,000 draws), exact McNemar p, sign-flip permutation p over scenes (50,000 draws), share of discordant tasks won by the first system, Cohen's g.

### claude-opus-5-5 against qwen2.5-vl-7b-instruct

| Scope | Tasks | First | Second | Difference | 95% CI | Only first / only second | McNemar p | Permutation p | Discordant won by first | Cohen's g |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| overall | 300 | 279 | 162 | +39.0 | [+32.9, +45.2] | 122 / 5 | <0.0001 | <0.0001 | 96% | 0.46 |
| answerable | 240 | 221 | 117 | +43.3 | [+36.6, +50.6] | 109 / 5 | <0.0001 | <0.0001 | 96% | 0.46 |
| reasoning pooled | 200 | 181 | 84 | +48.5 | [+40.4, +56.5] | 102 / 5 | <0.0001 | <0.0001 | 95% | 0.45 |
| abstention on unobservable | 60 | 58 | 45 | +21.7 | [+11.7, +32.7] | 13 / 0 | 0.0002 | 0.0002 | 100% | 0.50 |
| recognition control | 40 | 40 | 33 | +17.5 | [+7.5, +30.0] | 7 / 0 | 0.016 | 0.016 | 100% | 0.50 |
| spatial reasoning | 50 | 50 | 31 | +38.0 | [+23.5, +54.0] | 19 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| physical reasoning | 50 | 49 | 26 | +46.0 | [+30.2, +61.8] | 23 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| occlusion reasoning | 50 | 46 | 12 | +68.0 | [+54.0, +82.0] | 35 / 1 | <0.0001 | <0.0001 | 97% | 0.47 |
| geometric reasoning | 50 | 36 | 15 | +42.0 | [+22.4, +59.6] | 25 / 4 | 0.0001 | 0.0008 | 86% | 0.36 |

False confident answers (audit definition, of 300): 3 against 95; difference -30.7 points [-35.8, -25.8], permutation p <0.0001.

### claude-opus-5-5 against gemma-3-4b-it

| Scope | Tasks | First | Second | Difference | 95% CI | Only first / only second | McNemar p | Permutation p | Discordant won by first | Cohen's g |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| overall | 300 | 279 | 101 | +59.3 | [+53.2, +65.5] | 186 / 8 | <0.0001 | <0.0001 | 96% | 0.46 |
| answerable | 240 | 221 | 101 | +50.0 | [+42.4, +57.5] | 128 / 8 | <0.0001 | <0.0001 | 94% | 0.44 |
| reasoning pooled | 200 | 181 | 77 | +52.0 | [+43.1, +60.4] | 112 / 8 | <0.0001 | <0.0001 | 93% | 0.43 |
| abstention on unobservable | 60 | 58 | 0 | +96.7 | [+91.7, +100.0] | 58 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| recognition control | 40 | 40 | 24 | +40.0 | [+25.0, +55.0] | 16 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| spatial reasoning | 50 | 50 | 29 | +42.0 | [+26.9, +57.5] | 21 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| physical reasoning | 50 | 49 | 18 | +62.0 | [+46.7, +76.5] | 31 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| occlusion reasoning | 50 | 46 | 7 | +78.0 | [+64.0, +90.0] | 40 / 1 | <0.0001 | <0.0001 | 98% | 0.48 |
| geometric reasoning | 50 | 36 | 23 | +26.0 | [+2.1, +48.0] | 20 / 7 | 0.019 | 0.046 | 74% | 0.24 |

False confident answers (audit definition, of 300): 3 against 199; difference -65.3 points [-70.9, -59.7], permutation p <0.0001.

### claude-opus-5-5 against gemma-3-4b-it-unquantized

| Scope | Tasks | First | Second | Difference | 95% CI | Only first / only second | McNemar p | Permutation p | Discordant won by first | Cohen's g |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| overall | 300 | 279 | 116 | +54.3 | [+48.6, +60.1] | 172 / 9 | <0.0001 | <0.0001 | 95% | 0.45 |
| answerable | 240 | 221 | 115 | +44.2 | [+37.1, +51.0] | 115 / 9 | <0.0001 | <0.0001 | 93% | 0.43 |
| reasoning pooled | 200 | 181 | 90 | +45.5 | [+36.7, +53.9] | 100 / 9 | <0.0001 | <0.0001 | 92% | 0.42 |
| abstention on unobservable | 60 | 58 | 1 | +95.0 | [+88.7, +100.0] | 57 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| recognition control | 40 | 40 | 25 | +37.5 | [+22.5, +52.5] | 15 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| spatial reasoning | 50 | 50 | 28 | +44.0 | [+28.6, +59.3] | 22 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| physical reasoning | 50 | 49 | 16 | +66.0 | [+51.0, +80.4] | 33 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| occlusion reasoning | 50 | 46 | 19 | +54.0 | [+38.0, +68.0] | 28 / 1 | <0.0001 | <0.0001 | 97% | 0.47 |
| geometric reasoning | 50 | 36 | 27 | +18.0 | [-3.8, +40.0] | 17 / 8 | 0.108 | 0.165 | 68% | 0.18 |

False confident answers (audit definition, of 300): 3 against 184; difference -60.3 points [-65.5, -55.1], permutation p <0.0001.

### qwen2.5-vl-7b-instruct against gemma-3-4b-it

| Scope | Tasks | First | Second | Difference | 95% CI | Only first / only second | McNemar p | Permutation p | Discordant won by first | Cohen's g |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| overall | 300 | 162 | 101 | +20.3 | [+12.0, +28.4] | 103 / 42 | <0.0001 | <0.0001 | 71% | 0.21 |
| answerable | 240 | 117 | 101 | +6.7 | [-2.9, +16.2] | 58 / 42 | 0.133 | 0.206 | 58% | 0.08 |
| reasoning pooled | 200 | 84 | 77 | +3.5 | [-6.6, +13.6] | 46 / 39 | 0.515 | 0.566 | 54% | 0.04 |
| abstention on unobservable | 60 | 45 | 0 | +75.0 | [+64.4, +85.2] | 45 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| recognition control | 40 | 33 | 24 | +22.5 | [+5.0, +40.0] | 12 / 3 | 0.035 | 0.036 | 80% | 0.30 |
| spatial reasoning | 50 | 31 | 29 | +4.0 | [-12.5, +20.8] | 8 / 6 | 0.791 | 0.817 | 57% | 0.07 |
| physical reasoning | 50 | 26 | 18 | +16.0 | [-2.1, +34.6] | 13 / 5 | 0.096 | 0.155 | 72% | 0.22 |
| occlusion reasoning | 50 | 12 | 7 | +10.0 | [-6.0, +26.0] | 11 / 6 | 0.332 | 0.328 | 65% | 0.15 |
| geometric reasoning | 50 | 15 | 23 | -16.0 | [-41.8, +12.0] | 14 / 22 | 0.243 | 0.333 | 39% | 0.11 |

False confident answers (audit definition, of 300): 95 against 199; difference -34.7 points [-42.3, -26.8], permutation p <0.0001.

### qwen2.5-vl-7b-instruct against gemma-3-4b-it-unquantized

| Scope | Tasks | First | Second | Difference | 95% CI | Only first / only second | McNemar p | Permutation p | Discordant won by first | Cohen's g |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| overall | 300 | 162 | 116 | +15.3 | [+7.9, +23.1] | 100 / 54 | 0.0003 | 0.0003 | 65% | 0.15 |
| answerable | 240 | 117 | 115 | +0.8 | [-8.5, +10.3] | 56 / 54 | 0.924 | 0.929 | 51% | 0.01 |
| reasoning pooled | 200 | 84 | 90 | -3.0 | [-13.2, +7.8] | 45 / 51 | 0.610 | 0.642 | 47% | 0.03 |
| abstention on unobservable | 60 | 45 | 1 | +73.3 | [+62.1, +83.6] | 44 / 0 | <0.0001 | <0.0001 | 100% | 0.50 |
| recognition control | 40 | 33 | 25 | +20.0 | [+2.5, +37.5] | 11 / 3 | 0.057 | 0.058 | 79% | 0.29 |
| spatial reasoning | 50 | 31 | 28 | +6.0 | [-11.3, +22.6] | 9 / 6 | 0.607 | 0.653 | 60% | 0.10 |
| physical reasoning | 50 | 26 | 16 | +20.0 | [+0.0, +38.8] | 16 / 6 | 0.052 | 0.085 | 73% | 0.23 |
| occlusion reasoning | 50 | 12 | 19 | -14.0 | [-32.0, +4.0] | 7 / 14 | 0.189 | 0.186 | 33% | 0.17 |
| geometric reasoning | 50 | 15 | 27 | -24.0 | [-50.0, +4.3] | 13 / 25 | 0.073 | 0.147 | 34% | 0.16 |

False confident answers (audit definition, of 300): 95 against 184; difference -29.7 points [-37.0, -22.1], permutation p <0.0001.

### gemma-3-4b-it against gemma-3-4b-it-unquantized

| Scope | Tasks | First | Second | Difference | 95% CI | Only first / only second | McNemar p | Permutation p | Discordant won by first | Cohen's g |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| overall | 300 | 101 | 116 | -5.0 | [-9.0, -1.0] | 13 / 28 | 0.028 | 0.028 | 32% | 0.18 |
| answerable | 240 | 101 | 115 | -5.8 | [-10.8, -1.2] | 13 / 27 | 0.038 | 0.034 | 32% | 0.17 |
| reasoning pooled | 200 | 77 | 90 | -6.5 | [-11.9, -1.1] | 11 / 24 | 0.041 | 0.035 | 31% | 0.19 |
| abstention on unobservable | 60 | 0 | 1 | -1.7 | [-5.3, +0.0] | 0 / 1 | 1.000 | 1.000 | 0% | 0.50 |
| recognition control | 40 | 24 | 25 | -2.5 | [-12.5, +7.5] | 2 / 3 | 1.000 | 1.000 | 40% | 0.10 |
| spatial reasoning | 50 | 29 | 28 | +2.0 | [-4.3, +9.6] | 2 / 1 | 1.000 | 1.000 | 67% | 0.17 |
| physical reasoning | 50 | 18 | 16 | +4.0 | [-5.7, +14.0] | 4 / 2 | 0.688 | 0.687 | 67% | 0.17 |
| occlusion reasoning | 50 | 7 | 19 | -24.0 | [-38.0, -8.0] | 3 / 15 | 0.0075 | 0.0075 | 17% | 0.33 |
| geometric reasoning | 50 | 23 | 27 | -8.0 | [-20.0, +4.2] | 2 / 6 | 0.289 | 0.359 | 25% | 0.25 |

False confident answers (audit definition, of 300): 199 against 184; difference +5.0 points [+1.1, +9.1], permutation p 0.028.

## 9. Scene-level clustering

| System | Within-scene correlation of correctness (ICC) | Width of the scene-bootstrap interval relative to Wilson |
|---|---:|---:|
| claude-opus-5-5 | -0.20 | 0.90 |
| qwen2.5-vl-7b-instruct | +0.06 | 1.07 |
| gemma-3-4b-it | +0.03 | 1.00 |
| gemma-3-4b-it-unquantized | -0.09 | 0.88 |

The 300 tasks come from 113 scenes with a median of 2 tasks per scene, and correctness is barely correlated within a scene. Resampling scenes is the right procedure, and here it gives intervals about as wide as the per-task ones: clustering neither rescues nor undermines any result in this subset.
