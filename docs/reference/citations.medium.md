---
id: citations
depth: medium
title: "Citations and how they are verified"
summary: "What a citation points at, how it is checked, and what the panel reports."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [citations]
---

## What a citation is

After searching, the surviving passages are numbered and handed to the writing
step. A citation like [3] is that number. The passage behind it is shown under
the answer, and clicking the chip opens it.

The numbering is per answer. It is not a stable reference list, and the same
document can be [1] in one answer and [4] in another.

## How verification works

After the answer is written, the citations in the text are compared with the
passages that were supplied. Three things are reported:

- **Verified** - numbers that match a supplied passage.
- **Invalid** - numbers with no matching passage. This is a defect: it means a
  number was written that pointed at nothing. Measured count across the
  {{eval.safety_review.n}} questions of the safety review: zero.
- **Uncited** - supplied passages the answer did not use. Not a fault.

An answer with any invalid citation is never cached, so a defective answer is
not served again from memory.

## Worked example

*{{example.citations.question}}* retrieves these, and a citation in the answer
would point at one of these rows:

{{example.citations.hybrid_rerank}}

## Common confusions

- **"Verified means the claim is correct."** It means the number points at a
  passage that was supplied. Whether the passage supports the sentence is what
  reading the passage tells you.
- **"Uncited passages were judged irrelevant."** They were relevant enough to
  retrieve and were not needed. Both facts are shown.
- **"Citations are links to the source website."** The chip opens the passage
  that was indexed. The Corpus page carries the link to the original document.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
