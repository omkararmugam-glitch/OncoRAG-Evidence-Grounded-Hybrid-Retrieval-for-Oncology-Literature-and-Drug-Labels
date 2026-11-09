---
id: fusion-rrf
depth: large
title: "Reciprocal Rank Fusion"
summary: "The formula, the constant, and why ranks rather than scores."
audience: "engineers"
last_verified: 2026-11-09
depends_on: []
---

## The formula

For a chunk `d` appearing at rank `r_i(d)` in retriever `i`'s ranked list:

```
RRF(d) = sum over i of  1 / (k + r_i(d))
```

with `k` = `RRF_K` = {{config.RRF_K}}. A chunk absent from a retriever's list
contributes nothing from that retriever.

## Why ranks and not scores

Cosine similarity lives in -1 to 1. BM25 is unbounded and its scale depends on
the query's term statistics. Any score-level combination needs a
normalisation, every normalisation is a modelling choice with no principled
answer here, and it would need re-deriving whenever either retriever changed.
Ranks are comparable by construction.

## What `k` does

It damps the influence of the top of each list. With `k` = {{config.RRF_K}},
the difference between rank 1 and rank 2 is `1/61 - 1/62`, about 0.00026,
while the difference between appearing at rank 20 and not appearing at all is
`1/80`, about 0.0125 - roughly fifty times larger. So AGREEMENT between
retrievers dominates either retriever's confidence, which is the property
worth having when the two disagree about what is relevant.

## Settings

| Setting | Value |
|---|---|
| `FUSION_METHOD` | `{{config.FUSION_METHOD}}` |
| `RRF_K` | {{config.RRF_K}} |
| `CONVEX_ALPHA` | {{config.CONVEX_ALPHA}} |
| `VECTOR_TOP_K` | {{config.VECTOR_TOP_K}} |
| `BM25_TOP_K` | {{config.BM25_TOP_K}} |
| `RERANK_CANDIDATES` | {{config.RERANK_CANDIDATES}} |

Alternatives - convex score combination, different `k`, different pool sizes -
were swept and recorded in
`evaluation/results/fusion_and_pool_experiments.json`.

## Measured effect

| Method | Recall@{{config.FINAL_TOP_K}} | MRR |
|---|---|---|
| BM25 | {{eval.recall_at_5.bm25}} | {{eval.mrr.bm25}} |
| Vector | {{eval.recall_at_5.vector}} | {{eval.mrr.vector}} |
| Hybrid (RRF) | {{eval.recall_at_5.hybrid}} | {{eval.mrr.hybrid}} |

Fusion improves recall over either input. The reranker then improves MRR more
than recall, which is the division of labour the design intends.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
