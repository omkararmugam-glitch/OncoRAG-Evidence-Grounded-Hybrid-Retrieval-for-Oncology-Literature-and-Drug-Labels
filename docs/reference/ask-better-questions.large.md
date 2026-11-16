---
id: ask-better-questions
depth: large
title: "Query handling and decomposition"
summary: "Routing, the splitting rules, and the per-factor retrieval path."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [ask-better-questions]
---

## Routing

`decompose()` in `src/decomposition.py` decides once, by regex, between two
destinations: a single pass or a decomposed pass. No model decides, so a run
can never be ambiguous about what happened, and `decomposition.method` is
always populated - a single-intent question records `method="single"`.

| Setting | Value |
|---|---|
| `USE_QUERY_DECOMPOSITION` | {{config.USE_QUERY_DECOMPOSITION}} |
| `USE_FACTOR_DECOMPOSITION` | {{config.USE_FACTOR_DECOMPOSITION}} |
| `DECOMPOSITION_MAX_SUB_QUESTIONS` | {{config.DECOMPOSITION_MAX_SUB_QUESTIONS}} |
| `DECOMPOSITION_MIN_CLAUSE_WORDS` | {{config.DECOMPOSITION_MIN_CLAUSE_WORDS}} |
| `FACTOR_MIN_FACTORS` | {{config.FACTOR_MIN_FACTORS}} |

## The decomposed path

Per sub-question it calls the same two functions a single question calls -
`retrieve_hybrid` then `select_by_tier` - once each. Nothing about retrieval,
scoring, fusion, reranking or gating differs; the number of calls is fixed by
the split. Results merge with provenance: `chunk_sources` maps a chunk id to
the sub-question labels that retrieved it, which the trace renders.

## Factors and values

A factor is a clinical dimension; a value is a point on it. Material about
HER2-negative disease is not material about HER2-positive disease. The
grounding prompt requires content about a value that was not asked about to be
separated and labelled in plain clinical language naming the values - never by
naming the instruction.

Residual failures are reported rather than claimed absent: some citations in
multi-factor answers were filed under a heading their content did not
support. Counts and sample sizes are in `evaluation/results/factor_value_ab.json`.

## Worked failure

{{example.ask-better-questions.hybrid_rerank}}

A single common word matches passages about the topic in general, which is
what it asked for.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
