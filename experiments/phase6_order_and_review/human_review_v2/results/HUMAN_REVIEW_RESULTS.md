# Blinded human review, version 2: results

_Kit `geo71v2-s20261202-1a32a55a`. 2 usable reviewer file(s) of 2. Computed by `scripts/score_human_review_v2.py` from the reviewers' files; nothing here is written by hand._

## Per reviewer

| Reviewer | Items complete | Own answer (answerable items) | Own answer (unobservable items) | B5: reference correct / incorrect / cannot tell | Median s per item |
|---|---:|---|---|---|---:|
| R2 | 71 | agrees 33, other option 16, cannot 1 | cannot 21, answers 0 | 54 / 17 / 0 | 46 |
| R3 | 71 | agrees 44, other option 4, cannot 2 | cannot 21, answers 0 | 65 / 0 / 6 | 45 |

## Agreement between reviewers

| Question | Items | Percent agreement | Kappa | Gwet's AC1 | Krippendorff's alpha |
|---|---:|---|---|---|---|
| A1 information visible | 71 | 0.85 [0.76, 0.93] | 0.70 [0.54, 0.84] | 0.79 [0.67, 0.91] | 0.70 [0.54, 0.84] |
| A2 own answer | 71 | 0.82 [0.72, 0.90] | 0.76 [0.64, 0.86] | 0.80 [0.69, 0.89] | 0.76 [0.63, 0.87] |
| A3 picture ambiguous | 71 | 0.83 [0.75, 0.92] | 0.18 [-0.07, 0.48] | 0.79 [0.64, 0.90] | 0.16 [-0.11, 0.46] |
| A4 wording precise | 71 | 1.00 [1.00, 1.00] | n/a | 1.00 [1.00, 1.00] | n/a |
| B5 reference correct | 71 | 0.76 [0.65, 0.86] | 0.21 [0.09, 0.32] | 0.72 [0.58, 0.83] | 0.16 [-0.01, 0.29] |

Kappa is Cohen's for two reviewers and Fleiss' for more. Intervals: 2,000 item-bootstrap draws.

## Item verdicts (rule fixed in the README before any response)

| Verdict | Items |
|---|---:|
| supported | 54 |
| split | 11 |
| reference doubtful | 4 |
| ambiguous | 2 |

21 items with a disagreement on at least one question: G002 (visible, answer, reference_judgement), G006 (visible, answer, reference_judgement), G007 (ambiguous), G010 (ambiguous), G012 (answer, reference_judgement), G015 (answer, reference_judgement), G021 (visible, ambiguous, reference_judgement), G029 (visible, ambiguous, reference_judgement), G030 (answer, reference_judgement), G035 (visible, answer, ambiguous, reference_judgement), G042 (answer, reference_judgement), G044 (visible), G045 (visible, answer, ambiguous, reference_judgement), G051 (visible, answer, ambiguous, reference_judgement), G053 (visible, ambiguous, reference_judgement), G056 (ambiguous), G058 (answer, reference_judgement), G060 (answer, reference_judgement), G061 (ambiguous, reference_judgement), G068 (visible, answer, ambiguous, reference_judgement), G069 (visible, answer, ambiguous, reference_judgement).

## After unblinding (post hoc)

Human item verdicts against how each evaluated system answered the item, and against the Phase 5 unblinded inspection by an AI model:

| Group | ambiguous | reference doubtful | split | supported |
|---|---:|---:|---:|---:|
| claude-opus-5-5: abstained | 1 | 0 | 0 | 21 |
| claude-opus-5-5: correct | 1 | 2 | 6 | 27 |
| claude-opus-5-5: wrong | 0 | 2 | 5 | 6 |
| gemma-3-4b-it-unquantized: correct | 0 | 0 | 7 | 20 |
| gemma-3-4b-it-unquantized: wrong | 2 | 4 | 4 | 34 |
| gemma-3-4b-it: correct | 0 | 1 | 5 | 17 |
| gemma-3-4b-it: wrong | 2 | 3 | 6 | 37 |
| phase5 inspection: ambiguous | 0 | 2 | 3 | 0 |
| phase5 inspection: borderline | 0 | 0 | 1 | 2 |
| phase5 inspection: defensible | 0 | 0 | 1 | 4 |
| phase5 inspection: reference_not_defensible | 1 | 0 | 0 | 0 |
| phase5 tier: clear | 0 | 0 | 2 | 13 |
| phase5 tier: hard | 2 | 2 | 5 | 9 |
| qwen2.5-vl-7b-instruct: abstained | 1 | 0 | 6 | 23 |
| qwen2.5-vl-7b-instruct: correct | 1 | 1 | 2 | 11 |
| qwen2.5-vl-7b-instruct: wrong | 0 | 3 | 3 | 20 |

| Code | Task | Template | Human verdict | Phase 5 inspection | Phase 5 tier | Systems wrong |
|---|---|---|---|---|---|---|
| G001 | task_02756 | robot_passage | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G002 | task_03493 | robot_passage | ambiguous | reference_not_defensible | hard | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G003 | task_03840 | robot_passage | supported |  | clear | qwen2.5-vl-7b-instruct |
| G004 | task_00523 | passage_numeric | supported |  | clear | gemma-3-4b-it |
| G005 | task_00200 | robot_passage | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G006 | task_02760 | robot_passage | ambiguous |  | hard | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G007 | task_01595 | gap_bin | supported |  |  | gemma-3-4b-it |
| G008 | task_01931 | wider_gap | supported |  |  | qwen2.5-vl-7b-instruct, gemma-3-4b-it |
| G009 | task_02466 | passage_numeric | supported |  | clear | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G010 | task_01974 | robot_passage | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G012 | task_02766 | robot_passage | split |  | hard | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G013 | task_01559 | robot_passage | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G014 | task_03302 | robot_passage | supported |  | clear | qwen2.5-vl-7b-instruct |
| G015 | task_02218 | gap_bin | split |  |  | qwen2.5-vl-7b-instruct, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G017 | task_02546 | robot_passage | supported |  | hard | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G018 | task_03953 | gap_bin | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G019 | task_03029 | passage_numeric | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G020 | task_00295 | passage_numeric | supported | borderline | hard | claude-opus-5-5, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G021 | task_03335 | passage_numeric | reference doubtful |  | hard | qwen2.5-vl-7b-instruct, gemma-3-4b-it-unquantized |
| G022 | task_02462 | passage_numeric | supported |  | clear | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G023 | task_00919 | robot_passage | supported |  | clear | qwen2.5-vl-7b-instruct |
| G024 | task_01563 | robot_passage | supported |  | clear | qwen2.5-vl-7b-instruct |
| G025 | task_02154 | wider_gap | supported |  |  | qwen2.5-vl-7b-instruct |
| G026 | task_02732 | passage_numeric | supported | borderline | hard | claude-opus-5-5, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G027 | task_01586 | gap_bin | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G028 | task_02001 | robot_passage | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G029 | task_02907 | gap_bin | reference doubtful | ambiguous |  | claude-opus-5-5, qwen2.5-vl-7b-instruct, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G030 | task_00638 | gap_bin | split |  |  | gemma-3-4b-it |
| G031 | task_02539 | robot_passage | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G032 | task_01413 | robot_passage | supported | defensible | hard | claude-opus-5-5, qwen2.5-vl-7b-instruct |
| G033 | task_03474 | wider_gap | supported |  |  | qwen2.5-vl-7b-instruct, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G034 | task_02458 | passage_numeric | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G035 | task_00738 | passage_numeric | split | ambiguous | hard | claude-opus-5-5, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G036 | task_02489 | passage_numeric | supported |  | hard | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G037 | task_01984 | robot_passage | supported | defensible | clear | claude-opus-5-5, qwen2.5-vl-7b-instruct |
| G038 | task_00701 | gap_bin | supported |  |  | qwen2.5-vl-7b-instruct, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G039 | task_02011 | robot_passage | supported | defensible | clear | claude-opus-5-5 |
| G040 | task_01920 | wider_gap | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G041 | task_02294 | wider_gap | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G042 | task_02131 | gap_bin | split | borderline |  | claude-opus-5-5, qwen2.5-vl-7b-instruct, gemma-3-4b-it |
| G043 | task_01570 | robot_passage | supported | defensible | clear | claude-opus-5-5, qwen2.5-vl-7b-instruct |
| G044 | task_02005 | robot_passage | supported |  | hard | qwen2.5-vl-7b-instruct |
| G045 | task_02195 | robot_passage | split |  | hard |  |
| G047 | task_02789 | gap_bin | supported |  |  | qwen2.5-vl-7b-instruct, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G048 | task_02512 | robot_passage | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G049 | task_03483 | robot_passage | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G050 | task_03197 | gap_bin | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G051 | task_02522 | robot_passage | split | defensible | clear | claude-opus-5-5 |
| G052 | task_02922 | wider_gap | supported |  |  | qwen2.5-vl-7b-instruct, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G053 | task_03402 | passage_numeric | reference doubtful |  | hard | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G054 | task_00482 | robot_passage | supported |  | hard | qwen2.5-vl-7b-instruct |
| G055 | task_03022 | gap_bin | supported |  |  | qwen2.5-vl-7b-instruct, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G056 | task_00880 | passage_numeric | supported |  | clear | qwen2.5-vl-7b-instruct, gemma-3-4b-it-unquantized |
| G057 | task_02494 | passage_numeric | supported |  | hard | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G058 | task_04029 | robot_passage | split |  | clear | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G059 | task_02933 | wider_gap | supported |  |  | qwen2.5-vl-7b-instruct |
| G060 | task_00210 | robot_passage | split | ambiguous | hard | claude-opus-5-5 |
| G061 | task_02366 | gap_bin | reference doubtful | ambiguous |  | claude-opus-5-5, qwen2.5-vl-7b-instruct, gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G062 | task_03835 | robot_passage | supported |  | clear | qwen2.5-vl-7b-instruct |
| G063 | task_01924 | wider_gap | supported |  |  | qwen2.5-vl-7b-instruct, gemma-3-4b-it |
| G064 | task_03898 | wider_gap | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G065 | task_03831 | robot_passage | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G066 | task_02191 | robot_passage | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G067 | task_03587 | passage_numeric | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G068 | task_01590 | gap_bin | split |  |  |  |
| G069 | task_00204 | robot_passage | split | ambiguous | hard | claude-opus-5-5, qwen2.5-vl-7b-instruct |
| G070 | task_02486 | passage_numeric | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |
| G071 | task_01938 | wider_gap | supported |  |  | gemma-3-4b-it, gemma-3-4b-it-unquantized |

_Two or three people are a check on items, not a human baseline. An item judged doubtful or not decidable is a candidate for a new benchmark version; v3 is not edited and no v3 result changes._
