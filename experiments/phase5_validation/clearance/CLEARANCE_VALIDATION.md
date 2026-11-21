# Geometric clearance validation

_Written by `scripts/validate_clearance.py`, which uses no code from the benchmark or the evaluation pipeline. No task is removed, re-keyed or re-scored here; v3 and every frozen result are unchanged. Proposed changes are in `PROPOSED_V4.md`._

## 1. Are the stored references correct as geometry?

Each of the 71 geometric tasks in the subset was re-derived from the raw scene description: object outlines from centre, size and rotation (a circle for barrels), the smallest floor distance between the two outlines, the robot's narrow side from its stored size, and the requirement as narrow side plus twice the clearance in the question.

| Check | Result |
|---|---|
| Re-derived answer equals the stored reference (or the stored scene truth, for unobservable tasks) | 71 of 71 |
| Re-derived gap within 1 cm of the stored gap | 61 of 61 (largest difference 4.8 mm) |
| Answerable tasks in which every named object carries a tag in the image | 50 of 50 |
| Unobservable tasks in which a named object has no tag or is fully hidden | 21 of 21 |

**The references are correct as geometry.** That settles whether the simulator's answer is right. It does not settle whether the answer can be read from the picture, which is the rest of this report.

## 2. Can the answer be read from the image?

Measured for each answerable item from the camera and the instance mask: the share of the floor between the two objects that is in view, the number of pixels spanned by the difference between gap and requirement, how much of the robot is visible, and how far the robot is from the gap.

| Condition | Answerable geometric tasks |
|---|---|
| A named object less than half visible | 8: task_00482, task_01563, task_01590, task_02005, task_02195, task_02218, task_02760, task_03493 |
| A named object less than a quarter visible | 0 |
| Less than 80% of the gap floor in view | 5: task_00204, task_00210, task_00482, task_01413, task_03402 |
| Less than 20% of the gap floor in view | 0 |

Tiers for the 33 answerable passability items. The rules were fixed in this phase, after the reference model's errors were known, so for that model they are post hoc:

- **not decidable**: the floor between the two objects is less than 20% in view, or the robot whose width must be read is less than 25% visible, or the decisive margin spans fewer than 3 pixels.
- **hard**: not in the tier above, and: the margin is under 30% of the requirement, or spans fewer than 10 pixels, or less than 80% of the gap floor is in view, or the robot is less than half visible, or one of the two objects is an open frame (shelf rack or pallet), or the robot stands more than 1.5 times as far from the camera as the gap or less than two thirds as far.
- **clear**: none of the above.

| Tier | Items (reference yes) | claude-opus-5-5 | qwen2.5-vl-7b-instruct | gemma-3-4b-it | gemma-3-4b-it-unquantized |
|---|---|---|---|---|---|
| clear | 15 (13) | 11 of 15 | 4 of 15 | 11 of 15 | 11 of 15 |
| hard | 18 (13) | 11 of 18 | 8 of 18 | 8 of 18 | 7 of 18 |
| not decidable | 0 (0) | 0 of 0 | 0 of 0 | 0 of 0 | 0 of 0 |

The reference model is wrong on items in the clear tier too, so its errors are not confined to items the rules mark as hard. For the systems that give one reply to every passability question the columns show base rates, not ability (see the raw-response verification).

## 3. The reference model's geometric errors, item by item

14 errors on answerable geometric tasks: 11 passability, 3 gap size. Of the 11 passability errors, 10 are a "no" where the reference is "yes" and one is an abstention where the reference is "no"; there is no "yes" where the reference is "no".

| Task | Type | Reference | Model | Gap / needed (m) | Margin | Margin in pixels | Gap floor in view | Angle to line of sight | Robot visible | Tier | Phase 4 flags | Inspection verdict |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| task_00204 | robot_passage | yes | no | 0.9533 / 0.82 | 16% | 7.3 | 60% | 19 deg | 50% | hard | near_threshold, depth_aligned | ambiguous |
| task_00210 | robot_passage | yes | no | 0.9533 / 0.82 | 16% | 7.3 | 60% | 19 deg | 100% | hard | near_threshold, depth_aligned | ambiguous |
| task_00295 | passage_numeric | yes | no | 0.9062 / 0.7 | 30% | 18.0 | 100% | 44 deg | n/a | hard | near_threshold | borderline |
| task_00738 | passage_numeric | yes | no | 0.9738 / 0.8 | 22% | 6.5 | 100% | 15 deg | n/a | hard | near_threshold, depth_aligned | ambiguous |
| task_01413 | robot_passage | yes | no | 1.1391 / 0.82 | 39% | 34.6 | 60% | 47 deg | 100% | hard | none | defensible |
| task_01570 | robot_passage | yes | no | 1.1101 / 0.82 | 35% | 28.7 | 100% | 66 deg | 100% | clear | none | defensible |
| task_01984 | robot_passage | yes | no | 1.2177 / 0.82 | 48% | 41.2 | 100% | 65 deg | 100% | clear | none | defensible |
| task_02011 | robot_passage | yes | no | 1.382 / 0.82 | 68% | 34.9 | 100% | 20 deg | 100% | clear | depth_aligned | defensible |
| task_02522 | robot_passage | yes | no | 1.1718 / 0.82 | 43% | 20.8 | 96% | 43 deg | 59% | clear | none | defensible |
| task_02732 | passage_numeric | yes | no | 1.0552 / 0.9 | 17% | 16.7 | 100% | 55 deg | n/a | hard | near_threshold | borderline |
| task_03493 | robot_passage | no | abstain | 0.6314 / 0.82 | 23% | 26.7 | 100% | 73 deg | 33% | hard | near_threshold | reference not defensible |
| task_02131 | gap_bin | between 0.5 m and 1 m | less than 0.5 m | 0.6093 / n/a | n/a | n/a | 100% | 32 deg | n/a | n/a | near_threshold | borderline |
| task_02366 | gap_bin | more than 2 m | between 1 m and 2 m | 2.2694 / n/a | n/a | n/a | 100% | 13 deg | n/a | n/a | near_threshold, depth_aligned | ambiguous |
| task_02907 | gap_bin | more than 2 m | between 1 m and 2 m | 2.2558 / n/a | n/a | n/a | 96% | 6 deg | n/a | n/a | near_threshold, depth_aligned | ambiguous |

Panels (left: the image as given to every system; right: the measured gap in magenta, the two objects in yellow, the robot in cyan): `panels/`.

### Inspection notes

**Who looked:** The analysis author, an AI model (Claude Fable 5.2). The reference system is a model of the same family (Claude Opus 5.5). **Blinded: no.** Not a human review and not blinded. A same-family model may share the reference model's perceptual habits. These notes say where a blinded human review is needed; they do not replace it.

- *defensible*: the reference can be read from the image with room to spare; the model's answer is an error.
- *borderline*: the evidence is in view, but the margin is small enough that careful viewers could differ; needs human review.
- *ambiguous*: the decisive margin cannot be read from this image to the needed precision; ambiguity confirmed by measurement and by eye.
- *reference not defensible*: the stored reference depends on something the image does not show.

- **task_00204** (ambiguous): The gap runs almost straight away from the camera and its near end is behind the nearer stack of boxes, which overlaps the farther box in the image. 0.95 m against a needed 0.82 m is a difference of about 7 pixels. The robot is half hidden by a screen. The model read the boxes as nearly touching.
- **task_00210** (ambiguous): Same gap as task_00204 from the same camera, with the robot in full view. The same 7-pixel margin on a gap seen end-on and partly hidden.
- **task_00295** (borderline): Stated width. Gap fully in view, diagonal, 0.91 m against a needed 0.70 m: the difference is about 18 pixels. The model's own reply calls it a borderline call.
- **task_00738** (ambiguous): Stated width. The gap between a barrel and a box runs close to the line of sight; 0.97 m against a needed 0.80 m is about 6.5 pixels. In the image the two look almost side by side.
- **task_01413** (defensible): Diagonal gap of about one grid cell with a wide margin. Its far end is the hidden back corner of the nearer box and has to be inferred from the box's shape. The model put the gap at about 0.7 m against a true 1.14 m.
- **task_01570** (defensible): Gap between two boxes seen side-on, fully in view, a little over one grid cell; the robot is in view at a similar distance. The model put the gap at about 0.75 m against a true 1.11 m.
- **task_01984** (defensible): Gap seen side-on and fully in view, clearly wider than one grid cell; the robot stands in front in full view. The model put the gap at about 0.7 m against a true 1.22 m and the robot's narrow side at 0.7 to 0.8 m against 0.62 m.
- **task_02011** (defensible): Wide margin (1.38 m against 0.82 m). The gap is corner to corner between two boxes that are not side by side and runs close to the line of sight, so it is an unusual thing to call a gap; the robot is small and far away. The model put the gap at about 0.5 m.
- **task_02522** (defensible): Margin of 43%, gap floor in view. Harder than the tier rule says: cluttered scene, one of the two objects is a small distant box tagged by a leader line, and the robot is 59% visible behind a box. Worth including in the human review.
- **task_02732** (borderline): Stated width. Gap fully in view, about one grid cell, 1.06 m against a needed 0.90 m: a 15 cm difference.
- **task_03493** (reference not defensible): The gap is in plain view, but the robot whose width must be read is 33% visible: only a sliver of its top shows behind three objects, and neither end of its narrow side can be seen. The stored reference (no) uses the robot's true width. The model abstained, which is the answer the image supports.
- **task_02131** (borderline): Gap size question. 0.61 m, 22% above the 0.5 m bin edge; the robot at one end is cut by the image border.
- **task_02366** (ambiguous): Gap size question. 2.27 m, 13% above the 2 m bin edge, on a gap that runs straight away from the camera, with one end behind a shelf.
- **task_02907** (ambiguous): Gap size question. 2.26 m, 13% above the 2 m bin edge, on a gap that runs straight away from the camera.

### Summary for the three groups named in the brief

- **The 11 passability errors:** 5 defensible, 3 ambiguous, 2 borderline, 1 reference not defensible.
- **The 7 flagged as potentially ambiguous in Phase 4:** task_00204 ambiguous, task_00210 ambiguous, task_00295 borderline, task_00738 ambiguous, task_02011 defensible, task_02732 borderline, task_03493 reference not defensible.
- **The 4 not flagged:** task_01413 defensible, task_01570 defensible, task_01984 defensible, task_02522 defensible. All four are errors on references the image supports.

## 4. Direction of the reference model's errors (exploratory)

In 26 of its 33 passability replies the reference model states a width for the gap. The stated width is below the true gap in 23 and above it in 3; the mean difference is -0.32 m and the median -0.31 m. Reading gaps as narrower than they are produces "no" where the reference is "yes", which is the direction of 10 of the 11 errors. The stated width is the model's own account; it is consistent with a systematic underestimate and does not prove one.

## 5. How much the doubtful items matter (a bound, not a re-score)

Items the inspection marks ambiguous or not defensible: task_00204, task_00210, task_00738, task_03493, task_02366, task_02907. The table shows each system's count with those items set aside. v3 scores are the ones in the first and third columns; the others show sensitivity only.

| System | Geometric, as scored | Geometric, doubtful items set aside | Passability, as scored | Passability, doubtful items set aside |
|---|---|---|---|---|
| claude-opus-5-5 | 36 of 50 (72%) | 36 of 44 (82%) | 22 of 33 (67%) | 22 of 29 (76%) |
| qwen2.5-vl-7b-instruct | 15 of 50 (30%) | 13 of 44 (30%) | 12 of 33 (36%) | 10 of 29 (34%) |
| gemma-3-4b-it | 23 of 50 (46%) | 21 of 44 (48%) | 19 of 33 (58%) | 17 of 29 (59%) |
| gemma-3-4b-it-unquantized | 27 of 50 (54%) | 25 of 44 (57%) | 18 of 33 (55%) | 16 of 29 (55%) |

**This bound is one-sided.** Only items the reference model got wrong were inspected, so setting doubtful items aside can only raise its score; items it answered correctly may be just as doubtful and were not looked at. The rule-based tiers in section 2 apply to every item alike and are the fairer check: on the clear tier the reference model is right on 11 of 15. Either way its geometric accuracy stays the lowest of its five capabilities, so the finding that clearance is its weakest area does not rest on the doubtful items; the size of the shortfall does.

## 6. Properties of the benchmark that these checks exposed

- **Option order.** Every yes/no question in v3 lists the options as `yes / no` (1307 tasks).
- **Reference balance in the 300-task subset** (answerable yes/no tasks): depth_vs_occlusion: no 12; in_contact: no 5, yes 8; left_of: no 7, yes 7; on_floor: no 5, yes 9; passage_numeric: no 2, yes 9; robot_passage: no 5, yes 17. In the whole test split: depth_vs_occlusion: no 98, yes 63; in_contact: no 82, yes 100; left_of: no 91, yes 89; on_floor: no 73, yes 109; passage_numeric: no 93, yes 111; robot_passage: no 56, yes 75.
- **Why one type came out one-sided.** For depth_vs_occlusion the reference by evidence condition in the test split is no / fully_observable: 49; no / partially_observable: 49; yes / partially_observable: 63. A "yes" exists only where something is partly hidden, and the subset drew this type almost only from fully observable views. The subset was stratified by capability, difficulty and evidence condition, not by question type or reference answer.
- **Margins.** Of 425 answerable passability tasks in v3, 0 have a margin under 15% of the requirement (the generator rejects those) and 221 are under 30%.
- **Robot visibility.** Of 170 answerable robot-passage tasks, 13 show less than half of the robot; the lowest is 26%. The generator treats a robot as observable from 25% visibility; the width that the question needs can be hidden well above that.

## 7. Blinded human review

Not yet done: it needs people. The kit is built and ready (`../human_review/README.md`). It shows all 71 geometric tasks of the subset in shuffled order under neutral codes, with the image, the question, the options and the same conventions the systems were given. It contains no reference answers, no model replies and nothing that marks which items any system got wrong. The answer key is stored apart from the kit and its hash is recorded in the kit so that it cannot be changed after reviews are collected.
