# ADR 0007 — Pluggable dense-vector backend, FAISS stays the default

**Status:** accepted
**Date:** 2026-11-09
**Supersedes:** nothing. The FAISS decision in `src/vector_index.py` stands.

## Context

The dense stage was hard-wired to `faiss.IndexFlatIP`. That is an exhaustive
scan: exact by construction, with no recall to trade away, and linear in
corpus size. At 85,153 chunks it is not the bottleneck — the cross-encoder is,
by an order of magnitude — but "linear in corpus size" is a claim with a limit
in it, and nobody had measured where that limit falls.

Two separate questions were tangled together:

1. **Is a vector database needed?** A question about measured latency at a
   stated budget.
2. **Is the pipeline able to use one if it ever is?** A question about
   structure, answerable without changing any behaviour.

The second can be settled cheaply and permanently. The first should be
settled by measurement, not by the general observation that vector databases
exist.

## Decision

**Introduce a `VectorStore` interface with two implementations, and do not
change the default.**

- `FaissFlatStore` — the default. It holds a `VectorIndex` and forwards to it.
  It adds no search logic, so the default path is still the code that produced
  every number in `evaluation/results/`.
- `QdrantStore` — available behind `VECTOR_BACKEND=qdrant`, backed by a
  Qdrant container, talking HTTP.

The seam is one operation: *given a query vector and a k, return the k nearest
chunks with their cosine similarities.* BM25, Reciprocal Rank Fusion,
cross-encoder reranking and both relevance gates sit above it and were not
touched. Fusion stays in `src/rrf.py`.

### Why FAISS remains the default

The measurement, in full in
[`evaluation/results/vector_backend.md`](../../evaluation/results/vector_backend.md):

- FAISS flat meets the 100 ms p95 search budget at the real corpus size with
  roughly an order of magnitude of headroom.
- The crossover — the corpus size at which flat search stops meeting the
  budget — is far beyond anything this project will hold.
- Under exact search, Qdrant and FAISS agree on **every ranking decision that
  is determined**: 0 real disagreements in 300 queries, with the only
  differences being exact score ties, where both orderings are correct.
- Under Qdrant's **default HNSW** graph, 63 of 300 queries returned a
  genuinely lower-scoring chunk in place of a higher-scoring one
  (mean recall@20 = 0.969).

That last point is the decisive one and it is easy to state backwards. HNSW is
not worse than flat search; it is a different trade, and a good one when the
corpus makes exhaustive search infeasible. This corpus does not. Accepting
0.969 recall to speed up a stage that already has an order of magnitude of
headroom, in a pipeline whose dominant cost is elsewhere, would be paying in
the only currency that matters here — which documents reach the prompt — for
something there is no shortage of.

### Why the interface exists anyway

Three reasons it is worth having while unused:

1. **It bounds a future change.** When the corpus does outgrow flat search,
   the change is a configuration value and a sync script, not a refactor of
   retrieval. The parity harness already exists to validate it.
2. **It makes the alternative measurable.** The numbers above only exist
   because both backends can be driven through one contract. "We should
   probably use a vector DB" is not a measurement; 0.969 recall@20 is.
3. **It documents the filtering question.** Payload filtering is the real
   argument for Qdrant — not speed. `FaissFlatStore` implements `filter` by
   over-fetching and discarding, and says in its own docstring where that
   breaks (a filter more selective than the over-fetch factor returns a short
   page). Nothing in the pipeline filters today; if that changes, the cost of
   each backend is already written down.

## Consequences

### What is now true

- `VECTOR_BACKEND=faiss` (default) or `qdrant`, read in exactly one place:
  `open_vector_store()`. A second read would be a second chance to disagree
  about which store answered.
- The point id in Qdrant is the chunk's position in `chunk_metadata.json`, the
  same integer FAISS returns. Result identity is therefore identical in both
  backends, and a parity difference can only come from the search.
- The payload carries `chunk_id`, `tier`, `cancer_type` and `license` — and no
  text. Qdrant is a read-side vector store: the markdown files remain the
  source of truth for content, `chunk_metadata.json` resolves a hit to a
  chunk, and Postgres still holds the telemetry. Nothing was moved.
- `version` is the same function for both backends, deliberately. Two backends
  over one corpus describe one corpus; a version that differed by backend
  would invalidate every cached answer on a switch and would make
  `index_version` mean "which store am I using", which no consumer of it asks.

### What this costs

- One more optional container, one more script to run when the index is
  rebuilt (`scripts/qdrant_sync.py`), and a second thing that can be stale.
  The staleness is detected rather than served: the store compares the
  collection's exact point count against the metadata at load, and
  cross-checks the payload's `chunk_id` against the resolved chunk on the
  first query. A collection built against a different index fails loudly
  instead of citing the wrong documents — the same failure mode as the PDQ
  cache-key incident, which is why it is checked at all.
- `HybridRetriever.load()` changed one line. `retrieve_vector` did not change
  behaviour: it calls `search_pairs(vector, k)` through a shim that returns
  the same `[(chunk, score)]` the old `VectorIndex.search` returned.

### Rejected alternatives

**Switch to Qdrant as the default.** Rejected on the measurement: it trades
recall for latency in a stage that has headroom, in a pipeline bottlenecked
elsewhere.

**Use FAISS HNSW instead of flat.** Not evaluated here, and deliberately: the
project's own rule from the scale-up work is that an approximate index may not
replace an exact one without a measured recall comparison. That comparison is
now cheap to run — the parity harness is backend-agnostic — but a change to
the FAISS index type is a change to the default path and needs its own
measurement and its own decision.

**Use the official `qdrant-client`.** It imports `grpc` at package import
time, and on the development machine `grpcio`'s native extension is blocked by
an Application Control policy (`DLL load failed while importing cygrpc`).
Depending on a native wheel that can be blocked by local policy, to use three
endpoints of a documented REST API, is the wrong trade. `requests` was already
a dependency.

**Put the chunk text in the Qdrant payload.** It would make Qdrant
self-sufficient for a search result, and it would create a second copy of the
content that can disagree with the files. The brief constrains Qdrant to the
read side; this keeps it there.
