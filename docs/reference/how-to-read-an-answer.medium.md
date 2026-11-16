---
id: how-to-read-an-answer
depth: medium
title: "Reading an answer properly"
summary: "Headings, citation chips, the citation check panel and the closing lines."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [how-to-read-an-answer]
---

## Work through it in this order

**Start with the headings.** They tell you what kind of source each part rests
on. An answer with one heading drew on one kind of source; an answer with four
drew on four, and the parts are kept separate on purpose.

**Then check the citation panel.** It lists the numbers the answer used, the
numbers that matched no passage, and the passages that went unused. A number
with no matching passage is a defect and is reported as one. Across the
{{eval.safety_review.n}} questions of the safety review, that count was zero.

**Then read a passage or two.** Click a citation chip to open the exact text
behind the claim. This is the step that makes the answer checkable, and it is
the one most worth doing.

**Finally, note the closing line.** It is fixed text, chosen by which kinds of
source the answer cited. The panel also says whether the model included it or
the code had to add it - which is a measurement of whether the instruction
alone is enough.

## Worked example

Asking *{{example.citations.question}}* retrieves these passages with the full
pipeline:

{{example.citations.hybrid_rerank}}

An answer written from those would carry a clinical-reference heading, and its
citations would point at these rows.

## Common confusions

- **"Unused passages mean something went wrong."** No. Search supplies
  several; the writing step uses what answers the question.
- **"The bracketed number is a reference list number."** It is a position in
  the list of passages for *this answer only*. It is not stable across
  questions.
- **"A missing heading means the tool ignored that source."** It means no
  passage from that kind of source scored above
  {{config.TIER_RELEVANCE_THRESHOLD}}, so it earned no heading. The Evidence
  trace shows the score that dropped it.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
