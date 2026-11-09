---
id: corpus-and-sources
depth: large
title: "Corpus construction"
summary: "Sources, fetchers, quality filters, licences and the integrity checks."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [corpus-and-sources]
---

## Composition

{{corpus.by_tier}}

{{corpus.by_source}}

{{corpus.by_license}}

## Fetching

Each tier has a resumable fetcher under `scripts/fetch_*.py` writing through
`src/corpus_fetch.py`, which applies the quality filters: minimum word count,
English-only, content-hash near-duplicate dedup, retraction detection, and for
research articles a licence whitelist that admits CC BY, CC0 and public domain
and excludes `nc`, `nd` and `sa`. Raw downloads are cached under
`data/cache/`, gitignored, so a re-run is cheap.

Every document carries a provenance header whose `> Source:` line is parsed
back out at ingestion into the chunk's `source_url`. A fetch manifest per tier
records per-document provenance.

## Two integrity failures, and what they taught

**Tier contamination.** The PDQ fetcher keyed its HTTP cache on a path with
`/patient/` and `/hp/` stripped, so both versions collided and 115 of 197
patient-facing documents held health-professional text. Nothing automated
caught it: HTTP returned 200, the cleaner received valid markup, and
content-hash dedup structurally could not see it because the two tiers trim to
different word budgets and hold separate hash sets. It was found by reading a
generated answer whose source list showed the wrong version under a
patient heading.

**Manifest loss.** The partial re-fetch that fixed it then overwrote the PDQ
manifests, leaving 185 documents with no provenance row. `save_manifest` now
merges, keeping rows for documents still on disk and marking them
`carried_over`.

Both are why `scripts/load_corpus_to_db.py` refuses to activate a projection
whose passages do not line up with the search index, and why the alignment
check re-embeds a sample rather than self-searching it.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
