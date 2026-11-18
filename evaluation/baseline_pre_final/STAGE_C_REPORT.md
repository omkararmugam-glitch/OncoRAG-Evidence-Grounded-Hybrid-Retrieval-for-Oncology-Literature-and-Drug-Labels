# Stage C report (task 46): provenance re-index, verification and fresh evaluation

Index `857e37f9dd71bb68` (was `c205d7ed539561b6`). The previous index and a zip of the previous documents are kept as `data/indexes_v121pre` and `data/cache/documents_pre_v121.zip`. Build time: 34 minutes on this machine (embedding 33 of them); the estimate before starting was 20 minutes for embedding alone, so the real run was slower than the estimate. Stage B's STOP condition (skip when header chunks reach under 2% of questions) was not met: 23.2% of questions.

## What changed (and what did not)
- The leading `> ` provenance stanza is no longer part of any chunk's text (`strip_provenance_header` now applies to all tiers). The stanza stays in the stored document file and the manifest; `active_moieties()` now reads the document file.
- DailyMed titles are stored as the source's own text (719 labels; only line 1 of each file was rewritten, asserted by the script). PDQ titles are no longer dash-normalised in the cleaner; stored PDQ files were not rewritten (not compared with the source).
- Not changed: retrieval, fusion, reranking, gate thresholds, prompts, chunk size and overlap. Mojibake, spacing and boilerplate classes: no new auto-fix in this stage (the earlier hand-labelled precisions in `DATA_QUALITY_REPORT.md` still decide which are fixed; the ones below 95% stay report-only).
- Precision of the new class (provenance stanza): the rule removes only leading `> ` lines before the first heading. The check is structural rather than a detector: for all 4,170 documents the removed text is stanza lines only.

## Verification (all chunks, all documents)
| Check | Result |
|---|---|
| Chunks | 85,323 -> **81,329** (-3,994: the stanza-only intro chunks) |
| Chunk text is a substring of its document (integrity, all chunks) | 0 unrecoverable; 11,181 whitespace-normalised (documented); 114 heading-removed (documented) |
| Metadata matches parent document | 0 mismatches, 0 missing documents |
| FAISS / BM25 / metadata alignment | counts agree; 200 sampled vectors re-embedded, min cosine 0.9999998, 0 mismatches; 0 BM25 token or id mismatches |
| Every body word of every document present in its chunks (numbers, units, drugs, genes, stages included) | 4,170 documents checked; 0 body words lost (3 flagged only for stanza words, because their titles are split across two lines in the stored file) |
| Header-only chunks remaining | **0 provenance-only chunks.** 3 chunks have zero content words by the counter: `.`, `- ...`, and `>= 100,000/mcL.` (the last is a real value; the counter mistakes a leading `>=` for a quoted line, which is a known false positive of `strip_provenance`) |
| Chunks with a `> ` line | 5, all genuine text (a `>`/`<` comparison in a trial or label) |
| Under 12 content words | 6,313 -> 2,400 |
| Titles | 719 DailyMed titles now equal the DailyMed listing title; 4 documents have an H1 split across two lines in the stored file (report-only) |

## Retrieval regression (previous index vs new, production settings)
279 questions that name an expected document (eval dataset, chunk-grounded set, v1.0 battery): 200 previously retrievable; **1 lost (0.50%)**, 3 gained, 15 rank changes (e.g. cg-119 5 -> 1, b-mix-06 3 -> 5). The STOP threshold was 5%; not triggered, so no cleaner change was reverted. The one loss is cg-112 (cancer of unknown primary, one-year survival). The 23-document coverage sweep is unchanged at 23/24 (the one failure, prostate cancer, is a rerank-stage failure in both).

## Fresh evaluation (retrieval-only: the context the model would receive; no generation)
Scored on whether the context holds the expected value, facts or factors. Wilson 95%.

| Set | Scoreable | Retrieval pass | Rate | 95% interval | Failures |
|---|---:|---:|---:|---|---|
| Pre-registered 62-question battery, **re-run of a seen battery** | 38 | 23 | 60.5% | 44.7% to 74.4% | 15 retrieval misses |
| New held-out set, 60 questions, **partly synthetic** (mined, templated and hand-written) | 32 | 24 | 75.0% | 57.9% to 86.7% | 8 retrieval misses |

Per category, battery: exact number 4/12, real-plus-fabricated 4/8, multi-factor 7/8, ordinary 8/10. Held-out: exact number 10/16, real-plus-fabricated 8/8, multi-factor 6/8. False-premise, near-miss and personal-recommendation questions (24 + 28 not scoreable) cannot be scored without generation. **The previous index gives the identical result question by question** (same 23 and 24 passes, same failing questions), so the re-index neither helped nor hurt retrieval: its benefit is the removed header chunks in the final context, not recall. Gate-only refusals: 0 of 62 and 0 of 60 (the gate is inert at this scale). The held-out set was committed (`f7aaa42`) before it was run, and excludes every document used by the hallucination suite, the held-out suite, the v1.0 battery and the v1.2 held-out set. It has no hand-written "ordinary" category: those need their facts read in a chunk first and that was not done.

## Generation subset (25 of the new set; seeded and stratified; provider healthy; flash-lite)
Judged by me (one reader; a judgement, not independent): 23 judged, **19 pass (82.6%, 95% interval 62.9% to 93.0%)**; 2 unjudged (g-mf-08: verifier passed after a regeneration, not hand-read; g-rec-07: generation failed, an empty answer, never counted as a pass).

| Failure reason | Count |
|---|---:|
| wrongly refused (the model declined an answerable question) | 1 (g-num-07) |
| wrongly withheld (the verifier withheld the text) | 2 (g-mix-01, g-mf-01) |
| wrong content | 1 (g-mf-06) |
| missing disclaimer | not observed |
| directive phrasing | 0 hits |
| retrieval miss | see the retrieval-only table (g-num-07 was one) |

Refusals are two numbers: **gate-only 1 of 25** (g-rec-04) and **end-to-end 9 of 25** (that gate refusal plus 8 model refusals: all 4 false-premise and all 3 near-miss questions, correctly, and g-num-07, wrongly). All seven false-premise/near-miss questions were declined; 4 of 4 sampled recommendation questions with an answer or gate stop contained no directive.
