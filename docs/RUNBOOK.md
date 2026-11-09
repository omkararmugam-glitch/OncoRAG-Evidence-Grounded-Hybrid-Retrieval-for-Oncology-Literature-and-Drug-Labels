# ClinicalRAG Console — runbook

What to do when something is wrong. Each section states the symptom first,
because that is what you have when you arrive, then how to confirm it, then
what to do, then what NOT to do.

Every `curl` below assumes `BASE=http://localhost:8000` and, where a command
needs admin, `ADMIN=<the admin bearer token>`.

```bash
export BASE=http://localhost:8000
export ADMIN=...                      # never echoed into shell history in prod
```

**The first command for any incident**, because it answers half the questions
below at once:

```bash
curl -s $BASE/readyz | python -m json.tool
curl -s -H "Authorization: Bearer $ADMIN" $BASE/api/v1/admin/runtime | python -m json.tool
```

---

## 1. The language model's quota is exhausted

**Symptom.** Answers stop appearing. The Ask page shows a yellow
"generation unavailable" panel with retrieval results beneath it. No error
page, no 500s.

**This is not an outage.** Retrieval-only is a designed mode (invariant 6).
The service is still answering; it is answering with passages instead of
prose.

**Confirm:**

```bash
curl -s $BASE/metrics | grep -E 'llm_errors_total|llm_rate_limited_total'
curl -s -H "Authorization: Bearer $ADMIN" $BASE/api/v1/admin/runtime \
  | python -c "import json,sys; d=json.load(sys.stdin); print(d['mode'], d['llm_available'])"
```

`mode: "retrieval_only"` with a rising `llm_rate_limited_total` is quota
exhaustion. `mode: "full"` with rising `llm_errors_total` is something else —
go to §2.

**Do:**

1. Nothing urgent. The free tier resets on its own; the quota window is per
   minute and per day, so a per-minute exhaustion clears in under a minute.
2. If it is the daily quota and the service must keep generating, put a key
   with remaining quota in `GEMINI_API_KEY` and restart the API container.
   A restart costs ~40 seconds of model loading, during which `/readyz`
   returns 503 and the load balancer will not route to it.
3. Tighten `CONSOLE_RATE_LIMIT_QUERY_PER_MINUTE` if the exhaustion is caused
   by traffic rather than by a batch job. The default is deliberately low for
   this reason.

**Do not:**

- Do not disable the relevance gate to "save calls". The gate refuses before
  the call; disabling it increases call volume.
- Do not raise `CONSOLE_MAX_CONCURRENCY`. Concurrency is not the constraint;
  the provider's per-minute quota is, and more workers reach it faster.
- Do not cache failures. The cache deliberately stores only successful full
  answers — see §6 — so a quota failure is never served again later as if it
  were an answer.

---

## 2. Generation fails for a reason that is not quota

**Symptom.** `llm_errors_total` rising, `mode` still `full`, individual
requests returning the retrieval-only panel inconsistently.

**Confirm.** The client is never told the provider's message (it can carry key
fragments and endpoint paths), so the detail is in the server log:

```bash
docker compose logs --tail=200 api | grep -E '"event": *"(llm_error|generation_failed)"'
```

**Do:**

1. Read the `reason` field. `no_provider_configured` means the key is absent
   or empty — check the container's environment, not the `.env` file on disk;
   a compose change needs `docker compose up -d` to take effect.
2. A network error (`ConnectionResetError`, DNS failure) is usually the host's
   egress, not the provider. Test from inside the container:
   `docker compose exec api python -c "import urllib.request;
   print(urllib.request.urlopen('https://generativelanguage.googleapis.com', timeout=5).status)"`
3. A persistent provider error with a healthy network: set
   `GEMINI_API_KEY=` (empty) and restart. The service then runs in
   retrieval-only mode deliberately rather than failing one request in three,
   which is a better experience and a clearer signal.

---

## 3. The index is missing or will not load

**Symptom.** `/readyz` returns 503 with `"index_loaded": false`. `/healthz`
still returns 200 — the process is alive, it just has nothing to search.
Every `/query` and `/retrieve` returns 503.

**Confirm:**

```bash
curl -s $BASE/readyz | python -m json.tool
docker compose exec api ls -la /app/data/indexes
```

Expect `faiss.index`, `chunks.pkl` (or `chunks.json`), `bm25.pkl` and
`manifest.json`. The sizes at the current corpus scale are roughly 125 MB,
221 MB and 313 MB; a file that exists at a few hundred bytes is a truncated
write, which is worse than a missing one because it loads and returns
nonsense.

**Do:**

1. If the volume is simply not mounted, fix the mount. The index is mounted
   **read-only** by design (`:ro` in `docker-compose.yml`); a container cannot
   corrupt it.
2. If a file is truncated or the manifest does not match, rebuild on the host
   and reload rather than rebuilding inside the serving container:

   ```bash
   python scripts/build_index.py --out data/indexes_new
   curl -s -X POST -H "Authorization: Bearer $ADMIN" \
        -H 'content-type: application/json' \
        -d '{"index_dir": "/app/data/indexes_new"}' \
        $BASE/api/v1/admin/reload-index | python -m json.tool
   ```

   A rebuild takes about 36 minutes at 85,000 chunks, almost all of it
   embedding; `scripts/build_index.py` checkpoints and resumes, so an
   interrupted build does not start over.
3. If the index is gone entirely and there is no backup, the corpus is still
   on disk under `data/documents/` and the manifests under `data/manifests/`.
   Rebuilding from those reproduces the same index; nothing is lost but time.

**Do not** delete `data/indexes/` to "force a rebuild". The running container
is serving from it, and the reload protocol in §5 exists so you never have to.

---

## 4. Latency is high

**Symptom.** p95 on `/query` or `/retrieve` well above its usual value.

**Confirm which stage**, because the five stages fail for completely different
reasons:

```bash
curl -s $BASE/metrics | grep retrieval_stage_seconds_bucket | grep -E 'stage="(dense|bm25|rrf|rerank)"'
```

Expected shape at the current scale, on a 4-core CPU container:

| Stage | Typical p95 | Scales with | If it is high |
|---|---:|---|---|
| `dense` (embed + FAISS) | ~75 ms | corpus size, linearly | FAISS is an exact scan; see §4.1 |
| `bm25` | ~660 ms | corpus size and vocabulary | the known hot spot; see §4.2 |
| `rrf` | <1 ms | pool size only | never the problem |
| `rerank` | ~1,200 ms | `rerank_candidates` only, **not** corpus size | CPU contention or thermal throttling |

**4.1 Dense search.** `IndexFlatIP` is a brute-force inner-product scan, so it
is linear in chunk count. At 85,153 chunks it is ~8 ms and not worth touching.
If the corpus grows an order of magnitude, HNSW becomes worth *proposing* —
and the project's own rule is that it may not be switched without a measured
recall comparison, not just a latency one.

**4.2 BM25.** `rank_bm25` scores every document in Python per query and is the
largest single stage after reranking. `bm25s` is ~150× faster (1.3 ms vs
202.7 ms measured), **and it was not adopted**: behind the identical
tokenizer it reproduced the same top-1 for 22 of 25 queries and a mean
overlap@20 of 18.64, but an identical ranking for 0 of 25, because it defaults
to the Lucene BM25 variant where `rank_bm25` uses Okapi. The measurement is in
`evaluation/results/scale_latency.json` under `bm25s_comparison`. Do not swap
it in during an incident.

**4.3 Reranking.** The cross-encoder is a fixed 18 candidates regardless of
corpus size, so a rise here is about the machine, not the data. Check
`executor.in_flight` and `executor.queue_depth` in `/api/v1/admin/runtime`: if
the queue is deep, requests are waiting for a worker and the latency is
queueing, not compute. Raise `CONSOLE_MAX_CONCURRENCY` only up to the
container's CPU limit — the cross-encoder releases the GIL inside torch, but
beyond the core count the workers simply contend.

**Do not** raise `CONSOLE_QUEUE_MAX` to make 503s stop. A deeper queue
converts shed requests into slow ones, which is worse: the client has already
given up and the worker is still computing an answer nobody will read.

---

## 5. An index reload went wrong

**Symptom.** `POST /api/v1/admin/reload-index` returned `{"swapped": false}`,
or returned success but answers now look wrong.

**`swapped: false` means nothing changed.** The reload protocol loads the new
index, runs a known-answerable readiness question against it, and only then
promotes it in a single assignment. The previous index served every request
throughout. There is nothing to roll back.

**Confirm what is serving:**

```bash
curl -s -H "Authorization: Bearer $ADMIN" $BASE/api/v1/admin/runtime \
  | python -c "import json,sys; d=json.load(sys.stdin); print(d['index_version'], d['index_dir'], d['chunks'])"
```

**If the swap succeeded and the answers are wrong**, roll back by reloading
the previous directory:

```bash
curl -s -X POST -H "Authorization: Bearer $ADMIN" \
     -H 'content-type: application/json' \
     -d '{"index_dir": "/app/data/indexes_previous"}' \
     $BASE/api/v1/admin/reload-index
```

This is why the deployment procedure keeps the previous index directory rather
than overwriting in place — see [DEPLOYMENT.md](DEPLOYMENT.md).

**The cache does not need clearing.** Every cache key includes
`index_version`, which is derived from the manifest's document hashes plus the
chunk count and the embedding model name. A new index has a new version, so
its key space is new and the old entries become unreachable and expire. Entries
for an index you roll BACK to are still valid, which is correct: they were
produced by exactly that index, that config and that prompt.

---

## 6. The cache is behaving oddly

**Expected behaviour, so you can tell odd from normal:**

- `X-Cache: HIT|MISS` on every `/query` response.
- Only **successful, fully generated** answers are cached. Never an LLM
  failure, never a refusal caused by an error, never an answer whose citations
  failed verification. A cached refusal would outlive the corpus change that
  fixed it, and a cached quota failure would be served as an answer.
- A gate refusal is also not cached, for the same reason: it is a statement
  about the corpus, not about the question.
- Redis absent or unreachable → the cache disables itself at startup, logs
  once, and every request reports `MISS`. The service does not fail.

**Confirm:**

```bash
curl -s $BASE/metrics | grep -E 'cache_(hits|misses|errors)_total'
docker compose exec redis redis-cli INFO keyspace
docker compose exec redis redis-cli --scan --pattern 'answer:*' | head
```

**To clear it deliberately** (there is no endpoint for this on purpose — it is
a Redis operation, not an API feature):

```bash
docker compose exec redis redis-cli --scan --pattern 'answer:*' | \
  xargs -r -n 100 docker compose exec -T redis redis-cli DEL
```

A `FLUSHALL` also removes the rate-limit counters, which briefly resets every
client's budget. That is usually acceptable; know that you did it.

---

## 7. The database is unavailable

**Symptom.** Query logging stops. `/api/v1/admin/queries` returns 503.
Answers keep working.

**This asymmetry is deliberate.** The write path never raises: the answer is
the product and the log row is telemetry, so telemetry cannot fail the
product. Admin *reads* do raise, because an operator asking for the query log
must be told the store is down rather than shown an empty table that reads as
"no queries yet".

**Do:**

```bash
docker compose ps postgres
docker compose logs --tail=100 postgres
docker compose exec api python -c "from service.db.session import init_engine, session_scope; \
from service.core.config import get_settings; init_engine(get_settings()); \
import sqlalchemy; \
print(next(iter(session_scope())).execute(sqlalchemy.text('select 1')).scalar())"
```

Restore from backup per [DEPLOYMENT.md](DEPLOYMENT.md#backup-and-restore) if
the volume is damaged. Nothing in the serving path reads the database, so a
restore can be taken at leisure; what is lost is telemetry and feedback.

---

## 8. Requests are being shed with 503

**Symptom.** Clients see 503 with `Retry-After`. `error: "overloaded"`.

**This is the design working.** Admission is bounded at
`max_concurrency + queue_max`; past that, a request is refused immediately
instead of joining an unbounded queue that guarantees everyone a timeout.

**Confirm:**

```bash
curl -s -H "Authorization: Bearer $ADMIN" $BASE/api/v1/admin/runtime \
  | python -c "import json,sys; d=json.load(sys.stdin); print(d['executor'])"
```

`rejected_queue_full` rising means arrival rate exceeds service rate.
`rejected_timeout` rising means requests are waiting longer than
`CONSOLE_QUEUE_TIMEOUT_SECONDS` for a worker.

**Do:** add a container (horizontal) before raising limits (vertical). One
worker process per container is deliberate — the models are 2.4 GB resident
and two workers in one container double that for no throughput gain on a
CPU-bound stage. See
[ADR 0006](adr/0006-concurrency-model.md).

---

## 9. Readiness flaps

**Symptom.** The load balancer removes and re-adds the instance.

`/readyz` requires the index loaded **and** the models warmed — the
bi-encoder and cross-encoder each having run at least once. Reporting ready
before warm-up sends the first real request into a 30-second model load.

Flapping after a healthy start usually means the readiness check is competing
with request load for CPU and timing out at the balancer rather than failing.
Raise the balancer's readiness timeout to 5 seconds; `/readyz` itself does
not go through the bounded executor, so it cannot queue behind retrieval.

---

## 9a. The dense backend is Qdrant and something is wrong with it

**This only applies if `VECTOR_BACKEND=qdrant`.** The default is FAISS, which
is in-process and has nothing to go wrong independently of the API.

**Which backend is serving?** The store logs it at load, and the collection's
point count is the other half of the answer:

```bash
docker compose logs api | grep -E 'Loaded FAISS index|Attached to Qdrant'
curl -s http://127.0.0.1:6333/collections/clinicalrag_chunks \
  | python -m json.tool | head -20
```

**Symptom: the API will not start, saying the collection is stale.**

```
Qdrant collection 'clinicalrag_chunks' holds 85153 points but the chunk
metadata has 91204 chunks. The collection is stale.
```

This is the check working. The index was rebuilt and the collection was not,
so the two disagree about what chunk a position refers to — which would make
every citation point at the wrong document while returning 200. Re-sync:

```bash
python scripts/qdrant_sync.py --recreate     # ~65 s for 85,153 points
```

**Symptom: a query fails with "does not match the chunk metadata".** Same
cause, caught one layer later: the point count matched but the payload's
`chunk_id` did not. Same fix. Do not work around it by clearing the payload
check — it is the only thing standing between a stale collection and silently
wrong citations.

**Symptom: Qdrant is unreachable.** The store says so and names the fix
(`docker compose up -d qdrant`). There is no automatic fallback to FAISS, on
purpose: a backend that silently changed under a running service would make
two answers to the same question incomparable, with nothing in the response
to say which store produced which. Set `VECTOR_BACKEND=faiss` and restart if
you want FAISS.

**Symptom: results differ from the FAISS-backed deployment.** Expected, and
quantified: Qdrant's default HNSW graph returned a genuinely lower-scoring
chunk on 63 of 300 queries (mean recall@20 = 0.969). Under exact search the
two agree on every determined ranking decision. If parity matters more than
latency for an investigation, force exact search rather than reasoning about
it:

```python
store.exact = True      # bypasses the HNSW graph; see src/vector_store.py
```

Full numbers: `evaluation/results/vector_backend.md`.

---

## 10. Rollback

In order of blast radius, smallest first:

1. **Bad index** → reload the previous index directory (§5). Seconds, no
   restart, no downtime.
2. **Bad API image** → `docker compose up -d api` with the previous tag. One
   container restart, ~40 s of unreadiness, the web container keeps serving
   and shows its error state.
3. **Bad web image** → `docker compose up -d web` with the previous tag.
   Seconds; nginx serves static files.
4. **Bad configuration** → `.env` is read at startup only, so a config
   rollback is an edit plus `docker compose up -d`. `Settings` validates
   fail-fast, so a bad value stops the container rather than serving a
   half-configured API: if the API will not start after a config change, read
   its first ten log lines, the reason is there.
5. **Bad migration** → `alembic downgrade -1`. No migration in this project
   drops a column; the tables are append-only telemetry, so a downgrade is
   recoverable.

6. **Bad dense backend** → `VECTOR_BACKEND=faiss` and
   `docker compose up -d api`. FAISS needs no external service and no sync, so
   this is always available as the way back.

Nothing here rolls back the pipeline, because no release changes it: the index
and the prompts are data and configuration, not image contents.
