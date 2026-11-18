# Self-correction A/B: criteria fixed before the run

Written and committed on 2026-11-14, before the A/B on the held-out set was
run. Nothing in this file is to be changed after results are seen. If a
criterion turns out to be badly chosen, that is reported as a finding and the
loop stays off; the criterion is not edited.

## What is compared

Both arms start from the same stored first drafts: the 93 prose answers in
`evaluation/results/heldout_suite.json` (161 generated answers, of which 68
are refusals; a refusal is never withheld or corrected and is excluded from
both arms). No answer in this set was used to design the verifier fix or the
loop.

- **Arm A, verify-and-withhold (the default system).** The fixed verifier
  runs on the first draft. An answer with a blocking finding is withheld
  whole. Computed without model calls, because the verifier is deterministic.
- **Arm B, the correction loop.** The same verifier, then the bounded loop:
  at most 2 rounds and 1 targeted re-retrieval per answer.

## The loop becomes the default ONLY IF all three hold

**(a) Wrongful withholding falls.** The wrongful-withholding rate in arm B is
lower than in arm A.

- An answer counts as *withheld* in arm B if it is withheld whole OR has at
  least one section withheld. Whole and partial are also reported separately.
- A withholding is *wrongful* when none of the answer's blocking findings on
  the first draft is labelled a true positive in
  `evaluation/verifier_labels_heldout.json`. Those labels were made before
  this file was written.
- Denominator: all 93 prose answers, in both arms.

**(b) The hand-read false-correction rate has an upper 95% bound at or below
5%.** Wilson interval, over answers whose text the loop changed.

- A *false correction* is a changed answer in which the loop removed or
  altered a claim that the cited chunks support, as judged by reading the
  before and after text beside the cited chunks.
- With zero false corrections the upper bound reaches 5% only at about 73
  changed answers (72 gives 5.06%, 73 gives 5.00%). **If the run produces
  fewer changed answers than that, this criterion cannot be evaluated, the
  loop stays off, and the report says "cannot be evaluated", not "passed".**
- Every changed answer is read, not a sample, unless there are more than 75,
  in which case 75 are drawn at random with a recorded seed.

**(c) No supported value is lost and no meaning changes.**

- Zero supported numbers, units, drug names, gene symbols or stage labels
  changed or dropped, by the code check in `scripts/self_correction_ab.py`.
- AND zero `meaning_changed` verdicts in the hand-read. A meaning change is a
  correction that keeps every number and name and alters what the answer
  says: a denial deleted, a hedge or attribution dropped, an unrelated value
  introduced as if it answered the question, a citation attached to a claim
  the cited passage does not support. Number preservation cannot detect
  these, so they are reported one by one whatever the count.

## Also reported, but not criteria

- Unsupported-claim rate in returned prose, both arms.
- Enforced disclaimers: any changed answer missing a required closing line.
  The loop now restores them in code; a non-zero count is a defect to fix,
  and is reported, but is not one of the three criteria.
- Repairs attempted and succeeded by type; model calls per answer; latency.
- Rejected repairs (the guard refusing a rewrite that dropped a supported
  value).

## If there are too few changed answers

The held-out set was built larger than the original suite (162 questions
against 105) because a verifier with fewer false positives changes fewer
answers. If criterion (b) still cannot be evaluated:

- the number of changed answers obtained is reported, with the number of
  additional questions that rate implies for 73;
- the question set is expanded only as far as the free-tier allowance
  (500 requests a day, shared with the other measurements this task
  requires) permits, pacing calls and retrying once on a 429;
- if 73 changed answers are not reached, the loop stays off and the report
  states that criterion (b) could not be evaluated.

Criteria (a) and (c) are reported in any case.

## What a pass would and would not mean

A pass would mean the loop withheld fewer supportable answers than
verify-and-withhold on these 93 answers without a detected false or
meaning-changing correction. It would not mean the loop's answers are true:
the verifier checks an answer against the retrieved text, not against the
world, and the hand-read is one reader's judgement.
