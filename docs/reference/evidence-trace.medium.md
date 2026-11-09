---
id: evidence-trace
depth: medium
title: "Reading the evidence trace"
summary: "Each column, what it means, and what a blank tells you."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [evidence-trace]
---

## The columns

- **Dense rank** - position in the meaning-based search, or blank if it did
  not return this passage.
- **BM25 rank** - position in keyword search, or blank.
- **Vector score** - cosine similarity, -1 to 1, higher is closer.
- **BM25 score** - unbounded keyword score, comparable only with other BM25
  scores for the same query.
- **RRF** - the fused score, built from the two ranks rather than the two
  scores.
- **Rerank** - the cross-encoder's score. This is the number both relevance
  gates are compared against.
- **In prompt** - whether the passage reached the writing step, and its
  bracketed number if so.

A blank rank is not a zero. It means that retriever did not return the passage
in its top {{config.VECTOR_TOP_K}}, which is a different statement from
"ranked it last".

## Worked example

*{{example.evidence-trace.question}}*, showing where each passage ranked under
each method:

{{example.evidence-trace.movement}}

## What the page also shows

The gate's decision and the score behind it; which tiers were dropped and the
score that dropped them; and for a split question, each part's own search with
its own gate outcome. Per-stage timings are at the bottom.

## Common confusions

- **"Everything retrieved was used."** Only the rows marked with a bracketed
  number reached the writing step.
- **"A high RRF score means a strong match."** RRF values are small and close
  together by construction; they encode agreement between retrievers, not
  confidence.
- **"The trace shows why the answer says what it says."** It shows what the
  answer could draw on. Reading the cited passage is what shows the rest.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
