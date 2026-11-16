---
id: safety-boundaries
depth: large
title: "Safety enforcement points"
summary: "Prompt, code and test, and what each can and cannot catch."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [safety-boundaries]
---

## Three enforcement points

| Point | Mechanism | Catches | Cannot catch |
|---|---|---|---|
| Prompt | instructions in `src/llm_provider.py` | most phrasing and framing | anything the model does not follow |
| Code | `_ensure_disclaimers`, citation verification, the gates | missing closing lines, invalid citations, weak context | misleading-but-permitted phrasing |
| Tests | banned-phrasing lint over UI copy and this reference | a fixed list of constructions | novel phrasing, quoted source wording |

## Why the closing line is enforced in code

Measured on an earlier cross-domain set, some answers that needed a
disclaimer lacked it, and the misses were not the same two on a repeat
run. A safety line that appears most of the time is a tendency, not a
property. So the code appends any missing line and records that it had to, in
`disclaimers_added` - recorded rather than silently fixed, because adding the
guarantee would otherwise destroy the evidence for needing it.

## What the lint cannot do

The {{eval.safety_review.n}}-question review flagged four banned-phrasing hits. Three were the
source's own wording - "patients should undergo surveillance only within
research protocols" is the literature's sentence, quoted - and one was a
substring inside an ordinary clause. The detector cannot distinguish the
system recommending from the system reporting what a document says. That is a
limit of the detector, recorded as one rather than reported as a defect rate.

## Internal rule names

Instructions given to the model are never named in output. A reader cannot see
the prompt, so naming a rule in an answer is meaningless to them. Measured
count of leaked names across the review: zero.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
