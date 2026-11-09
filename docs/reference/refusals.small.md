---
id: refusals
depth: small
title: "When it declines to answer"
summary: "Two separate checks can stop an answer being written."
audience: "anyone"
last_verified: 2026-11-09
depends_on: []
---

Sometimes the tool says it does not have enough information. This happens in
two separate ways, and the page tells you which.

The first is a score check in the code. If the best passage found is not close
enough to your question, no answer is attempted at all. The second is the
writing step itself, which is told to say so when the passages do not answer
the question.

On a set of questions chosen to be outside the documents, the score check
stopped {{eval.refusal.gate_only}} and the total stopped was
{{eval.refusal.end_to_end}}. Both numbers are always shown, because they
measure different things.

> **What this is not**
>
> Not medical advice. Not a tool for diagnosis or treatment planning. Not a
> substitute for an oncologist, who has your full clinical picture and this
> system does not.
