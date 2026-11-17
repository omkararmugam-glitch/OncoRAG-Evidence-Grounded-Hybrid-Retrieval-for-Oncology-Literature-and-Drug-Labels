---
id: compare-methods
depth: medium
title: "Comparing the four retrieval methods"
summary: "What each method is good at, with one question run through all four."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [compare-methods]
---

## The four methods

- **BM25** is keyword matching. Finds exact terms reliably; misses
  paraphrase entirely.
- **Vector** is meaning-based. Finds paraphrase; can miss an exact term.
- **Hybrid** merges the two ranked lists by position.
- **Hybrid + rerank** adds a slower model that reads question and passage
  together and re-orders the shortlist.

Measured on the hand-written question set, each finding the right document:

- BM25 alone: {{eval.recall_at_5.bm25}}
- Vector alone: {{eval.recall_at_5.vector}}
- Hybrid: {{eval.recall_at_5.hybrid}}
- Hybrid + rerank: {{eval.recall_at_5.hybrid_rerank}}

The intervals overlap in places. Where they do, the honest reading is that
this sample cannot separate those two methods.

## Worked example

*{{example.compare-methods.question}}* under all four methods, showing where
each passage ranked:

{{example.compare-methods.movement}}

A dash means that method did not return the passage at all. Those cells are
the informative ones: they are where the methods genuinely disagree, and they
are the reason for running both.

## Why this page is free to use

It calls no language model. Search is local computation, so you can run it as
often as you like without consuming the generation quota.

## Common confusions

- **"Hybrid is always ahead."** On these questions it scored
  {{eval.recall_at_5.hybrid}} against {{eval.recall_at_5.vector}} for vector
  alone. The intervals overlap, so this does not show a difference. On an
  individual question, keyword search alone sometimes puts the right passage
  first.
- **"A higher score means a better answer."** Scores are comparable only
  within a method. BM25 scores are unbounded; vector scores sit in -1 to 1;
  re-scoring produces logits.
- **"The reranker finds new documents."** It only re-orders the shortlist the
  other two produced. If neither found a passage, re-scoring cannot rescue it.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
