---
id: ask-better-questions
depth: medium
title: "Asking questions this corpus can answer"
summary: "What helps, what does not, and why, with a worked failure."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [ask-better-questions]
---

## What helps

- **Use the documents' vocabulary.** Generic drug names, staging systems,
  test names. Keyword search rewards exact terms and the corpus is written in
  clinical language.
- **Name the thing you want to know about.** A passage saying "the
  recommended dose is 50 mg twice daily" does not say which drug. The index
  prefixes each passage with its document title and section, which is what
  lets a named query reach it.
- **Be specific about the factor.** "HER2-positive" retrieves different
  material from "HER2". The corpus contains both values and the system keeps
  them apart.

## What does not help

- **One-word questions.** They match too much.
- **Asking what to do.** The tool cannot answer that.
- **Very long compound questions.** They are split by rule, but each part
  still needs enough to search on.

## Worked failure

Searching for the single word *{{example.ask-better-questions.question}}*
returns:

{{example.ask-better-questions.hybrid_rerank}}

These are not wrong - they are passages about cancer in general. They are just
not about anything in particular, which is all the query asked for.

## How splitting works

A question naming several clinical factors is split by a fixed rule and each
part is searched separately, then the results are merged. No model decides
whether to split, so the behaviour is the same every time. The Evidence trace
shows each part, the query actually sent for it, its top score and whether it
was gated out.

## Common confusions

- **"Longer questions give better answers."** Longer questions give more
  terms to match, which can dilute the signal. Splitting helps; it is not
  magic.
- **"The system understands my situation."** It has no information about any
  reader. It matches text.
- **"Rephrasing will eventually work."** If the corpus does not cover the
  topic, no phrasing reaches it. The Corpus page is the way to check.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
