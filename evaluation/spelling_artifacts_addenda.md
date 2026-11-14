## Addendum: superscript spacing in drug labels ("mg/m 2") — PROPOSAL, NOT APPLIED

Hand-written, 2026-11-14. Appended to this report by `scripts/artifact_scan.py`
so it survives regeneration. Found while labelling verifier false positives,
not by the scanner: "2" is in the source vocabulary, so the scanner has no
reason to flag it.

**What the chunks say.** In the drug-label tier a unit written with a
superscript appears with a space before the digit, and often glued to the
next word:

| Form in the cleaned text | Occurrences | Files |
|---|---:|---:|
| a unit followed by `/m 2` (for example `45 mg/m 2/day`) | 950 | 92 |
| of those, the `2` glued to the next word (`100 mg/m 2orally`) | 357 | |

946 of the 950 are in `clinical_reference` (DailyMed labels) and 4 in
`clinical_trials`. Counted over `data/documents/**/*.md` with the patterns
`(mg|mcg|g|IU|units?|mL)/m 2` and `/m 2[a-z]`.

**Where it comes from.** The raw SPL XML for the daunorubicin label
(`label_daunorubicin_daunorubicin_hydrochloride_injection_f4312095`) reads:

```
45 mg/m 
  <sup>2</sup>/day IV on day
```

The whitespace before `<sup>` is in the source file, as line-wrapping inside
the element. A browser renders `<sup>2</sup>` raised and collapses that
whitespace visually into "mg/m²"; the cleaner keeps the whitespace and drops
the tag, giving "mg/m 2". Where the source has no whitespace AFTER the tag
(`</sup>orally`), the digit fuses with the next word. So this is an
extraction defect, not a fault in the label: the label's meaning is "m²" and
the stored text no longer says so unambiguously.

**What it costs.** Nothing was lost: every digit and unit is still present.
But "100 mg/m 2orally" is not a token any query matches, and a reader of a
cited chunk sees "m 2".

**Not the cause of the withheld daunorubicin answer.** I first attributed
that false positive to this spacing. That was wrong. The verifier's matcher
already tolerates the space; the answer was withheld because the dose is
written "45 mg/m2/day" and "/day" was not a unit the verifier knew. That is
fixed in the verifier (per-day rate units). The spacing is a separate defect
in the stored text.

**Proposed cleaner change (for review; NOT applied).** In
`src/dailymed_cleaner.py`, where inline elements are flattened: for a
`<sup>` or `<sub>` whose entire text is digits, `+` or `-`:

1. if the text collected so far ends in whitespace that follows a letter or
   digit, remove that whitespace before appending the element's text; and
2. if the element's tail begins with a letter, insert one space before it.

That turns `mg/m \n<sup>2</sup>orally` into `mg/m2 orally`.

**Why this needs a decision rather than a patch.** It changes stored text in
two ways the project's first invariant forbids without documentation: it
removes whitespace the source file contains, and step 2 inserts a space the
source file does not contain. Both are arguably "markup removal done
correctly", since the raised digit was the visual separator, but that is a
judgement about what the source means. It would also need the fidelity
audit re-run, the affected labels re-chunked and the index rebuilt
(92 documents), and the regression set re-run afterwards.

A narrower alternative is step 1 alone, which removes only whitespace and
leaves "mg/m2orally" glued; it never adds a character.

**Not an extraction defect: "1 hourbefore".** The sorafenib label
(`label_sorafenib_sorafenib_tablet_film_coated_faa9d847`) reads
"400 mg orallytwice daily without food (at least 1 hourbefore or 2 hours
after a meal) until the patient is no longer clinically benfiting". All
three typos are in the manufacturer's raw file, byte for byte. The chunk is
faithful and nothing should be changed; the verifier is not taught to
forgive it either, so a correct answer quoting "1 hour before" is still
flagged against this one label.
