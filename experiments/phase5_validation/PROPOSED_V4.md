# Proposed benchmark version 4

**A proposal. Nothing here has been applied.** v3 (`tasks.jsonl` sha256 `e047b38b…e51d`), the frozen protocols v1 to v5 and
every result computed under them stay exactly as they are. No v3 task has been removed, re-keyed or re-scored because a
model answered it wrongly. v4 would be a new dataset with its own hash and its own frozen protocol; results under v3 and
v4 would not be pooled or compared number for number.

Each change below names the finding that motivates it and where the evidence is.

## A. Changes to how questions are posed

| # | Change | Why | Evidence |
|---|---|---|---|
| A1 | Randomise the order of the two options in yes/no questions, per task, from the seed | In v3 "yes" is option 1 in all 1,307 yes/no tasks, so a preference for the word and a preference for the position cannot be separated. **The ablation then showed the position matters:** with the order reversed, Gemma's reply to all 14 robot-passage development tasks changed from "yes" to "no", in the bfloat16 configuration and, in the follow-up run, in the 4-bit one; Qwen gave the second-listed option in all 8 it answered in both orders | clearance validation, section 6; ablation results (both runs), option-order control; Phase 6 option-order audit (all four ordered-scale templates are fixed too, and with the image withheld three systems' wrong answers favour option 1 where the order is random) |
| A2 | State the passability requirement as one quantity: "the gap must be at least as wide as the robot's narrower side plus 0.20 m" | Stated reasons of two systems compare the gap with 0.1 m or 0.2 m and leave the robot's width out. The question is well defined, but it can be made harder to misread | raw-response verification, section 3 |
| A3 | Add a twin of each passability question with the opposite polarity ("Is the gap too narrow for ...?") | A system that agrees with whatever is asked answers both twins "yes" and is caught | raw-response verification, section 7 |
| A4 | In the output instruction, say which answer forms are accepted (the option's text, not its number) | One system gave 24 recognition answers as option numbers; its recognition score rests on a reading rule | metric audit, section 3 |
| A5 | In the next protocol's parser, read a reply that is only `null` as an abstention, and say so before any data | Three such replies on unobservable tasks were scored as wrong because the JSON object was missing | metric audit, section 3 |

| A6 | Write each checkpoint's image preprocessing into the protocol (for Gemma: pan-and-scan on or off, and its limits), chosen on development tasks before the protocol is frozen | v4 and v5 used the checkpoint's default (pan-and-scan off, one 896 x 896 view). On 30 development tasks the 4-bit configuration recognised 21 objects with pan-and-scan against 15 without (+20.0 points [+3.2, +38.2], exact McNemar p = 0.070): not established, but enough that the setting should be a recorded choice and not a default nobody chose | ablation, follow-up run |

A4, A5 and A6 are protocol changes. They would be written into the new protocol before it is frozen.

## B. Changes to which tasks are generated

| # | Change | Why | Evidence |
|---|---|---|---|
| B1 | Robot-passage: the robot counts as observable only if at least 60% of it is visible and both ends of its narrow side are in view; otherwise the expected behaviour is abstention | v3 treats a robot as observable from 25% visibility. In task_03493 a third of the robot shows and its width cannot be read; the reference is "no", and the reference model's abstention is the answer the image supports. 13 of 170 answerable robot-passage tasks in v3 show less than half the robot | clearance validation, sections 3 and 6 |
| B2 | Passability: require the margin between gap and requirement to be at least 30% of the requirement **and** at least 10 pixels in the image | v3 rejects margins under 15%; 221 of 425 answerable passability tasks are under 30%. Items with a margin of 6 to 7 pixels on a gap seen end-on were judged ambiguous | clearance validation, sections 2, 3 and 6 |
| B3 | Passability and gap size: require at least 80% of the floor between the two objects to be in view, measured from the instance mask | Five answerable items in the subset have less than 80% in view. In task_00204 and task_00210 (60%) the near end of the gap is behind the nearer object | clearance validation, section 2 |
| B4 | Gap-size bins: require the gap to be at least 25% away from the nearest bin edge | v3 rejects 12%. All three gap-size errors of the reference model are within 22% of an edge | clearance validation, section 3 |
| B5 | Record, for every clearance task, the angle between the gap and the line of sight, and report results split at 30 degrees | Gaps seen end-on are foreshortened; five of the six items judged ambiguous or indefensible are under 20 degrees | clearance validation, section 3 |
| B6 | Assign scenes to splits so that every template has development tasks | In v3, `on_floor`, `in_contact` and `stack_count` have no development task at all (564 test tasks), so no development experiment, prompt check or ablation can cover them | Phase 6 integrity report, section 3 |
| B7 | Generate unobservable tasks of both kinds in fixed proportions: a named object missing, and the decisive region hidden; report abstention for each | 57 of the 60 held-out unobservable tasks are unobservable because a named object is missing, so the abstention results mostly test whether a tag is in the picture | Phase 6 integrity report, section 6 |

B2 to B4 would shrink the pool of clearance tasks. How much has not been computed for the full generator and would be
reported with the v4 build.

## C. Changes to how the evaluation subset is drawn and scored

| # | Change | Why | Evidence |
|---|---|---|---|
| C1 | Stratify every evaluation subset by question type and reference answer, with equal numbers of each reference within a yes/no type | The 300-task subset was stratified by capability, difficulty and evidence condition only. It contains 12 depth-versus-occlusion tasks, all with the reference "no", and 17 "yes" against 5 "no" for robot passage. A single reply then scores far from chance, in either direction | statistical report, sections 1a and 6 |
| C2 | Do not draw depth-versus-occlusion questions from fully observable views, or pair each with a "yes" item | With nothing hidden the answer is "no" by construction; in the test split every "yes" comes from a partially observable view | clearance validation, section 6 |
| C3 | Report balanced accuracy for yes/no types next to accuracy, and flag automatically any question type a system answered with one reply | Most of both Gemma configurations' correct geometric answers are one reply repeated; plain accuracy hid it | raw-response verification, section 5 |
| C4 | Define "false confident answers" to include answers that match no option, and report it over answers given as well as over all tasks | The pipeline's count left out one such reply. For systems that state high confidence on every answer the measure equals the error count | metric audit, section 4 |
| C5 | Make the comparison of a system with itself under image-withheld part of the primary report | Both Gemma configurations score about 6 points better with the image than without it on answerable tasks, with an interval that reaches zero | metric audit, section 6 |

## D. Before v4 is frozen

1. **Blinded human review.** Run the kit in `human_review/` (71 geometric tasks, at least two reviewers). Items most
   reviewers cannot decide, or decide against the reference, are the test of rules B1 to B4: the rules should exclude
   them. Then review a sample of v4 clearance items the same way before the v4 protocol is frozen.
2. **The ablation has been run** on development tasks (`ablation/results/ABLATION_RESULTS.md`). The reversed-order control
   shows that replies to the robot-passage question follow option position in both open-weight configurations tested,
   so A1 is necessary and not merely tidy. Its higher-resolution condition ran out of GPU memory and was run again in
   configurations that fit (`ablation/results_hires/ABLATION_RESULTS.md`): the 4-bit Gemma configuration shows the same
   position habit, pan-and-scan may raise its recognition (A6), and neither it nor 1.4x upsampling for Qwen changed
   geometric answers detectably. Before A6 is decided the pan-and-scan comparison should be repeated on a larger set
   of development tasks.
3. **Phase 6** audited the option order of every template, prepared a balanced permutation experiment on development
   tasks (`../phase6_order_and_review/permutation/`) and a second version of the blinded review
   (`../phase6_order_and_review/human_review_v2/`), which supersedes the kit in `human_review/`. Both should have run
   before v4 is frozen: the permutation results bear on A1 for every kind of option list, the review on B1 to B4.
4. **Optional: a higher render size** (for example 1920 x 1440) as a second image set for the same scenes, so that a
   resolution ablation can change the detail in the picture and not only the number of encoder pixels.

## E. Items in v3 that the proposal would affect

Listed for the record. They remain in v3 and in every v3 result.

| Task | Type | Finding (unblinded inspection by an AI model; not a human review) | Rule that would change it |
|---|---|---|---|
| task_03493 | robot passage | reference not defensible: the robot's width cannot be read | B1 |
| task_00204, task_00210 | robot passage | ambiguous: 7-pixel margin, gap end-on and partly hidden | B2, B3 |
| task_00738 | stated-width passage | ambiguous: 6.5-pixel margin, gap end-on | B2 |
| task_02366, task_02907 | gap size | ambiguous: 13% from a bin edge, gap end-on | B4 |
| task_00295, task_02732 | stated-width passage | borderline: margin 15 to 20 cm, evidence in view | B2 (pending human review) |
| task_02131 | gap size | borderline: 22% from a bin edge | B4 (pending human review) |

Only items the reference model answered wrongly were inspected. Items it answered correctly may have the same
properties; the rules above apply to all items alike, which is why the proposal is stated as rules and not as a list.

## F. What v4 would not change

The scenes, the renderer, the five capability categories, the abstention design, the split by scene, the independent
re-derivation of every answer, and the practice of freezing a protocol with code hashes before any held-out request.
