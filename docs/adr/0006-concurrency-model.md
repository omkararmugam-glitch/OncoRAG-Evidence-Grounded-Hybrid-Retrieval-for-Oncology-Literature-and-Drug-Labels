# ADR-0006: One process, warmed models, bounded thread executor

**Status:** accepted - **Date:** 2026-11-07

## Context

The retrieval stack is synchronous and CPU-bound: a FAISS search, a BM25 pass
over ~85,000 chunks, and a cross-encoder forward pass per candidate. Loaded
models and indexes occupy ~2.4 GB resident. Measured retrieval latency is
~0.70 s mean and 0.97 s at p95, of which the cross-encoder is about two
thirds.

## Options considered

1. **async handlers calling the pipeline directly** - blocks the event loop
   for the duration of retrieval, serialising every request behind one,
   including `/healthz`. Wrong, and subtly so, because it looks concurrent.
2. **Several uvicorn workers** - each is a separate process with its own
   2.4 GB of models. Four workers is ~10 GB of RAM for no gain on a CPU-bound
   workload.
3. **One process, unbounded thread pool** - shares the models but accepts
   unlimited queued work, so under load every request slowly degrades until
   they all time out. The worst available behaviour.
4. **One process, bounded thread pool, reject when full** - shares the models
   and sheds load explicitly.

## Decision

Option 4, with the thread-safety assumption **measured rather than reasoned
about**.

- `MAX_CONCURRENCY` worker threads (default 2), queue bounded to `QUEUE_MAX`
  (default 8). A submission that cannot start within
  `QUEUE_TIMEOUT_SECONDS` (default 10) returns **503 with `Retry-After`**.
- **Models are warmed in the lifespan handler.** Both `EmbeddingModel` and
  `CrossEncoderReranker` build their model lazily on first use
  (`self._model = ...`); warming makes that write happen once, before any
  concurrency, so request threads are pure readers of the model.
- `scripts/concurrency_probe.py` runs the same queries serially and then from
  N threads x M repeats, asserting **bit-identical** results: chunk ids plus
  every stage score compared with `repr()`, because a thread-safety bug in a
  scoring stack perturbs floats rather than raising.
- Threads rather than processes, because sharing the loaded models is the
  entire point, and the expensive stages (FAISS, PyTorch forward passes)
  release the GIL.

## Consequences

- **Throughput is bounded by CPU and the API says so**, rather than queueing
  silently. At the default concurrency of 2, sustained throughput is about two
  concurrent retrievals; beyond that clients receive 503 and a `Retry-After`.
- Scaling is horizontal - more containers behind a load balancer, one worker
  each - as described in DEPLOYMENT.md.
- A passing probe does not prove thread safety in general; it shows that this
  build behaved deterministically under concurrency on this machine. The
  design does not rely on more than that, because the pool is bounded and the
  models are warmed before serving.
- `/healthz` and `/readyz` do **not** pass through the executor, so liveness
  remains answerable while the pool is saturated. A health check that queues
  behind retrieval gets the container killed exactly when it is busiest.
- One known shared-state wart, recorded rather than fixed:
  `src/reranker.get_reranker()` assigns `_SHARED_RERANKER.config = config` on
  every call. With a single process-wide `CONFIG` that write never changes the
  value, and the service always passes the same object - but it would be a
  race the moment per-request configuration were introduced.
