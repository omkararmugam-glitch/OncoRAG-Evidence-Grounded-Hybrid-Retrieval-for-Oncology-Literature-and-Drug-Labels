# Pluggable vector backend: FAISS flat vs Qdrant

Generated 2026-11-09 19:34 from `vector_backend.json`, `vector_backend_parity.json` and `vector_backend_parity_exact.json`. Decision and reasoning: [ADR 0007](../../docs/adr/0007-vector-backend.md).

- Corpus: **85,153 vectors**, dimension 384
- FAISS: `IndexFlatIP` (exhaustive, exact), faiss-cpu 1.15.0
- Qdrant: 1.12.4 in Docker, cosine distance, HTTP API
- Budget under test: **100 ms p95** for the search stage alone
- Queries per measurement: 200 (sampled from the corpus)

**Default backend: FAISS.** Unchanged. `VECTOR_BACKEND=qdrant` selects the alternative.

---

## 1. Search latency

Qdrant is measured twice, because one number would hide which part is which. **wall** is what a caller waits for, HTTP round trip included. **engine** is the search time Qdrant reports in its own response, and is the figure comparable with FAISS. FAISS is an in-process call, so it has no transport cost to separate.

| Backend | Scale | Vectors | p50 ms | p95 ms | p99 ms | Within 100 ms p95? |
|---|---|---|---|---|---|---|
| FAISS flat | real | 85,153 | 5.47 | 13.77 | 17.82 | yes |
| Qdrant (wall) | real | 85,153 | 4.37 | 5.49 | 5.80 | yes |
| Qdrant (engine) | real | 85,153 | 0.78 | 1.31 | 1.72 | yes |
| FAISS flat | 10x_synthetic | 851,530 | 77.69 | 88.45 | 91.02 | yes |
| Qdrant (wall) | 10x_synthetic | 851,530 | 14.30 | 96.75 | 372.78 | yes |
| Qdrant (engine) | 10x_synthetic | 851,530 | 9.30 | 90.64 | 358.65 | yes |

HTTP transport cost (wall p95 minus engine p95): **4.18 ms** at real, **6.11 ms** at 10x_synthetic. At the real corpus size this is most of Qdrant's wall time, so a reader who saw only the wall figure would conclude the index is slow when the round trip is.

## 2. Memory

| Backend | Scale | Vectors | Index cost | Vectors alone (n x d x 4B) | Peak resident |
|---|---|---|---|---|---|
| FAISS flat | real | 85,153 | 124.8 MB | 124.7 MB | 305.6 MB |
| Qdrant | real | 85,153 | 57.2 MB | — | 125.4 MB |
| FAISS flat | 10x_synthetic | 851,530 | 1247.4 MB | 1247.4 MB | 2691.5 MB |
| Qdrant | 10x_synthetic | 851,530 | 478.7 MB | — | 553.1 MB |

Two caveats on these figures, both of which cut against Qdrant looking cheap:

1. **FAISS is measured in-process; Qdrant is measured with `docker stats`.** They are different instruments.
2. **Qdrant mmaps vectors from disk**, so container RSS understates what it is using - the pages are in the OS page cache, attributed to no process. FAISS flat holds every vector in the process heap, which is why its number tracks `n x d x 4 bytes` almost exactly. The comparison to draw is "FAISS costs RAM proportional to the corpus", not "Qdrant is 10x smaller".

## 3. Crossover: where FAISS flat stops meeting 100 ms

Flat search is a full scan, so p95 is linear in the vector count. Fitted on the measured points:

> **p95 = 5.47 ms + 97.4 ms per million vectors**

| Measured at | p95 ms |
|---|---|
| 85,153 vectors | 13.77 |
| 851,530 vectors | 88.45 |

**Crossover: ~970,026 vectors** (11.4x the current corpus) before flat search reaches a 100 ms p95.

*Caveat:* Two measured points make the fit exact by construction; R^2 is not evidence of linearity. Add a third size to test it.

The extrapolation is short: the 10x point is already measured at close to the budget, so the crossover is interpolated between a measured pass and a measured near-miss rather than projected into the dark.

## 4. Parity: does Qdrant return the same results?

300 queries, top-20, drawn from the project's own question sets rather than generated - a random query vector samples the embedding space uniformly, which is not how this corpus is searched, and near-ties are where two implementations are most likely to differ.

| Qdrant mode | Exact ordered match | Mean recall@20 | Same top-1 | Real disagreements | Equivalent up to ties |
|---|---|---|---|---|---|
| Qdrant HNSW (default) | 173/300 (57.7%) | 0.9692 | 282/300 | 63 | 79.0% |
| Qdrant exact scan | 217/300 (72.3%) | 0.9987 | 290/300 | 0 | 100.0% |

### Why "equivalent up to ties" is the number that matters

Cosine scores come in **tie groups**: sets of chunks with the same score to float32 precision. This corpus has large ones, and the reason is in the data - generic drug labels from different manufacturers carry byte-identical section text, so three allopurinol labels produce one identical vector and therefore one identical score. Within a tie group any order is correct, and which members a top-k cut includes is arbitrary.

So two rankings are counted as equivalent when, for every tie group, both lists take the same number of chunks from that group and every chunk they take belongs to a group. Anything else is a real disagreement: one backend preferred a lower-scoring chunk over a higher-scoring one.

**Under exact search there were 0 real disagreements in 300 queries.** The two backends agree on every ranking decision that is determined. Score agreement on shared chunks was within 1.5e-07 - float32 precision - which also confirms that Qdrant's cosine and FAISS's inner product over unit vectors are the same quantity.

**Under the default HNSW graph, 63 of 300 queries returned a genuinely lower-scoring chunk** in place of a higher-scoring one, for a mean recall@20 of 0.9692. That is the approximation working as designed, and it is the cost of the speed in the table above.

## 5. Decision

**FAISS flat stays the default.** It meets the 100 ms budget at the real corpus size with 7.3x headroom (13.77 ms p95), it is exact, and the stage is not the pipeline's bottleneck - the cross-encoder is, at roughly 1,200 ms p95.

Qdrant is documented as an available backend with the numbers above. It is faster and it is approximate; at this corpus size that trade has nothing to buy. The interface exists so that the switch is a configuration change when the corpus does outgrow exhaustive search, and so that this comparison can be re-run rather than re-argued.

### Reproducing

```bash
docker compose up -d qdrant
python scripts/qdrant_sync.py --recreate
python scripts/vector_backend_parity.py --queries 300            # HNSW
python scripts/vector_backend_parity.py --queries 300 --exact    # exact
QDRANT_MEMORY_LIMIT=6g docker compose up -d qdrant               # for 10x
python scripts/vector_backend_benchmark.py --queries 200 --scale 10
python scripts/vector_backend_report.py
```

*Synthetic-scale caveat:* Synthetic vectors are random unit vectors, and they are fair to the two backends in DIFFERENT DEGREES - which the measured numbers show.

For FAISS flat they are fair: an exhaustive scan's cost depends on vector count and dimension, not on content, so the 10x figure is a real 10x figure and the crossover fitted from it holds.

For Qdrant they are the WORST CASE, and not by a little. HNSW navigates a proximity graph, and in 384 dimensions random unit vectors are nearly orthogonal - there is no cluster structure for the graph to exploit, so traversal degenerates towards visiting everything. That is visible in the result: at 851,530 random vectors Qdrant's engine p95 (90.64 ms) came out SLOWER than FAISS's exhaustive scan (88.45 ms), while at the real corpus it was about ten times faster (1.31 ms vs 13.77 ms). The difference is the data, not the software.

So the Qdrant figure at synthetic scale is a floor on its performance, not an estimate of it. Measuring Qdrant honestly at 10x would need 851,530 real embeddings, which means a corpus ten times this one - the thing being hypothesised about.

Neither backend's synthetic numbers say anything about retrieval QUALITY, because every score sits near zero and the ranking is meaningless. No recall is reported at synthetic scale.

