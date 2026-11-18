<!-- superseded-banner -->
> **SUPERSEDED.** Measured on the 28-document medical corpus, long before the current index (81,329 chunks; measured at 516 chunks or fewer). Kept as measured; it is not a statement about v1.0. Current numbers: [`FINAL_REPORT.md`](FINAL_REPORT.md).

# ClinicalRAG - Experiment Results

Generated: 2026-09-07T09:51:11.892777+00:00

- Documents: 18
- Questions: 51 (44 answerable, 7 unanswerable)
- Embedding model: `sentence-transformers/all-MiniLM-L6-v2`
- Cross-encoder: `cross-encoder/ms-marco-MiniLM-L-6-v2`
- RRF k: 60

All retrieval metrics are computed over the **answerable** questions only.
Unanswerable questions have no relevant documents, so recall, precision and
MRR are undefined for them; they are analysed separately.

## Experiment A - Retrieval method

Default configuration, 156 chunks, K=5.

| Method | Recall@5 | Precision@5 | MRR | Hit Rate@5 | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25-only | 0.977 | 0.609 | 0.890 | 1.000 | 0.2 |
| Vector-only | 0.977 | 0.873 | 1.000 | 1.000 | 10.9 |
| Hybrid (RRF) | 0.977 | 0.818 | 0.989 | 1.000 | 9.5 |
| Hybrid + Rerank | 0.989 | 0.809 | 0.966 | 1.000 | 562.0 |

### Unanswerable questions - score separation

| Group | n | Mean top-1 rerank score | Boundary |
| --- | ---: | ---: | ---: |
| Answerable | 44 | +3.626 | min -3.579 |
| Unanswerable | 7 | -4.333 | max +0.681 |

Cleanly separable by a score threshold: **no - the ranges overlap**

## Experiment B - Chunk size and overlap

Each configuration rebuilds the index, because chunk boundaries change what
gets embedded.

| Config | Size | Overlap | Chunks | Recall@5 | Precision@5 | MRR | Hit@5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `small-128-20` | 128 | 20 | 204 | 0.977 | 0.827 | 0.977 | 1.000 |
| `default-220-40` | 220 | 40 | 156 | 0.989 | 0.809 | 0.966 | 1.000 |
| `no-overlap-220-0` | 220 | 0 | 155 | 0.989 | 0.818 | 0.977 | 1.000 |
| `large-320-64` | 320 | 64 | 142 | 0.989 | 0.795 | 0.977 | 1.000 |

(Metrics shown for **Hybrid + Rerank**.)

## Experiment C - Candidate counts and top-K

Default chunking throughout; only retrieval parameters vary. Metrics are
computed at each configuration's own `final_top_k`, since that is how many
chunks actually reach the prompt.

| Config | vector_top_k | rerank_candidates | final_top_k | Recall@K | Precision@K | MRR | Hit@K | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `narrow-10-8-3` | 10 | 8 | 3 | 0.989 | 0.894 | 0.966 | 1.000 | 184.9 |
| `default-20-18-5` | 20 | 18 | 5 | 0.989 | 0.809 | 0.966 | 1.000 | 522.7 |
| `wide-40-30-5` | 40 | 30 | 5 | 0.989 | 0.791 | 0.966 | 1.000 | 1055.0 |
| `wide-context-40-30-8` | 40 | 30 | 8 | 0.989 | 0.690 | 0.966 | 1.000 | 1033.6 |

Note: Precision@K falls mechanically as K grows, because the denominator
grows while the number of relevant chunks does not. Compare Recall and MRR
across K, not Precision.
