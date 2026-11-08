# ADR-0003: Redis answer cache, keyed on everything that can change an answer

**Status:** accepted - **Date:** 2026-11-07

## Context

A full `/query` costs a retrieval pass plus an LLM call: roughly 0.7 s of
local CPU, and one request against a free-tier quota that allows only a few
per minute. Repeated questions are the common case for a dashboard, so a cache
earns its place. But a cache that serves a stale answer after a corpus or
prompt change is worse than no cache, because the staleness is invisible to
the reader.

## Decision

An optional Redis cache (`CACHE_ENABLED`, and silently off when no Redis URL
is configured), keyed on the SHA-256 of:

    normalized question | config fingerprint | prompt version | model | index_version

### What each component is there to prevent

| Component | Prevents |
|---|---|
| normalized question (lowercased, whitespace collapsed, control characters stripped) | trivial misses on spacing and case, while keeping genuinely different wording distinct - "stage II" and "stage 2" must not share an entry |
| config fingerprint (top-k values, `rrf_k`, fusion method, convex alpha, gate thresholds, decomposition flags, chunk sizes) | serving an answer produced under different retrieval settings |
| prompt version (hash of the three system prompts) | serving an answer produced by an older prompt - a prompt edit changes every answer in the system |
| model name | mixing answers produced by different LLMs |
| index_version | serving an answer about a corpus that no longer exists |

**Invalidation is therefore implicit.** Nothing calls a flush. Rebuild the
index and every key changes; edit a prompt and every key changes. There is no
code path that can forget to invalidate, which is the failure a TTL-only cache
still has.

### What is never cached

Only a **successful full answer**. Excluded, each for its own reason:

- **retrieval-only fallbacks and anything with `error` set** - a cached LLM 429
  would make a transient quota failure look like a permanent property of the
  question;
- **gate refusals** - a refusal is a statement about the corpus, and a cached
  one would outlive the corpus change that fixed it;
- **everything from `/retrieve`** - it costs no LLM call, and caching four
  ranked lists per question spends memory for no saving.

TTL (`CACHE_TTL_SECONDS`, default 24 h) is a backstop against unbounded growth,
not the invalidation mechanism.

## Consequences

- `X-Cache: HIT|MISS` on every `/query` response, shown in the UI and exported
  as a Prometheus ratio.
- Redis is optional. Without it every request is a MISS and nothing else
  changes; the cache is never load-bearing for correctness.
- A hit returns an answer generated earlier, so the response carries
  `generated_at` and the UI displays it rather than implying freshness.
