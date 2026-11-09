# ClinicalRAG Console — architecture

A web dashboard and HTTP API wrapped around the existing retrieval pipeline in
[`src/`](../src/). The pipeline is **not modified**: the service is a reader of
it, and the one capability the API needed that the pipeline did not expose was
added as a read-only accessor (see [Additive changes](#8-additive-changes-to-src)).

---

## 1. Why the pipeline is treated as read-only

Everything this project claims rests on measurements of one specific
configuration: gate thresholds fitted on measured score distributions, prompts
whose banned-phrasing rules were arrived at by reading failures, chunk
boundaries held byte-identical to a tagged baseline so pre- and post-scale
retrieval numbers stay comparable
(`tests/test_new_tiers.py::test_existing_tiers_chunk_identically`).

A service layer that "just tweaked" `final_top_k` for a nicer UI, or trimmed a
disclaimer to fit a card, would invalidate that evidence silently. So the
boundary is explicit and enforced by tests:

- the service calls `RAGPipeline.answer()` and `HybridRetriever.retrieve()` and
  reads the returned objects;
- it **never** constructs a different `Config` for retrieval, and never edits
  generated text — the parity test
  (`tests/service/test_parity.py`) asserts that the API's sections, citations,
  refusal decision and disclaimers equal the direct pipeline output for a fixed
  question set;
- UI copy is checked against the same banned-phrasing scanner the answers are
  (`tests/service/test_ui_copy.py`).

---

## 2. Components

```
┌──────────────────────────────────────────────────────────────────────────┐
│ BROWSER                                                                  │
│   Vite + React + TypeScript, TanStack Query, Tailwind + shadcn/ui         │
│   API client GENERATED from the OpenAPI schema (openapi-typescript)       │
│   Pages: Ask · Compare · Trace · Corpus · Evaluation · Operations(admin)  │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │ HTTPS, bearer token
┌───────────────────────────────▼──────────────────────────────────────────┐
│ nginx (container `web`)                                                  │
│   serves the built SPA, gzip, security headers, /api → api:8000          │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │ HTTP (internal network only)
┌───────────────────────────────▼──────────────────────────────────────────┐
│ FastAPI (container `api`, ONE worker process)                            │
│                                                                          │
│  api/v1/        routers. HTTP concerns only: status codes, headers,      │
│                 pagination params, auth dependency.                      │
│  schemas/       Pydantic v2 request/response contracts. The OpenAPI       │
│                 schema — and therefore the TS client — comes from here.   │
│  services/      adapters over src/. The ONLY place that imports the      │
│                 pipeline. Converts pipeline objects → schemas.           │
│  repositories/  data access: SQLAlchemy for query_log/feedback/eval_run,  │
│                 file readers for chunk metadata, manifests, eval results. │
│  core/          settings, logging, security, metrics, executor, errors,   │
│                 privacy redaction, cache.                                │
│                                                                          │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │ Loaded ONCE in the lifespan handler, before traffic is accepted:   │  │
│  │   MiniLM bi-encoder · ms-marco cross-encoder · FAISS · BM25        │  │
│  │   ≈ 2.4 GB resident. This is why there is one worker per container.│  │
│  └────────────────────────────────────────────────────────────────────┘  │
└──────┬──────────────────────┬───────────────────────┬────────────────────┘
       │                      │                       │
┌──────▼──────┐      ┌────────▼────────┐     ┌────────▼─────────────────┐
│ PostgreSQL  │      │ Redis (optional)│     │ Index volume (READ-ONLY) │
│ query_log   │      │ answer cache    │     │ faiss.index              │
│ feedback    │      │ rate limits     │     │ chunk_metadata.json      │
│ eval_run    │      │                 │     │ bm25.pkl + manifest      │
└─────────────┘      └─────────────────┘     └──────────────────────────┘
                                             ┌──────────────────────────┐
                                             │ HF model cache (volume)  │
                                             │ downloaded once          │
                                             └──────────────────────────┘
```

**Data ownership.** The index volume is owned by the build process
(`scripts/build_index.py`) and mounted read-only by the API — the API can never
corrupt it. Postgres is owned by the API. Redis holds only derived data and can
be wiped at any time without loss. Evaluation results are files produced by the
evaluation scripts and read by the API; the API never writes them.

---

## 3. Request flow

### `POST /api/v1/query` (the expensive path)

```
client
  → nginx
  → FastAPI router                       request_id assigned, auth checked
  → rate limiter                         429 + Retry-After if over budget
  → validation (Pydantic)                length cap, control chars stripped
  → cache lookup                         X-Cache: HIT → return, done
  → bounded executor .submit()           503 + Retry-After if queue full/slow
      │  (worker thread)
      │  RAGPipeline.answer(question)
      │    decompose → retrieve → gate → tier-select → build context → LLM
      └─ returns RAGAnswer
  → services/answer.py                   RAGAnswer → QueryResponse schema
                                         (verbatim text; nothing reformatted)
  → cache store                          only if generated and not a refusal
  → repositories/query_log               hash + metadata (raw text only if
                                         LOG_QUESTION_TEXT is on, redacted)
  → metrics                              latency, refusal kind, citations
  → response                             + X-Request-ID, X-Index-Version
```

**Where generation can fail, and what the client sees.** An LLM 429, timeout
or missing key does not fail the request. `RAGPipeline` already falls back to
retrieval-only and sets `generated=False` with an `error` string; the API
returns HTTP **200** with `mode: "retrieval_only"` and
`generation_unavailable.reason`, and the UI renders a notice above the
retrieval results. This is invariant 6, and it is the reason the dashboard has
no "error page" for the common case.

### `POST /api/v1/retrieve` (the cheap path)

No LLM call, so no cache and a looser rate limit. `method: "all"` runs
`bm25`, `vector`, `hybrid` and `hybrid_rerank` over one question and returns
four ranked lists plus each chunk's rank in each — the Compare page's whole
purpose, and the project's core demonstration.

---

## 4. Concurrency model

Measured, not assumed — `scripts/concurrency_probe.py` runs the same queries
serially and then from N threads and asserts **bit-identical** results
(chunk ids, and every stage score compared by `repr()`, so a perturbed last
bit would fail).

- **One worker process per container.** The models are ~2.4 GB resident;
  a second worker doubles that for no throughput gain on a CPU-bound stack.
  Scaling is horizontal — more containers behind a load balancer — and
  documented in [DEPLOYMENT.md](DEPLOYMENT.md).
- **Models are warmed in the lifespan handler** before the app accepts
  traffic. Both `EmbeddingModel` and `CrossEncoderReranker` construct their
  model lazily on first use (`self._model = ...`); warming removes the only
  write in the query path, so concurrent requests are pure readers.
- **CPU-bound work runs in a bounded `ThreadPoolExecutor`** with a queue
  limit and a submit timeout. Over budget returns **503 + Retry-After**
  rather than queueing unboundedly — a dashboard that hangs for 40 s is
  worse than one that says "busy".
- Threads rather than processes because the point is to share the loaded
  models, and the heavy stages (FAISS, PyTorch forward passes) release the
  GIL.

**One known shared-state wart, reported rather than fixed:**
`src/reranker.get_reranker()` assigns `_SHARED_RERANKER.config = config` on
every call. With a single process-wide `CONFIG` this is a no-op write; with
two different configs it would be a race. The service always passes the same
config object, and `services/pipeline.py` holds one retriever for the process
lifetime, so the write never varies. Noted because it is the kind of thing
that becomes a bug the moment someone adds per-request configuration.

---

## 5. Failure modes

| Failure | Detection | Behaviour | Client sees |
|---|---|---|---|
| No LLM key configured | `provider.is_available()` at startup | retrieval-only mode for every query | 200, `mode: retrieval_only`, notice |
| LLM 429 / quota exhausted | provider returns `ok=False` after its own retries | pipeline falls back; metric `llm_errors_total{kind="rate_limit"}` | 200, `mode: retrieval_only`, reason |
| LLM timeout or 5xx | same | same | same |
| Index files missing | `readyz` fails; startup raises `IndexNotBuiltError` | container not marked ready | 503 from `/readyz`, nginx keeps old container in rotation |
| Index mid-rebuild (torn files) | version file + readiness check on the new index before swap | old version keeps serving | unaffected |
| Executor saturated | queue depth ≥ limit, or submit wait > timeout | reject early | 503 + `Retry-After` |
| Postgres down | repository raises | query still answered; logging degraded, warning logged, metric incremented | 200 (answer unaffected) |
| Redis down | client error caught | cache bypassed, in-memory rate limiting | 200, `X-Cache: MISS` |
| Malformed/oversized question | Pydantic validation | reject before any work | 422 with error envelope + request_id |
| Unhandled exception | exception handler | log with traceback server-side only | 500 with envelope + request_id, **no traceback** |

The principle: **only a bad request or a missing index is an error.** Anything
else degrades to retrieval-only, because the retrieval half of this system is
the half that was actually measured.

---

## 6. Caching and invalidation

Key = SHA-256 of a canonical string joining:

```
normalized question ‖ config fingerprint ‖ prompt version ‖ model ‖ index_version
```

- **normalized question** — lowercased, whitespace collapsed, control
  characters stripped. Nothing else; "stage II" and "stage 2" are different
  questions and must not share an entry.
- **config fingerprint** — the retrieval-affecting settings
  (`vector_top_k`, `bm25_top_k`, `rerank_candidates`, `final_top_k`, `rrf_k`,
  `fusion_method`, `convex_alpha`, gate thresholds, decomposition flags,
  chunking sizes). Changing any of them must miss the cache.
- **prompt version** — a hash of the three system prompts. Editing a prompt
  changes every answer, so it must invalidate every entry.
- **index_version** — read from the index manifest. A rebuilt index
  invalidates the whole cache without an explicit flush.

**Only successful full answers are cached.** Never cached: retrieval-only
fallbacks, LLM failures, gate refusals or any response with an `error`. A
cached refusal would make a transient quota failure look permanent, and a
cached gate refusal would survive a corpus change that should have fixed it.

`X-Cache: HIT|MISS` on every `/query` response.

---

## 7. Privacy posture

Users may type personal health details into a box on a cancer-information
site. The default is therefore to **store no question text at all**: only a
SHA-256 hash, plus metadata (timestamp, latency, tier sections, refusal kind,
citation counts). The hash supports "how often is this asked" without holding
the text.

`LOG_QUESTION_TEXT=true` enables redacted storage — emails, phone numbers,
long digit runs, dates of birth and detectable person names replaced with
`[REDACTED:kind]` — and a retention job deletes rows older than
`LOG_RETENTION_DAYS` (default 30). The UI shows a first-use notice: *Do not
enter personal health information.*

No request body or question text ever reaches the logs. Log records carry the
`request_id`, the question **hash**, and lengths — asserted by
`tests/service/test_privacy.py`.

---

## 8. Additive changes to `src/`

Every change made to the pipeline package, and why it was unavoidable. All are
read-only or default-off, and none alters retrieval, fusion, ranking, gating,
prompts, chunking or indexing.

| Change | Why | Risk control |
|---|---|---|
| `src/hybrid_retrieval.py`: optional per-call `vector_top_k`, `bm25_top_k`, `rerank_candidates` on `retrieve_hybrid()` | Added during the 4,000-document scale-up (Part 5) to measure pool recall at 1× and 2× in one process. The Compare page reuses it for nothing — it passes no overrides. | All three default to `None` → the configured value. Existing callers are byte-identical in behaviour; `tests/test_context_and_gate.py` and `tests/test_rrf.py` cover it. |
| `src/pipeline.py`: `RAGPipeline.index_version` property | The API must stamp every response with the index version and key the cache on it. Nothing in the pipeline knew the index had a version. | Pure read: returns the manifest's `index_version` string, or `"unknown"`. No retrieval path reads it. |
| `src/pipeline.py`: `RAGAnswer.refused_by` and `RAGAnswer.refused` properties | The API contract needs `{by: gate\|llm\|none}`. The pipeline encoded this across `error == "relevance_gate"` (the deterministic gate) and a substring test against `INSUFFICIENT_CONTEXT_MESSAGE` (the model refusing on its own), and that distinction is load-bearing — conflating gate-only with end-to-end refusal is the exact error the project's earlier write-ups were corrected for. | Pure read over fields already set by the time an answer is returned. Nothing in the pipeline reads either property. |
| `src/hybrid_retrieval.py`: `HybridRetriever.load()` builds the dense store via `open_vector_store(config)` instead of `VectorIndex.load(config)`, and `retrieve_vector` calls `search_pairs` through a shim | The pluggable vector backend (ADR 0007) has to be selectable somewhere, and the brief for it requires `VECTOR_BACKEND=faiss\|qdrant`. | One line at the CONSTRUCTION site; no retrieval logic changed. The default returns `FaissFlatStore`, which holds a `VectorIndex` and forwards to it, so the default path is still the original code. `retrieve_vector` still receives `[(chunk, score)]`. BM25, RRF, reranking and both gates are untouched, and `tests/test_vector_store.py` asserts that `vector_store.py` imports none of them. |
| `src/vector_store.py` (new): `VectorStore`, `FaissFlatStore`, `QdrantStore`, `open_vector_store` | As above. | New module; nothing in `src/` imports it except the one `HybridRetriever.load()` line. |
| `src/config.py`: `vector_backend`, `qdrant_url`, `qdrant_collection` | The backend selection and its connection details. | Read in exactly one place, `open_vector_store()`. Defaults keep FAISS. |
| `src/hybrid_retrieval.py`: optional `stage_timings` dict sink on `HybridRetriever.retrieve_hybrid()`, filling `dense_ms`, `bm25_ms`, `rrf_ms`, `rerank_ms` | The brief requires per-stage retrieval latency in `/query` and the Operations page. The pipeline recorded only aggregate `retrieval_ms`. | Write-only and **observational**: no branch reads the values. The clock itself is not even created when the sink is absent (`clock = time.perf_counter if stage_timings is not None else None`), so a caller that passes nothing pays nothing. Verified byte-identical results with the sink on — see §8.1. |

`RAGPipeline._compute_index_version()` is the helper behind the
`index_version` property and is listed for completeness; it hashes the fetch
manifests' document hashes together with the chunk count and the embedding
model name. The version is **derived rather than stored**, so it cannot go
stale relative to the index it names.

Anything else the API wanted, it computed itself from what the pipeline already
returned — the retrieval trace, for instance, is assembled in
`service/services/answer.py` out of `RetrievedChunk.ranks`, `vector_score`,
`bm25_score`, `rrf_score`, `rerank_score`, `rerank_base_score` and
`rerank_boost`, all of which existed.

### 8.1 How the list is kept honest

`tests/console/test_limits_and_copy.py` holds the enforcement, and it checks
behaviour rather than just existence:

- every accessor above exists, `stage_timings` defaults to `None`, and it is
  the **last** parameter — a new positional parameter in the middle would
  break existing callers silently;
- the gate, fusion, chunking and top-k constants still hold the values
  recorded in `evaluation/results/scale_baseline.md`, so a change to any of
  them can never be accidental;
- a static scan of `service/` for assignments or `setattr` calls against a
  pipeline module, which is the one thing that would break the read-only rule
  without failing any behavioural test;
- this section mentions each accessor by name, so the document cannot go stale
  while the tests pass.

Separately, `tests/console/test_parity.py` runs 20 fixed questions through the
real pipeline and the HTTP API and requires the answer text to be
byte-identical, with the sections, citations, refusal decision, disclaimers,
context-block numbering and the whole reranked pool equal. That is the check
that the additive accessors did not quietly change what the pipeline
produces.

---

## 9. What is deliberately not here

- **No SSO/OIDC.** Two roles, hashed bearer tokens from env. Stated in
  [ADR-0005](adr/0005-auth-model.md).
- **No embeddings in Postgres.** Vectors live in FAISS; Postgres holds logs,
  feedback and evaluation runs only.
- **No write path to the corpus.** Documents and indexes are produced by the
  fetch and build scripts. The API's only index operation is an atomic
  read-only swap.
- **No server-side rendering.** A static SPA plus a JSON API is enough and
  keeps the deployment to two small containers.
- **No multi-region, no autoscaling.** Single VM, documented in
  [DEPLOYMENT.md](DEPLOYMENT.md).
