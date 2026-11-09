---
id: index-lifecycle
depth: large
title: "Index lifecycle"
summary: "Building, versioning, staging, swapping and rolling back."
audience: "engineers"
last_verified: 2026-11-09
depends_on: []
---

## Building

`scripts/build_index.py`: ingest, chunk, embed, write FAISS, write BM25.
Measured stages:

{{index.stages}}

Embedding dominates and is checkpointed, so an interrupted build resumes
rather than restarts.

## Versioning

{{index.version}}, derived rather than stored: a hash of the ingestion
manifest's document entries plus the chunk count plus the embedding model name
(`src/index_identity.py`). Derived, so it cannot go stale relative to the
index it names. It is deliberately not a function of which vector backend is
serving - two backends over one corpus describe one corpus.

It appears on every API response and in every answer-cache key alongside the
config fingerprint, the prompt version and the model name. A rebuild therefore
invalidates the cache by construction rather than by a flush.

## Staging and swapping

The Postgres projection keys chunks on `(index_version, chunk_id)` so two
versions coexist. `scripts/load_corpus_to_db.py` writes the new version's
rows, verifies them, and only then marks the version active. The previous
version serves throughout.

Verification is three checks:

1. chunk count against `index.ntotal`;
2. sampled positions readable and unit-norm;
3. a sample of chunks **re-embedded** and compared with the stored vector.

The third is the only one that can catch a metadata list that is intact but
shifted - the failure that would make every citation point at its neighbour
while nothing appears broken. The first version of this check self-searched
instead, which failed on a healthy index because of duplicate vectors and
could not have caught a shift.

On any mismatch the loader refuses to activate and records why.

## Swapping at runtime

`POST /api/v1/admin/reload-index` loads the new index, runs a known-answerable
question against it, and promotes it in a single assignment only if that
passes. `swapped: false` means nothing changed and the previous index served
every request.

## Rolling back

Reload the previous index directory. The cache needs no action: entries for a
version you roll back to are still valid, because they were produced by
exactly that index, config and prompt.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
