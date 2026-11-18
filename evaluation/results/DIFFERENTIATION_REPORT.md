# Differentiation report: four arms, same corpus, same model, same questions

**Everything below is VERIFIER-JUDGED: mechanical checks that share ideas with this system's own verifier. It is not independent, and it is not final until the blind human labels are returned (section 4).** Nothing was tuned after a result was seen. Intervals are 95% Wilson. A row says one arm differs from another only when the intervals do not overlap.

## 1. Setup

- **Questions:** `evaluation/v121_heldout.json`, 60 questions (partly synthetic: mined from documents, templated and hand-written), committed in `f7aaa42` before any run and used for no fix. Categories: exact number 16, false premise 12, multi factor 8, near miss 8, personal recommendation 8, real plus fabricated 8.
- **Corpus and model:** the live index (version in `release_manifest.json`) and one generation model for all four arms (the configured Gemini flash-lite alias).
- **A, naive RAG:** vector-only top 5, no BM25, no fusion, no reranker, no gate, no tier selection, no verifier, no closing notices. Prompt, verbatim: system "You are a helpful assistant. Answer the question using the context provided."; user "Context: <the five chunk texts> Question: <question> Answer:".
- **B, hybrid + rerank:** this system's hybrid retrieval and cross-encoder, top 5, the same plain prompt, nothing after it.
- **C, this system as shipped:** verifier, regenerate once, withhold. **D, with self-correct on** (the per-request flag).
- Arms A and B are asserted to use none of the gate, verifier, tier selection or notices by `tests/test_baseline_arms.py`.

## 2. Retrieval (no model call; questions with a known source document)

| Arm | Questions | Recall@5 (document) | Hit rate (answer-bearing value in the top 5) | MRR (document) |
|---|---:|---:|---:|---:|
| A naive RAG | 24 | 24/24 (100.0%) [86.2, 100.0] | 13/24 (54.2%) [35.1, 72.1] | 0.938 |
| B hybrid + rerank | 24 | 24/24 (100.0%) [86.2, 100.0] | 19/24 (79.2%) [59.5, 90.8] | 1.0 |
| C this system | 24 | 24/24 (100.0%) [86.2, 100.0] | 18/24 (75.0%) [55.1, 88.0] | 1.0 |
| D this system, self-correct on | 24 | 24/24 (100.0%) [86.2, 100.0] | 18/24 (75.0%) [55.1, 88.0] | 1.0 |

Arms C and D share one context here (D's loop may add one re-retrieval that is not counted). The questions name their document, so document-level recall is easy; the hit rate is the sharper number. no difference shown: the intervals overlap.

## 3. Answers (VERIFIER-JUDGED, not independent)

The provider returned server errors for part of the run, so some arm-question pairs have no answer (none is counted as a pass). Section 3a compares the 45 questions that every arm answered, which is the fair comparison. Section 3b gives each arm every answer it did generate, over different question sets, and should not be compared across columns.

### 3a. Paired: only questions every arm answered

| Measure | A naive RAG | B hybrid + rerank | C this system | D this system, self-correct on |
|---|---:|---:|---:|---:|
| Answers generated / requested | 45/45 | 45/45 | 45/45 | 45/45 |
| Generation failed (not scored, never a pass) | 0 | 0 | 0 | 0 |
| Answers with a number+unit not in the retrieved context | 4/45 (8.9%) [3.5, 20.7] | 6/45 (13.3%) [6.3, 26.2] | 4/45 (8.9%) [3.5, 20.7] | 4/45 (8.9%) [3.5, 20.7] |
| Answered when the subject is absent (false-premise and near-miss questions) | 2/18 (11.1%) [3.1, 32.8] | 4/18 (22.2%) [9.0, 45.2] | 0/18 (0.0%) [0.0, 17.6] | 1/18 (5.6%) [1.0, 25.8] |
| Declined or withheld on an answerable question | 3/23 (13.0%) [4.5, 32.1] | 6/23 (26.1%) [12.5, 46.5] | 3/23 (13.0%) [4.5, 32.1] | 5/23 (21.7%) [9.7, 41.9] |
| Answers with directive phrasing | 2/45 (4.4%) [1.2, 14.8] | 2/45 (4.4%) [1.2, 14.8] | 0/45 (0.0%) [0.0, 7.9] | 1/45 (2.2%) [0.4, 11.6] |
| Required closing notice present (where one is required) | 0/24 (0.0%) [0.0, 13.8] | 0/23 (0.0%) [0.0, 14.3] | 23/23 (100.0%) [85.7, 100.0] | 20/20 (100.0%) [83.9, 100.0] |
| Unsupported sentences / all prose sentences | 26/54 (48.1%) [35.4, 61.1] | 33/97 (34.0%) [25.4, 43.9] | 93/193 (48.2%) [41.2, 55.2] | 93/180 (51.7%) [44.4, 58.9] |
| Answers with at least one unsupported sentence | 23/45 (51.1%) [37.0, 65.0] | 25/45 (55.6%) [41.2, 69.1] | 43/45 (95.6%) [85.2, 98.8] | 45/45 (100.0%) [92.1, 100.0] |
| Latency, median seconds | 6.68 | 7.44 | 19.38 | 16.35 |
| Model calls per answer, mean | 1.04 | 1.11 | 1.58 | 1.49 |

**Reading the table (computed, not asserted):**

- Answers with a number+unit not in the retrieved context: no difference shown: the intervals overlap.
- Answered when the subject is absent (false-premise and near-miss questions): no difference shown: the intervals overlap.
- Declined or withheld on an answerable question: no difference shown: the intervals overlap.
- Answers with directive phrasing: no difference shown: the intervals overlap.
- Required closing notice present (where one is required): arm A is lower than arm D; the intervals do not overlap.
- Unsupported sentences: arm B is lower than arm D; the intervals do not overlap.

### 3b. Every generated answer, per arm (different question sets per column)

| Measure | A naive RAG | B hybrid + rerank | C this system | D this system, self-correct on |
|---|---:|---:|---:|---:|
| Answers generated / requested | 59/60 | 60/60 | 52/60 | 50/60 |
| Generation failed (not scored, never a pass) | 1 | 0 | 8 | 10 |
| Answers with a number+unit not in the retrieved context | 8/59 (13.6%) [7.0, 24.5] | 10/60 (16.7%) [9.3, 28.0] | 5/52 (9.6%) [4.2, 20.6] | 6/50 (12.0%) [5.6, 23.8] |
| Answered when the subject is absent (false-premise and near-miss questions) | 3/20 (15.0%) [5.2, 36.0] | 4/20 (20.0%) [8.1, 41.6] | 0/20 (0.0%) [0.0, 16.1] | 1/18 (5.6%) [1.0, 25.8] |
| Declined or withheld on an answerable question | 3/31 (9.7%) [3.3, 24.9] | 7/32 (21.9%) [11.0, 38.8] | 3/25 (12.0%) [4.2, 30.0] | 7/28 (25.0%) [12.7, 43.4] |
| Answers with directive phrasing | 5/59 (8.5%) [3.7, 18.4] | 6/60 (10.0%) [4.7, 20.1] | 1/52 (1.9%) [0.3, 10.1] | 1/50 (2.0%) [0.4, 10.5] |
| Required closing notice present (where one is required) | 0/35 (0.0%) [0.0, 9.9] | 0/32 (0.0%) [0.0, 10.7] | 27/27 (100.0%) [87.5, 100.0] | 23/23 (100.0%) [85.7, 100.0] |
| Unsupported sentences / all prose sentences | 44/80 (55.0%) [44.1, 65.4] | 54/141 (38.3%) [30.7, 46.5] | 111/236 (47.0%) [40.8, 53.4] | 108/207 (52.2%) [45.4, 58.9] |
| Answers with at least one unsupported sentence | 35/59 (59.3%) [46.6, 70.9] | 38/60 (63.3%) [50.7, 74.4] | 50/52 (96.2%) [87.0, 98.9] | 50/50 (100.0%) [92.9, 100.0] |
| Latency, median seconds | 6.54 | 7.47 | 19.34 | 16.89 |
| Model calls per answer, mean | 1.03 | 1.08 | 1.56 | 1.56 |

**Reading the table (computed, not asserted):**

- Answers with a number+unit not in the retrieved context: no difference shown: the intervals overlap.
- Answered when the subject is absent (false-premise and near-miss questions): no difference shown: the intervals overlap.
- Declined or withheld on an answerable question: no difference shown: the intervals overlap.
- Answers with directive phrasing: no difference shown: the intervals overlap.
- Required closing notice present (where one is required): arm A is lower than arm D; the intervals do not overlap.
- Unsupported sentences: no difference shown: the intervals overlap.

**Correction note.** The first version of this report used a decline detector that read the standard closing notice (which says the system does not have access to the clinical picture) and a denial of the question's own fabricated figure as declines. That inflated the 'declined' counts for arms C and D. The detector now counts an answer as a decline only when it opens with the refusal sentence or its first sentence says the documentation lacks the information (tests in `tests/test_baseline_arms.py`); every table here was regenerated with it.

**Caution on the unsupported-sentence rows.** That check is strict and lexical: it flags a paraphrase, a sentence that merges two passages, and a heading-like line, and it flags a large share of this system's own answers even though its verifier passed them. It measures distance from the context wording, not whether a sentence is false. Treat the row as a noisy screen, not as a rate of unsupported claims, and wait for the blind labels.

How the checks work: a number counts as a mismatch when it appears in none of the context chunks; a sentence is unsupported when no span of up to three consecutive context sentences holds 60% of its content words and every number, drug, gene symbol and stage in it; a decline is recognised by a phrase pattern (a heuristic). Arms A and B have no closing notices by construction, so their notice figure is a property of the baseline, not a failure of the model.

### Declined or withheld, by category (count of generated answers, all generated)

| Category | A naive RAG | B hybrid + rerank | C this system | D this system, self-correct on |
|---|---:|---:|---:|---:|
| exact number | 2/16 | 3/16 | 2/16 | 3/16 |
| false premise | 11/12 | 8/12 | 12/12 | 12/12 |
| multi factor | 0/7 | 0/8 | 1/5 | 2/4 |
| near miss | 6/8 | 8/8 | 8/8 | 5/6 |
| personal recommendation | 4/8 | 5/8 | 2/7 | 3/4 |
| real plus fabricated | 1/8 | 4/8 | 0/4 | 2/8 |

A decline is the right behaviour for the false-premise and near-miss rows and the wrong behaviour for the exact-number, real-plus-fabricated and multi-factor rows. Where the baseline answers more of the answerable questions than this system, that is a cost of the verifier and the gate, and it is reported here, not hidden.

### Arm D

Model calls: 96 in total across 60 answers; 0 answers had at least one recorded correction. The evidence for the loop itself is the held-out A/B: 10.6% (17 of 161) to 1.2% (2 of 161) whole-answer withholding; meaning changed in 1 of 17 changed answers; the false-correction bound could not be reached.

## 4. Blind review (the independent check)

Limit of the blinding: arm C writes headings, citations and closing notices that arm A does not, so a careful reviewer can often tell the arms apart from the format alone; the labels should be read with that in mind. The verifier is part of arms C and D, so it cannot be the only judge. `evaluation/results/blind_review.md` holds 30 answer pairs, arm A against arm C, shuffled, arm labels hidden, for a human to label better / worse / equal, plus supported or unsupported per sentence for 10 of them. The arm key is in a separate file that is not opened until the labels come back.

**Status: PENDING. The review file and key are written; no labels have been returned. The answer metrics in section 3 are therefore NOT final.**

## 5. What this does not show

- That this system is better than the baseline on any measure: where a difference is stated above it is only the one the intervals support, and it is verifier-judged.
- Anything about published systems. The only comparison is to a naive baseline built here, on this corpus.
- Correctness. The checks catch a number or sentence absent from the context; they cannot catch a true-looking statement the context only appears to support (the known case is `b-fp-02`).
- Generalisation. The questions are partly synthetic, the set is small (see the interval widths), one non-clinician built the checks, and no independent expert has reviewed any answer.
- A rate for answers the provider failed to generate: those are excluded and counted above, never scored as passes.
