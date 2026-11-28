# Phase 6 claim audit: what holds after the option-order experiment

Audit of 2026-11-28. It checks every statement in the project's documents and applications about geometric clearance,
robot passage, option order and model comparison against the stored results of the option-permutation experiment
(`experiments/phase6_order_and_review/permutation/results/`) and of the separate Claude agent probe
(`experiments/phase6_order_and_review/permutation/agent_probe/`). No model was called and no experiment was run for
this audit. Figures quoted here were recomputed from the stored replies by `scripts/phase6_claim_audit.py`, which shares
no code with the experiment's own analysis; its output is
`experiments/phase6_order_and_review/claim_audit/claim_audit_checks.json`.

## 1. Executive summary

* **The main correction.** The held-out geometric-clearance results of the three open-weight configurations are
  confounded with the position of the answer options. Every v3 yes/no question lists "yes" first. On development
  tasks, with everything but the option order held fixed, both Gemma configurations answered the tagged-robot passage
  question with the first-listed option in 44 of 44 requests and Qwen with the second-listed in 30 of 30. Their
  held-out "passable" and "too narrow" answers, the clearance scores, the collision and detour counts and any ranking
  between these configurations are therefore outputs under one fixed order, not measurements of how they judge a gap.
* **What was not shown, and is not claimed.** That these models cannot judge a gap, or that position caused every
  reply. On the stated-width passage question the same models mostly kept their word when the order changed.
* **The measured scores are kept.** No task, protocol, reply or score was changed. The scores stay in every table,
  with the caveat next to them.
* **The experiment's numbers reproduce.** 4,458 requests, none failed; all 23 primary cells recomputed to the same
  value before rounding, all counts and denominators equal. One cell is exactly 6.25 points, a tie that prints as
  +6.3 in the experiment's report and as 6.2 under round-half-to-even; +6.3 is used everywhere
  (`docs/RELEASE_INTEGRITY_AUDIT.md`, section 2).
* **Three statements written on 2026-11-27 were too strong and are corrected:** that the identical repeat shows a
  changed answer "is caused by the order"; that Gemma's "passable" "is the position of the word yes, not a judgement
  of width"; and that the open-weight error direction "is what position alone produces".
* **Claude is not covered.** Its arm of the experiment is switched off. The 44-request agent probe is exploratory, ran
  through the Claude Code harness and not the benchmark's API request, and establishes nothing about the API path.
* **Statistical strength varies by cell.** Of 23 estimable cells the interval excludes zero in 14; the sign-flip test
  over scenes also gives p < 0.05 in 10 of them, and 8 stay below 0.05 with Holm's adjustment over all 23.

## 2. Claims audit

Classification: **Supported**; **Supported with qualification**; **Confounded** (the result exists, its
interpretation is undermined); **Exploratory**; **Unsupported**; **Outdated**. "As found" means the text before this
audit. The last column says what was done.

| Location | Existing claim (as found) | Evidence | Classification | Correction |
|---|---|---|---|---|
| `README.md`, results table, row "Geometric clearance" | Qwen 30.0% (15/50), Gemma 46.0% (23/50) and 54.0% (27/50) shown beside Claude 72.0% as capability scores | Scores verified. A reply that always takes the first-listed option scores 29 of 50, one that always takes the last-listed 14 of 50. On the 22 tagged-robot questions Gemma chose the first-listed option 22 of 22 times, Qwen 0 of 14 | Confounded as a capability measure or ranking; supported as measured output | Footnote added to the row; scores kept |
| `README.md`, results table, row "Too-narrow gap called passable" | Qwen 2 of 7, Gemma 5 of 7 and 7 of 7 | Counts verified. Each is one fixed reply per question type: tagged-robot "yes" 5 of 5 (both Gemma), "no" or abstain (Qwen); stated-width question: Gemma 4-bit 0 of 2, Gemma bf16 2 of 2, Qwen 2 of 2 | Confounded | Same footnote; counts kept |
| `README.md`, finding 3; `docs/APPLICATION.md`, section 1 | "Claude's errors are all on the safe side" (10 of 26 passable called too narrow, 0 of 7 too narrow called passable) | Counts verified. In 23 of the 26 passability replies that state a gap width it is below the true gap. Small counts, post hoc, one option order; order not varied for Claude under the protocol | Supported with qualification | Qualifier added in both places |
| `README.md`, finding 3; `APPLICATION.md`; `PRESENTATION_OUTLINE.md`, slide 9; `TECHNICAL_RECORD.md` | "The same accuracy can hide opposite risks": Gemma's 7 of 7 set against Claude's 0 of 7 as a difference in risk behaviour | Gemma's 7 of 7 is confounded (above) | Confounded for the open-weight side | Reworded as observation, with the confound stated |
| `README.md`, finding 3 (added 2026-11-27) | "For the open-weight models the direction is largely the order of the options, not a judgement of width" | True of the tagged-robot question on development tasks; on the stated-width question the replies kept their word (same answer in both orders on 22 of 22, 17 of 22, 16 of 19 tasks) | Supported with qualification | Reworded: "confounded with the position of the options" |
| `README.md`, finding 6; `TECHNICAL_RECORD.md`; `DEMO.md`; `PRESENTATION_OUTLINE.md` (2026-11-27) | "An identical repeat reproduced 188 of 188 replies ..., so a changed answer is caused by the order" | The repeat is 188 of 188 in every model and condition (recomputed from reply text). It covers rotation 0 only and shows reproducibility. The causal reading rests on the design: only the order differs between the requests of a task | Supported with qualification (conclusion sound, reason given was wrong) | Rewritten in all four documents and on both Answer Order pages |
| `README.md`, finding 6 | First-option excess with the image: Gemma 4-bit +14.8 [+10.9, +19.2] (yes/no), +17.7 [+12.9, +22.9] (shuffled); bf16 +9.5 [+3.8, +15.8], +13.2 [+7.8, +18.9]; Qwen -14.3 [-19.4, -9.2] (yes/no) | Recomputed exactly; intervals resample scenes (clustered); sign-flip p from the test's floor of 1/20001 to 0.006. Development tasks, one run | Supported, as exploratory development-set results | Kept; labelled exploratory; "not one rule" added |
| `README.md`, finding 6; `TECHNICAL_RECORD.md` | Gemma's held-out "passable" (22 of 22) and Qwen's "too narrow" (14 of 22) "are what position alone produces" | Consistent with position; the held-out tasks were asked in one order only, so position is not separated from content there | Supported with qualification | Reworded: "confounded with option position"; observed, controlled and interpretation separated |
| `DEMO.md` narration; `PRESENTATION_OUTLINE.md`, slide 9; `APPLICATION.md` (2026-11-27) | "Gemma's 'passable' is the position of the word yes, not a judgement of width"; "It is not a judgement for the open-weight models"; "this direction is not a judgement of width" | The experiment shows the reply follows position on the tested tasks. It does not show the absence of any geometric ability | Unsupported as worded | Rewritten: "cannot be read as a judgement of width" |
| `TECHNICAL_RECORD.md`, cross-model findings | "On passability the open-weight models do not judge the gap" | Replies did not vary with the gap; inability is not shown | Unsupported as worded | Reworded; Phase 6 qualification appended |
| `README.md`, finding 2; web Home page insight | Claude's weakest capability is clearance (72%); "high recognition accuracy does not guarantee reliable geometric reasoning" | 36 of 50 verified; measured with one option order; one reference not defensible and several borderline (Phase 5) | Supported with qualification | Qualifier added in the README; Home insight unchanged (it is computed and refers to Claude only) |
| `docs/FINAL_REPORT.md`, section 8 | Claude: "The pattern is a conservative reading of gaps" | Stated widths below the true gap in 23 of 26 replies (mean -0.32 m) | Supported with qualification | Generator reworded; adds that the order was not varied for Claude |
| `README.md`, finding 1; `FINAL_REPORT.md`, section 5 | Recognition minus reasoning is above zero for every model (pre-specified) | Primary analysis, reproduced by the Phase 5 audit; not re-derived here | Supported | None. Note: for the open-weight runs, position-following and fixed replies are part of why reasoning sits near the floor |
| `README.md`, finding 4 | Abstention separates the models: 58 of 60 against 0 of 60 | Counts verified. 57 of the 60 tasks are unobservable because a named tag is missing | Supported with qualification | Caveat added |
| `README.md`, finding 5 | Claude falls to guessing level without the image; Gemma is 6 to 7 points higher with it | Counts verified. The image-withheld request uses a different system prompt (best guess, no abstention) | Supported | None |
| `README.md`, "What has not been done"; `APPLICATION.md`; `DEMO.md`; Phase 6 README | Claude agent probe: "the 3 changes went in both directions"; "gave no sign of it"; "changes in both directions are not a sign of a position effect" | 44 replies; 20 tasks answered in both orders: 17 same, 1 to the first-listed, 2 to the second-listed; no repeat; agent harness | Exploratory | Rewritten everywhere with: "No consistent directional preference was observed in this small Claude Code agent-harness probe. This does not establish option-order robustness for the benchmark's API inference path." |
| `DEMO.md`, likely questions | Claude gave both answers on held-out robot questions, "which a position-follower would not" | 10 yes, 11 no, 1 abstention. Rules out answering by position alone, not a weaker effect | Supported with qualification | Reworded |
| `FINAL_REPORT.md`, executive summary (generated) | "position changes the chosen option in" 14 listed cells | 14 intervals exclude zero; 10 also have sign-flip p < 0.05; 4 do not (three ordered-scale cells; Qwen "two options named", image withheld, 8 questions) | Supported with qualification | Generator now lists the 10 and the 4 separately and states that nothing is adjusted for the number of cells |
| Phase 6 README (2026-11-27); summary given in the audit brief | "Without the image the Gemma effects are larger"; "without images, positional effects were larger" | Paired difference (withheld minus image) excludes zero for Gemma 4-bit yes/no (+13.4) and shuffled (+20.5), Gemma bf16 yes/no (+22.2) and scale (+11.1). It includes zero for Gemma bf16 shuffled (+4.9 [-3.8, +13.1]) and for every Qwen cell | Supported with qualification | Stated per cell in the Phase 6 README and the technical record |
| Audit brief; `README.md`, finding 6 | "Qwen showed a second-listed preference on yes/no questions" | Pooled yes/no: -14.3 points for the first option, with the image. Tagged-robot question: second-listed in 30 of 30. Stated-width question: same word in both orders on 16 of 19 tasks. Without the image: no detectable effect (20 questions; Qwen abstained on 352 of 555 requests) | Supported with qualification | "Not one rule" paragraph added wherever the preference is stated |
| `PERMUTATION_RESULTS.md`, "Reading" column and p column | "prefers / avoids the first-listed option" wherever the interval excludes zero; p printed as 0.000 | Follows the pre-specified rule (interval only, unadjusted). The stored p is 1/20001 or 2/20001, the smallest the test can return | Supported with qualification | Left unchanged by this audit. The release audit of 2026-11-28 regenerated the file from the unchanged results with one change of presentation: a p below 0.0005 prints as <0.001, with a note on the 1/20001 floor (`docs/RELEASE_INTEGRITY_AUDIT.md`, section 3) |
| `FINAL_REPORT.md`, corrections and section 8; `TECHNICAL_RECORD.md`; Phase 4 README and AUDIT; Phase 5 README | "The open-weight models' geometric scores are mostly base rates"; Claude against unquantized Gemma on clearance "is not a sign of comparable ability" | Phase 5 audit; consistent with Phase 6 | Supported | Kept. Final report row extended with the position finding |
| `experiments/phase4_open_weight/comparison/CROSS_MODEL_REPORT.md`, section 4 (false passes and false fails, paired clearance tests); Phase 3 and Phase 4 generated reports | Clearance tables per model, presented as an exploratory investigation | Numbers reproduced by Phase 5. Written before the experiment; no statement there that Gemma is reckless or Qwen cautious | Supported with qualification (historical record) | Not edited. The Reports library entry now says to read the clearance sections with this audit |
| Web and dashboard, Reliability, "Which way the errors fall" | Collision and detour counts per run with no statement about option order | As rows 1 to 4 | Confounded for runs that follow position | Caveat added under the table in both applications |
| Web and dashboard, Model Comparison, clearance investigation | "False pass" and "False fail" per model, paired differences | As rows 1 to 4 | Confounded for the open-weight runs | Caveat added at the top of the view in both applications |
| Web and dashboard, Leaderboard, accuracy by capability | Geometric bars compared across models | As row 1 | Confounded as a ranking | Note added under the chart in both applications |
| Web and dashboard, Answer Order, permutation tab | Results table with a one-line caption | Table agrees with the report (checked row by row for three rows on screen; both read the same file) | Supported, explanation missing | Added: how to read first and second position, what the repeat shows, what it changes, that Claude did not take part; the Claude probe as a separate, labelled panel |
| `docs/ENGINEERING_AUDIT.md`, `docs/ARCHITECTURE.md`, `docs/READINESS_AUDIT.md` | Permutation experiment "not run" | Run on 2026-11-27 | Outdated | Dated notes added; the audits' own text kept |
| `docs/DEMO_SCRIPT.md` | First-version script: one model, 204 tests | Superseded | Outdated | Marked superseded on 2026-11-28; not otherwise edited |
| `experiments/phase7_frontier_family/README.md`, question 2 | "Does geometric clearance remain the weakest capability for every frontier model?" (prepared, not run) | A question, not a claim. If run, it uses the same fixed option order | Supported with qualification | Not edited; listed under open questions |

## 3. Geometric clearance: original and revised interpretation

**What the original results showed (unchanged).** On the 50 answerable held-out clearance tasks: Claude Opus 5.5 36,
Qwen2.5-VL-7B 15, Gemma 3 4B 23 (4-bit) and 27 (bf16). On the 33 passage questions among them (26 passable, 7 too
narrow): too-narrow gaps called passable, 0, 2, 5 and 7 of 7; passable gaps called too narrow, 10, 11, 9 and 8 of 26.

**Observed behaviour, by question type** (held-out replies, options in the order yes, no):

| | Tagged-robot question (22: 17 yes, 5 no) | Stated-width question (11: 9 yes, 2 no) |
|---|---|---|
| Claude Opus 5.5 | yes 10, no 11, abstain 1 (14 correct) | yes 6, no 5 (8 correct) |
| Qwen2.5-VL-7B (4-bit) | no 14, abstain 8 (3 correct) | yes 11 (9 correct) |
| Gemma 3 4B (4-bit) | yes 22 (17 correct) | no 11 (2 correct) |
| Gemma 3 4B (bf16) | yes 22 (17 correct) | no 8, yes 3 (1 correct) |

Each open-weight configuration gave one reply, or nearly one, per question type. Its score on a question type is the
share of references that happen to equal that reply.

**Controlled evidence** (development tasks, same question and image, both option orders, with the image):

| | Tagged-robot question | Stated-width question |
|---|---|---|
| Gemma 3 4B (4-bit) | first-listed option in 44 of 44 requests; same answer in both orders on 0 of 22 tasks | first-listed in 22 of 44; same answer on 22 of 22 |
| Gemma 3 4B (bf16) | first-listed in 44 of 44; same answer on 0 of 22 | first-listed in 27 of 44; same answer on 17 of 22 |
| Qwen2.5-VL-7B (4-bit) | first-listed in 0 of 30; same answer on 0 of 15 (7 tasks had an abstention) | first-listed in 16 of 38; same answer on 16 of 19 |

**Interpretation.**

* The fixed "yes"-first order of v3 is a response-position confound for the tagged-robot question: a configuration
  that takes the first option answers "passable" every time, and one that takes the second answers "too narrow".
* Gemma's 22 of 22 "passable" is not evidence of geometric reasoning, reliable or reckless. Qwen's "too narrow"
  answers are not evidence of a cautious reading of gaps.
* The stated-width replies are a different case: they kept their word across orders, so they are a fixed answer, not
  a position effect. They do not vary with the gap either, so they are not evidence of geometric judgement.
* A reply that always takes the first-listed option scores 29 of 50 on the held-out clearance tasks, more than either
  Gemma configuration; one that always takes the last-listed scores 14, one less than Qwen. The difference between the
  open-weight clearance scores is therefore not a clean capability comparison.
* Not concluded: that these models have no geometric capability; that every reply was caused by position; that the
  same holds on held-out tasks in another order (they were asked in one order only); anything about Claude.

## 4. The controlled permutation experiment: what is established

Design: 188 development tasks (none held out, none used to develop the prompt), every cyclic order of the options,
with the image and with it withheld, plus one unchanged repeat of the dataset order per task and condition. Three
open-weight configurations, settings read from their frozen protocols. 1,486 requests per configuration, 4,458 in all;
4,458 answered, none failed; every stored request equals its row in the manifest written before the run.

Primary measure: the first-listed option's share on tasks answered in every order, against the share a position-blind
answer would give. Question-weighted; intervals resample base scenes, which is the right unit because several
questions and views come from one scene; p from a sign-flip test over scenes.

| Configuration | Condition | Option list | Excess (points) [95% CI] | Sign-flip p | Holm over 23 cells | Strength |
|---|---|---|---|---|---|---|
| Gemma 3 4B (4-bit) | image | yes/no | +14.8 [+10.9, +19.2] | 1/20001 | 0.001 | robust |
| Gemma 3 4B (4-bit) | image | shuffled | +17.7 [+12.9, +22.9] | 1/20001 | 0.001 | robust |
| Gemma 3 4B (4-bit) | image | ordered scale | +6.3 [+1.0, +12.1] | 0.107 | 1.000 | interval only; with every task weighted equally +4.3 [-1.2, +10.2] |
| Gemma 3 4B (4-bit) | withheld | yes/no | +28.2 [+23.1, +33.1] | 1/20001 | 0.001 | robust |
| Gemma 3 4B (4-bit) | withheld | shuffled | +37.3 [+31.1, +43.7] | 1/20001 | 0.001 | robust |
| Gemma 3 4B (4-bit) | withheld | ordered scale | +7.3 [+2.9, +12.8] | 0.015 | 0.214 | test only, not Holm |
| Gemma 3 4B (bf16) | image | yes/no | +9.5 [+3.8, +15.8] | 0.006 | 0.085 | test only, not Holm |
| Gemma 3 4B (bf16) | image | shuffled | +13.2 [+7.8, +18.9] | 0.0005 | 0.009 | robust |
| Gemma 3 4B (bf16) | image | ordered scale | -5.2 [-9.7, -1.1] | 0.124 | 1.000 | interval only |
| Gemma 3 4B (bf16) | withheld | yes/no | +31.7 [+27.4, +35.9] | 1/20001 | 0.001 | robust |
| Gemma 3 4B (bf16) | withheld | shuffled | +18.5 [+12.8, +24.3] | 1/20001 | 0.001 | robust |
| Gemma 3 4B (bf16) | withheld | ordered scale | +5.2 [+1.9, +9.2] | 0.063 | 0.816 | interval only |
| Qwen2.5-VL-7B (4-bit) | image | yes/no | -14.3 [-19.4, -9.2] | 2/20001 | 0.002 | robust |
| Qwen2.5-VL-7B (4-bit) | withheld | two options named in the question | -31.2 [-43.8, -12.5] | 0.063 | 0.816 | interval only; 8 questions |

Three tiers, which are not the same set: **robust** (8 cells: interval excludes zero, sign-flip p < 0.05, Holm-adjusted
p < 0.05), **test only, not Holm** (2 cells: interval and p < 0.05, adjusted p above 0.05) and **interval only** (4
cells: the design's own rule, p above 0.05). "10 cells pass the test" and "8 cells survive the adjustment" are
different statements; the 6 cells outside the robust tier are exploratory and are named as weaker wherever quoted.

The sign-flip test draws 20,000 random sign assignments over scenes and returns (count + 1) / 20001. 1/20001 (about
0.00005) is therefore the smallest value it can return: a bound set by the number of draws, not an exact probability.

The other 9 estimable cells have intervals that include zero; one cell (Qwen, image withheld, ordered scale) cannot be
estimated because no task was answered in every order. The Holm column was computed for this audit from the stored
p-values; the experiment's own report adjusts nothing across cells, as its design says.

Established on these tasks:

1. The option chosen depends on where it is listed, for both Gemma configurations on yes/no questions and shuffled
   lists, and for Qwen on yes/no questions with the image.
2. Gemma and Qwen differ in direction on yes/no questions: Gemma towards the first-listed option, Qwen towards the
   second-listed.
3. The effect is not one rule (section 3): it is complete on the tagged-robot question and largely absent on the
   stated-width question.
4. The dataset-order requests are reproducible: 188 of 188 identical reply texts in each of the six model-condition
   combinations, and 32 of 32 replies shared with the Phase 5 ablation identical across sessions.
5. Without the image the first-option share is higher than with it for four Gemma cells (section 2); not for Qwen.

## 5. The Claude agent probe: assessment

* **What it is.** 44 fresh Claude Code agents (model `claude-opus-5-5`, effort medium, confirmed in every transcript),
  one per request: the 22 development tagged-robot tasks in both option orders. Each agent read its own image once
  and returned an answer; no other tool call was made. The design was written before the first request.
* **What it observed.** 44 replies. Of 20 tasks answered in both orders, 17 got the same answer, 1 changed to the
  first-listed option and 2 to the second-listed; the 2 unobservable tasks were abstained on in both orders.
* **What it is not.** It is not the benchmark's API inference path: the agent harness adds its own system prompt and
  context, the frozen instructions are quoted inside the task message, the image is read from a file, and nothing but
  model and effort can be set. There was no repeat, so a single changed answer may be ordinary variation.
* **Assessment.** No consistent directional preference was observed in this small Claude Code agent-harness probe.
  This does not establish option-order robustness for the benchmark's API inference path. It is not a replacement for
  a controlled Claude API permutation experiment and is not part of the 4,458 requests (verified: the experiment's
  results folder holds 4,458 reply files and no Claude prediction file; the probe's 44 requests are in its own folder).
* **Related evidence that cuts the other way.** In stored held-out replies with the image withheld, Claude's wrong
  answers land on the first-listed option in 33 of 52 cases where the order is random (+30.8 points [+16.5, +43.6],
  observational). An order effect for Claude cannot be assumed absent.

Statements to avoid: "Claude is unaffected by option order", "Claude passed the permutation experiment", "Claude has
no positional bias".

## 6. Statistical and methodological limitations

* **Development tasks, not the held-out set.** The experiment's figures are exploratory and are not benchmark scores.
  Whether the held-out replies would change with the order is inferred from the same question types on development
  tasks, not measured.
* **One run per configuration, one prompt, three open-weight configurations.** Nothing is attributed to model size,
  architecture or quantization.
* **Multiplicity.** 23 cells, unadjusted in the report. Six of the 14 "position effect" cells do not survive Holm's
  adjustment over all cells; four of them do not pass the unadjusted sign-flip test.
* **Weighting of mixed-length lists.** Ordered scales and shuffled lists hold 3 to 5 options and the rate pools
  requests, so a five-option task weighs more than a three-option one. With every task weighted equally, one reading
  changes: Gemma 4-bit, ordered scale, with the image (interval then includes zero).
* **Repeat control.** It repeats the dataset order only. It establishes reproducibility of those requests and says
  nothing by itself about causes; using it for the other orders assumes repeatability does not depend on the order.
* **Scope of the preference.** A first-listed or second-listed preference on yes/no questions as a whole is an
  average over question types that behave differently. It must not be generalised to all multiple-choice tasks, nor
  to the three templates outside the experiment (`on_floor`, `in_contact`, `stack_count`).
* **Image withheld.** That condition also changes the system prompt (best guess, no abstention), so the comparison
  with the image-present condition is not of the image alone. Qwen abstained on 352 of 555 image-withheld requests,
  which leaves few tasks answered in every order.
* **Small cells.** Two recomputed intervals differ from the report's by more than one point, both in cells of 8 and 16
  questions, where a resampling interval is coarse.
* **Not re-derived in this audit.** The recognition-reasoning intervals, the paired cross-model statistics and the
  abstention metrics; the Phase 5 audit reproduced 137 of 139 of those reported quantities.

## 7. Files changed by this audit

Documents (edited by hand): `README.md`, `docs/APPLICATION.md`, `docs/DEMO.md`, `docs/PRESENTATION_OUTLINE.md`,
`docs/TECHNICAL_RECORD.md`, `experiments/phase6_order_and_review/README.md`; dated notes in
`docs/ENGINEERING_AUDIT.md`, `docs/ARCHITECTURE.md`, `docs/READINESS_AUDIT.md`. New: this file.

Generated reports, corrected at the source and regenerated: `docs/FINAL_REPORT.md` (through
`scripts/phase6_report_sections.py` and `scripts/phase5_report.py`);
`experiments/phase6_order_and_review/permutation/agent_probe/PROBE_RESULTS.md` (through
`scripts/claude_agent_probe.py`; its replies, requests and journal are byte-identical before and after).

New script and output: `scripts/phase6_claim_audit.py`,
`experiments/phase6_order_and_review/claim_audit/claim_audit_checks.json`.

Applications (caveats and the separate probe panel only; no redesign):
`web/src/pages/AnswerOrder.tsx`, `web/src/pages/Reliability.tsx`, `web/src/pages/Leaderboard.tsx`,
`web/src/components/results/Clearance.tsx`, the rebuilt `web/dist`; `src/visiprobe/dashboard/app.py`,
`src/visiprobe/dashboard/product.py`; `src/visiprobe/api/data.py` (report library entries for this audit and the
probe, and the probe's result file).

Not changed: `dataset_v3/`, `protocol/`, the held-out replies and reports of Phases 3 to 5, the permutation
experiment's design, subset, manifest, replies, predictions and `PERMUTATION_RESULTS.md`, the files pinned by the
frozen protocols, the version number.

## 8. Verification

| Check | Result |
|---|---|
| Python test suite | 226 passed |
| Frontend type check (`tsc --noEmit`) and production build | both pass |
| Dashboard page-render check (`scripts/check_dashboard_pages.py`) | 101 renders, 0 with an exception |
| Web application, viewed in a browser: Answer Order (permutation tab and probe panel), Reliability, Model Comparison, Leaderboard | notes present, three table rows compared with the report, no console error |
| Streamlit dashboard | rendered headless by the check above; not inspected by eye |
| Published numbers against `PERMUTATION_RESULTS.md` | all 23 primary cells equal before rounding (largest difference 2e-14 points); 22 print identically to one decimal and one is a rounding tie at 6.25; counts, denominators and scenes equal in all 23; 21 of 23 intervals within one point; repeat counts recomputed from reply text |
| The 44 probe requests are not among the 4,458 | verified |
| Development results are not shown as held-out results | the experiment's folder is not a results set of either application's leaderboard; every page and document that shows it says "development tasks" |
| Raw results and frozen assets unchanged | no modification under `dataset_v3/`, `protocol/`, `results_real/`, Phases 3 to 5, or the permutation results, manifest, subset, configuration and design; `tasks.jsonl` hash `e047b38b…e51d`; integrity audit 24 pass, 5 findings, 3 notes as before |
| Search for the withdrawn wordings | none left outside this file |

Nothing was committed or staged.

## 9. Open questions

1. Does Claude Opus 5.5's answer to the passage questions depend on the option order under the benchmark's API
   request? Only the switched-off arm of the experiment can answer it.
2. Do the held-out replies of the open-weight configurations change with the order? Inferred, not measured.
3. Why does a reply follow position for one question type and keep its word for another?
4. What are the clearance scores of any model when the option order is randomised per task and the references are
   balanced (proposed version 4)?
5. Can people answer the clearance questions from the image? The blinded review has no scored result yet.
   *Added 2026-11-29:* two reviewers, reported by the project owner as independent, have since reviewed the 71
   geometric items and both support 54 of them (final report, section 8). The question stays open for the 17 items
   they did not both support, and the two agree poorly on whether a reference is correct (kappa 0.21).
6. Would the three more Claude models of Phase 7, if run, inherit the same confound? Yes for the fixed order; the
   run would need the same caveat.

## 10. Claims that are safe to use in the presentation

1. VisiProbe generates visual reasoning tasks from 3D scenes, derives every answer twice by independent code, and
   keeps a task only if the evidence is visible in the rendered image: 4,236 of 28,771 candidates were rejected, each
   with its reason; 646 of 646 injected faults were caught.
2. On the same 300 held-out tasks, Claude Opus 5.5 scored 93.0% and the open-weight configurations 33.7% to 54.0%,
   with recognition above reasoning for every model (the hypothesis fixed in advance).
3. Claude abstained on 58 of the 60 tasks whose evidence is missing; the 4-bit Gemma on none. Most of those tasks have
   a missing tag, the simplest form of the behaviour.
4. Claude's lowest capability score is geometric clearance (72%), and its 10 passage errors on passable gaps are all
   "too narrow"; measured with one option order.
5. The benchmark tested its own answer format: in a controlled experiment on 188 development tasks (4,458 requests),
   two small open-weight models chose answers by their position in the list, Gemma towards the first option and Qwen
   towards the second on yes/no questions.
6. Because every yes/no question lists "yes" first, the earlier clearance scores and collision counts of those models
   are confounded with option position. They are reported as measured, with that caveat.
7. For a warehouse robot this matters because a "passable" that comes from the layout of the question is a collision
   risk that an accuracy score does not reveal; an evaluation has to separate visual understanding from artefacts of
   the answer format.
8. The project corrected its own earlier statements when the evidence changed, and says which.

Not safe: that Gemma or Qwen cannot reason about geometry; that Gemma is reckless or Qwen cautious about gaps; that
Claude is unaffected by option order; that development-set figures are benchmark scores; anything about real robot
safety or real footage.
