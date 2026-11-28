# Notes on the response files

Facts about how each response was produced, recorded as they were reported. Nothing here is a result: results come only
from `scripts/score_human_review_v2.py`.

**Where things stand (2026-11-29).** Two reviewers, R2 and R3, each completed all 71 items. The review is closed with
these two responses. Both files are in this folder, and they were scored together on 2026-11-29 (`../results/`).

**Independence.** Both reviewers are recorded as independent of the project and as not having seen its results, which
is what the kit asks for (README, "How to run it", step 1). This is the project owner's statement. Nothing in the
repository can confirm it. Reviewers are identified by code only.

**What the files show, and what they do not.**

* Shown: two separate response files with the item order drawn for each code; R3's session ended on 2026-11-27 and
  R2's began on 2026-11-28, so R3 cannot have seen R2's answers; on every item of both files part A was locked before
  part B; the two files differ on 26 of the 71 part-A records and on 17 of the 71 judgements of the reference, so
  neither is a copy of the other. All times are recorded by the reviewer's own browser.
* Shown: the kit a reviewer receives holds the pictures, the questions and the options, with no task id and no model
  output. The reference is hidden until part A is locked, by obfuscation and not by encryption. The kit, the rule and
  the scorer were committed on 2026-11-21, before either session, and have not changed since.
* Not shown: whether R2 saw R3's answers or spoke with R3; whether either reviewer looked at the answer key, the
  dataset's references or the stored model replies, all of which were already in the repository as pushed to its
  remote, or in the public dataset, when the reviews were done; and who each reviewer is in relation to the project.

**Correction (2026-11-29).** Notes written here on 2026-11-28, and the reports built from them, described R3 as the
project author's own review and for that reason as not independent. That description came from how the file was
first reported when it was handed over on 2026-11-27. The project owner corrected it on 2026-11-29: R3 is an
independent reviewer, not the author. The correction was made before the scorer was run, and the reports were changed
accordingly before anything was published.

## R3 (received 2026-11-27)

* **Who.** An independent reviewer (see "Independence" and "Correction" above).
* **Timing.** It was reported with the file that on 2 to 3 items the recorded time is longer than the time actually
  spent, because of phone calls during the session. The items were not identified. The scorer uses time only as a
  median per reviewer (`median_seconds_per_item`), which a few long items barely move; no judgement depends on it.
* **File.** `review_v2_R3.json`, exported from the kit page (25,902 bytes, SHA-256 beginning `a77776940bb2eeed`),
  copied into this folder on 2026-11-28.
* **Checks run on 2026-11-28**, before any scoring (the scorer's own `load_responses`, plus field checks; no answer
  was compared with the reference): kit id and key hash match the kit; the item order is the one drawn for code R3;
  71 of 71 items complete; every required field of part A filled; part A locked before part B on every item; no issue
  raised. Session from 16:05 to 17:40 UTC on 2026-11-27 (95 minutes). Recorded time per item: median 45 seconds; the
  three longest are 315, 480 and 836 seconds, which fits the reported interruptions.

## R2 (received 2026-11-29)

* **Who.** An independent reviewer (see "Independence" above).
* **File.** `review_v2_R2.json`, exported from the kit page (25,898 bytes, SHA-256 beginning `7680aa75864e7228`),
  placed in this folder on 2026-11-29.
* **Checks run on 2026-11-29**, before any scoring (the same checks as for R3): kit id and key hash match the kit; the
  item order is the one drawn for code R2, which differs from R3's; 71 of 71 items complete; every required field of
  part A filled; part A locked before part B on every item; no issue raised. Session from 17:14 to 18:30 UTC on
  2026-11-28 (76 minutes). Recorded time per item: median 46 seconds; the three longest are 216, 244 and 527 seconds.
  Nothing unusual about the session was reported.

## Scoring (2026-11-29)

How the two reviews would be reported was settled before the scorer was run: both files together, under the rule the
kit's README fixed before any response existed. Command, with both files named:

```bash
python scripts/score_human_review_v2.py experiments/phase6_order_and_review/human_review_v2/responses/review_v2_R2.json experiments/phase6_order_and_review/human_review_v2/responses/review_v2_R3.json
```

It wrote `../results/human_review_scores.json` and `../results/HUMAN_REVIEW_RESULTS.md`. Running it again gives the
same files. No number from them is repeated here.
