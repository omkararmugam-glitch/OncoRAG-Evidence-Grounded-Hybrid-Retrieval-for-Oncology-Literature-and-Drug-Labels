---
id: explain-more
depth: medium
title: "Small, Medium and Large"
summary: "What Medium and Large add, how they are chosen and what is checked."
audience: "curious readers"
last_verified: 2026-11-16
depends_on: [how-to-read-an-answer]
---

## What each level does

**Small** is the original text of that part of the answer, exactly as shown.

**Medium** searches again for the topic of that part, using the same search as
the main answer. It shows up to a handful of passages and prefers
patient-facing and general-reference sources.

**Large** searches wider, shows more text, and prefers clinical reference,
research articles and trial records.

Passages the answer already used are not repeated. The original answer is never
replaced; the new material appears below it and is labelled with its depth.

## Nothing is rewritten

Every number, unit, drug name, gene symbol and stage in a passage is shown
exactly as stored. If a passage is about a different version of something the
question named (for example a different receptor status), it is not shown as
support. It is listed in a separate note so that nothing is hidden.

## The optional summary

The summary toggle makes one extra call to the writing model. The model sees
only the passages on screen. The result goes through the same checks as a main
answer: numbers, names, scope, quotations, citations and wording. If it fails,
it is tried once more. If it fails again, no summary is shown and the page says
that it could not be verified. Sentences are never edited quietly.

There is a limit on how many summaries one session can ask for, so the shared
quota is not used up. Without a model, or with the limit reached, the passages
still appear.

## Terms

A marked term opens a side panel with the same three levels. Small is the
definition. A term has a definition only if a document in the corpus defines
it; the panel names that document. Of the {{glossary.terms}} terms listed,
{{glossary.defined}} have a definition and {{glossary.undefined}} show
"no definition available".

## Worked example

An answer about a drug label has a section headed "Clinical reference". Choose
Medium under it. The page keeps the original paragraph, then adds a block
labelled "Medium" with a few more passages on the same topic: where each came
from, its link and its licence. Choose Large and a block labelled "Large"
appears with longer, more technical passages. Switch the summary on and, if it
passes its checks, a short plain-language paragraph appears above the
passages, with the same bracketed numbers.

## Common confusions

- **"Medium is a simpler rewrite."** It is more source text, not a rewrite.
  Only the optional summary is written in new words, and only after checking.
- **"No summary means an error."** It means the check did not pass, the limit
  was reached, or no model was available. The passages are still the answer to
  "what do the documents say".
- **"A term with no definition is missing from the tool."** It means no
  document in the corpus defines it, so none is shown rather than guessed.

> **What this is not**
>
> Not medical advice. Not a tool for diagnosis or treatment planning. Not a
> substitute for an oncologist, who has your full clinical picture and this
> system does not.
