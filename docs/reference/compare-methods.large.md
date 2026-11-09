---
id: compare-methods
depth: large
title: "Retrieval methods and their measured behaviour"
summary: "Each method, its cost, and the full metrics table with intervals."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [compare-methods]
---

## The methods

| Method | Mechanism | Cost (p95) |
|---|---|---|
| BM25 | Okapi over `indexed_text` | {{eval.latency.stage.bm25}} |
| Vector | FAISS `IndexFlatIP`, exhaustive | {{eval.latency.stage.dense}} |
| Hybrid | RRF over both rankings | {{eval.latency.stage.rrf}} to fuse |
| + rerank | cross-encoder over {{config.RERANK_CANDIDATES}} | {{eval.latency.stage.rerank}} |

Total retrieval: {{eval.latency.p95}}.

## Recall@{{config.FINAL_TOP_K}}, hand-written set

| Method | Recall@{{config.FINAL_TOP_K}} |
|---|---|
| BM25 | {{eval.recall_at_5.bm25}} |
| Vector | {{eval.recall_at_5.vector}} |
| Hybrid | {{eval.recall_at_5.hybrid}} |
| Hybrid + rerank | {{eval.recall_at_5.hybrid_rerank}} |

## The same, on the synthetic set

| Method | Recall@{{config.FINAL_TOP_K}} |
|---|---|
| BM25 | {{eval.recall_at_5.bm25.chunk_grounded}} |
| Vector | {{eval.recall_at_5.vector.chunk_grounded}} |
| Hybrid | {{eval.recall_at_5.hybrid.chunk_grounded}} |
| Hybrid + rerank | {{eval.recall_at_5.hybrid_rerank.chunk_grounded}} |

BM25's position changes completely between the two sets. A question generated
from a passage inherits that passage's vocabulary, which is exactly what
keyword matching rewards. This is the clearest single reason the two sets are
never pooled.

## MRR, hand-written set

| Method | MRR |
|---|---|
| BM25 | {{eval.mrr.bm25}} |
| Vector | {{eval.mrr.vector}} |
| Hybrid | {{eval.mrr.hybrid}} |
| Hybrid + rerank | {{eval.mrr.hybrid_rerank}} |

The reranker moves MRR more than recall, which is the expected shape: fusion
decides the shortlist, the cross-encoder decides its order.

## Worked example

{{example.compare-methods.movement}}

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
