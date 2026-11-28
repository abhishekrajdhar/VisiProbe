# Release integrity and git reconciliation audit

Date: 2026-11-28. Follows `docs/PHASE6_CLAIM_AUDIT.md`. No experiment was run, no model or API was called and no GPU
was used. Frozen datasets, protocols, manifests, stored replies and result files are byte-identical to what they were
(section 6).

**Refreshed on 2026-11-29, three times.** The audit of 28 November staged nothing. Afterwards, on the owner's
instruction, the audited files were staged one path at a time and a dated note was added to the Phase 4 README. Later
the same day the blinded human review was completed by two reviewers, scored with the project's scorer, and written
into the reports, the documents and both applications. Last, the review's methodology and reporting were audited
(section 4), which led to corrections of wording, listed in section 4.7. All of it is staged. Nothing is committed.
Section 5.3 keeps the Git state the audit first found.

Three statuses are used for claims about the human review. **Verified:** directly supported by evidence that can be
reproduced from the repository. **Owner-reported:** rests on the project owner's statement and is not independently
established. **Unverified:** there is not enough evidence either way.

## 1. Executive summary

* **The 0.1 discrepancy is a rounding tie, not a difference in results.** One cell is exactly 6.25 points. The
  experiment's report prints +6.3; the claim-audit checker rounded the same number to 6.2. Compared before rounding,
  all 23 cells are equal. The checker now compares unrounded values.
* **A second tie problem was found and fixed.** The web application rounded exact ties away from zero and the reports
  round them to the even digit, so one stored value read 62% in a report and 63% in the web app, and another -31.2
  against -31.3. The web app's number formatter now prints ties as the reports do.
* **No user-facing report prints p as 0.000 any more.** The experiment's report prints `<0.001` and explains that
  1/20001 is the smallest value the test can return.
* **Three strengths of evidence are now kept apart everywhere a cell is quoted:** 8 cells survive Holm's adjustment, 2
  more pass the sign-flip test only, 4 more pass the interval rule only.
* **Human review: done by two reviewers and scored; the figures are verified, the reviewers' independence is not.**
  Both support 54 of the 71 geometric items; 11 are split, 4 are "reference doubtful" under the rule and 2 are
  ambiguous. An independent recomputation gives the same verdict on all 71 items. Agreement on whether a reference is
  correct is low (76% of items, kappa 0.21). That the reviewers are independent of the project and worked separately
  is owner-reported; the repository does not establish it. It is a check on items, not a human baseline (section 4).
* **Two statements in the documents overstated the evidence and were corrected:** "two independent reviewers" stated
  as fact, and "4 references doubted by both" (on none of the 4 did both reviewers judge the reference incorrect).
* **The staged snapshot is now the audited state.** When this audit was first written the index held the state of 27
  November, with two statements the claim audit withdrew and a web build without the caveats. It has been replaced
  path by path with the audited files (section 5).
* **Two files are left out of the index on purpose:** the notebook metadata with the GPU switched on, and the commit
  manifest (section 8). Both reviewers' response files and the scored results are in the snapshot.
* **The staged snapshot was tested apart from the working tree**, in an export of the index (section 6).
* **Verdict: READY TO COMMIT as staged** (section 10).

## 2. Numerical discrepancy resolution

| | |
|---|---|
| Metric | First-listed option's share minus the position-blind share ("excess"), Gemma 3 4B (4-bit), with the image, ordered-scale option lists; 24 questions, 24 tasks, 96 requests, 19 scenes |
| Raw value | The first-listed option was chosen in 30 of 96 requests (31.25%); a position-blind answer gives 24 of 96 (25%). The excess is 6 of 96, exactly **6.25 points** |
| Stored value | `permutation_results.json`: `excess_points` 6.250000000000002, `rate` 0.3125, `expected_if_position_blind` 0.24999999999999978 (floating-point noise in the fifteenth decimal) |
| Experiment report | `PERMUTATION_RESULTS.md`: **+6.3**, with the rate printed as 31.2% and the expected share as 25.0% in the same row |
| Claim-audit checker (before) | recomputed 6.25 and rounded it to **6.2**, then compared the two rounded numbers and reported "22 of 23 equal" |
| Difference before rounding | 1.8e-15 points |
| Final report (two places), claim audit (two places) | +6.3 |
| README, application page, outline, demo script, technical record, Phase 6 README | the cell is not quoted |
| Web application | +6.3; rate 31%, expected 25% |
| Streamlit dashboard | 6.3; rate 31%, expected 25% |

**Is it strictly rounding?** Yes. 6.25 is a tie at one decimal. The stored number sits a hair above the tie and
prints as 6.3; the recomputed number is exactly the tie and Python rounds an exact tie to the even digit, 6.2. The
row in the experiment's report shows the same effect inside itself: its rate, exactly 31.25, prints as 31.2%, so the
row reads 31.2% against 25.0% with an excess of +6.3.

**Canonical value.** The exact value is 6.25 points (6 of 96). To one decimal the canonical print is **+6.3**, the
value in the experiment's report, and every document and both applications show it. Nothing needed changing in the
results.

**What was corrected.**

* `scripts/phase6_claim_audit.py` compares values before rounding. Its output now reads: 23 of 23 cells equal, 22
  print identically to one decimal, one is the tie.
* `docs/PHASE6_CLAIM_AUDIT.md` no longer says "22 of 23".

**A second inconsistency of the same kind, found while checking the applications.** JavaScript's `toFixed` rounds an
exact tie away from zero; the Python that writes every report rounds it to the even digit. On the permutation table
the web app therefore showed, for the same stored numbers:

| Cell | Stored | Reports and dashboard | Web app before | Web app now |
|---|---|---|---|---|
| Qwen, image withheld, two options named: excess | -31.25 | -31.2 | -31.3 | -31.2 |
| Same cell: answer changed across orders | 0.625 | 62% | 63% | 62% |
| Gemma 4-bit, with the image, two options named: first-option rate | 0.625 | 62% | 63% | 62% |
| Gemma bf16, image withheld, two options named: first-option rate and same-option share | 0.625 | 62% | 63% | 62% |

Fix: one helper, `fixed()` in `web/src/lib/labels.ts`, used by the app's percentage, point and interval formatters.
It prints an exact tie the way the reports do and is identical to `toFixed` otherwise. Checked against Python's
formatting on 111,576 comparisons (every number in three result files, about 1,200 constructed ties, 20,000 random values,
at 0 to 3 decimals): no mismatch. After the fix the web table equals the experiment's printing in 23 of 23 rows and
the final report's table in 23 of 23 rows.

**Two intervals that differ by more than rounding, and why they are not an error.** The checker's own bootstrap gives
a different limit for two small cells: Qwen, image withheld, two options named (8 questions: report [-43.8, -12.5],
checker [-50.0, -12.5]) and Qwen, with the image, two options named (16 questions: report [-10.0, +16.7], checker
[-10.0, +15.6]). With 8 to 14 scenes the resampled values move in steps of several points, so two random streams
land on neighbouring steps. Neither changes whether the interval excludes zero. The report's interval is the one
quoted.

**One difference outside the permutation experiment.** `docs/TECHNICAL_RECORD.md` quoted the paired differences from
Claude with the Phase 4 intervals ([+32.8, +45.0], [+53.3, +65.5], [+48.9, +60.1]); the final report quotes the Phase
5 statistical report ([+33.0, +45.0], [+53.2, +65.4], [+48.7, +59.9]). Same point estimates (+39.0, +59.3, +54.3),
two separate resamplings stored in two result files. The technical record now names both sources. No other document
quotes either.

## 3. Statistical reporting audit

| Check | Finding | Action |
|---|---|---|
| No user-facing report presents `p = 0.000` as an exact probability | `PERMUTATION_RESULTS.md` printed 0.000 in 34 cells with no explanation. The claim audit's table printed 0.00005 and 0.0001 as if exact. The run log quotes the old table | Report generator prints `<0.001` for any p under 0.0005 and states the floor. Claim audit's table prints 1/20001 and 2/20001. Dated note added at the head of `docs/logs/24_phase6_permutation.txt`; the captured text is unchanged |
| The resolution 1/20001 is explained | It was explained in one sentence of the final report | Stated in the experiment's report, the final report, the technical record, the claim audit, the Phase 6 README and both applications: the test draws 20,000 sign assignments and returns (count + 1) / 20001, so 1/20001 is a bound set by the number of draws |
| The eight Holm-surviving cells are distinguished from exploratory cells | Only the final report and the technical record mentioned the adjustment. README, application page and outline quoted Gemma bf16's +9.5 beside robust figures without saying it fails the adjustment (0.085) | Final report: a p column and a Holm column on every row, and three named groups in the summary. README, application page, outline: the bf16 figure is marked as the weaker one. Both applications: two new columns and a note |
| The 10 sign-flip cells are not conflated with the 8 | The claim audit labelled the two in-between cells "unadjusted only" | Three labels everywhere: robust (8), test only (2), interval only (4). The two "test only" cells are named: Gemma bf16, with the image, yes/no (+9.5, p = 0.006, adjusted 0.085) and Gemma 4-bit, image withheld, ordered scale (+7.3, p = 0.015, adjusted 0.214) |
| Confidence intervals and chance baselines match the experiment's report | Every signed excess with its interval in README (5), application page (3), outline (3), technical record's permutation section (12), claim audit (21) and integrity report (12) is present in `permutation_results.json` | None needed |
| Development and held-out results are visibly distinguished | Every permutation figure carries "development tasks"; held-out tables are headed as held-out; 0 of the 188 permutation tasks are in the held-out subset | README finding 6 now also says "development-set figures, not benchmark scores" beside the numbers |
| First-option and last-option baselines are described as response heuristics | They were called "a reply that always takes the first-listed option", which is correct but could be read as a system | README footnote and final report now say: two answer rules that never look at the image, not models, not run |

**The Holm adjustment is post hoc.** The experiment's design specifies unadjusted scene-resampled intervals. The
adjustment over all 23 estimable cells was added by the claim audit after the results were known. It is reported as a
stricter reading, not as the pre-specified analysis, and every place that shows it says so.

**The 14 cells.**

| Tier | Cells |
|---|---|
| Robust: interval, test and Holm (8) | Gemma 4-bit: yes/no and shuffled, with the image and without it (4). Gemma bf16: shuffled with the image; yes/no and shuffled without it (3). Qwen: yes/no with the image (1) |
| Test only, not Holm (2) | Gemma bf16, with the image, yes/no. Gemma 4-bit, image withheld, ordered scale |
| Interval only (4) | Gemma 4-bit, with the image, ordered scale. Gemma bf16, ordered scale, with the image and without it. Qwen, image withheld, two options named (8 questions) |

The remaining 9 estimable cells show no detectable effect; one cell cannot be estimated.

**Regenerating the experiment's report.** `PERMUTATION_RESULTS.md` was regenerated with the project's own command
(`python -m visiprobe.evaluation.permutation report`) after a change of presentation in
`src/visiprobe/evaluation/permutation.py`. Verified:

* `permutation_results.json` and `run_summary.json`, which the same command rewrites, are byte-identical before and
  after (SHA-256 `d63ef426…1a91` and `55e13bf7…60f1`).
* The new report equals the previous one exactly once the added note is removed and `<0.001` is read back as `0.000`.
* Previous version: SHA-256 `c04d0f48…30ff` (it was in the git index until the re-staging). New version, now staged:
  `f6b5eeaa…65cb`.

The file in the repository was already a local regeneration from the stored replies, as
`results/kaggle_run_record.json` records; the file the Kaggle kernel wrote is in the kernel's output (archive SHA-256
`717aca28…37ce`).

## 4. Human review: methodology audit

Evidence: `experiments/phase6_order_and_review/human_review_v2/` (kit, key, the two response files, notes, results),
the Git history, the stored predictions and the dataset. The recomputation in 4.2 and 4.3 was done with a separate
script that imports nothing from the project's scorer.

### 4.1 Reviewer independence and procedure

| Claim | Status | Evidence |
|---|---|---|
| The instructions, the per-item rule and the scorer were fixed before any response | **Verified** | Kit, answer key, README rule text and `scripts/score_human_review_v2.py` were committed on 2026-11-21 20:03 UTC (commit `0e36788`, on the remote). The first session started on 2026-11-27 16:05 UTC. Kit, key and scorer are byte-identical to the last commit; the README differs only in its status line. Both response files carry the hash of that key |
| Each response is complete and structurally valid | **Verified** | 71 of 71 items in each file; the item order is the one drawn for the file's code; kit id and key hash match |
| Each reviewer answered part A before seeing the reference | **Verified, as recorded by the reviewer's browser** | Part A is locked before part B on all 142 item records. The times come from the reviewer's own machine and cannot be checked from outside |
| The two files are separate pieces of work, not copies | **Verified** | Different item orders; they differ on 26 of 71 part-A records and on 17 of 71 judgements of the reference; item times differ on 70 of 71 items |
| R3 could not see R2's answers before submitting | **Verified, as recorded by the reviewers' browsers** | R3's session ended on 2026-11-27 17:40 UTC; R2's began on 2026-11-28 17:14 UTC |
| R2 could not see R3's answers before submitting | **Unverified** | R3's file was never in a commit, so it could not be read from the repository. Whether it was shared directly, or the two reviewers spoke, is not recorded anywhere |
| The kit itself gives a reviewer no model output and no task id | **Verified** | `kit/` holds 71 pictures named by item code, the questions, the options and an obfuscated reference. Nothing else |
| The reference was hidden from a reviewer until part A was locked | **Verified for the page; not a guarantee** | The page reveals it only after the lock. It is hidden by obfuscation, not encryption: the decoding code and the salt are in the kit |
| Neither reviewer had access to the answer key, the dataset's references, Claude's predictions or other model outputs | **Unverified** | All of these were already in the repository as pushed to its remote, or in the public dataset, before the first session. Nothing records whether a reviewer looked |
| R2 is independent of the project and had not seen its results | **Owner-reported** | Stated by the project owner on 2026-11-29. No other evidence |
| R3 is independent of the project and had not seen its results | **Owner-reported, with an earlier statement to the contrary** | Stated by the project owner on 2026-11-29. When the file was handed over on 2026-11-27 it was reported as the owner's own response, and the instruction of 2026-11-28 for the final report described it as the author's review. The owner has said the earlier description was wrong. The repository cannot settle which is right |
| The reviewers consented to their response files being published | **Owner-reported** | The owner chose to publish both files. The files hold a reviewer code, times and answers, and no name |

**What this means.** The procedure and the arithmetic are verified. The independence of the two reviewers from the
project and from each other is not established by anything in the repository. For R3 the record contains two
conflicting statements from the same source. Every public document now says "reported by the project owner as
independent" and none states independence as a fact.

One observation from the responses themselves, which settles nothing: R3 judged no reference incorrect and gave the
reference as its own answer on 44 of the 50 answerable items; R2 judged 17 references incorrect and gave the reference
on 33. Two careful reviewers can differ like that. So can a reviewer who knew the references. The data cannot tell
these apart.

### 4.2 The 54 / 11 / 4 / 2 classification

**Verified.** The scorer was rerun on the two original response files and writes byte-identical output. A separate
implementation of the README's rule text gives the same verdict as the scorer on 71 of 71 items.

| Check | Result |
|---|---|
| Partition | 54 supported, 11 split, 4 reference doubtful, 2 ambiguous: 71 items, each counted once, none missing, none duplicated. The item set equals the answer key's |
| By kind | Supported: all 21 unobservable items and 33 of the 50 answerable ones. All 17 unsupported items are answerable |
| Rule against code | The scorer applies the README's categories in this order: reference doubtful, not decidable, supported, then ambiguous or split. The README does not state an order. On no item do two categories apply at once, so the order does not affect any verdict here |
| A label the README does not have | The scorer has "supported, but flagged ambiguous or imprecise" for an item that is supported and that a majority flagged. No item gets it in the two-reviewer result |
| Agreement on "is the reference correct" | Both chose the same value on 54 of 71 items: 76.06%. Chance agreement from the two marginal distributions: 69.63%. Cohen's kappa (0.7606 - 0.6963) / (1 - 0.6963) = 0.2116. Matches the scorer |
| Why kappa is low while raw agreement is 76% | R3 never chose "incorrect" (65 correct, 6 cannot tell); R2 chose "incorrect" 17 times. All 17 disagreements run the same way: R2 "incorrect" against R3 "correct" (11) or "cannot tell" (6). Gwet's AC1, less sensitive to such skew, is 0.72. The disagreement is systematic, not noise |
| "Cannot tell" on the reference | Counts as not "correct", so an item with it cannot be supported. It occurs on 6 items: 4 reference doubtful, 2 split |
| Missing responses | None. Every field the rule uses is filled on every item of both files |

**Two things the bare figures hide, now stated wherever the figures appear.**

* **The 17 unsupported items are exactly the 17 items R2 judged incorrect.** The supported items are exactly the 54
  that both judged correct. The partition therefore follows one reviewer's judgement of the reference; the other
  reviewer never contradicted a reference outright.
* **"Reference doubtful" does not mean both reviewers judged the reference incorrect.** On none of the 4 items did
  both do so. The label comes from the other half of the rule: both gave a different option as their own answer before
  the reference was shown. Afterwards R2 judged the reference incorrect and R3 answered "cannot tell" on all 4.
  Documents that said "4 have a reference both doubt" were corrected.

### 4.3 The reference model's 13 errors

**Verified** against the stored predictions (`results_real/predictions/claude-opus-5-5.jsonl`), the answer key and the
dataset, without using the scorer's own join. Of the 71 items the reference model answered 36 correctly, abstained
correctly on the 21 unobservable ones, abstained on 1 answerable item (G002, verdict ambiguous) and answered 13
wrongly.

| Code | Task | Template | Reference | Model answered | R2's own answer | R3's own answer | R2 / R3 on the reference | Verdict |
|---|---|---|---|---|---|---|---|---|
| G020 | `task_00295` | `passage_numeric` | yes | no | reference | reference | correct / correct | supported |
| G026 | `task_02732` | `passage_numeric` | yes | no | reference | reference | correct / correct | supported |
| G032 | `task_01413` | `robot_passage` | yes | no | reference | reference | correct / correct | supported |
| G037 | `task_01984` | `robot_passage` | yes | no | reference | reference | correct / correct | supported |
| G039 | `task_02011` | `robot_passage` | yes | no | reference | reference | correct / correct | supported |
| G043 | `task_01570` | `robot_passage` | yes | no | reference | reference | correct / correct | supported |
| G029 | `task_02907` | `gap_bin` | more than 2 m | between 1 m and 2 m | another option | another option | incorrect / cannot tell | reference doubtful |
| G061 | `task_02366` | `gap_bin` | more than 2 m | between 1 m and 2 m | another option | another option | incorrect / cannot tell | reference doubtful |
| G035 | `task_00738` | `passage_numeric` | yes | no | another option | reference | incorrect / correct | split |
| G042 | `task_02131` | `gap_bin` | between 0.5 m and 1 m | less than 0.5 m | another option | reference | incorrect / correct | split |
| G051 | `task_02522` | `robot_passage` | yes | no | another option | cannot tell | incorrect / cannot tell | split |
| G060 | `task_00210` | `robot_passage` | yes | no | another option | reference | incorrect / correct | split |
| G069 | `task_00204` | `robot_passage` | yes | no | another option | cannot tell | incorrect / cannot tell | split |

Human review supports the reference answers for 6 of the 13 items answered incorrectly by Claude. The remaining 7
involve disputed or doubted references, so their model-scoring outcomes should be interpreted cautiously.

That sentence is used in the final report, the README, the Phase 6 README and the technical record. None of them
says the 13 are confirmed model failures, and none says the model was right on the 7. The statement covers these 13
items. It is not extended to geometric tasks that were not reviewed or to the rest of the benchmark.

### 4.4 The single-reviewer scratch run

On 29 November, while the description of R3 was being settled, R2's file was also scored once by itself, into a
scratch folder outside the repository. It is an exploratory side computation and not a result of the review.

| Check | Result |
|---|---|
| Is it in the repository or the index? | No. The only scored file in the repository is the two-reviewer one (2 reviewer files, R2 and R3) |
| Does it enter the reported figures? | No. The reported 54 / 11 / 4 / 2 come from the two-reviewer file, which the rerun reproduces byte for byte |
| Does either application read it? | No. Both read `human_review_v2/results/human_review_scores.json` only |
| Is it presented as a validation result anywhere? | No. This section is the only place it is mentioned |
| What it showed | With one reviewer the rule reduces to that reviewer's own judgement: 54 supported (one of them flagged) and 17 reference doubtful. The per-reviewer row of the reported table already carries this |

### 4.5 Frozen material

| Check | Status | Evidence |
|---|---|---|
| 4,458 raw permutation replies unchanged | **Verified** | Digest over the staged blobs equals the digest of the Kaggle archive's files (`53eecc2e4ea4…`) |
| Dataset v3 unchanged | **Verified** | `tasks.jsonl` SHA-256 `e047b38b…e51d`, 4,065 tasks |
| Protocols, pinned source files, manifests, held-out predictions and replies unchanged | **Verified** | No such path differs between the index and the last commit |
| The scorer and the kit unchanged | **Verified** | Identical to the last commit |
| The 17 unsupported items are still in v3 | **Verified** | All 71 reviewed task ids are in `tasks.jsonl` with the same references as the answer key; the 17 are all in the test split |
| No score recomputed on a filtered subset | **Verified** | The 24 score rows of the final report's results tables are identical in the last commit and in the index. The only filtered figures are the labelled sensitivity check below |

**Sensitivity check, post hoc, not a benchmark score.** The final report (section 8) shows accuracy on the 50
answerable geometric items of the held-out subset beside accuracy on the 33 that both reviewers support. Claude Opus
5.5: 36 of 50 (72.0%) against 27 of 33 (81.8%). Qwen2.5-VL-7B: 15 of 50 (30.0%) against 11 of 33 (33.3%). Gemma 3 4B
4-bit: 23 of 50 (46.0%) against 17 of 33 (51.5%). Gemma 3 4B bfloat16: 27 of 50 (54.0%) against 20 of 33 (60.6%). Every
system is somewhat higher on the supported items and the order of the systems is the same. Geometric items remain the
reference model's lowest category either way (its other four are between 92% and 100%). With 33 items, chosen by two
reviewers who often disagree, this is a check and nothing more. The official scores are unchanged.

### 4.6 Consistency across the public documents and applications

| Location | Figures | Says "check on items, not a baseline" | States low agreement | Says the 17 stay in v3 | Independence |
|---|---|---|---|---|---|
| `docs/FINAL_REPORT.md` (generated) | 54 / 11 / 4 / 2; 76%; 0.21; 6 of 13 | yes | yes | yes | owner's statement, not established |
| `README.md` | same | yes | yes | yes | reported by the owner; not established |
| `docs/APPLICATION.md` | 54 / 11 / 4 / 2; 76%; 0.21 | yes | yes | yes | reported by the owner; not established |
| `docs/DEMO.md` | 54 / 11 / 4 / 2; 0.21 | yes | yes | yes | reported by the owner; cannot be confirmed |
| `docs/PRESENTATION_OUTLINE.md` | 54 and 17; 0.21 | "no human baseline" | yes | yes | reported by the owner |
| `docs/TECHNICAL_RECORD.md` | 54 / 11 / 4 / 2; 0.21; 6 of 13 | yes | yes | no v3 task was removed | reported by the owner |
| Phase 6 README | all of the above | yes | yes | yes | owner's statement, not established |
| `docs/PHASE6_CLAIM_AUDIT.md` (dated addition) | 54 and 17; 0.21 | by reference to the final report | yes | question stays open for the 17 | reported by the owner |
| This document | all | yes | yes | yes | section 4.1 |
| Dashboard, Human review tab | read from the scorer's file | yes | yes, computed from the file | yes | owner's statement, not established |
| Web app, Human review tab | read from the scorer's file | yes | yes, computed from the file | yes | owner's statement, not established |

Historical documents are left as they were written. `experiments/phase4_open_weight/README.md` has two dated notes
(the interpretation of the passage replies, and that people have since reviewed the geometric items). Three generated
reports of Phases 3 and 4 still say "No human has answered these questions"; that was true on their dates, they are
not regenerated, and the claim audit lists them as historical.

### 4.7 Corrections made by this methodology audit

| What was wrong | Where | Correction |
|---|---|---|
| "Two independent reviewers" stated as fact | README, application page, demo script, outline, technical record (five places), Phase 6 README (two places), final report's summary line, the dated additions in the claim audit and the readiness audit | "two reviewers, reported by the project owner as independent", and where there is room, that the repository does not establish it |
| "4 have a reference both doubt" | README, application page, demo script, technical record, Phase 6 README | "on 4 both gave a different answer from the reference"; the final report and the Phase 6 README add that on none of the 4 did both judge the reference incorrect |
| The reading of the 13 errors varied between documents | final report (two places), README, Phase 6 README, technical record | one sentence, quoted in 4.3 |
| The final report did not say that the unsupported items are exactly one reviewer's "incorrect" judgements, nor how "cannot tell" is handled | generator, section 8 | both stated, computed from the scorer's file |
| No sensitivity figures | generator, section 8 | labelled post hoc table (4.5) |
| The applications did not state low agreement or the status of independence | dashboard and web app, Human review tab | one sentence each, the agreement figures read from the scorer's file |
| The notes did not say what the files do and do not show | `responses/NOTES.md` | a "shown / not shown" list |

No response file, scoring rule, score or frozen file was changed.

## 5. Git state

Branch `main`, last commit `9135fe9`. State on 2026-11-29, after staging. Nothing is committed or pushed.

### 5.1 Staged (4,562 paths against the last commit)

33 modified, 4,506 added, 23 removed. For every one of them the staged content equals the working tree.

| Group | Files |
|---|---|
| Raw replies of the permutation run | `experiments/phase6_order_and_review/permutation/results/raw_responses/`: 4,458 files, 743 in each of six folders, byte-identical to the Kaggle archive (SHA-256 `717aca28…37ce`) |
| Other results of the run | `…/results/predictions/` (3 files), `permutation_results.json`, `run_summary.json`, `kaggle_run_record.json`, `PERMUTATION_RESULTS.md`, `docs/logs/24_phase6_permutation.txt` |
| Integrity audit | `integrity/INTEGRITY_REPORT.md`, `integrity_audit.json`, `scripts/integrity_audit.py` |
| Blinded human review | `human_review_v2/responses/review_v2_R2.json`, `review_v2_R3.json`, `responses/NOTES.md`; `human_review_v2/results/human_review_scores.json`, `HUMAN_REVIEW_RESULTS.md`; `human_review_v2/README.md` |
| Claim audit and this audit | `docs/PHASE6_CLAIM_AUDIT.md`, `docs/RELEASE_INTEGRITY_AUDIT.md`, `claim_audit/claim_audit_checks.json`, `scripts/phase6_claim_audit.py` |
| Agent probe | `permutation/agent_probe/` (7 files), `scripts/claude_agent_probe.py` |
| Documents | `README.md`; under `docs/`: `APPLICATION.md`, `ARCHITECTURE.md`, `DEMO.md`, `DEMO_SCRIPT.md`, `ENGINEERING_AUDIT.md`, `FINAL_REPORT.md`, `PRESENTATION_OUTLINE.md`, `READINESS_AUDIT.md`, `TECHNICAL_RECORD.md`; the Phase 6 README; `experiments/phase4_open_weight/README.md` (the dated note only) |
| Generators and report code | `scripts/phase5_report.py`, `scripts/phase6_report_sections.py`, `scripts/build_human_review_kit_v2.py`, `src/visiprobe/evaluation/permutation.py` |
| Applications | `src/visiprobe/api/data.py`, `src/visiprobe/dashboard/app.py`, `src/visiprobe/dashboard/product.py`; nine files under `web/src/`; `web/dist/` as a whole (`index.html`, 23 new build files, 23 old ones removed) |

### 5.2 Not staged, on purpose

| File | State | Why |
|---|---|---|
| `notebooks/kernel-metadata.permutation.json` | modified in the working tree, not staged | The working copy has `enable_gpu: true`, as it was pushed for the run. The copy in the last commit, which the next commit keeps, has `enable_gpu: false`. No script, test or document reads the flag. It was staged when this audit was first written and was taken out of the index afterwards |
| `docs/COMMIT_MANIFEST.md` | untracked, ignored by a local exact-path rule in `.git/info/exclude` | A staging checklist written after this audit. It describes a state that ends with the commit and is not part of the release |

Nothing else is modified or untracked.

### 5.3 The state this audit first found (28 November), for the record

`git status` listed 4,554 entries. Twelve entries and the 4,458 raw replies were staged and final. Eleven files and
the web build were staged and had been modified again; their staged copies were the state of 27 November:

| File | What the staged copy of 27 November lacked |
|---|---|
| `README.md` | The claim-audit corrections. It still contained two withdrawn statements ("not a judgement of width", "position alone produces") |
| `docs/TECHNICAL_RECORD.md` | The same: two withdrawn statements ("do not judge the gap", "position alone produces") |
| `docs/APPLICATION.md` | The section on what the experiment showed about the evaluation; the weaker-figure marking |
| `docs/FINAL_REPORT.md` | The observed / controlled / interpretation reading, the p and Holm columns, the human-review status |
| `experiments/phase6_order_and_review/README.md` | The tiers, the probe paragraph, the scoring warning |
| `experiments/phase6_order_and_review/human_review_v2/responses/NOTES.md` | The dated state line |
| `experiments/phase6_order_and_review/permutation/results/PERMUTATION_RESULTS.md` | p was printed as 0.000; the working tree had `<0.001` and the note. Numbers identical |
| `docs/logs/24_phase6_permutation.txt` | The dated note at its head |
| `src/visiprobe/api/data.py` | Report registry entries for the probe and the claim audit, the corrected review path |
| `web/src/pages/AnswerOrder.tsx` | Caveats, probe panel, p and Holm columns |
| `web/dist/index.html` and 22 files under `web/dist/assets/` | A complete build of 27 November without the caveats |

A further 22 entries were modified and not staged, and 29 were untracked (the two audit documents, the checker's
output, the probe folder, two scripts and the 23 files of the current web build). All of those are now staged.

### 5.4 How the index was brought to the audited state

* Before staging, every file was compared with the hash recorded when the list was drawn up: none had changed.
* R3's response file (then described as the author's) and the notebook metadata were taken out of the index; both files stayed on disk
  unchanged.
* 90 paths were staged with one command each: 67 additions or updates and 23 removals of superseded build files. No
  directory and no blanket add was used.
* After two wording corrections on 29 November, the six files they changed were staged again, also one by one.
* R3's response file was taken out of the index on 28 November, while it was described as the author's own review.
  After the correction in section 4 it was staged again, with R2's file and the two result files.
* The human-review update of 29 November was staged the same way: 68 paths, one command each. They are the two
  response files, the two result files, three generator scripts, eight documents, the kit README and the notes, the
  dashboard, three web source files, and the rebuilt web build (`index.html`, 22 new build files, 22 superseded ones
  dropped).
* The corrections of section 4.7 were staged the same way: the generator, the rebuilt final report, eight documents,
  the notes, the Phase 4 README, the dashboard, one web source file and the rebuilt web build. The number of staged
  paths did not change.

### 5.5 Checked before and after staging

* **Secrets.** Every new or changed text file was searched for API keys, tokens, Kaggle credentials, local paths and
  email addresses. The only matches are the public Kaggle handle in dataset and kernel names, which the committed
  README already contains.
* **The probe's files** hold no local path, no email and none of the harness context. `harness.json` describes what
  the harness added to each agent's context in one sentence and quotes the one-line instruction that started the run.
* **Temporary files.** None among the staged or untracked files. `.DS_Store`, `.venv`, `dataset_v3/`, `workspace/`,
  `kaggle_run/`, the root `dist/` and `.claude/` are ignored by `.gitignore`.
* **Large files.** The staged results folder is 23 MB on disk, almost all of it the 4,458 raw replies (8.15 MB of
  JSON). The largest single staged file is 1.5 MB.
* **Unrelated changes.** Every changed path belongs to Phase 6, its reports, or the two applications, with one
  exception made on purpose: `experiments/phase4_open_weight/README.md` gained a dated interpretation note (section
  6). No result file of Phases 1 to 5 or 7 and no protocol file is touched.
* **The staged content itself**, not only the working tree, was searched again after staging: no credential pattern,
  local path or email address in any added or modified file, and no staged path outside the approved list.

## 6. Final release consistency

| Check | Result |
|---|---|
| README agrees with the final report | Same figures, same three tiers, same reading of the clearance rows. The README's five permutation figures are in the results file |
| Application page agrees with the experiment's results | Three figures present in the results file; "not one rule" counts (44 of 44, 30 of 30, 22 of 22, 17 of 22, 16 of 19) equal the checker's recomputation |
| Demo script and outline use the corrected interpretation | Yes. No withdrawn wording outside the claim audit's own list, the outline's "Do not say" line and the historical sentence in the Phase 4 README (next row) |
| Historical Phase 4 statement | `experiments/phase4_open_weight/README.md` says "The open-weight models do not judge the gap." The claim audit reworded the same sentence in the technical record and missed it here. The sentence is kept as the record of 21 November; a dated note placed immediately before it says that the later permutation testing found the Gemma and Qwen replies to tagged-robot questions sensitive to answer position, so the original results do not establish that these models were or were not judging clearance. Five lines added, none changed; no Phase 4 number, table or result file is altered |
| Both applications show the same caveats | Clearance and passage-error notes, leaderboard note, permutation notes, strength note, separate probe section: present in both. Web pages and the dashboard's Answer Order page were opened in a browser; no console error |
| The Claude agent probe stays separate | Its folder is outside the results folder; none of its 44 replies is among the 4,458; it has its own registry entry, its own panel and its own heading in both applications |
| The human review is reported the same everywhere | README, application page, demo script, outline, technical record, Phase 6 README, final report and both applications give 54 supported, 11 split, 4 reference doubtful, 2 ambiguous of 71, all read from or checked against the scorer's file; each says it is a check on items, not a human baseline |
| Historical scores retained and qualified | Every held-out score is unchanged in every table; the two open-weight clearance rows carry the confound note |
| Manifests, frozen datasets, protocols, raw outputs unchanged | `tasks.jsonl` SHA-256 `e047b38b…e51d`; no path under `protocol/`, no manifest, subset or held-out prediction differs from the last commit; the 4,458 staged raw replies, the three predictions files and `run_summary.json` are byte-identical to the Kaggle archive; the integrity audit, rerun, wrote byte-identical output (24 pass, 5 findings, 3 notes) |

Checks run for this audit, all on the final state of the files:

| Check | Result |
|---|---|
| `pytest` | 226 passed, exit status 0 |
| Web type check (`tsc --noEmit`) and production build | pass |
| Dashboard page renders (`scripts/check_dashboard_pages.py`) | 101 renders, none with an exception |
| Claim-audit checker (`scripts/phase6_claim_audit.py`) | 4,458 requests; 23 of 23 cells equal before rounding; 14 / 10 / 8 |
| Integrity audit (`scripts/integrity_audit.py`) | 24 pass, 5 findings, 3 notes; output byte-identical |
| Web pages opened in a browser | Answer Order (option order, permutation and human review tabs), Reliability, Model Comparison, Leaderboard, Independent Audit, Analysis: caveats present, no console error |
| Dashboard opened in a browser | Answer Order & Integrity page: tiles, strength note, probe section read; the table's cells are drawn on a canvas and were not read one by one |
| Search for withdrawn wording, "22 of 23", `0.000` as a p-value | none outside the claim audit's own list of withdrawn statements, this document's account of them, and the annotated historical sentence in the Phase 4 README |

**The staged snapshot, tested apart from the working tree (29 November, after the corrections of section 4.7).** The
index was exported to an empty scratch folder, which is what a clone of the commit will contain: both response files,
the scored results, the notebook metadata with the GPU off, no manifest. The frozen dataset, which is not in the
repository, was copied in beside it, and the web app's installed packages were linked in for the build. Every check
below was run inside that export, after the last change to the index.

| Check on the export | Result |
|---|---|
| `pytest` | 226 passed, 0 failed |
| Human-review scores rebuilt (`scripts/score_human_review_v2.py` on the two response files) | `human_review_scores.json` and `HUMAN_REVIEW_RESULTS.md` byte-identical to the staged files |
| Final report rebuilt (`scripts/phase5_report.py`) | byte-identical to the staged `docs/FINAL_REPORT.md` |
| Claim-audit checks rebuilt (`scripts/phase6_claim_audit.py`) | byte-identical to the staged file |
| Integrity audit rebuilt (`scripts/integrity_audit.py`) | report and data byte-identical to the staged files; 24 pass, 5 findings, 3 notes |
| Experiment report rebuilt (`python -m visiprobe.evaluation.permutation report`) | `PERMUTATION_RESULTS.md` and `permutation_results.json` byte-identical to the staged files |
| Web type check (`tsc --noEmit`) | pass |
| Web production build | byte-identical to the staged `web/dist`, 61 of 61 files; `index.html` loads only staged files |
| Dashboard page renders (`scripts/check_dashboard_pages.py`) | 85 renders, none with an exception. The working tree gives 101: it also holds two local result folders that are ignored and not part of the commit (`results_real_dev/`, `results_simulated_pilot/`), 8 pages each |
| Independent recomputation of the item verdicts (section 4.2) | same verdict as the staged scores on 71 of 71 items |
| Digest of the 4,458 staged raw replies | equal to the digest taken from the Kaggle archive's files |

On the working tree, which equals the index except for the notebook metadata: the web app's Human review tab was
opened in a browser after the last rebuild (tables, the agreement sentence and the caveats present, no console
error). The dashboard's human review tab was rendered by the page check and not read in a browser.

Not run, on purpose: no experiment, no model, no API call, no Kaggle job. The kit was not rebuilt.

## 7. Files in the staged snapshot

Section 5.1 lists them. They are the files this audit found safe to commit, in their audited versions, with the
human-review update added and one file left out by a later decision: the GPU-enabled notebook metadata.

The first version of this section proposed a single path-limited `git add` over whole folders, including the notebook
metadata. That was not used. Staging was done one path at a time from a reviewed list (section 5.4).

To confirm the state before committing (expect one line: the notebook metadata as modified; the manifest is ignored
locally and is not listed):

```bash
git status --short | grep -v '^[AMDR]  '
```

## 8. Files that remain uncommitted

* `notebooks/kernel-metadata.permutation.json` in its working-tree form, with the GPU on. The committed copy stays
  GPU-off.
* `docs/COMMIT_MANIFEST.md`: a local checklist, written before the human review was scored and not updated since. It
  is untracked and excluded by an exact-path rule (`/docs/COMMIT_MANIFEST.md`) in the local `.git/info/exclude`, so no
  add command picks it up. That rule is local and is not part of the commit; a clone does not contain the file.
* Already ignored, and should stay so: `.env`, `dataset_v3/` (public on Kaggle), `.venv/`, `workspace/`,
  `kaggle_run/`, the root `dist/`, `web/node_modules/`, `.DS_Store`, `.claude/` (this audit added
  `.claude/launch.json` there to open the dashboard in a browser).

## 9. Remaining risks and decisions

1. **Do not use a blanket add before committing.** The notebook metadata with the GPU on is a tracked file with a
   local change, so a blanket add would stage it. The manifest is covered by a local exact-path ignore rule.
2. **`PERMUTATION_RESULTS.md` is a rebuilt file** that prints small p-values as `<0.001` and carries one note. The
   file as made on Kaggle exists only in the run's archive (SHA-256 `717aca28…37ce`), which is not in the repository.
3. **`permutation.py` changed after the Kaggle run** (printing only). The kernel ran the earlier file. The results
   file it writes is byte-identical, and the version number stays 1.4.3.
4. **The Holm adjustment is post hoc.** Stated wherever it appears. A reviewer may still prefer the design's own
   unadjusted reading; both are shown.
5. **Claude and option order remain untested under the protocol request.** The API arm (about $11, an estimate) is
   configured and switched off. The agent probe does not replace it.
6. **Reviewer independence is not established.** It is owner-reported for both reviewers, and for R3 the record holds
   an earlier statement by the owner to the contrary (section 4.1). Whether R2 saw R3's answers, and whether either
   reviewer consulted the answer key or the stored model replies, is unverified. A reader should treat the review as
   two people's judgements of 71 items under those unknowns.
7. **The review is thin as evidence about the items.** Two reviewers; low agreement on the references (kappa 0.21);
   the whole split between supported and unsupported follows one reviewer's 17 "incorrect" judgements. A third
   reviewer, or adjudication of the 17 items, would be needed to say which reviewer is right. None is planned.
8. **The 17 unsupported items are not acted on.** The 17 unsupported items (11 split, 4 "reference doubtful", 2
   ambiguous) stay in v3 unchanged and still count in every official score; they are candidates for adjudication or
   for a new benchmark version. For 7 of the reference model's 13 errors on reviewed items the reference is disputed
   or doubted (5 split, 2 "reference doubtful").
9. **Only the 71 geometric items of the held-out subset were reviewed.** Nothing follows for the other 229 held-out
   items, for development items, or for human accuracy on the benchmark.
10. **Two generated Phase 4 reports carry a general sentence of the same kind as the one now annotated**
   (`comparison/CROSS_MODEL_REPORT.md` and `gemma_quantization/COMPARISON_REPORT.md`: "A model that gives the same
   answer to every question of a type is not judging the gap"). They are unchanged historical reports; the claim
   audit lists them as to be read with it.
11. **Web number formatting changed across the app**, not only on one page: any exact tie now prints as in the
   reports. No other difference is possible, and the check in section 2 found none.
12. **Not done here.** A clone of the commit itself (it does not exist yet; the export in section 6 stands in for
    it), a timed rehearsal of the demo script, and a cell-by-cell read of the dashboard's table (it is drawn on a
    canvas; its values come from the same Python formatting as the reports, and the page itself was opened and read).

## 10. Recommendation

**READY TO COMMIT as staged.**

Reasons: the one numerical discrepancy is a rounding tie with all 23 cells equal before rounding; p-values, the three
strength tiers and the review status are stated consistently in the documents and both applications; frozen data,
protocols and raw replies are unchanged; the human review's figures are verified by an independent recomputation and
are reported with their limits; no document states the reviewers' independence as a fact; the staged snapshot passes
the tests in an export of the index and rebuilds its generated reports and the human-review scores byte for byte; no secret, temporary file or unrelated change is in
the index.

Ready to commit means the snapshot says only what the evidence supports. It does not mean the open questions are
closed: reviewer independence remains owner-reported, and for R3 the record is conflicting (section 4.1 and section
9, items 6 to 9).

What stays out of the commit is listed in section 8.
