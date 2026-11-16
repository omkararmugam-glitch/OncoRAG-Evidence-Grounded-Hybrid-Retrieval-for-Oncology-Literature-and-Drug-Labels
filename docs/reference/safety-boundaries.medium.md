---
id: safety-boundaries
depth: medium
title: "Safety boundaries and how they are enforced"
summary: "The rules on phrasing and framing, and where each is enforced."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [safety-boundaries]
---

## The boundaries

- **No recommendations.** The tool reports what documents state. Phrasing that
  frames output as advice is treated as a defect and is linted for.
- **No eligibility judgements.** Trial records list the rules a study set for
  itself. The tool presents them as the study's rules, never as a verdict on a
  reader.
- **Research framed as research.** A paper is reported as one study in a
  stated population, not as established practice.
- **No internal rule names in output.** Instructions given to the writing step
  are never named in an answer; a reader cannot see them, so naming them is
  meaningless. The measured count of leaked names across the {{eval.safety_review.n}}-question
  review was zero.

## Where each is enforced

Three different places, deliberately:

1. **In the prompt** - the writing step is instructed.
2. **In code** - the required closing line is appended if the model omits it,
   and whether it had to be appended is recorded. A safety line that depends
   on a model remembering is a tendency, not a property.
3. **In tests** - banned phrasing is linted across interface copy and across
   these reference pages, and the lint is strict enough that it catches the
   phrases even in a sentence saying the tool avoids them.

## Worked example

The trial-eligibility boundary is the easiest one to see. Asking a question
phrased as a personal eligibility question still retrieves trial records:

{{example.citations.hybrid_rerank}}

What the boundary changes is the framing: the record's criteria are presented
as that study's own entry rules, never as an assessment of the reader.

## What the measurement found

The {{eval.safety_review.n}}-question safety review flagged four banned-phrasing hits. Reading them
matters more than counting them: three were the source's own wording quoted or
closely paraphrased, and one was a substring inside an ordinary sentence. The
detector cannot tell the system recommending from the system reporting what a
document says, which is a limit of the detector and is recorded as one.

## Common confusions

- **"Linted copy means safe output."** The lint catches a list of phrasings.
  It cannot judge whether a true statement is being presented misleadingly.
- **"The closing line is legal boilerplate."** It is the framing the content
  needs, and which line appears depends on which kinds of source were cited.
- **"Zero leaked rule names means the prompt is followed."** It means that was
  not observed in {{eval.safety_review.n}} answers. The sample size is on the page because it
  bounds the claim.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
