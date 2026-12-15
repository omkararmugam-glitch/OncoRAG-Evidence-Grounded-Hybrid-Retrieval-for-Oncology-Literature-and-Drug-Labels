# OncoRAG: Evidence-Grounded Hybrid Retrieval for Oncology Literature and Drug Labels

**A production-style GenAI system that answers oncology questions only from cited sources, verifies its own answers, and withholds them when the checks fail.**

> **Research and education tool. Not medical advice.** OncoRAG reports what indexed documents state. It does not recommend treatments. "Verified" means an answer passed automated checks against its cited passages. It does not mean the answer is clinically correct.

---

## Why this project is different

| Capability | What it does |
|---|---|
| **Hybrid retrieval** | Dense vectors (FAISS) + BM25 fused with a hand-written Reciprocal Rank Fusion, then a cross-encoder rerank |
| **Answer verification** | Numeric, entity, scope, quote and citation-support (NLI) checks on every generated answer |
| **Self-correcting RAG** | A bounded loop that repairs only the sections that failed verification, then re-verifies with the same code |
| **Refuse, don't guess** | Absent-subject and false-premise questions are declined instead of answered from weak evidence |
| **Layered answers** | Small / Medium / Large "explain more" depth, extractive, with citations that stay consistent |
| **Model-agnostic generation** | One provider interface (Gemini, local Ollama) with caching, rate limiting, backoff and a call budget |
| **Opt-in advanced RAG modes** | Adaptive routing, corrective grading, reflective checks and a bounded agentic controller, each measured against the baseline |
| **Evaluation as a feature** | Pre-registered batteries, Wilson intervals, failure galleries and a Results page built from committed result files |
| **Operational tooling** | FastAPI service, React/TypeScript console, per-request token and latency tracking, Prometheus metrics, Docker demo |

---

## 1. Problem statement

Oncology questions need answers that can be traced to a source. General chatbots fail in four ways that matter here:

1. **Unsupported claims.** Fluent text with no grounding in a document.
2. **Wrong numbers and entities.** A dose, a gene symbol or a trial ID that is not in the cited passage.
3. **Answering when the evidence is absent.** Confident text for a question the corpus does not cover.
4. **Hidden uncertainty.** No signal about which parts are supported and which were generated.

OncoRAG addresses these with retrieval from a closed oncology corpus, a verifier that checks each answer against its citations, and a policy of regenerating once and then withholding.

**Non-goals:** treatment recommendations, diagnosis, patient-specific advice, live web retrieval.

---

## 2. Architecture

```mermaid
flowchart TD
    Q[User question] --> R{Router<br/>opt-in modes}
    R --> D[Query decomposition<br/>rule-based]
    D --> DENSE[Dense retrieval<br/>all-MiniLM-L6-v2 + FAISS]
    D --> BM25[BM25<br/>shared tokenizer]
    DENSE --> RRF[Reciprocal Rank Fusion<br/>manual, k=60]
    BM25 --> RRF
    RRF --> RERANK[Cross-encoder rerank<br/>ms-marco-MiniLM-L-6-v2]
    RERANK --> GATE[Relevance gate<br/>absolute floor + relative margin]
    GATE -->|insufficient evidence| REFUSE[Refuse: not covered]
    GATE --> CTX[Numbered context blocks<br/>per source tier]
    CTX --> LLM[LLM provider layer<br/>Gemini / Ollama<br/>cache, rate limit, budget]
    LLM --> VER[Verifier<br/>numeric, entity, scope, quote, NLI citation support]
    VER -->|pass| OUT[Answer + citations + closing notices]
    VER -->|fail| REGEN[Regenerate once]
    REGEN --> VER2[Re-verify]
    VER2 -->|pass| OUT
    VER2 -->|fail| WITHHOLD[Withhold + notice]
    VER -.->|opt-in| SC[Self-correction loop<br/>repair failed sections only]
    SC -.-> VER
```

### Pipeline stages

| Stage | Implementation | Notes |
|---|---|---|
| Chunking | Section-aware, with contextual prefix (`indexed_text` vs `text`) | SHA-256 content-hash dedup |
| Dense retrieval | `all-MiniLM-L6-v2`, FAISS `IndexFlatIP` on L2-normalised vectors | |
| Sparse retrieval | `rank-bm25` with one version-stamped tokenizer shared by index and query | |
| Fusion | Manual RRF (k=60); convex fusion available as an alternative | No library black box |
| Rerank | Cross-encoder over a capped candidate pool | Optional fine-tuned reranker (opt-in) |
| Gate | Absolute pool floor plus per-tier relative margin | Measured, see Results |
| Generation | Provider interface with cache, rate limit, backoff, call budget | |
| Verification | Rule checks plus local NLI citation-support model | |
| Closing notices | Added and enforced in code, not left to the model | Regression-tested on every retry path |

### Source tiers

The corpus is oncology-only and spans several source types (FDA drug labels from DailyMed, NCI PDQ summaries, research literature, patient-facing material and encyclopedic background). Each answer section is labelled with its source type, so a reader can tell a drug label from a literature review.

### Service layer

- **API:** FastAPI, validated `mode` and `provider` fields, `verified` and `unverified_reason` in every response.
- **Console:** React + TypeScript with Ask, Trace, Usage and Results pages.
- **Storage:** PostgreSQL for metadata only; optional Redis cache.
- **Observability:** per-request tokens, cache hit/miss, retries, latency by stage, Prometheus metrics.
- **Deployment:** Docker compose demo that runs with no API key.

---

## 3. Self-correcting RAG

Most RAG systems generate once and hope. OncoRAG checks its own output and repairs it.

```mermaid
flowchart LR
    G[Draft answer] --> V[Verify against cited passages]
    V -->|all checks pass| S[Ship]
    V -->|some sections fail| F[Identify failed sections]
    F --> RR[Re-retrieve once, only for those sections]
    RR --> RG[Regenerate only those sections]
    RG --> V2[Re-verify with the SAME verifier code]
    V2 -->|pass| S
    V2 -->|still fails after max rounds| W[Withhold + notice]
```

**Design rules**
- **Deterministic and bounded:** at most 2 rounds and 1 re-retrieval.
- **Targeted:** only failed sections are repaired. Passing sections are never rewritten.
- **No self-grading:** repaired text goes through the same verifier code as the original.
- **Safety preserved:** closing notices are restored in code after every repair.
- **Opt-in:** off by default, selectable per request. The dashboard labels any text that did not pass as an "Unverified draft".

**What was measured.** The first design-set A/B showed withholding falling sharply, but 4 of 22 changed answers changed meaning, and disclaimers were being dropped in 13. The disclaimer bug was fixed in code, the early run is marked as superseded, and the loop stays opt-in. Details are in `evaluation/results/SELF_CORRECTION_REPORT.md`.

---

## 4. Evaluation

Every result below comes from a committed file under `evaluation/results/`. Intervals are 95% Wilson. One reader judged all answers.

### Default pipeline (Gemini)

| Set | Passed | Rate (95% interval) |
|---|---|---|
| Held-out set (69 questions) | 56 / 69 | 81.2% (70.4 to 88.6) |
| Seen battery (62 questions) | 43 / 62 | 69.4% (57.0 to 79.4) |

Provider-failed runs (for example, API 503s) are counted separately and never scored as passes.

### Refusal behaviour

Gate-only and end-to-end refusal are reported as separate numbers, so the model's own refusals are not credited to the retrieval gate. On verified-absent questions, end-to-end refusal was 12 of 14 and 16 of 16 across two sets.

### Advanced RAG modes (opt-in, same sets)

| Arm | Held-out | Seen battery |
|---|---|---|
| classic (default) | 56/69 | 43/62 |
| adaptive | 52/69 | 42/62 |
| corrective | 55/69 | 43/62 |
| reflective (ablation) | 57/69 | 40/62 |
| full | 53/69 | 39/62 |
| agentic | 49/69 | 44/62 |

Result: no mode beat the classic pipeline once intervals were considered, so classic stays the default. The modes ship as experimental, with their traces visible in the console.

### Provider comparison

| Provider | Held-out | Seen battery |
|---|---|---|
| Gemini | 56/69 | 43/62 |
| Local qwen2.5:3b | 29/69 | 24/62 |

The local model is selectable only behind an explicit experimental flag and is labelled "not recommended". The comparison includes a named failure case (`b-mf-06`) in which the local model reversed a cited source and the verifier passed it. That case led to an offline meaning-reversal scan of all stored answers: 272 flagged sentences were read by hand, and 3 were real reversals. This is recorded as a candidate NLI contradiction check in `docs/V1_1_BACKLOG.md`.

### Fine-tuned reranker (opt-in)

Source-chunk-in-top-5 improved from 52/62 to 56/62 on model-written questions. End to end on the 70 held-out questions it did not improve (49/68 against 55/68), so it ships as opt-in and is not recommended as a default.

### Safety checks

- 0 banned recommendation phrases across the evaluated answers.
- Closing notices: 0 of 46 live answers missing a required notice after a retry-path fix (CAR-T and other regenerate-heavy questions included).
- A dropped-notice bug on regenerated answers was found, fixed, and covered by 7 retry-path tests.

### Test suite

| Suite | Result |
|---|---|
| Python | 1,451 passed |
| Vitest | 99 passed |
| Playwright | 98 passed, 1 skipped |
| Type check, lint, API contract check | clean |

---

## 5. Engineering decisions and scope

These are deliberate boundaries, each measured or documented.

- **Report, never advise.** Answers describe what documents state. Recommendation phrasing is banned and checked.
- **"Verified" is narrow by design.** It means passed the automated checks. The verifier does not judge clinical correctness, and a meaning-preservation check is on the backlog with measured motivation.
- **Gate honesty.** At roughly 80k chunks, the relevance gate overlaps heavily between absent and answerable questions, so refusal relies mostly on the model. This is documented instead of tuned to look better.
- **One reader, one domain.** Labels come from a single reader who also built the system, not from a clinician. External review is an open item.
- **Closed corpus.** No live web retrieval, so every citation comes from an indexed chunk.
- **Opt-in complexity.** Advanced modes, self-correction and the fine-tuned reranker stay off by default until they beat the baseline.

The full list, with rates, is in `evaluation/results/FINAL_REPORT.md` and `CLOSEOUT_REPORT.md`.

---

## 6. Quick start

Exact commands and interpreter notes are in `docs/COMMANDS.md`. In outline:

```powershell
# 1. Environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Configuration (never commit keys)
copy .env.example .env      # then add your Gemini key to .env

# 3. Run the API and console
# see docs/COMMANDS.md for the serve and web commands

# 4. Or run the key-free demo stack
docker compose -f <demo-compose-file> up --build
```

Provider and mode are selectable per request (`--mode adaptive|corrective|full|agentic` on the CLI, `mode` in the API). The local model needs the experimental flag.

---

## 7. Repository layout

```
src/                 pipeline, retrieval, fusion, verifier, self-correction
rag/orchestrator/    opt-in router, grader, reflective checks, agentic controller
service/             FastAPI service and answer assembly
web/                 React + TypeScript console
evaluation/          batteries, pre-registrations, scripts, results and reports
docs/                commands, demo script, deployment, backlog
data/                corpus, indexes and cache (not committed)
tests/               Python test suite
```

---

## 8. Reproducibility

- Pre-registered plans are committed **before** each evaluation run.
- Results are generated into committed files; the Results page reads them directly and links each figure to its source file.
- The index id and prompt hash are recorded with every run.
- LLM calls are cached and runs are resumable, so evaluations can be repeated without extra cost.

---

## 9. Data sources and licences

- FDA drug labels: DailyMed (U.S. National Library of Medicine), public domain.
- NCI PDQ summaries: National Cancer Institute.
- Research literature: open-access articles, used under their respective licences.
- Encyclopedic background: Wikipedia, CC BY-SA.

Each document keeps its source URL and licence line in its provenance header.

---

## 10. Roadmap

- Add an NLI contradiction check for meaning reversals (motivated by the measured 3 reversals in 272 flags).
- Clinician review of a sample of answers.
- Blind-review labels for the four-arm comparison.
- Extend the evaluation to additional providers.

---

*Built as a portfolio project demonstrating retrieval engineering, answer verification and evaluation practice for high-stakes GenAI. Research and education use only.*