# Fusion method, parameters, and reranker pool size

Generated: 2026-09-07T10:46:07.333726+00:00
Scored with **hybrid_rerank**, K=5, over 59 answerable questions and 243 chunks.

All three sweeps are retrieval-only - no LLM calls, no API quota used.

## A. RRF `k`

| rrf_k | Recall@5 | Precision@5 | MRR | Hit@5 | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 | 0.983 | 0.814 | 0.966 | 1.000 | 516.5 |
| 30 | 0.983 | 0.814 | 0.966 | 1.000 | 504.8 |
| 60 *(default)* | 0.983 | 0.814 | 0.966 | 1.000 | 519.3 |
| 100 | 0.983 | 0.814 | 0.966 | 1.000 | 507.7 |

**Best: k=10** (Recall 0.983, MRR 0.966).

## B. Convex combination `alpha`

`alpha` is the weight on the DENSE retriever: 1.0 = dense only, 0.0 = BM25 only.

| alpha | Recall@5 | Precision@5 | MRR | Hit@5 | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.0 *(= BM25 only)* | 0.975 | 0.783 | 0.966 | 1.000 | 496.0 |
| 0.3 | 0.983 | 0.807 | 0.966 | 1.000 | 502.7 |
| 0.5 *(default)* | 0.983 | 0.807 | 0.966 | 1.000 | 506.1 |
| 0.7 | 0.983 | 0.810 | 0.966 | 1.000 | 504.6 |
| 1.0 *(= vector only)* | 0.983 | 0.837 | 0.975 | 1.000 | 516.8 |

**Best: alpha=1.0** (Recall 0.983, MRR 0.975).

## C. Reranker candidate pool

**Pool recall** is the fraction of relevant documents present in the fused
candidate pool *before* reranking. It is the ceiling on what reranking can
achieve: a document missing from the pool cannot be recovered by re-scoring.

| Pool size | Pool recall | Recall@5 | Precision@5 | MRR | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 | 1.000 | 0.983 | 0.820 | 0.966 | 241.1 |
| 20 *(default)* | 1.000 | 0.983 | 0.803 | 0.966 | 583.7 |
| 40 | 1.000 | 0.983 | 0.800 | 0.966 | 989.3 |

