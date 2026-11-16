---
id: faq
depth: large
title: "Engineering questions"
summary: "The questions that come up when reading the code."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [faq]
---

## Why RRF rather than weighted score fusion?

The two retrievers' scores are not comparable - cosine in -1 to 1 against
unbounded BM25 - so combining them requires a scaling decision that has no
principled answer and would need re-tuning whenever either retriever changed.
RRF uses only ranks. `CONVEX_ALPHA` is {{config.CONVEX_ALPHA}} and
`FUSION_METHOD` is `{{config.FUSION_METHOD}}`; the alternatives were measured
in `evaluation/results/fusion_and_pool_experiments.json`.

## Why `IndexFlatIP` and not HNSW?

Exhaustive search has no recall to trade away, and at {{corpus.chunks}} chunks
it costs {{eval.latency.stage.dense}} - a small fraction of the budget, which
is dominated by reranking. A pluggable backend exists and Qdrant was measured
against it: under exact search the two agreed on every determined ranking
decision across the measured queries, and under Qdrant's default HNSW graph some
queries returned a genuinely lower-scoring chunk. Flat search crosses its
latency budget at {{eval.vector_backend.crossover}}. Full numbers in
`evaluation/results/vector_backend.md`.

## Why is the cross-encoder the bottleneck, and why not cache it?

It reads question and passage together, which is what lets it discriminate
between passages the other stages rank similarly - and is also why it cannot
be precomputed: the pair is new on every query. Its cost is set by
{{config.RERANK_CANDIDATES}} candidates, not corpus size, so it does not grow
with the corpus. Answer-level caching exists and is keyed on the question, the
config fingerprint, the prompt version, the model and
{{index.version}}.

## Why are gate-only and end-to-end refusal separate?

They measure different layers, and the gap is large:
{{eval.refusal.gate_only}} against {{eval.refusal.end_to_end}}. Earlier
write-ups of this project reported three different figures for what were
different measurements of these two things. The reference build now refuses to
render one unlabelled figure covering both layers.

## Why is `index_version` derived rather than stored?

So it cannot go stale relative to the index it names. It hashes the ingestion
manifest's document entries with the chunk count and the embedding model name
(`src/index_identity.py`). It had two different definitions at one point - the
pipeline's and the vector store's - which returned different strings for the
same corpus and keyed the database on one while every API response carried the
other.

## What does the reference build refuse to do?

Render an unresolved placeholder; render a hand-typed number next to a
measurement word; render an evaluation value without its sample size; render a
synthetic-set figure without its label; collapse the two refusal layers into
one unlabelled figure; or print a secret-bearing config field. Each is a build
failure, not a warning.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
