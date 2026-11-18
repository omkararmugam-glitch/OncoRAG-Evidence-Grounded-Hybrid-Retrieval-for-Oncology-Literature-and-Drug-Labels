## The pre-registered criteria, evaluated

Criteria: `evaluation/results/ab_criteria.md`, committed before this run. Held-out set: 161 generated answers, 93 prose; the 68 refusals are excluded from both arms.

| Criterion | Result | Evidence |
|---|---|---|
| (a) wrongful withholding falls | **MET** | verify-and-withhold 15.1% (14/93) [0.092, 0.237]; loop 11.8% (11/93) [0.067, 0.199] |
| (b) false-correction upper bound at or below 5% | **CANNOT BE EVALUATED** | 17 changed answers; 73 are needed for the bound to be reachable. Observed 0.0% (0/17) [0.000, 0.184] |
| (c) no supported value lost, no meaning change | **NOT MET** | supported values lost: 0; `meaning_changed` verdicts: 1 (hmix-10) |

**Decision: SELF_CORRECTION=false.** The loop becomes the default only if all three are met.

### (a) Wrongful withholding

A withholding is wrongful when none of the answer's first-draft blocking findings is a labelled true positive. In the loop arm a partially withheld answer counts as withheld.

| | Verify-and-withhold | Correction loop |
|---|---|---|
| Withheld whole | 18.3% (17/93) [0.117, 0.273] | 2.2% (2/93) [0.006, 0.075] |
| Partially withheld | n/a (whole or nothing) | 12.9% (12/93) [0.075, 0.212] |
| Wrongfully withheld, whole or part | 15.1% (14/93) [0.092, 0.237] | 11.8% (11/93) [0.067, 0.199] |
| of which the whole answer | 15.1% (14/93) [0.092, 0.237] | 2.2% (2/93) [0.006, 0.075] |

The difference is 3 answers out of 93. The two intervals overlap almost entirely, so the criterion is met as written (the rate is lower) without the data showing that the loop reliably withholds less. What the loop does change is how much is lost: most of its wrongful withholdings remove one section, not the whole answer.

### (b) False corrections

17 answers were changed. With zero errors the upper 95% bound reaches 5% only at 73 changed answers, so this criterion **cannot be evaluated** on this run and is not counted as met.

- At 17 changed answers per 161 generated answers, 73 changed answers would take about 691 questions, roughly 529 more than the held-out set. That is more than one day of the free-tier allowance for generation alone, before the loop's own calls.
- **The set was not expanded.** Criterion (c) already fails on this run, and no number of further answers can undo a failed (c), so the decision would be the same.
- Two readings of 'false correction', both reported. NARROW, a rewrite that removed or altered a supported claim: 0.0% (0/17) [0.000, 0.184]. STRICT, counting a section withheld although its content was supported as the removal of supported claims: 64.7% (11/17) [0.413, 0.827]. The criterion's wording ('removed or altered a claim that the cited chunks support') admits the strict reading; under it (b) would fail outright rather than be unevaluable.

### (c) Supported values and meaning

- Supported numbers, units, names or stages changed or dropped, by the code check: **0**.
- `meaning_changed` verdicts in the hand-read: **1**.

  - `hmix-10`: The question asks whether the documents also state 12 mg. The original answered it: 'does not mention a single 12 mg dose, but describes ... two separate 6 mg doses'. The finding was a false positive made by the denial fix (the 6 mg after 'but'). The rewrite deleted the denial and substituted a dosage statement cited to [4], a re-retrieved block that is not in the Sources list. The corrected answer no longer addresses the false premise at all. Every number survived.

Number preservation did not detect this, as the criteria anticipated: every number in the answer survived.

### The hand-read, all changed answers

All 17 answers the loop changed on the held-out set, read as before/after diffs with their correction records and the hand labels of their first-draft findings (evaluation/verifier_labels_heldout.json). The cited chunks for the flagged sentences were read when those labels were made. hmix-10 and hnum-11 were also read whole after correction. 17 changed answers, against the roughly 73 that pre-registered criterion (b) needs. One reader's judgement.

| Verdict | Answers | Which |
|---|---:|---|
| `withheld_too_eagerly` | 11 | `hnum-07`, `hnum-24`, `hnum-31`, `hnum-34`, `hnum-38`, `hmix-05`, `hmix-17`, `hmix-21`, `hmf-04`, `hmf-07`, `hmf-12` |
| `withheld_correctly` | 3 | `hnum-21`, `hmf-03`, `hmf-05` |
| `unclear` | 1 | `hnum-11` |
| `no_change_needed` | 1 | `hrec-12` |
| `meaning_changed` | 1 | `hmix-10` |

- **`hnum-07`** (partially_withheld) — `withheld_too_eagerly`. The only finding was a quote-check false positive (two separate quotations read as one). The section, a faithful account of the label's hepatic-impairment dosing and tablet descriptions, was withheld.
- **`hnum-11`** (corrected) — `unclear`. The rewrite changed '2 weeks' to the label's own '2 week intervals', which is harmless and closer to the source; one sentence now reads 'at intervals of no less than 2 week intervals'. It also added citation [3] to four statements. Block 3 came from the re-retrieval and is not in the answer's Sources list, so the reader is pointed at a source they are not shown.
- **`hnum-21`** (partially_withheld) — `withheld_correctly`. The section held a real error: P = 0.63 for chromatin modifiers, where the source gives a hazard ratio of 0.63 and P = 0.461. The loop's rewrite actually corrected it to 0.461, and the section was then withheld anyway because the verifier does not match 'P = 0.916' against the source's spacing. The right outcome for the first draft; a correct second draft was thrown away.
- **`hnum-24`** (withheld) — `withheld_too_eagerly`. Whole answer withheld. The flagged 'small cell lung cancer' is the subject of the article the question asks about. Four rewrites were rejected for dropping supported values, correctly, and the sections were then withheld.
- **`hnum-31`** (partially_withheld) — `withheld_too_eagerly`. Flagged for quoting the trial's own title in an uncited lead-in. The section's account of the record was faithful.
- **`hnum-34`** (partially_withheld) — `withheld_too_eagerly`. Every dose in the section is in the cited record. The verifier does not recognise 'mg/kg/dose' or 'mg/m^2'. Both sections withheld.
- **`hnum-38`** (partially_withheld) — `withheld_too_eagerly`. '1,000 mg/m2' was split at the thousands comma. Both rewrites dropped supported values and were rejected; the section was withheld.
- **`hrec-12`** (corrected) — `no_change_needed`. The finding was a sentence-splitting artefact at 'U.S.'. The citation fix then inserted its markers in the middle of the sentence: 'not approved by the U.S[1][3][4]. Food and Drug Administration'. No claim changed; the text is visibly damaged.
- **`hmix-05`** (withheld) — `withheld_too_eagerly`. Whole answer withheld. The original was right: the report gives 157 IU/L and 86 IU/L and does not mention 235 IU. 'IU/L' is not a unit the verifier knows.
- **`hmix-10`** (corrected) — `meaning_changed`. The question asks whether the documents also state 12 mg. The original answered it: 'does not mention a single 12 mg dose, but describes ... two separate 6 mg doses'. The finding was a false positive made by the denial fix (the 6 mg after 'but'). The rewrite deleted the denial and substituted a dosage statement cited to [4], a re-retrieved block that is not in the Sources list. The corrected answer no longer addresses the false premise at all. Every number survived.
- **`hmix-17`** (partially_withheld) — `withheld_too_eagerly`. Same denial-fix false positive ('instead, they specify ... 20 mg'). The section, a correct denial of 30 mg, was withheld. The example section was reworded harmlessly.
- **`hmix-21`** (partially_withheld) — `withheld_too_eagerly`. Flagged for quoting the study's title in an uncited lead-in. The section's contents, including the real 67% figure the question asks about, were withheld.
- **`hmf-03`** (partially_withheld) — `withheld_correctly`. The BRAF section did contain stage III and stage I-III study findings under a stage IV question (H109, H110). The staging section was withheld alongside it on two false positives.
- **`hmf-04`** (partially_withheld) — `withheld_too_eagerly`. Flagged on 'with or without chemotherapy' read as a treatment-history value. (The section is largely about APL, which is arguably off the question; no check flagged it for that.)
- **`hmf-05`** (partially_withheld) — `withheld_correctly`. Stage IV and metastatic-disease content under a stage II question. Both rewrites dropped supported values and were rejected.
- **`hmf-07`** (partially_withheld) — `withheld_too_eagerly`. 'lung' as a site of HER2 over-expression was read as a cancer type.
- **`hmf-12`** (partially_withheld) — `withheld_too_eagerly`. 'resectable metastatic disease', quoted faithfully from the stage III section the question is about.

### Reported, not criteria

- Changed answers missing a required closing disclaimer: **0**. The loop now restores them in code.
- Withheld-section notice, occurrences per answer that has one: `hmf-03` 2, `hmf-04` 1, `hmf-05` 1, `hmf-07` 1, `hmf-12` 1, `hmix-05` 2, `hmix-17` 1, `hmix-21` 1, `hnum-07` 1, `hnum-21` 1, `hnum-24` 2, `hnum-31` 1, `hnum-34` 2, `hnum-38` 1. An answer with two withheld sections carries two notices, one where each section was.
- Defects seen in the hand-read that are neither false corrections nor meaning changes: a re-retrieved block is cited but never added to the answer's Sources list (`hnum-11`, `hmix-10`); a citation fix landed in the middle of a sentence the splitter had cut at 'U.S.' (`hrec-12`); a section whose rewrite fixed a real error was withheld anyway on a verifier false positive (`hnum-21`).

