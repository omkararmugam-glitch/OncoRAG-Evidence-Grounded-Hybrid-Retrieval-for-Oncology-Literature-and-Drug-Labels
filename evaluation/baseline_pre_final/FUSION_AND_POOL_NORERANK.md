# Fusion method, parameters, and reranker pool size

Generated: 2026-09-07T10:45:39.930079+00:00
Scored with **hybrid**, K=5, over 59 answerable questions and 243 chunks.

All three sweeps are retrieval-only - no LLM calls, no API quota used.

## A. RRF `k`

| rrf_k | Recall@5 | Precision@5 | MRR | Hit@5 | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 | 0.966 | 0.820 | 0.983 | 1.000 | 12.1 |
| 30 | 0.975 | 0.820 | 0.983 | 1.000 | 10.4 |
| 60 *(default)* | 0.975 | 0.827 | 0.983 | 1.000 | 10.6 |
| 100 | 0.975 | 0.831 | 0.983 | 1.000 | 9.8 |

**Best: k=100** (Recall 0.975, MRR 0.983).

## B. Convex combination `alpha`

`alpha` is the weight on the DENSE retriever: 1.0 = dense only, 0.0 = BM25 only.

| alpha | Recall@5 | Precision@5 | MRR | Hit@5 | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.0 *(= BM25 only)* | 0.975 | 0.647 | 0.918 | 1.000 | 10.3 |
| 0.3 | 0.975 | 0.766 | 0.963 | 1.000 | 9.9 |
| 0.5 *(default)* | 0.975 | 0.824 | 0.983 | 1.000 | 10.3 |
| 0.7 | 0.983 | 0.864 | 0.992 | 1.000 | 10.0 |
| 1.0 *(= vector only)* | 0.975 | 0.878 | 1.000 | 1.000 | 10.5 |

**Best: alpha=0.7** (Recall 0.983, MRR 0.992).

## C. Reranker candidate pool

**Pool recall** is the fraction of relevant documents present in the fused
candidate pool *before* reranking. It is the ceiling on what reranking can
achieve: a document missing from the pool cannot be recovered by re-scoring.

| Pool size | Pool recall | Recall@5 | Precision@5 | MRR | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 | 1.000 | 0.975 | 0.827 | 0.983 | 10.3 |
| 20 *(default)* | 1.000 | 0.975 | 0.827 | 0.983 | 9.8 |
| 40 | 1.000 | 0.975 | 0.827 | 0.983 | 10.0 |

