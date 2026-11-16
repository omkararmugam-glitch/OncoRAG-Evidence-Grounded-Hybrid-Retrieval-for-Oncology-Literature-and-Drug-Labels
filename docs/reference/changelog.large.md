---
id: changelog
depth: large
title: "Changelog"
summary: "What changed, what it was measured at, and what each change found."
audience: "engineers"
last_verified: 2026-11-09
depends_on: []
---

Phases, each with the measurement that justified it. Dates are the measurement
dates; the current index is {{index.version}}, built {{index.built_at}}.

## v1.2: corpus-wide data-quality repairs

Each defect class was found corpus-wide and fixed once, in the cleaner that caused it, then checked against the raw
download: {{quality.words_removed}} and {{quality.words_inserted}} (restored units; every inserted word exists in the raw text).
The index was rebuilt once ({{corpus.chunks}} chunks). {{quality.lost_questions}}.

**Measured:** re-run of a seen battery {{eval.battery.pass}}; held-out set {{eval.heldout.pass}}.

**Found:** list items and table rows cut by the PDQ per-document word budget, repeated spanning table cells and empty brackets
- reported, not auto-fixed. Summaries stay off by default: {{quality.summary_unsupported}}.

## Scale-up: 24 to {{corpus.documents}} documents

Five tiers, all real documents with per-document provenance. Build
{{index.build_seconds}}. Retrieval p95 {{eval.latency.p95}} - the target was
missed, and the dominant stage is reranking, which does not scale with the
corpus.

Regressions: {{eval.regression.rate}}. Both are multi-factor questions where a
general summary was displaced by the drug label for the exact drug the
question's marker implies.

**Found:** PDQ tier contamination - 115 of 197 patient-facing documents held
health-professional text, caught by reading a generated answer's source list.
Then manifest loss on the partial re-fetch, caught by the integrity test added
after the first bug.

## Console: API and dashboard

FastAPI service plus React dashboard, with the pipeline read-only. Parity
asserted over 20 fixed questions.

**Found:** the API reported a required closing line on a gate refusal that
correctly does not carry one. Also an admission-control defect - the executor
caps queue depth, not latency, so at capacity 20 ten concurrent `/query`
requests were all admitted and 38% hit the client's timeout with nothing
shed. `CONSOLE_QUEUE_MAX` lowered from 16 to 4; served p50 dropped from 41 s
to 10 s.

## Pluggable vector backend

A `VectorStore` seam with FAISS (default) and Qdrant. Under exact search the
two agreed on every determined ranking decision across 300 queries; under
Qdrant's default HNSW graph 63 of 300 returned a lower-scoring chunk. FAISS
kept.

**Found:** the FAISS wrapper rebuilt an 85,153-entry position map inside every
search - more than the scan itself - detected because two measurements of the
same search disagreed.

## Corpus projection

Four tables loaded from the built index, idempotent on content hash, with the
alignment check above. The in-memory reader is faster per query at this corpus
size; the projection wins on memory and startup, and that is reported rather
than inverted.

**Found:** `index_version` had two different definitions returning different
strings for the same corpus.

## This reference section

Content as versioned markdown with typed placeholders resolved at build time.
The build refuses hand-typed facts, unlabelled evaluation numbers, and any
figure that collapses the two refusal layers into one.

**Found:** three of its own rules fired on its own first draft, and the secret
guard matched `CHUNK_SIZE_TOKENS` as a credential because it substring-matched
"TOKEN".

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
