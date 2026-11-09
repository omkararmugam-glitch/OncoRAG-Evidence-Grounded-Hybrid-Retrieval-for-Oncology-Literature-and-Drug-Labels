---
id: evaluation
depth: small
title: "How it was measured"
summary: "What was tested, on how many questions, and how certain the result is."
audience: "anyone"
last_verified: 2026-11-09
depends_on: []
---

The tool was tested by asking questions whose correct document was known, then
checking whether the search found it. On hand-written questions, the full
search found the right document {{eval.recall_at_5.hybrid_rerank}} of the
time.

Every number comes with how many questions it was measured on and a range
showing how much it could move. The ranges here are wide, because the question
sets are small.

One larger set of questions was written by a language model rather than a
person. Those are easier, so that set is always labelled and never mixed with
the hand-written one.

> **What this is not**
>
> Not medical advice. Not a tool for diagnosis or treatment planning. Not a
> substitute for an oncologist, who has your full clinical picture and this
> system does not.
