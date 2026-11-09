---
id: refusals
depth: medium
title: "Refusals: two layers, measured separately"
summary: "What each layer checks, how often each fires, and what to do next."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [refusals]
---

## Two layers, never one number

**Layer 1, the relevance gate.** A plain numeric comparison in the code: the
best re-scored passage must clear {{config.POOL_FLOOR}}. If it does not, no
language model is called at all and the refusal text is written by code,
including the score and the threshold so you can see why.

**Layer 2, the grounding instruction.** The writing step is told to say it
cannot answer when the supplied passages do not support one. A question can
pass layer 1 and be refused here.

These are always reported as two numbers. On the unanswerable question set,
layer 1 caught {{eval.refusal.gate_only}} and the total refused was
{{eval.refusal.end_to_end}} - so most of the work was done by layer 2.
Collapsing the two into one figure would hide that, and earlier write-ups of
this project were corrected for doing exactly that.

## What the gate costs

At its current setting the gate blocks {{eval.gate.false_block_rate}} and
catches {{eval.gate.gate_only_refusal_rate}}. Those two numbers are the trade:
a higher floor refuses more unanswerable questions and risks refusing
answerable ones.

## Worked example

*{{example.refusals.question}}* names a drug and a species that are not in the
corpus. Search still returns its nearest matches:

{{example.refusals.hybrid_rerank}}

Those scores are what the gate compares against {{config.POOL_FLOOR}}.
Something always comes back from a search; the gate's job is deciding whether
it is close enough to be worth writing from.

## What to do with a refusal

Try the vocabulary the documents use - a drug's generic name, the name of a
staging system, the name of a test. Check the Corpus page for whether the
topic is covered at all. If it is not, no rephrasing will help, and that is
the honest outcome.

## Common confusions

- **"A refusal means a bug."** It is a designed outcome, and the layer that
  fired is reported.
- **"The gate decides whether the answer is true."** It decides whether the
  retrieved passages are close enough to attempt an answer. Nothing checks
  truth.
- **"Refusals and errors are the same."** They are not. A refusal is an
  answer; an error is a failure, and the two are reported differently.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
