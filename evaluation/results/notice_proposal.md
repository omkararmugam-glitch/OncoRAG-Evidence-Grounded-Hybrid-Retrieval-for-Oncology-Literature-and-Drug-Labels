# Closing notices: what changed, and a proposal that is NOT enabled

## What the display now does (in force)

The text the model wrote and the pipeline enforced (`answer_markdown`) is **unchanged**. The console shows a separate
`answer_display_markdown` in which each closing notice is moved, never edited, to where it is needed:

- the **treatment** notice follows the Clinical Reference section, or the Patient Information section only when the
  cited patient material comes from a section about treatment (its own section heading names treatment, therapy,
  dosage, surgery, chemotherapy or radiation);
- the **trial-records** notice follows the Registered Clinical Trials section; the **research** notice follows the
  research-literature section; the **legal** notice follows the legal sections;
- a notice with no section of its own goes **before `## Sources`**, never after it;
- a notice whose kind of content is **not cited** is not shown, and the response records that it was omitted and why
  (`notices[].placement == "omitted"`).

Measured on the 51 shown answers of the stored v1.0 battery (refusals excluded):

| Notice | End of its section | Before Sources | Omitted |
|---|---:|---:|---:|
| Treatment | 20 | 11 | **1** |
| Trial records | 12 | 9 | 0 |
| Research | 11 | 8 | 0 |

The one omission is `b-mf-02`, whose cited content was general-reference and patient-background material with no
treatment section. Before this change it ended with "This describes documented treatment approaches, not a
recommendation..." although the answer described none.

## What is missing: an answer with no notice at all

For such an answer the console now shows no closing notice. The persistent banner ("Educational and research tool. Not
medical advice") is still on every page, but the answer itself ends bare. **A non-treatment line is proposed below. It
is not enabled and nothing in the code uses it.**

### Proposed line (needs approval)

> This summarises what the cited documents state. It is general information, not a diagnosis, and not advice for any
> individual.

Why this wording: it makes no claim about treatment (the thing the existing line wrongly implied); it says what the text
is (a summary of cited documents); it names the two things a reader might otherwise take it for. It contains none of the
banned advice phrasings and passes the project's phrasing lint.

### How it would be enabled, if you approve

1. Add the line to `src/llm_provider.py` beside the existing notices, and to `src/answer_display.NOTICES` with
   `tiers=("wikipedia_general", "patient_facing")`.
2. Show it only when no other notice is attached to any section (so it never doubles up).
3. It would be a DISPLAY addition first (no prompt change, no change to `_ensure_disclaimers`); making it a required
   line the pipeline enforces would be a prompt and test change, and needs its own decision.

### Alternatives considered

- **Show the treatment notice whenever any patient or clinical tier is cited** (the behaviour before this change): safe,
  and wrong about the content for 1 of 51 answers.
- **Show nothing extra** (current state): defensible given the page-level banner, and the least change.
