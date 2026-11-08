# ADR-0001: FastAPI for the API layer

**Status:** accepted - **Date:** 2026-11-07

## Context

The console needs an HTTP API over a synchronous, CPU-bound retrieval stack
(FAISS, rank-bm25, two transformer models). Three requirements bear on the
choice: a machine-readable schema the frontend client is generated from,
validation strict enough to reject a 100 KB question before any model runs,
and a startup hook that loads ~2.4 GB of models exactly once.

## Options considered

1. **FastAPI** - ASGI, Pydantic v2 validation, OpenAPI generated from the
   models, lifespan hook.
2. **Flask** - synchronous, which actually matches the workload, but
   validation and OpenAPI are add-ons (flask-smorest, apispec) and the schema
   becomes a second artefact to keep in sync. That is precisely the drift this
   project has already been bitten by in its documentation.
3. **Django + DRF** - brings an ORM, admin and auth, almost all of which is
   unused here (three small tables, two roles). Heaviest option.
4. **Litestar** - comparable feature set, smaller ecosystem, no advantage that
   offsets that.

## Decision

FastAPI, because the OpenAPI schema is a by-product of the request and
response models rather than a document somebody maintains. That property is
what makes the generated TypeScript client (ADR-0002) trustworthy, and CI
enforces it: the client is regenerated and the build fails if it differs from
what is committed.

## Consequences

- The schema is the contract. Changing a response shape changes the generated
  client, and CI fails until the client is regenerated. That is the point.
- **ASGI does not make a CPU-bound stack concurrent.** Retrieval is not
  awaitable. It runs in a bounded executor (ADR-0006). Declaring handlers
  `async def` and calling the pipeline inside them would block the event loop
  and serialise every request behind one - including `/healthz`, which would
  then fail under load and get the container killed.
- Pydantic v2 is already used by `src/config.py`, so no new validation concept
  enters the project.
