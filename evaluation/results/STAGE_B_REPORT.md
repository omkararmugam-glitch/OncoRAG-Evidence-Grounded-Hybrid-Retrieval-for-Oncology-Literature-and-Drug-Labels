# Stage B: header-only chunks, measured before any re-index (task 46)

Retrieval-only (`scripts/stage_b_header_chunks.py`; no generation). The single-pass retrieval path was reproduced (full reranked pool, tier selection, context builder). Decomposition and the factor guard act later and are not applied. A header-only chunk has zero content words after `> ` lines and provenance phrases are removed. The 20 "label states" questions are templated from the manifest (`evaluation/stage_b_label_states.json`, written before the measurement) and are SYNTHETIC.

| | Battery (62) | "Label states" (20, synthetic) | All 82 |
|---|---:|---:|---:|
| Questions with a header-only chunk in the top 20 | 42 | 20 | 62 |
| Header-only chunks in the top 20 | 108 | 77 | 185 |
| Questions with a header-only chunk in the final context | 10 (16.1%) | 9 (45.0%) | 19 (23.2%) |
| Header-only chunks in the final context | 18 | 9 | 27 |
| Questions where a header chunk displaced a content chunk | 5 | 8 | 13 |
| ...of which the displaced chunk was one the question needed | 0 | 0 | 0 |
| Gate refusals | 0 | 0 | 0 |

Per-chunk dense and BM25 ranks of every header chunk in the top 20 are in `header_chunks.json`. "Displaced" = the content chunk enters the context only when header chunks are removed from the pool first. "Needed" = holds the expected value (battery) or belongs to the expected label and section ("label states").

**Share of the 85,323 chunks that are header-only** (the brief says 85,328; the index holds 85,323): 3,916 (4.6%); under 12 content words 6,313.

| Source | Chunks | Header-only | Under 12 words |
|---|---:|---:|---:|
| ClinicalTrials.gov record | 16,239 | 1,401 (8.6%) | 2,146 |
| Europe PMC article | 31,747 | 1,397 (4.4%) | 1,861 |
| FDA drug label | 22,895 | 718 (3.1%) | 1,661 |
| MedlinePlus | 294 | 65 (22.1%) | 65 |
| NCI PDQ | 11,612 | 326 (2.8%) | 549 |
| NCI non-PDQ page | 192 | 8 (4.2%) | 8 |
| Wikipedia | 2,344 | 1 (0.0%) | 23 |

**STOP condition for skipping Stage C: not met.** The condition was header chunks in the final context for fewer than 2% of questions and never displacing a needed chunk. They reached 23.2% of questions; none displaced a needed chunk, but the first clause fails. Stage C proceeds.

## Proposal (Stage C)
- **Provenance lines become metadata only.** The leading `> ` stanza of every document is dropped from the text that is chunked and indexed (the existing `strip_provenance_header`, now applied to every tier instead of only the two legal tiers). The stanza stays in the stored document file and the manifest (URL, licence, labeler, label date, active moiety), so nothing is lost; `active_moieties()` is switched to read the document file.
- **Titles stored as in the source** (DailyMed listing text for 717 labels). Titles are prefixed onto every chunk for indexing, so this changes embeddings for those documents; the regression run measures it.
- **Expected hash change:** the index version (`c205d7ed539561b6`) changes; chunk count falls by roughly the intro chunks that were only stanza (about 3,900); every document's chunk boundaries after its first heading are unchanged.
- **Re-evaluation plan:** integrity and alignment on all chunks; content-word preservation on all documents; retrieval regression on every question that names a document (STOP at >5% loss); re-run of the seen 62-question battery; a new held-out set of at least 60 questions written and committed before running; retrieval-only scoring, generation only on a 25-question subset when the provider is healthy.
