---
id: tiers
depth: large
title: "Tiers: assignment, chunking and selection"
summary: "How a tier is assigned, what it drives, and the selection algorithm."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [tiers]
---

## Assignment

A tier is a directory under `data/documents/` and is decided by the fetcher,
not inferred from content. Current composition:

{{corpus.by_tier}}

## What a tier drives

1. **Chunking.** `TIER_FAMILIES` in `src/section_patterns.py` maps a tier to
   its section-pattern families. A drug label's headings and a trial record's
   headings are recognised by different patterns, and a chunk carries both its
   raw heading path (`section`) and a normalised `section_role`.
2. **Answer structure.** `TIER_SECTIONS` in `src/tier_selection.py` maps tier
   to heading. Headings are fixed strings, not model output.
3. **Closing lines.** `TIER_DISCLAIMERS` in `src/pipeline.py`. The research
   and trial tiers carry their own lines rather than the oncology one, because
   "documented treatment approaches, not a recommendation" is the wrong framing
   for a single study or a registry entry.

## Selection

`select_by_tier` runs after reranking. It partitions the reranked pool by
tier, takes each tier's best score, and keeps tiers clearing
{{config.TIER_RELEVANCE_THRESHOLD}}. Surviving tiers are returned in a fixed
order so answers are structurally comparable. `rejected_tiers` carries the
dropped tiers and their scores, which the Evidence trace renders.

## Adding a tier

Additive by construction: add the directory, add a section-pattern family,
add a `TIER_SECTIONS` entry and a `TIER_DISCLAIMERS` entry. The existing
tiers' chunking must not change, and a test asserts the pre-scale documents
chunk byte-identically after a family is added.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
