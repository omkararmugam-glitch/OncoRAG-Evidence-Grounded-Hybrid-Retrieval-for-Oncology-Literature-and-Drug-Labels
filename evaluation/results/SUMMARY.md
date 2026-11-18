<!-- superseded-banner -->
> **SUPERSEDED.** Measured on the 28-document medical corpus, long before the current index (81,329 chunks; the figures here were measured at 516 chunks or fewer). Kept as measured; it is not a statement about v1.0. Current numbers: [`FINAL_REPORT.md`](FINAL_REPORT.md).

# DomainRAG - Experiment Summary

> **These experiments were run on the medical-only corpus**, before the legal
> tiers were added, and the setup line below describes that corpus. They are
> kept as they were rather than re-run, because their conclusions are about
> fusion, pool size, context ordering and gating — none of which the second
> domain changes — and because re-running them would silently move the baseline
> every later number is reported against.
>
> For the current five-tier corpus see
> [`baseline_k5_crossdomain.json`](baseline_k5_crossdomain.json) (same 67
> questions, 516 chunks: every metric within 0.02 of the numbers here) and
> [`DOMAIN_LEAKAGE.md`](DOMAIN_LEAKAGE.md) for the cross-domain reliability
> metric, which the medical-only corpus could not produce at all.
>
> **Query decomposition** (step 21), which addresses the intra-document
> section-selection limitation documented near the end of this file, is summarised
> in the last section here and written up in full in
> [`DECOMPOSITION.md`](DECOMPOSITION.md).

Plain-language summary of the retrieval experiments. Raw numbers are in
[`experiments.json`](experiments.json), full tables in [`RESULTS.md`](RESULTS.md),
and the single-configuration baseline in [`baseline_k5.json`](baseline_k5.json).

**Setup:** 28 documents across three tiers (9 patient-facing, 9
clinical-reference, 10 curated Wikipedia), 243 chunks, 66 evaluation questions —
59 answerable, 7 deliberately unanswerable. Embeddings `all-MiniLM-L6-v2`,
reranker `ms-marco-MiniLM-L-6-v2`, RRF k=60. Retrieval metrics are computed over
the 59 answerable questions only.

**Headline table over all three tiers (K=5, n=59):**

| Method | Recall@5 | Precision@5 | MRR | Hit Rate@5 | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25-only | 0.975 | 0.647 | 0.918 | 1.000 | 0.3 |
| Vector-only | 0.975 | **0.878** | **1.000** | 1.000 | 9.6 |
| Hybrid (RRF) | 0.975 | 0.827 | 0.983 | 1.000 | 10.0 |
| Hybrid + Rerank | **0.983** | 0.814 | 0.966 | 1.000 | 529.2 |

The ordering is unchanged from the two-tier corpus: reranking buys recall, plain
vector search wins on precision and MRR. Experiments A–C below were run on the
two-tier corpus (18 documents, 156 chunks) and their *relative* conclusions still
hold; the per-tier analysis further down uses the full three-tier corpus.

---

## The headline

**Hybrid + Reranking gives the best recall (0.989) — it is the only
configuration that finds a relevant document for every question but one — but
it costs roughly 60× the latency of hybrid alone, and it slightly *reduces*
MRR and precision compared with plain vector search.**

The honest one-sentence version: **on this corpus the reranker buys ~1 point of
recall for ~550 ms per query, and everything else is a wash.** That is a real
trade, not an obvious win, and which side you take depends on whether a missed
document or a slow answer is worse for your use case.

---

## Experiment A — which retrieval method?

| Method | Recall@5 | Precision@5 | MRR | Hit Rate@5 | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25-only | 0.977 | 0.609 | 0.890 | 1.000 | 0.2 |
| Vector-only | 0.977 | **0.873** | **1.000** | 1.000 | 10.9 |
| Hybrid (RRF) | 0.977 | 0.818 | 0.989 | 1.000 | 9.5 |
| Hybrid + Rerank | **0.989** | 0.809 | 0.966 | 1.000 | 562.0 |

**What to say about this:**

1. **Hybrid + Rerank wins on recall, and recall is the metric that matters
   most.** A document the retriever never returns is one the LLM can never
   cite, and no amount of prompt engineering recovers it. 0.989 vs 0.977 is one
   additional question (out of 44) whose correct document was found.

2. **BM25 alone has by far the worst precision (0.609).** It finds the right
   document but drags in 2 irrelevant chunks out of every 5. Those wasted
   context slots are exactly what a limited prompt budget cannot afford.

3. **Plain vector search is the surprise winner on ordering** — MRR 1.000 means
   the very first result was relevant for *every single question*. On a corpus
   this small and this clean, semantic similarity is close to sufficient on its
   own.

4. **Reranking slightly hurt MRR (0.989 → 0.966).** This is worth being honest
   about rather than hiding. The cross-encoder occasionally promotes a chunk
   that is topically excellent but from a neighbouring document. At this corpus
   size the fusion ordering was already near-perfect, so there was almost no
   headroom for the reranker to improve — only room to disturb.

5. **Latency differs by three orders of magnitude**: 0.2 ms (BM25) → ~10 ms
   (vector/hybrid) → 562 ms (reranked). The reranker is ~98% of query time.

**Why keep the hybrid, then?** Because the failure modes are complementary and
this corpus is too small and too clean to show it fully. BM25 is the component
that matches `eGFR`, `875 mg` and `aliskiren` literally; the bi-encoder blurs
exactly those rare tokens. As a corpus grows and paraphrase overlap increases,
the sparse half is what stops precise numeric queries from degrading. The RRF
machinery costs essentially nothing (9.5 ms vs 10.9 ms — hybrid was in fact
marginally *faster* than vector alone here, within noise).

---

## Experiment B — chunk size and overlap

| Config | Size | Overlap | Chunks | Recall@5 | Precision@5 | MRR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `small-128-20` | 128 | 20 | 204 | 0.977 | 0.827 | 0.977 |
| `default-220-40` | 220 | 40 | 156 | **0.989** | 0.809 | 0.966 |
| `no-overlap-220-0` | 220 | 0 | 155 | **0.989** | 0.818 | 0.977 |
| `large-320-64` | 320 | 64 | 142 | **0.989** | 0.795 | 0.977 |

*(Hybrid + Rerank. Precision figures move by ~0.03, which on 44 questions is
one or two chunks — treat as noise, not signal.)*

**Findings:**

1. **Chunk size barely matters here, because section-aware chunking is doing
   the real work.** The documents are split on markdown headings *first*, so a
   chunk is normally one complete section regardless of the token budget. Size
   only takes effect for the minority of sections that exceed it.

2. **Smallest chunks (128) were the only configuration to lose recall**
   (0.977). Splitting more aggressively fragments sections that should stay
   together — a "Dosage and Administration" block cut in half puts the adult
   dose and the renal adjustment in different chunks.

3. **Overlap made almost no difference** (0.989 recall both with 40-token
   overlap and with none). This follows directly from finding 1: overlap only
   applies where a section was split, and at size 220 only **12 of 154
   sections** are large enough to split at all.

4. **A methodological catch worth reporting.** The first sweep compared
   320-token chunks with 64-token overlap against 320 with *no* overlap and got
   byte-identical results. The cause: the largest single section in the corpus
   is **284 tokens**, so at a 320-token budget *nothing ever splits* and the
   overlap parameter is inert. The comparison was moved to 220 tokens, where
   splitting genuinely occurs. A config sweep that varies a parameter with no
   effect produces confident-looking but meaningless rows.

**Recommendation: keep 220/40.** It ties for best recall, and its advantage
over 320 is robustness — it stays meaningful if longer documents are added
later, whereas at 320 the size parameter is currently doing nothing at all.

---

## Experiment C — candidate counts and top-K

| Config | vector_top_k | rerank_candidates | final_top_k | Recall@K | Precision@K | MRR | ms/query |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `narrow-10-8-3` | 10 | 8 | 3 | 0.989 | **0.894** | 0.966 | **184.9** |
| `default-20-18-5` | 20 | 18 | 5 | 0.989 | 0.809 | 0.966 | 522.7 |
| `wide-40-30-5` | 40 | 30 | 5 | 0.989 | 0.791 | 0.966 | 1055.0 |
| `wide-context-40-30-8` | 40 | 30 | 8 | 0.989 | 0.690 | 0.966 | 1033.6 |

**This is the clearest result in the whole study:**

**Casting a wider net bought nothing and cost everything.** Recall and MRR are
*identical* (0.989 / 0.966) across all four configurations, while latency rises
5.7× from the narrowest to the widest. Doubling `vector_top_k` from 20 to 40
and `rerank_candidates` from 18 to 30 doubled query time and changed not one
retrieval outcome.

The reason is that the relevant chunk is essentially always in the top 10
already. Candidates ranked 20–40 are noise, and paying a cross-encoder forward
pass to re-score each one is pure waste.

**Precision falls as final_top_k grows (0.894 → 0.690)** — but this is
mechanical, not a quality regression. The denominator grows while the number of
genuinely relevant chunks does not. Compare recall and MRR across different K;
never compare precision across different K.

**Recommendation: `narrow-10-8-3` is the better operating point on this
corpus** — same recall, same MRR, best precision, and **2.8× faster**
(185 ms vs 523 ms). The default of 20/18/5 is kept as shipped because it leaves
headroom for a larger corpus, where the relevant chunk will not always sit in
the top 10. For this demo, narrow is strictly better.

---

## Unanswerable questions — does it refuse?

7 questions have no answer in the knowledge base, several deliberately chosen as
*near misses* (levothyroxine dosing, where thyroid disease is mentioned only as
a risk factor; COVID vaccines, where flu vaccination is covered; insulin
titration, where insulin's role is explained but no product label exists).

**Result: the system declined to answer 7 of 7 (100%)**, producing the required
sentence — *"The available documentation does not contain enough information to
answer this question."* — and then correctly describing what the retrieved
sources *do* cover. Verified with live Gemini calls via
`python scripts/evaluate.py --abstention`.

**But a retrieval score threshold alone would NOT be safe:**

| Group | n | Mean top-1 rerank score | Boundary |
| --- | ---: | ---: | ---: |
| Answerable | 44 | **+3.626** | min **−3.579** |
| Unanswerable | 7 | **−4.333** | max **+0.681** |

The means separate cleanly (+3.6 vs −4.3), but **the ranges overlap**: the
worst answerable question scores −3.58 while the best unanswerable one scores
+0.68. Any cutoff placed between them would either reject real questions or
admit out-of-scope ones.

**This is the most defensible finding in the project.** Retrieval confidence is
a *useful signal but not a sufficient guard* — the grounding rules in the
system prompt are what actually produce the refusal, and the citation verifier
is what confirms the model did not invent a source to justify itself. Anyone
who claims a score threshold solves hallucination has not measured the overlap.

---

## Tier comparison — and the most counterintuitive result in the project

A third tier was added: **`wikipedia_general`**, 10 curated medical Wikipedia
articles (Vaccine, Antimicrobial resistance, Immune system, Public health,
Epidemiology, …) cleaned from raw wikitext. It is deliberately the messiest,
loosest-structured source in the corpus, against two hand-written tiers.

Per-tier retrieval, K=5, answerable questions only:

| Tier | n | BM25 Recall/Prec | Vector Recall/Prec | Hybrid Recall/Prec | Hybrid+RR Recall/Prec |
| --- | ---: | ---: | ---: | ---: | ---: |
| `patient_facing` | 18 | 1.000 / 0.644 | 1.000 / 0.800 | 1.000 / 0.767 | 1.000 / 0.700 |
| `clinical_reference` | 19 | 1.000 / **0.526** | 1.000 / 0.916 | 1.000 / 0.800 | 1.000 / 0.863 |
| `wikipedia_general` | 12 | 1.000 / **0.783** | 1.000 / 0.883 | 1.000 / 0.867 | 1.000 / 0.850 |
| `cross_tier` | 10 | 0.850 / 0.720 | 0.850 / 0.940 | 0.850 / 0.940 | 0.900 / 0.880 |

**Recall is 1.000 on every single-tier group for every method.** The messy
Wikipedia prose is retrieved exactly as reliably as the clean hand-written
documents. Only the cross-tier (multi-document) questions fall short. So the
answer to "does the tier's structure hurt retrieval?" is: **no, not for recall.**

### The counterintuitive part

**BM25's precision is BEST on Wikipedia (0.783) and WORST on drug labels
(0.526)** — the exact opposite of what the design rationale predicts. Drug
labels are full of rare literal tokens (`eGFR`, `875 mg`, `aliskiren`), which is
supposedly where lexical search shines.

Digging into which retriever ranks relevant chunks higher (top-20 lists, before
fusion):

| Tier | relevant chunks | missed by BM25 | missed by vector | BM25 ranked higher |
| --- | ---: | ---: | ---: | ---: |
| `patient_facing` | 123 | 19 (15%) | 3 | 22.8% |
| `clinical_reference` | 192 | **50 (26%)** | 3 | 24.0% |
| `wikipedia_general` | 101 | **13 (13%)** | 2 | **26.7%** |
| `cross_tier` | 131 | 48 (37%) | 4 | 25.2% |

BM25 misses **twice as many** relevant chunks on drug labels (26%) as on
Wikipedia (13%), and it is on Wikipedia that it most often out-ranks the
bi-encoder (26.7%).

### Why — measured, not assumed

The explanation is **IDF, and it is testable**. Measuring vocabulary
distinctiveness across the corpus:

| Tier | docs | Mean pairwise Jaccard overlap | Mean IDF | Tokens in *every* doc |
| --- | ---: | ---: | ---: | ---: |
| `patient_facing` | 9 | 0.152 | 2.430 | 25 |
| `clinical_reference` | 9 | **0.234** | **2.379** | **58** |
| `wikipedia_general` | 10 | **0.136** | **2.647** | 30 |

The nine drug labels share **58 tokens in common across every single one** —
`administration`, `adverse`, `contraindications`, `discontinue`, `dosage`,
`patients`… They are structurally near-identical documents, which is exactly
what makes them nice to chunk and terrible for BM25: the shared skeleton has
very low IDF, so a query like *"what is the maximum daily dose"* matches the
"Dosage and Administration" section of **all nine drugs** roughly equally. The
rare tokens do help, but they are a small fraction of each chunk.

Wikipedia articles are the opposite — topically distinct, minimal shared
structure (lowest Jaccard 0.136, highest IDF 2.647). "Herd immunity",
"epidemiology" and "Recommended Dietary Allowance" each appear in exactly one
article, so lexical matching is close to unambiguous.

**The reportable lesson: BM25's usefulness depends on how much documents differ
from each other, not on how "technical" they look.** Highly templated corpora —
drug labels, legal contracts, financial filings, API docs — are the *worst* case
for sparse retrieval despite being full of precise terminology, because the
template dominates the term statistics.

*One honest caveat:* the Wikipedia tier's 30 shared tokens are mostly my own
provenance header (`cc`, `4.0`, `adapted`, `curated`, `https`), not article
content. Real shared vocabulary there is lower still, so the effect is if
anything understated.

### Which half carries the Wikipedia tier?

**The bi-encoder still does most of the work everywhere** — it ranks relevant
chunks higher 73–77% of the time and misses almost nothing (2–4 chunks per
tier). But BM25's contribution is *highest* on Wikipedia (26.7% of relevant
chunks ranked higher) and its coverage there is best (only 13% missed). If you
were to drop one retriever per tier, BM25 is most defensible on Wikipedia and
least defensible on the drug labels.

---

## The one question everything fails: a vocabulary gap

Exactly one answerable question is missed by every configuration tried — **q39**,
the only reason recall is 0.989 rather than 1.000:

> *"I have asthma and need a painkiller. Which common painkiller might trigger
> an attack?"*
> Expected: `patient_facing/asthma` + `clinical_reference/ibuprofen`.
> Retrieved: `patient_facing/asthma` + `patient_facing/migraine`. Recall 0.50.

**Root cause: the word "painkiller" appears nowhere in the corpus.** The answer
is genuinely present — `asthma.md` lists *"aspirin and other NSAIDs in sensitive
people"* among triggers, and `ibuprofen.md` contraindicates it after *"asthma,
urticaria or other allergic-type reaction"* — but the bridging vocabulary is
"NSAID" and "analgesic", never "painkiller".

Both retrievers fail for their own characteristic reason:

- **BM25** has *zero* lexical overlap. "Painkiller" is not a token in the index,
  so the sparse half contributes nothing at all.
- **The bi-encoder** cannot make the two-hop jump painkiller → NSAID → ibuprofen
  *across a document boundary*. It gets as far as "medication-related" and
  returns `migraine.md`, which does discuss analgesics.

Rewriting the same question with the corpus's own vocabulary retrieves
`ibuprofen.md` immediately:

| Query | ibuprofen found? |
| --- | --- |
| "I have asthma and need a **painkiller**..." | **no** |
| "Which **NSAID** should be avoided in asthma?" | **yes** |

**I left this failing rather than adding the word "painkiller" to the corpus.**
Editing source documents so they match the test set would raise recall to 1.000
and measure nothing. The failure is the useful artefact: it is a clean,
reproducible demonstration that hybrid retrieval does not solve vocabulary
mismatch, only *lexical* and *semantic* mismatch separately. Closing this gap
needs a different mechanism — query expansion with synonyms, or an LLM rewriting
the query into domain vocabulary before retrieval.

---

## What I would do next

1. **Grow the corpus.** At 18 documents, metrics are near ceiling (recall 0.977
   for *every* method) and differences between methods are one or two
   questions wide. The relative ordering is meaningful; the absolute values are
   not, and they compress the very differences the hybrid exists to exploit.
2. **Add chunk-level relevance labels.** Document-level judgements cannot
   distinguish "found the right document" from "found the right paragraph",
   which is what precision should really measure.
3. **Ship `narrow-10-8-3`** unless the corpus grows past a few hundred
   documents.
4. **Measure answer quality, not just retrieval.** Faithfulness and
   answer-relevance scoring would close the loop; right now generation quality
   is guarded by the citation verifier and inspected by eye.
5. **Add query expansion** to close the vocabulary gap above — a synonym layer
   or an LLM query rewrite is the only mechanism that would fix q39, and it is
   the single highest-value addition this pipeline is missing.

---

# Reliability Improvements

Five targeted changes, each evaluated independently. **Three of the five made no
measurable difference on this corpus**, and that is reported here rather than
buried — a null result on a small clean corpus is information, and claiming
otherwise would be the easiest thing in this document to catch.

| # | Change | Verdict |
| --- | --- | --- |
| 8.1 | Convex-combination fusion alongside RRF | **Beat RRF** (without reranker) — with a caveat |
| 8.2 | Sweep RRF `k`, convex `alpha`, reranker pool | **`k` inert; pool 20→10 is free** |
| 8.3 | Lost-in-the-middle context reordering | **No measurable effect** at this context size |
| 8.4 | Corrective-RAG relevance gate | **Works: 43% of refusals, 0 false blocks** |
| 8.5 | Answer-consistency check | **Verdicts fully stable; citation sets drift** |

---

## 8.1 + 8.2 — Fusion method, parameters, and pool size

Full tables: [`FUSION_AND_POOL.md`](FUSION_AND_POOL.md) (with reranker) and
[`FUSION_AND_POOL_NORERANK.md`](FUSION_AND_POOL_NORERANK.md) (fusion measured
directly).

### The finding that matters: the reranker erases fusion tuning

Scored **with the reranker**, every fusion setting gives an identical result:

| rrf_k | Recall@5 | Precision@5 | MRR |
| --- | ---: | ---: | ---: |
| 10 / 30 / 60 / 100 | 0.983 | 0.814 | 0.966 |

All four values of `k` are the same to three decimals. Not "close" — identical.

The cause is visible in sweep C: **pool recall is 1.000 at every pool size
tested (10, 20, 40)**. Every relevant document already reaches the reranker
regardless of how fusion ordered them, and the cross-encoder then re-sorts
everything from scratch. Fusion decides *which* candidates enter the pool; when
the pool always contains everything relevant, its ordering is discarded.

**So tuning `rrf_k` or `alpha` is wasted effort as long as reranking is on.**
That is worth knowing before spending a day on it.

### Without the reranker, fusion tuning does matter — and convex wins

Re-running with `--no-rerank` isolates fusion quality:

| Fusion | Recall@5 | Precision@5 | MRR |
| --- | ---: | ---: | ---: |
| RRF k=10 | 0.966 | 0.820 | 0.983 |
| RRF k=60 *(default)* | 0.975 | 0.827 | 0.983 |
| RRF k=100 | 0.975 | 0.831 | 0.983 |
| Convex alpha=0.0 *(BM25 only)* | 0.975 | 0.647 | 0.918 |
| Convex alpha=0.3 | 0.975 | 0.766 | 0.963 |
| Convex alpha=0.5 *(default)* | 0.975 | 0.824 | 0.983 |
| **Convex alpha=0.7** | **0.983** | **0.864** | **0.992** |
| Convex alpha=1.0 *(vector only)* | 0.975 | 0.878 | 1.000 |

**Convex combination at alpha=0.7 beats RRF k=60 on every metric** — recall
0.983 vs 0.975, precision 0.864 vs 0.827, MRR 0.992 vs 0.983. It is the only
configuration in the study to reach 0.983 recall without a reranker.

**The caveat that must be stated with it:** alpha=0.7 was selected by testing
five values against the same 59 questions it is scored on. That is tuning on the
test set. RRF's k=60 came from the original paper and was never tuned here.
Comparing a fitted parameter against an unfitted one and declaring the fitted
one better is not a fair fight, and on a 59-question set the gap (0.983 vs
0.975) is **one question**.

RRF also keeps two structural advantages the table cannot show: it needs no
tuning when the corpus changes, and it has no candidate-set dependence — convex
normalization is computed over whatever candidates were retrieved, so the same
document scores differently when `top_k` changes (there is a unit test pinning
this in `tests/test_rrf.py`).

**Decision: RRF stays the default.** Convex is available via
`FUSION_METHOD=convex` and `CONVEX_ALPHA=0.7`, and on this corpus without a
reranker it is genuinely better. With a reranker the choice is irrelevant.

### BM25 hurts precision at every weight — measured

The alpha sweep is also the cleanest measurement of the earlier tier finding.
Precision rises monotonically as weight shifts from BM25 to dense:

    alpha 0.0 -> 0.647    alpha 0.5 -> 0.824    alpha 1.0 -> 0.878
    alpha 0.3 -> 0.766    alpha 0.7 -> 0.864

Every increment of BM25 weight costs precision. The sparse half earns its place
on recall and on robustness to rare tokens, not on precision.

### Pool size: 20 → 10 is free

| Pool | Pool recall | Recall@5 | Precision@5 | ms/query |
| --- | ---: | ---: | ---: | ---: |
| **10** | 1.000 | 0.983 | **0.820** | **231.6** |
| 20 *(default)* | 1.000 | 0.983 | 0.803 | 580.7 |
| 40 | 1.000 | 0.983 | 0.800 | 1009.9 |

**Pool recall is already 1.000 at 10 candidates**, so a larger pool cannot
improve anything — it can only add noise for the reranker to sift. Halving the
pool is **2.5× faster with slightly better precision and identical recall**.
This independently reproduces the earlier Experiment C result by a different
route.

---

## 8.3 — Lost-in-the-middle reordering: no measurable effect

Implemented per Liu et al. (2023), *Lost in the Middle: How Language Models Use
Long Contexts*: the strongest chunk is placed first, the second-strongest last,
the third second, alternating inward, so the weakest material lands in the
middle where LLM attention is weakest. For five chunks the prompt order becomes
`[1, 3, 5, 4, 2]`.

Three previously hand-tested questions were re-run under both orderings:

| Question | Same sources cited? | Substantive difference? |
| --- | --- | --- |
| Metformin eGFR + contrast scan | yes | no — same thresholds, same protocol |
| Cold vs flu, do antibiotics help | yes | no |
| Herd immunity | yes | no |

**Verdict: no observable improvement.** Answers differed only in wording and
length (278 vs 296 words on the metformin question); every factual claim and
every cited source was identical.

**Why, and why it was kept anyway.** The effect Liu et al. measured appears in
contexts of tens of thousands of tokens with a fact buried among many
distractors. This pipeline sends **five blocks, ~7,000 characters** — small
enough that nothing is meaningfully "in the middle". The reordering costs one
list operation and cannot hurt, so it stays on as cheap insurance for a larger
`FINAL_TOP_K`; but claiming it improved answers here would be unsupported.
`CONTEXT_ORDERING=score_sorted` restores plain best-first for comparison.

---

## 8.4 — Relevance gate: works, and is deliberately conservative

Before the LLM is called, the top reranked chunk's score is checked against
`RELEVANCE_THRESHOLD` (default **-6.0**). Below it, the pipeline refuses **in
code** and never calls the model.

Measured across all 66 questions:

| Threshold | Blocks answerable | Catches unanswerable |
| --- | ---: | ---: |
| -6.0 *(default)* | **0 of 59 (0%)** | **3 of 7 (43%)** |
| -4.0 | 0 (0%) | 3 (43%) |
| -3.0 | 1 (2%) | 4 (57%) |
| -2.0 | 3 (5%) | 5 (71%) |
| -1.0 | 6 (10%) | 6 (86%) |

**The gate never blocks an answerable question, and catches 43% of out-of-scope
ones before any API call.** It fires on the three most clearly out-of-scope
questions (warfarin INR -8.86, chemotherapy -7.34, COVID vaccines -7.24) and
correctly stands aside for near-misses that score higher.

**The two refusal paths visibly do different work**, which is the strongest
argument for having both. In the consistency run:

- `q47` (chemotherapy) → **refused by the gate**, 5 runs of 5, no LLM call made.
- `q50` (insulin glargine, the hardest near-miss at -3.60) → **passed the gate**
  and was refused by the **LLM** instead, 5 runs of 5.

Neither layer alone catches both. Raising the threshold to -2.0 would catch 71%
of unanswerable questions but start refusing 5% of answerable ones — the wrong
trade when the prompt already handles the remainder. Every trigger is logged as
`RELEVANCE_GATE_TRIGGERED`, distinct from LLM-decided refusals, so the split is
countable in `logs/clinicalrag.log`.

---

## 8.5 — Consistency: verdicts stable, citation sets drift

Five questions × 5 runs = 25 live calls at **temperature 0.1**. Full report:
[`consistency_report.md`](consistency_report.md).

| Question | Verdict across 5 runs | Sources |
| --- | --- | --- |
| `q20` metformin eGFR (numeric) | ANSWERED ×5 | 2 different sets |
| `q52` herd immunity (conceptual) | ANSWERED ×5 | 2 different sets |
| `q38` BP medicines (cross-tier) | ANSWERED ×5 | 3 different sets |
| `q47` chemotherapy (unanswerable) | REFUSED by gate ×5 | same every run |
| `q50` insulin glargine (near-miss) | REFUSED by LLM ×5 | same every run |

**The verdict never flipped once in 25 runs.** No question was answered on one
run and refused on another — which is the failure that would actually matter,
since it would mean the system's willingness to answer a clinical question was
a coin toss.

**Citation sets did drift on 3 of 5 questions**, varying by 1–2 citations (`q38`
cited 4, 2, 3, 2, 2 sources across its five runs). Retrieval is deterministic —
the same five chunks were retrieved every time — so this is purely the model
choosing how many of them to lean on. All cited sources were correct on every
run; the variation is in *how many*, not *which documents*.

Temperature 0.1 is doing the work here: near-greedy decoding is why verdicts are
stable, and it is the right default for an extraction task. Raising it would
destabilise both columns.

---

## What these five changes actually bought

Honestly summarised, for an interview:

1. **The measurable win is the pool size** — 2.5× faster for free, found by
   measuring pool recall rather than guessing.
2. **The most useful negative result is that reranking makes fusion tuning
   pointless.** That saves anyone reading this from tuning `rrf_k`.
3. **The relevance gate is real defence in depth** — it and the prompt catch
   different questions, demonstrated rather than assumed.
4. **Lost-in-the-middle reordering is theoretically right and practically
   inert here.** Kept because it is free, not because it helped.
5. **Convex fusion beat RRF, but on a tuned parameter against an untuned one,
   by one question.** Not enough to change the default.

---

# Diagnosed bug: the missing treatment drug

A reported failure, traced to root cause before anything was changed. Worth
reading as a worked example of diagnosing a retrieval bug rather than guessing
at it — the first two plausible explanations were both wrong.

## The report

> **"What is hypertension, why does it increase the risk of heart problems, what
> medication is typically used to manage it, and is it connected to stroke
> risk?"**
>
> The Clinical Reference section cited NSAID / drug-interaction content from the
> Lisinopril document, but never surfaced Lisinopril's own *Indications*
> content — "indicated for the treatment of hypertension" — which is the direct
> answer to the medication part of the question.

The system answered a neighbouring sub-topic instead of the one asked.

## Diagnosis (no code changed at this stage)

### (a) Is it a recall problem? **No.**

The target chunk `clinical_reference/lisinopril::1` is present in both candidate
pools and reaches the reranker:

| Stage | Result |
| --- | --- |
| Chunking | `Indications and Usage` is its **own 92-token chunk**, not merged with Drug Interactions — section-aware chunking working as designed |
| Dense retrieval | rank **11** of `vector_top_k=20` — inside the pool |
| BM25 retrieval | rank **9** of `bm25_top_k=20` — inside the pool |
| RRF fusion | fused rank **7** of 31, score 0.02858 |
| Reranker pool | reaches it (`rerank_candidates=18`) |

Raising `top_k` would have changed nothing. **Recall was never the problem.**

### (b) Is it a reranking problem? **Yes — and this is the root cause.**

The cross-encoder scored the chunks like this:

| # | Rerank | Document | Section |
| ---: | ---: | --- | --- |
| 3 | −1.94 | ibuprofen | Warnings and Precautions |
| 4 | −3.54 | atorvastatin | Indications and Usage |
| 6 | −3.81 | **lisinopril** | **Drug Interactions** ← what got cited |
| 8 | **−4.77** | **lisinopril** | **Indications and Usage** ← the actual answer |

The direct answer scored **0.96 lower than the interaction content from the same
document**, and fell below the −3.0 tier threshold, so it never reached the
prompt.

**But the cross-encoder is not blind to Indications chunks in general.** Scoring
that same chunk against a single-intent phrasing:

| Query phrasing | Indications | Drug Interactions |
| --- | ---: | ---: |
| The reported four-part question | **−4.77** | −3.81 |
| "What medication is used to treat hypertension?" | **+3.77** | −2.43 |
| "Which drug is indicated for high blood pressure?" | **+1.66** | −7.14 |
| "What is lisinopril indicated for?" | **+9.29** | +0.15 |

Same chunk, same model. Asked one thing, it scores **+3.77** and wins by 6.2
points. Asked four things at once, it scores **−4.77** and loses.

**Root cause: multi-intent query dilution.** A cross-encoder scores
whole-query against whole-passage. When a question bundles four sub-questions
(*what is it / why heart risk / what medication / stroke link*), a passage with
broad shallow overlap across several sub-questions outscores a passage that
answers exactly one of them precisely. The Drug Interactions chunk contains
"increase" and "risk"; the ibuprofen Warnings chunk contains hypertension, heart
failure and risk. Both look *more* relevant to the query as a whole than the
chunk that actually answers the medication question.

### (c) Is it vocabulary mismatch? **No.**

BM25 found it — rank 9 — on three shared tokens (`hypertension`, `heart`,
`used`). Dense retrieval found it too, at rank 11. Both halves of the hybrid
worked. The failure is downstream of retrieval entirely.

## The fix

Matching the diagnosed cause: a **metadata-aware boost**, implemented as an
explicit, logged, config-driven rule in `src/reranker.py` — never a silent tweak.

```
if the query asks for a treatment              (wants_treatment_info)
   and the chunk's section starts with
   "Indications" or "Dosage"                   (ANSWER_SECTIONS)
   and the chunk shares a content word
   with the query                              (guard against wrong drug)
then  rerank_score += SECTION_BOOST  (+2.0, logged)
```

Three deliberate constraints:

1. **Narrow intent detection.** It fires only when the question explicitly asks
   which drug or treatment is used — not merely because a drug is named. So
   *"What are the adverse reactions of ibuprofen?"* gets **no** boost, and its
   Indications section is not promoted over the adverse-reaction content it
   actually asked for. Verified against 13 positive and negative phrasings with
   zero false positives and zero false negatives (`tests/test_context_and_gate.py`).
2. **Content-word guard.** An Indications section from an unrelated drug is not
   promoted just because the question said "medication".
3. **Small and auditable.** +2.0 was chosen to lift the observed case (−4.77 →
   −2.77) past the tier threshold and past Drug Interactions (−3.81) — not large
   enough to rescue a chunk the cross-encoder genuinely rated poorly.
   `rerank_base_score` and `rerank_boost` are stored separately so the trace
   shows exactly what the rule changed, and every application logs
   `SECTION_BOOST applied`.

## Verification

**The reported question, after the fix** — the Clinical Reference section now
opens with the direct answer:

> "The clinical documentation indicates that lisinopril is an
> angiotensin-converting enzyme (ACE) inhibitor indicated for the treatment of
> hypertension in adults and paediatric patients 6 years of age and older to
> lower blood pressure [3]."

The NSAID interaction content is still present, now as supporting detail rather
than as the whole section.

**No regression.** Every metric on the full evaluation set is **identical** with
the boost on and off:

| Method | Recall@5 | Precision@5 | MRR | Hit@5 |
| --- | ---: | ---: | ---: | ---: |
| Hybrid + Rerank, boost ON | 0.983 | 0.814 | 0.966 | 1.000 |
| Hybrid + Rerank, boost OFF | 0.983 | 0.814 | 0.966 | 1.000 |

Worth being precise about why: the eval metrics are **document-level**, and the
bug was **section-level** — the right document was always retrieved, just the
wrong section of it. Document-level metrics are structurally incapable of seeing
this class of bug. That is a limitation of the evaluation, not evidence the fix
does nothing, and it is the reason the fix needed a hand-written regression case.

**Other medication questions still work:**

| Question | Expected document | Present after fix |
| --- | --- | --- |
| q43 first medicine for type 2 diabetes | metformin | yes (Indications boosted) |
| q42 acute migraine + triptan dosing | sumatriptan | yes (Indications + Dosage boosted) |
| q40 which reflux medicine before a meal | omeprazole | yes, after widening intent detection |

q40 initially failed — but it was **not** a regression: the intent pattern did
not match *"medicine **must be** taken"*, so the boost never fired. Widening the
noun-to-verb gap fixed it without introducing any false positive.

## Permanent regression guard

The exact reported question is now **q67** in `evaluation/eval_dataset.json`,
with all three expected documents and a note recording the diagnosis. It
currently scores **recall 1.000**, and the Lisinopril Indications chunk is
confirmed present in the selected context.

## What this cost

The honest limitation: on this question the boost also promotes
**atorvastatin's** Indications section (−3.54 → −1.54), which now outranks
lisinopril (−2.77). A uniform boost cannot distinguish the two, and both are
Indications sections mentioning query terms. It is defensible here — atorvastatin
is indicated to reduce stroke risk, which the question explicitly asks about —
but on a question where only one drug is relevant, the boost widens the net
rather than sharpening it. Separating them would need term-level matching
between the query's condition and the chunk's indication list, which is a
larger change than the bug warranted.

---

# Contextual chunk prefixing: implemented, measured, and NOT the fix

An attempted root-cause fix that **did not achieve its goal**. Recorded in full
because the measurement is the useful part — including a regression it caused.

## The hypothesis

> clinical_reference documents share identical section vocabulary across all 9
> drug labels. BM25 rewards rare terms, so shared headers give near-zero signal.
> Lisinopril scored BM25 rank 18/20 on a direct question about it. Prefix every
> chunk with `"{title}. {section}. {body}"` before indexing, giving BM25
> something genuinely rare to match on ("Lisinopril").

## Why the premise was already false

Checked before implementing: **the prefix already existed.** Chunk text was
already `"LISINOPRIL - Tablets, Oral - Indications and Usage\n\n{body}"`, and
`lisinopril` was already a BM25 token in that chunk.

Lisinopril's BM25 rank 18 was never caused by the drug name being missing from
the index. It was caused by the **query** — *"What medication is used to treat
high blood pressure?"* — containing no drug name to match. You cannot lexically
match a term the user did not say. This is the vocabulary-mismatch category, and
no amount of index-side prefixing addresses it.

**Confirmed by the result: BM25 ranks did not move at all.**

| Document | BM25 rank before | after |
| --- | ---: | ---: |
| lisinopril | r18 | **r18** |
| sertraline | r13 | **r13** |
| omeprazole | r8 | **r8** |
| atorvastatin | r6 | **r6** |

## What was implemented anyway

The genuinely useful half of the request: `Chunk.text` (bare body, shown to the
LLM) is now separated from `Chunk.indexed_text` (`"{title}. {section}. {body}"`,
used for embedding, BM25 and reranking). Previously the LLM saw the
`"TITLE - Section"` header repeated on every context block — redundant noise it
had to read past. That part is a real improvement and is kept.

## Measured effect (both configurations with USE_SECTION_BOOST=false)

| Tier | Before, mean | After, mean | Δ | After, min |
| --- | ---: | ---: | ---: | ---: |
| clinical_reference | 2.38 | 2.43 | **+0.05** | **−1.37** |
| patient_facing | 6.28 | 6.63 | +0.35 | 4.34 |
| wikipedia_general | 7.31 | 7.62 | +0.31 | 5.38 |

**The tier it was meant to fix moved by +0.05.** The two tiers that were already
fine improved slightly. The gap did not narrow.

### The two target documents — the stated success criterion

The requirement was positive scores with real margin, from indexing alone:

| Document | Before (boost off) | After | Δ | Met criterion? |
| --- | ---: | ---: | ---: | --- |
| omeprazole | −0.77 | **−1.37** | −0.60 | **No — worse** |
| albuterol | −0.18 | **−0.16** | +0.02 | **No — still negative** |
| sertraline | +0.12 | −0.08 | −0.20 | No — went negative |
| atorvastatin | +0.70 | +0.62 | −0.08 | No change |

**Reported as not complete, per instruction.** Both remain negative. The boost
was not silently re-enabled.

## The actual root cause: list dilution, not IDF

Scoring the omeprazole *Indications* chunk against *"What drug treats acid
reflux?"* under different framings:

| Variant | Score |
| --- | ---: |
| Full prefix + section + body (**current**) | **−1.37** |
| Bare body, no prefix | −0.63 |
| Drug name only + body | −0.83 |
| Just the GERD bullet, alone | −2.77 |
| **Drug name + the GERD bullet alone** | **+2.87** |

The chunk is a 7-item bulleted list of indications; GERD is one bullet. The
cross-encoder scores whole-query against whole-passage, so **six irrelevant
bullets dilute the one that answers the question.** Isolate the right bullet and
the score jumps 4.2 points.

Across all four weak documents, per-bullet scoring wins decisively in three:

| Document | Current (full prefix) | Best single bullet | bullets |
| --- | ---: | ---: | ---: |
| omeprazole | −1.37 | **+3.24** | 7 |
| albuterol | −0.16 | **+2.26** | 2 |
| atorvastatin | +0.62 | **+3.73** | 4 |
| sertraline | −0.08 | −0.36 | 6 |

Note also that the prefix is **actively harmful to the reranker in 4/4 cases** —
bare body beats prefixed every time.

## But removing the prefix from the reranker is worse overall

Tested (`RERANK_ON_INDEXED_TEXT=false`):

| Tier | Prefixed | Bare body | Δ |
| --- | ---: | ---: | ---: |
| clinical_reference | 2.43 | 2.23 | −0.20 |
| patient_facing | **6.63** | **3.12** | **−3.51** |
| wikipedia_general | 7.62 | 7.21 | −0.40 |

It rescues the weak clinical documents by +0.5 to +0.8 but **destroys
patient_facing** and pushes `migraine` negative. That is trading one tier's
reliability for another's, so the prefix stays on the reranker.

## Regression this change caused

**q67 — the permanent regression guard from the step-10 diagnosis — now fails.**

| Configuration | q67 recall | Lisinopril *Indications* in prompt |
| --- | ---: | --- |
| Before this change, boost ON | 1.000 | yes |
| After, boost OFF (current default) | **0.667** | **no** |
| After, boost ON (legacy) | **0.667** | **no** |

The reranker input changed from `"TITLE - Section\n\n{body}"` to
`"TITLE. Section. {body}"`. That formatting difference alone was enough to drop
the lisinopril *Indications* chunk below the cut — and the section boost no
longer rescues it either. The step-10 bug is back.

## Fragility stress test (step 4)

Each weak document asked three ways. **Scores swing violently**, and two
rephrasings fail outright:

| Document | Range | Spread | Failures |
| --- | --- | ---: | --- |
| omeprazole | −8.87 … +2.55 | **11.42** | *"Name a treatment for heartburn"* → **−8.87 FAIL** |
| albuterol | −9.53 … −0.01 | **9.52** | *"What drug opens the airways quickly?"* → **−9.53 FAIL** |
| atorvastatin | −0.99 … +7.20 | 8.19 | none |
| sertraline | −0.08 … +4.16 | 4.24 | none |

Dense retrieval still found both failures (ranks r3 and r2) — **it is the
reranker that collapses**, not retrieval. A spread of 9–11 points on synonymous
questions means these documents are not reliably retrievable; passing one fixed
wording proves very little.

## What to try next

In order of expected value:

1. **List-aware chunking.** Split enumerated `Indications` / `Contraindications`
   lists so each item becomes its own chunk (with the document title prefixed).
   The data predicts +3 to +4 points for omeprazole, albuterol and atorvastatin.
   The catch, measured: **sertraline gets worse** (−0.36 vs +0.70), because its
   query spans two conditions listed in different bullets. So this needs a
   hybrid — keep both the whole-section chunk *and* per-item chunks, and let
   retrieval choose. That increases chunk count and needs its own evaluation.
2. **Query expansion** before retrieval. Would address both this and the step-10
   vocabulary gap, and is the only approach that helps when the user says
   "heartburn" and the label says "gastro-oesophageal reflux disease".
3. **A reranker better suited to list-structured text.** `ms-marco-MiniLM-L-6-v2`
   is trained on web passages; drug-label enumerations are out of distribution.

## Honest status

- Display separation: **done and kept** — a real improvement.
- BM25 discrimination: **unchanged**, because the premise was already satisfied.
- clinical_reference gap: **not closed** (+0.05).
- omeprazole and albuterol: **still negative**, criterion not met.
- q67: **regressed**, and the boost no longer masks it.
- All 28 documents still clear the relevance gate on their original phrasing,
  but the stress test shows that is thin protection.

---

# Known Limitation: intra-document section selection on bundled questions

> **Status (step 21): addressed by query decomposition.** Bundled questions
> went from 5/8 to **7/8** at the prompt level, with no regressions. q67, the
> originating case below, is fixed. q43 still fails, because it is a two-hop
> question outside a non-iterative layer's reach. See the last section of this
> file and [`DECOMPOSITION.md`](DECOMPOSITION.md). The analysis below is kept as
> written; it is the diagnosis the fix was built from.

A measured, scoped limitation. Not a bug introduced by this implementation, and
deliberately **not** patched — the previous four attempts to patch adjacent
symptoms each fixed one failure pattern while worsening its opposite.

## What it is

On a question bundling several sub-intents, the reranker reliably finds the
right **document** but can select the wrong **section** within it.

The originating case, q67:

> *"What is hypertension, why does it increase the risk of heart problems, what
> medication is typically used to manage it, and is it connected to stroke
> risk?"*

The retrieved lisinopril chunk was **Drug Interactions** (−3.97), not
**Indications and Usage** (−5.13) — which is the chunk that literally answers
the medication sub-question. Document-level recall scores this 1.000 and cannot
see the defect at all.

## Measured extent

16 questions carry `required_sections` assertions, split into two groups. The
expected section for each was verified by grepping the source documents, so the
expectation is grounded in where the answer actually lives, not inferred from
what the retriever returned.

| Group | n | Right document | Right section | **Correct-document-wrong-section** |
| --- | ---: | ---: | ---: | ---: |
| `control_single` (one sub-intent) | 8 | 8/8 | **8/8** | **0/8 — 0%** |
| `bundled_multi` (2+ sub-intents) | 8 | 8/8 | 6/8 | **2/8 — 25%** |

**The control group's 0% is the important half of this result.** It rules out a
general reranking weakness: on single-intent questions the cross-encoder picks
the right section every time. The failure appears only when a query carries
multiple intents.

The two failures move in **opposite directions**, which rules out a systematic
bias toward any particular section type:

| Question | Required | Retrieved instead |
| --- | --- | --- |
| q43 "first medicine for type 2 diabetes **and how is it dosed**" | Dosage | Indications and Usage |
| q67 four-part hypertension question | Indications | Drug Interactions |

## Why it happens

A cross-encoder scores **whole query against whole passage** and emits a single
relevance logit. It has no representation of "this passage answers sub-question
3 of 4". When a query bundles four asks, a passage with broad shallow overlap
across several of them outscores a passage that answers exactly one of them
precisely.

Measured directly on the q67 chunk, the same cross-encoder handles it correctly
when the query carries one intent:

| Query phrasing | Lisinopril *Indications* score |
| --- | ---: |
| The bundled four-part question | **−5.13** |
| "What medication is used to treat hypertension?" | **+3.77** |
| "What is lisinopril indicated for?" | **+9.29** |

Same chunk, same model, same index. The model is not blind to the passage; the
**query** dilutes the signal.

## This is a general limitation, not an implementation defect

Single-vector relevance scoring over a multi-intent query is a known weakness of
the cross-encoder reranking architecture, not of this codebase. `ms-marco-
MiniLM-L-6-v2` is trained on MS MARCO, where queries are short and
single-intent; a four-clause clinical question is out of distribution for it.
Any system that scores one query against one passage and reduces the result to
one number inherits this. It is the same mechanism as the list-dilution finding:
relevance concentrated in part of the input gets averaged away.

## Proposed fix — future work, not attempted

**Query decomposition.** Split a bundled question into its constituent
sub-queries, retrieve independently for each, then merge per detected sub-intent
before reranking:

```
"What is hypertension, why does it raise heart risk,
 what medication treats it, is it linked to stroke?"
        |
        +--> "What is hypertension?"              -> retrieve + rerank
        +--> "Why does hypertension raise heart risk?" -> retrieve + rerank
        +--> "What medication treats hypertension?"    -> retrieve + rerank
        +--> "Is hypertension linked to stroke risk?"  -> retrieve + rerank
        |
        +--> merge, keeping the best chunk per sub-intent
```

Each sub-query is single-intent, which is the regime where the control group
shows 0% failure. The measured evidence supports it: the same chunk scores
+3.77 under the isolated medication sub-query versus −5.13 under the bundle.

**Not attempted here, deliberately.** It needs an LLM call per query to
decompose (adding latency and cost to every question), a merge policy, and its
own evaluation. It is a design change, not a patch, and this project has already
demonstrated that patching adjacent symptoms produces regressions elsewhere.

> *Step 21, in hindsight:* the first premise turned out false. Regex rules
> decompose every question in the evaluation set, so no per-query LLM call is
> needed, and single-intent questions pay nothing. The other two premises held.
> The merge policy took three measured iterations, and the layer needed its own
> evaluation, which found two regressions before they shipped.

## This does NOT affect safety-critical behaviour

Verified separately and unaffected:

- **Insufficient-information refusal** — 4/7 unanswerable questions refused in
  code by the relevance gate, identical to the original behaviour; the rest are
  caught by the grounding prompt.
- **Reporting-not-recommending phrasing** — the Clinical Reference section still
  reports what documents state and still ends with the mandated sentence.
- **Citation verification** — every `[n]` is still resolved against blocks
  actually present; hallucinated citations are still detected.

The failure mode is an answer that is **less complete** than it should be — it
cites a real, correctly-attributed passage from the right document, just not the
most relevant passage in it. It is not an unsafe, fabricated, or
recommendation-shaped answer. That distinction is why this is documented as a
scoped quality limitation rather than treated as a defect requiring a fifth
patch.

---

# Query decomposition — iterative multi-step retrieval (step 21)

Full write-up: [`DECOMPOSITION.md`](DECOMPOSITION.md). Raw numbers:
[`decomposition.json`](decomposition.json). Reproduce with
`python scripts/decomposition_eval.py` (no API calls).

## What it is — stated precisely, because the scope claim depends on it

A **deterministic, fixed-step** layer: *decompose → retrieve per sub-question →
merge*. It is **not an autonomous agent**. Every step is pre-defined and runs in
the same order every time, with no independent tool selection, no open-ended
reasoning loop, no self-critique, no follow-up question generation and no
multi-turn memory. The split is made by regex rules, so the same question always
produces the same sub-questions and the same number of retrieval passes. The
core retrieval, fusion, reranking and gating code is untouched; the layer only
calls it once per sub-question. Single-intent questions skip the layer entirely,
at the cost of a regex match.

## Key result: section-selection success rate, before and after

Same 16 `required_sections` assertions, same process, checked against the
blocks that actually **reached the prompt**:

| Group | n | Before | After |
| --- | ---: | ---: | ---: |
| Single-intent (control) | 8 | 8/8 (100%) | 8/8 (100%) |
| **Bundled multi-intent** | 8 | **5/8 (62%)** | **7/8 (88%)** |

- **q67 fixed.** It is the dilution case this was built for. The medication
  sub-question, run on its own, retrieves lisinopril *Indications and Usage*,
  the chunk that scored −5.13 under the bundled query.
- **q65 fixed, but not by fixing dilution.** Its baseline failure is a
  pre-existing context-builder bug: lost-in-the-middle ordering puts the rank-2
  chunk last, and the character budget truncates from the end. It is recorded
  as a follow-up and not fixed here, so the baselines stay put.
- **q43 still fails.** It is two-hop: the answer (metformin) has to be retrieved
  before its dosing can be. That requires iteration, which is out of scope.
- **No regressions.** The step-14 figure of 75% was a top-5 *retrieval* check;
  the stricter prompt-level baseline is 62%.

## Everything previously measured, re-run

| Check | Criterion | After |
| --- | --- | ---: |
| Coverage sweep | stay 28/28 | **28/28** |
| Unanswerable questions refused in code | 4/7 or better | **4/7** |
| Cross-domain leakage (context stage) | stay 0% | **0.0%** |
| Rephrasing stress test, omeprazole / albuterol | report honestly | **no change** — see below |

**The stress test is unchanged, as predicted.** Both recorded failures (*"Name
a treatment for heartburn"*, *"What drug opens the airways quickly?"*) are
single-intent, so decomposition never runs on them. Their failure is score
depth, a vocabulary gap the reranker collapses on, and splitting a question
cannot add a word the document does not contain. On two new bundled wordings the
layer won one and lost one.

## What the measurements forced into the design

Each of these was absent from the first draft and added because a number got
worse without it:

1. **Topic anchoring.** Split sub-questions strand their pronouns: *"what
   medication is typically used to manage it?"* alone retrieved seasonal
   allergies and low back pain. Sub-questions that cannot stand alone get the
   question's topic appended. Anchoring *every* sub-question was also measured.
   It cost q41, so anchoring stays selective.
2. **Fair-share merge.** Scores from different queries are not comparable, so
   the merge goes by rank. Dealing until the budget was full admitted an
   irrelevant seasonal-allergies chunk, so each sub-question is capped at an
   equal share and unused slots stay empty.
3. **The whole question decides whether to answer.** Gating each sub-question
   separately dropped refusals from 4/7 to 3/7: one passing clause let q48
   through. The gate now scores the question as asked, so refusal behaviour is
   identical to the single-pass path by construction.

**Cost:** single-intent questions unchanged; decomposed questions ~3.1× latency
(one whole-question gate pass plus a mean of 2.2 sub-question passes). The
optional LLM classifier is off. It would be consulted on 2 of 95 questions, and
agreed with the rules on both.
