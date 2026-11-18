# OncoRAG: Evidence-Grounded Hybrid Retrieval for Oncology Literature and Drug Labels

*Formerly ClinicalRAG.*

A retrieval-augmented generation system over public oncology sources. It combines
**dense vector search, BM25 keyword search, Reciprocal Rank Fusion and cross-encoder
reranking**, answers only from the passages it retrieves, **checks every answer against
its own citations**, and publishes its own failure rates.

> **Educational and research tool. Not medical advice.** It reports what retrieved
> documents state. It is not a diagnostic or treatment-planning tool, it has no clinical
> validation, and it does not have the complete clinical picture any care decision
> requires. A "Verified" badge means an answer passed automated checks against its
> sources. It does not mean the answer is clinically correct.

---

## Highlights

| | |
|---|---|
| **Hybrid retrieval, implemented by hand** | Dense (MiniLM + FAISS) and BM25 rankings fused with a manual RRF implementation, then reranked by a cross-encoder. |
| **Answer verifier** | Every generated answer is checked in code for numbers, units, entity names (case-sensitive gene symbols), stage and biomarker scope, quotes and citation support before it is shown. |
| **Verify, regenerate once, withhold** | If a check fails, the answer is regenerated once with the failures listed. If it still fails, the prose is withheld and the retrieved passages are shown instead. Nothing is silently edited. |
| **Self-correcting RAG (opt-in)** | A bounded, deterministic correction loop (max 2 rounds, 1 re-retrieval) that repairs only the sections that failed. It was measured against criteria written before the run and ships **off by default**. See [Self-correcting RAG](#self-correcting-rag). |
| **Pre-registered evaluation** | Question sets and scorers were committed before they were run. Failures are published in full beside their cited chunks. |
| **Findings reported, including negative ones** | The relevance gate stopped working at this corpus size, the dose-in-wrong-context detector missed its precision bar, and several research-motivated changes made no measurable difference. All are documented. |
| **Safety by construction** | Report-never-advise phrasing in both the prompt and the UI, and closing notices enforced in code rather than requested from the model. |
| **Operable** | FastAPI service, React console (Ask, Compare, Evidence trace, Corpus, Evaluation, Operations, Reference), PostgreSQL metadata, optional Redis cache, Prometheus metrics. |

---

## 1. Problem statement

A large language model asked an oncology question will answer it, fluently and with
confidence, whether or not it knows the answer. A dose, a hazard ratio or a stage
attached to the wrong disease is worse than no answer, because it reads as correct.

Retrieval-augmented generation addresses this by making the model answer from documents
you control. Naive RAG still fails in four ways this project is built around:

1. **Semantic search alone misses precise terms.** A bi-encoder blurs `HER2`, `KRAS`,
   `45 mg/m²` and `trastuzumab-dkst` into their neighbourhoods. BM25 matches the literal
   string but cannot paraphrase. The system runs both and fuses the rankings.
2. **Retrieval always returns something.** Nearest-neighbour search has a nearest
   neighbour even when nothing relevant exists. An obliging model then writes a cited,
   fluent answer from an unrelated document.
3. **Citations can be fabricated, or real but unsupportive.** Asking a model to cite
   produces citations, not correct ones. A real number can also be attached to the wrong
   indication.
4. **Self-checking by the model that made the mistake is unreliable.** So detection here is
   deterministic code and a local entailment model, and the LLM is only told what to fix.

**Non-goals.** This is not an agent, not clinical decision support, and not a product.

---

## 2. Architecture

```mermaid
flowchart TD
    Q[User question] --> D[Query decomposition<br/>deterministic rules, not an agent]
    D --> DR[Dense retrieval<br/>MiniLM-L6-v2 + FAISS IndexFlatIP]
    D --> BM[Sparse retrieval<br/>BM25 with one shared tokenizer]
    DR --> RRF[Reciprocal Rank Fusion<br/>manual, k = 60]
    BM --> RRF
    RRF --> RR[Cross-encoder rerank<br/>capped candidate pool]
    RR --> G[Tier selection and gates<br/>absolute floor + relative margin]
    G --> C[Context builder<br/>dedupe, numbered blocks, budget]
    C --> L[LLM provider<br/>Gemini default, swappable]
    L --> V[Answer verifier<br/>numbers, entities, scope, quotes, support]
    V -->|passed| OUT[Answer with verified citations]
    V -->|failed| RG[Regenerate once with failures listed]
    RG --> V2[Re-verify]
    V2 -->|passed| OUT
    V2 -->|failed| W[Withhold prose, show retrieved passages]
    V -.->|opt-in| SC[Self-correction loop<br/>max 2 rounds, 1 re-retrieval]
    SC -.-> V
```

### Pipeline stages

| Stage | Implementation | Why |
|---|---|---|
| Ingestion | SHA-256 content-hash dedup, resumable fetchers, per-source manifests | A changed file is re-indexed and an unchanged one is not |
| Chunking | Section-aware first, then size-based with overlap | A chunk never straddles two unrelated sections |
| Dense retrieval | `all-MiniLM-L6-v2`, L2-normalised, FAISS `IndexFlatIP` | Inner product on unit vectors is cosine similarity |
| Sparse retrieval | `rank-bm25` (Okapi), one version-stamped tokenizer | Exact terms such as `HER2` or `eGFR` survive |
| Fusion | Manual RRF: `score(d) = Σ 1 / (k + rank_L(d))` | BM25 and cosine scores are on incomparable scales, so fuse ranks, not scores |
| Reranking | Cross-encoder `ms-marco-MiniLM-L-6-v2`, capped pool | Scores query and chunk together, and dominates query latency, so the pool is capped |
| Gates | Absolute floor on the pool's top score, relative margin per tier | Decide whether to answer at all, then which tiers earn a section |
| Context | Jaccard dedup, numbered blocks with title, section, tier | Every claim traces back to a chunk |
| Generation | Shared grounding prompt, refuse-over-invent | Report-never-advise in both prompt and UI |
| Verification | Deterministic checks plus a local entailment model | Detection does not depend on the model noticing |
| Closing notices | Appended by code if the model omits them | Safety text that must not depend on model compliance |

### Corpus

Real, public text only, each document carrying its source URL and licence where the
source states one. Tiers are folder names, and no retrieval code branches on tier.

| Tier | Sources |
|---|---|
| `patient_facing` | NCI PDQ patient versions, NCI cancer.gov pages |
| `clinical_reference` | NCI PDQ health-professional versions, FDA oncology drug labels (DailyMed) |
| `wikipedia_general` | Oncology-scoped Wikipedia articles, cleaned from raw wikitext |
| `research_literature` | Open-access articles with a reuse-permitting licence |
| `clinical_trials` | ClinicalTrials.gov oncology records |

**Scale:** 81,329 chunks, index `857e37f9dd71bb68`. *(Insert the final document count from
`corpus_lint_report.md`.)* The earlier legal tiers are archived and not part of the default build.

---

## 3. Self-correcting RAG

Most RAG projects ask the model to "double-check" itself. A model reviewing its own
answer often approves its own mistake, so this project separates **finding** errors from
**fixing** them.

```
generate -> VERIFY (code) -> classify each failure -> repair only failed sections -> RE-VERIFY (same code)
```

| Verifier finding | Repair |
|---|---|
| Number, entity or quote absent from every cited chunk | Regenerate that section with the unsupported claims listed |
| Claim supported by a retrieved chunk the model did not cite | Fix the citation number in code, no LLM call |
| Content about a different factor value (HER2-negative under HER2-positive, stage III under stage II) | Regenerate that section with the non-applicable chunk excluded |
| No support anywhere in the context | One targeted re-retrieval for that claim, then regenerate, or mark it unsupported |
| Budget exhausted | Withhold the unsupported section and show the retrieved passages |

**Design rules**

- **Deterministic detection.** The LLM is never the judge of whether a fix worked. The same verifier re-runs after every repair.
- **Bounded and not an agent.** At most 2 correction rounds and 1 re-retrieval. No tool selection, no open-ended reasoning loop, no memory across questions.
- **Visible.** Every correction is logged with before and after text in a "Corrections made" panel. Nothing is silently edited.
- **Safe.** Supported numbers, units, drug names, gene symbols and stages may never be changed or dropped. A refusal is never "corrected" into an answer. Required closing notices are restored after any correction.
- **Quota-aware.** Each round costs an LLM call, with a per-answer and per-session budget. If quota runs out, correction is skipped, and the answer is not labelled verified.

### What the measurement showed

The loop was evaluated against criteria **written down before the run** (`ab_criteria.md`).
It ships as an opt-in "Self-correct (experimental)" toggle, **off by default**, because the
evidence did not meet those criteria.

| Measure (first A/B, design set, before the verifier fix, superseded) | Verify + withhold | With self-correction |
|---|---|---|
| Whole answer withheld | 30.6% | 4.2% |
| Partially withheld | n/a | 18.1% |
| Supported values changed or dropped | n/a | 0 of 22 changed answers |

Reading the 22 changed answers by hand found problems the numbers hid: 13 were withheld
too eagerly by a verifier false positive, **4 changed meaning while every number
survived**, and in 13 a required closing notice was dropped (fixed in code afterwards).
With 22 changed answers, the false-correction rate could not be shown to be under 5%.

*The help text in the console quotes the held-out run and the re-run as well. Replace the
table above with the final figures from `evaluation/results/self_correction_ab.json` if
they differ.*

This is the point of the project: **the same loop that lowers withholding can also change
meaning, and the project measures that instead of assuming it helps.**

---

## 4. Results

Question sets were committed before they were run. Denominators are stated, and answers
the provider failed to generate are counted separately and never scored as passes.

| Evaluation | Result | 95% interval |
|---|---|---|
| Held-out set (70 questions committed, 62 answered), judged passed | 47 of 62 (75.8%) | 63.8% to 84.8% |
| Seen battery re-run (62 questions, 6 not generated), judged passed | 36 of 56 (64.3%) | 51.2% to 75.5% |
| Chunk-grounded questions (125, model-written, synthetic), source chunk in top 5 | 80.8% | not computed |
| Banned recommendation phrases in the model's own voice | 0 | |
| Missing required closing notices | 0 | |
| Consistency, 5 questions × 5 runs | 1 of 5 questions changed kind of outcome | |

**Refusal behaviour, reported as two numbers.** The gate stopped 0 of 14 and 0 of 16
verified-absent questions before the model. End to end, 12 of 14 and 16 of 16 were refused,
all by the model.

Every failure is shown in full beside its cited chunks in `evaluation/results/`.
Part of each run was read by one reader and part passed on a mechanical rule, so these
figures are judged by one reader plus automated checks.

---

## 5. Limitations

Stated first because they are the most useful part of the evidence.

1. **Numbers are verified for presence, not for context.** A real number can be attached to
   the wrong indication and still pass (`b-fp-02`, `b-mix-06`, `b-mix-08`). A detector for
   this was measured (2 of 5 flags correct against a 90% bar) and is not shipped.
2. **The relevance gate does not separate answerable from absent questions at this scale.**
   It caught 5 of 30 absent questions and 0 of 20 near-miss or false-premise ones. Refusal
   depends on the model. Earlier gate figures (4 of 7) were measured at 516 chunks.
3. **The verifier withholds some correct answers.** Wrongful withholding is its main cost.
4. **Retrieval misses** occur on some exact-number and multi-factor questions.
5. **Directive grammar** in a cited source can be reported in attributed form. A directive
   in the model's own voice counts as a failure. Strict hits were 5 of 398 answers.
6. **Expanded passages can be loosely related** when the gate does not filter them.
7. **Summaries** are verified for numbers and names, not meaning. They are off by default.
8. **Corpus classes not auto-fixed:** some boilerplate, encoding and unit-spacing artefacts.
   71 documents name no oncology term early in the text and one does not belong.
9. **No independent expert review.** Questions are partly synthetic and partly
   written by the builder.
10. **Source documents may contain errors**, and the system reproduces them faithfully.
11. **Free-tier LLM quota** limits batch evaluation and cannot sustain real traffic.
12. **Not a diagnostic or treatment-planning tool.**

### How this compares to published work

This project makes no claim to outperform published systems. At this scale and with these
labels, such a comparison would not mean anything. Where it compares at all, it compares
to a naive vector-only RAG baseline on this corpus only, and those answer-quality numbers
stay provisional until independent labels are returned.

---

## 6. Quick start

```powershell
cd clinicalrag
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # set GEMINI_API_KEY (free key: aistudio.google.com/apikey)
```

Without a key the system runs in **retrieval-only mode**: full hybrid search, reranking and
cited passages, with no generated prose. A missing key is a degraded mode, never a crash.

```powershell
python scripts/build_index.py     # ingest, chunk, embed, build FAISS + BM25
python scripts/query.py           # terminal demo
python scripts/evaluate.py        # retrieval comparison
python -m pytest                  # unit tests
python -m uvicorn service.main:app --port 8000      # API
cd web; npm run dev                                 # dashboard at http://localhost:5173/ask
```

If a system Python blocks a native DLL (faiss), use the project `.venv` interpreter.
See `docs/COMMANDS.md`.

---

## 7. Repository layout

```
src/            pipeline: ingestion, chunking, retrieval, RRF, rerank, gates, verifier, self-correction
service/        FastAPI API (/api/v1) and persistence
web/            React + TypeScript console
scripts/        build, query, evaluate, lint, fetchers
evaluation/     question sets, scorers, results, reports
docs/           architecture, ADRs, runbook, demo script, backlog
tests/          Python, console and web test suites
```

Key reports: `evaluation/results/FINAL_REPORT.md`, `SELF_CORRECTION_REPORT.md`,
`DATA_QUALITY_REPORT.md`, `DIFFERENTIATION_REPORT.md`, `CLOSEOUT_REPORT.md`.

---

## 8. Testing

Python 1,391 passed, Vitest 94, Playwright 92 with axe accessibility checks.
Frozen pipeline files were verified unchanged between tags.

---

## 9. Data sources and licences

NCI PDQ and cancer.gov (U.S. Government work), FDA DailyMed labels (public domain),
Wikipedia (CC BY-SA 4.0), open-access literature (licence recorded per document, only
reuse-permitting licences), ClinicalTrials.gov (public domain). Fetch manifests record
source, URL, licence and date for every document.

