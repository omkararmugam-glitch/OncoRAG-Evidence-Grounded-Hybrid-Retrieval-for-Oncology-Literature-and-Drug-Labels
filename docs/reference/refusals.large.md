---
id: refusals
depth: large
title: "Refusal paths"
summary: "Both layers, their measured rates, and how the API reports them."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [refusals]
---

## Layer 1: the relevance gate

A float comparison on cross-encoder logits, in code, before any model call.
See [the gates topic](/reference/gates) for both gates in full.

Refusal text is written by `_gate_refusal_text`, which includes the score, the
threshold and the nearest material found - so a refusal is diagnosable rather
than opaque.

## Layer 2: the grounding instruction

The system prompt requires the model to emit
`INSUFFICIENT_CONTEXT_MESSAGE` when the supplied blocks do not support an
answer. Detected by testing the generated text for that exact string.

## Measured, separately

| Layer | Unanswerable set |
|---|---|
| Gate only | {{eval.refusal.gate_only}} |
| End to end | {{eval.refusal.end_to_end}} |

The gap is the point. The gate catches a third of them; the prompt catches the
rest. This drove a configuration decision: a strictly better `POOL_FLOOR` was
identified by sweep and deliberately not adopted, because raising it would
have prevented about three model calls rather than one wrong answer. Recorded
in `evaluation/results/relevance_gate_history.md`.

## API surface

`refusal.by` is `gate`, `llm` or `none`; `refusal.refused` is the boolean a UI
needs; `refusal.gate_score` and `refusal.pool_floor` are the numbers behind a
gate decision. These are additive read-only properties on `RAGAnswer` - the
information was always there, spread across `error` and a substring test, and
a consumer should not have to re-derive a distinction this load-bearing.

## Cache interaction

Neither kind of refusal is cached. A refusal is a statement about the corpus,
and caching one lets it outlive the corpus change that fixed it.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
