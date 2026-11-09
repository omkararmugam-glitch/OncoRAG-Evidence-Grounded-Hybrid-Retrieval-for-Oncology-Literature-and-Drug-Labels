---
id: pipeline
depth: large
title: "Pipeline internals"
summary: "Module by module, with the invariants each one holds."
audience: "engineers"
last_verified: 2026-11-09
depends_on: []
---

## Modules

| Module | Responsibility | Invariant |
|---|---|---|
| `ingestion.py` | read markdown, parse the provenance header | `source_url` round-trips |
| `chunking.py` | section-aware splitting, build `indexed_text` | boundaries are deterministic |
| `section_patterns.py` | per-tier heading families, `section_role` | adding a family cannot change existing tiers |
| `embeddings.py` | encode, batch, checkpoint, resume | vectors are L2-normalised |
| `vector_index.py` | FAISS `IndexFlatIP` plus aligned metadata | position i is `chunks[i]`, checked at load |
| `vector_store.py` | pluggable backend seam | search only; knows nothing of fusion |
| `bm25_index.py` | Okapi BM25, one tokenizer | the same tokenizer indexes and queries |
| `rrf.py` | Reciprocal Rank Fusion | ranks only, never scores |
| `hybrid_retrieval.py` | orchestrate the four stages | `retrieve_vector` shape unchanged by the backend seam |
| `tier_selection.py` | per-tier thresholds and headings | headings are fixed strings |
| `context.py` | numbered blocks within budget | numbering is what citations check against |
| `llm_provider.py` | prompts, providers, retries | prompt text is versioned into the cache key |
| `citations.py` | post-hoc verification | reports, never rewrites |
| `pipeline.py` | wire it together, enforce closing lines | appends, and records that it appended |

## Build stages, measured

{{index.stages}}

Artefacts: FAISS {{index.faiss_size_mb}}, BM25 {{index.bm25_size_mb}}.
Embedding dominates, and `encode_checkpointed` makes an interrupted build
resumable rather than restartable.

## Two invariants worth stating

**Metadata alignment.** FAISS stores vectors and integer positions and knows
nothing about chunks. A parallel list holds the metadata in index order, and
the loader refuses to run if the lengths disagree - if they ever drifted,
every citation would point at the wrong document.

**Embedding model identity.** The loader refuses an index built with a
different embedding model than the configured one, because the same text under
a different encoder produces vectors that cannot be compared with the stored
ones.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
