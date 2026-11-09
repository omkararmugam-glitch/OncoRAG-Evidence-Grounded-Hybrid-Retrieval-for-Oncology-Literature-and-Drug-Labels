---
id: what-this-is
depth: large
title: "Architecture overview"
summary: "The pipeline, the service around it, and what is measured where."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [what-this-is]
---

## Shape

A hybrid retrieval pipeline with a two-layer refusal design, wrapped in a
FastAPI service and a React dashboard. The pipeline is pure Python over local
indexes; the only network dependency at query time is the language model, and
its absence is a supported mode rather than an error.

```
question
  |
  +-- decompose (regex rule; clause- or factor-based)
  |
  +-- for each sub-question:
  |     +-- dense: embed -> FAISS IndexFlatIP over {{corpus.chunks}} vectors
  |     +-- sparse: BM25 Okapi over the same indexed_text
  |     +-- fuse: Reciprocal Rank Fusion, k={{config.RRF_K}}
  |     +-- rerank: cross-encoder over {{config.RERANK_CANDIDATES}} candidates
  |     +-- gate 1: pool top score >= {{config.POOL_FLOOR}}  (else refuse, no LLM call)
  |     +-- tier select: per-tier threshold {{config.TIER_RELEVANCE_THRESHOLD}}
  |
  +-- build context: numbered blocks, {{config.FINAL_TOP_K}} per pass
  +-- generate: grounded prompt, citations required
  +-- verify: citation check, closing lines enforced in code
```

## Layers and what owns what

| Layer | Owns | Does not touch |
|---|---|---|
| `src/` | chunking, indexing, retrieval, fusion, reranking, gates, prompts | HTTP, the database, the browser |
| `service/` | HTTP, auth, rate limits, caching, telemetry, the corpus projection | anything in the retrieval path |
| `web/` | rendering, never rewriting generated text | — |

`src/` does not import `service/`, which a test enforces by AST. That is what
makes "the pipeline never queries Postgres" structural rather than a
convention.

## Measured characteristics

| Property | Value |
|---|---|
| Corpus | {{corpus.documents}} documents, {{corpus.chunks}} chunks, {{corpus.words}} words |
| Index | {{index.version}}, built {{index.built_at}} |
| Embeddings | {{index.embedding_model}}, {{index.dimension}} dimensions |
| Retrieval p95 | {{eval.latency.p95}} |
| Recall@{{config.FINAL_TOP_K}} | {{eval.recall_at_5.hybrid_rerank}} |
| Gate-only refusal | {{eval.refusal.gate_only}} |
| End-to-end refusal | {{eval.refusal.end_to_end}} |
| Tests | {{tests.fast}} fast, {{tests.integration}} integration |

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
