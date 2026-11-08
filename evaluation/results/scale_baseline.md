# Scale baseline: configuration and corpus BEFORE the 4,000-document rebuild

Written at Part 0 of the scale-up, **before any code or corpus change**, so
every number below describes the system that produced every result currently in
`evaluation/results/`. Git tag: **`v1-oncology-small`** (commit `057f9fa`).

The baseline artefacts themselves are copied to `evaluation/baseline_small/`:

| File | What it is |
|---|---|
| `chunk_metadata_v1_small.json` | the full 784-chunk index metadata at small scale |
| `ingestion_manifest_v1_small.json` | the 24 documents, with content hashes |
| `oncology_eval_set_v1_small.json` | the oncology question set as it stood |
| `oncology_eval_results_v1_small.json` | its last measured results |
| `coverage_sweep_v1_small.json` | the 24-question coverage sweep |
| `gate_scores_v1_small.json` | the gate score distribution the thresholds were fitted on |
| `factor_value_ab_v1_small.json` | the factor-value rule A/B |

## Corpus at baseline

| Tier | Documents | Chunks |
|---|---:|---:|
| clinical_reference (PDQ health-professional) | 8 | 519 |
| patient_facing (PDQ patient + NCI successor) | 8 | 193 |
| wikipedia_general (oncology articles) | 8 | 72 |
| **total** | **24** | **784** |

98,399 indexed words. Embedding dimension 384.

### Note on the "59 documents" figure in the scale-up brief

Checked rather than assumed, because three different numbers are in play and
the brief's "59-document scale" matches none of the *current* corpus:

| Figure | What it actually counts |
|---|---|
| **59 documents / 516 chunks** | the **archived** cross-domain corpus: `data/documents/archived/general_medical_v1` (28 documents) + `archived/legal_v1` (31 documents) = 59, across 5 tiers. This is the corpus the `relevance_threshold` curve in `config.py` was fitted on, and what README §11 means by "at 59 documents metrics are near ceiling". |
| **24 documents / 784 chunks** | the **current** oncology corpus, which every result in `evaluation/results/` was measured on and which this scale-up replaces. |
| **59 answerable / 7 unanswerable questions** | the question set the gate curve was actually measured over, as recorded in `evaluation/results/gate_scores.json`. `evaluation/eval_dataset.json` now holds **60** answerable, so one question was added after that measurement. |

So "59" legitimately names two different things in this project - the archived
corpus's document count and the gate measurement's answerable-question count -
which is why the brief's "59-document scale" needed checking rather than
assuming.

Three consequences for Part 5:

1. The gate thresholds were fitted on **516 chunks** of a corpus that no longer
   loads by default, then carried over to **784**. Neither is evidence about
   85,000.
2. The curve table in `config.py` reproduces `gate_scores.json` **exactly** -
   verified at Part 8: floor -6.0 blocks 0/59 answerable and catches 3/7
   unanswerable; -4.0 gives 0 and 3; -3.0 gives 1 (q39, top score -3.579) and
   4; -2.0 gives 3 and 5; -1.0 gives 6 and 6. Worst answerable -3.58, best
   unanswerable +0.68. Nothing in that comment has drifted.
3. The eval set has since grown to 60 answerable questions, so the saved curve
   is one question out of date. That is noted rather than silently re-run,
   because re-running it would overwrite the only record of the numbers the
   current thresholds were chosen from.

## Gate and threshold values (the ones Part 5 must re-check)

| Config field | Env override | Value | Role |
|---|---|---|---|
| `pool_floor` | `POOL_FLOOR` | **-3.0** | GATE 1: absolute floor on the pool's TOP reranked score. Decides "answer at all". |
| `relevance_threshold` | `RELEVANCE_THRESHOLD` | **-6.0** | Legacy absolute gate, used only when `use_relative_gate=False`. |
| `tier_relevance_threshold` | `TIER_RELEVANCE_THRESHOLD` | **-3.0** | A tier's best chunk must clear this to earn its own answer section. |
| `relative_margin` | `RELATIVE_MARGIN` | **9.0** | GATE 2: how far below the pool's best a chunk may sit and still be kept. |
| `absolute_floor` | `ABSOLUTE_FLOOR` | **-8.0** | Backstop under the per-chunk relative check. |
| `use_relative_gate` | `USE_RELATIVE_GATE` | **True** | Relative gate on; absolute `relevance_threshold` therefore inactive. |
| `use_relevance_gate` | `USE_RELEVANCE_GATE` | **True** | Gate enabled at all. |

Both `pool_floor` and `tier_relevance_threshold` sit at -3.0 but are separate
decisions with separate justifications; Part 5 reports them separately.

## Retrieval and rerank values (the ones Part 5 re-tests at 2x)

| Config field | Env override | Value |
|---|---|---|
| `vector_top_k` | `VECTOR_TOP_K` | **20** |
| `bm25_top_k` | `BM25_TOP_K` | **20** |
| `rerank_candidates` | `RERANK_CANDIDATES` | **18** |
| `final_top_k` | `FINAL_TOP_K` | **5** |
| `tier_top_k` | `TIER_TOP_K` | **3** |
| `max_context_blocks` | `MAX_CONTEXT_BLOCKS` | **8** |
| `rrf_k` | `RRF_K` | **60** |
| `fusion_method` | `FUSION_METHOD` | **rrf** |
| `convex_alpha` | `CONVEX_ALPHA` | **0.5** |
| `use_reranker` | `USE_RERANKER` | **True** |
| `rerank_on_indexed_text` | `RERANK_ON_INDEXED_TEXT` | **True** |
| `use_section_boost` | `USE_SECTION_BOOST` | **False** |
| `section_boost` | `SECTION_BOOST` | **2.0** (inactive) |

## Chunking, models, context

| Config field | Value |
|---|---|
| `chunk_size_tokens` | 220 |
| `chunk_overlap_tokens` | 40 |
| `min_chunk_tokens` | 25 |
| `embedding_model` | sentence-transformers/all-MiniLM-L6-v2 |
| `cross_encoder_model` | cross-encoder/ms-marco-MiniLM-L-6-v2 |
| `embedding_batch_size` | 32 |
| `max_context_chars` | 8000 |
| `dedupe_threshold` | 0.85 |
| `context_ordering` | reranked |

## Decomposition and LLM

| Config field | Value |
|---|---|
| `use_query_decomposition` | True |
| `decomposition_max_sub_questions` | 4 |
| `use_factor_decomposition` | True |
| `factor_min_factors` | 2 |
| `multi_tier_answer` | True |
| `gemini_model` | gemini-flash-lite-latest |
| `llm_max_tokens` | 1200 |
| `llm_temperature` | 0.1 |
