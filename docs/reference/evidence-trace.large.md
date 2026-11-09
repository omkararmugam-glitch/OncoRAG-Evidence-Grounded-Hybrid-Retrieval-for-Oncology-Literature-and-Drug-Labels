---
id: evidence-trace
depth: large
title: "The retrieval trace"
summary: "Every field, how it is assembled, and the additive accessor behind it."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [evidence-trace]
---

## Assembly

The trace is assembled by the API from fields that already existed on
`RetrievedChunk` - `ranks`, `vector_score`, `bm25_score`, `rrf_score`,
`rerank_score`, `rerank_base_score`, `rerank_boost`. The pipeline did not grow
a trace object.

Per-stage timings required one additive change: an optional `stage_timings`
dict sink on `HybridRetriever.retrieve_hybrid`, write-only, last parameter,
defaulting to `None`. The clock is not constructed when the sink is absent, so
a caller that passes nothing pays nothing.

## Score scales

| Field | Scale | Comparable with |
|---|---|---|
| `vector_score` | cosine, -1 to 1 | other vector scores |
| `bm25_score` | unbounded | other BM25 scores, same query only |
| `rrf_score` | small, ~1/{{config.RRF_K}} magnitude | other RRF scores |
| `rerank_score` | cross-encoder logit | the gate thresholds |

`null` means a stage did not run or did not return that chunk. "BM25 never saw
it" and "BM25 ranked it 19th" are different facts and the UI renders them
differently.

## Worked example

{{example.evidence-trace.movement}}

A dash is a chunk that method did not return in its top
{{config.VECTOR_TOP_K}}.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
