"""
The answer cache, and the key that makes its invalidation automatic.

See docs/adr/0003-caching.md for the decision. The implementation detail worth
reading is `AnswerCache.build_key`: everything that can change an answer is in
the key, so there is no code path that can forget to invalidate. Rebuild the
index and every key changes. Edit a prompt and every key changes. Nothing calls
a flush, because nothing has to.

The failure this design prevents is specific and nasty: a cached answer that
is correct for a corpus that no longer exists. Nobody notices, because the
answer looks fine.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .config import Settings

if TYPE_CHECKING:
    # Imported for typing only: `redis` is an optional runtime dependency and
    # the service must import cleanly without it installed.
    from redis import Redis
from .logging import get_logger
from .metrics import cache_requests_total
from .privacy import normalize_question

logger = get_logger(__name__)

# Settings that change retrieval, and therefore the answer. Taken from the
# PIPELINE's config (src/config.py), not the service's. Anything added here
# must genuinely affect output, or the cache loses its value for no reason.
_RETRIEVAL_FINGERPRINT_FIELDS = (
    "chunk_size_tokens",
    "chunk_overlap_tokens",
    "min_chunk_tokens",
    "embedding_model",
    "cross_encoder_model",
    "vector_top_k",
    "bm25_top_k",
    "rerank_candidates",
    "final_top_k",
    "rrf_k",
    "fusion_method",
    "convex_alpha",
    "use_reranker",
    "rerank_on_indexed_text",
    "use_section_boost",
    "section_boost",
    "max_context_chars",
    "dedupe_threshold",
    "context_ordering",
    "relevance_threshold",
    "use_relevance_gate",
    "use_relative_gate",
    "relative_margin",
    "pool_floor",
    "absolute_floor",
    "tier_relevance_threshold",
    "multi_tier_answer",
    "tier_top_k",
    "max_context_blocks",
    "use_query_decomposition",
    "decomposition_max_sub_questions",
    "use_factor_decomposition",
    "factor_min_factors",
    "llm_temperature",
    "llm_max_tokens",
)


def config_fingerprint(pipeline_config: Any) -> str:
    """Short hash of every retrieval-affecting setting.

    Short (16 hex) because it is one component of a key, not an identifier in
    its own right - and because it appears in log lines where a 64-character
    hash is noise.
    """
    values = {name: getattr(pipeline_config, name, None) for name in _RETRIEVAL_FINGERPRINT_FIELDS}
    if getattr(pipeline_config, "reranker", "base") != "base":      # left out for base, so existing keys hold
        values["reranker"] = pipeline_config.reranker
    encoded = json.dumps(values, sort_keys=True, default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:16]


def prompt_version(*prompts: str) -> str:
    """Short hash of the system prompts.

    A prompt edit changes every answer the system produces, so it must
    invalidate every cache entry. Hashing the prompt text means that happens
    without anyone remembering to bump a version number - which is the failure
    mode of a hand-maintained PROMPT_VERSION constant.
    """
    digest = hashlib.sha256()
    for prompt in prompts:
        digest.update(prompt.encode("utf-8"))
        digest.update(b"\x00")
    return digest.hexdigest()[:16]


@dataclass
class CacheResult:
    """What a lookup produced, and why."""

    hit: bool
    value: dict[str, Any] | None = None
    reason: str = "miss"

    @property
    def header_value(self) -> str:
        return "HIT" if self.hit else "MISS"


class AnswerCache:
    """Redis-backed cache for successful full answers.

    Optional by design: with no Redis configured every lookup is a miss and
    nothing else changes. The cache is never load-bearing for correctness, so
    a Redis outage degrades throughput and nothing else.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Redis | None = None
        self._available = False

    def connect(self) -> bool:
        """Connect, or decide to run without a cache. Never raises."""
        if not self.settings.cache_enabled or not self.settings.redis_url:
            logger.info("cache_disabled", extra={"reason": "not configured"})
            return False
        try:
            import redis

            self._client = redis.Redis.from_url(
                self.settings.redis_url,
                socket_timeout=1.0,
                socket_connect_timeout=1.0,
                decode_responses=True,
            )
            self._client.ping()
            self._available = True
            logger.info("cache_connected")
            return True
        except Exception as exc:
            # A missing cache must not stop the service starting. Logged once
            # at startup so the operator knows every request will be a MISS
            # rather than concluding the cache is working.
            logger.warning(
                "cache_unavailable",
                extra={"detail": type(exc).__name__},
            )
            self._client = None
            self._available = False
            return False

    @property
    def available(self) -> bool:
        return self._available and self._client is not None

    # ------------------------------------------------------------------ key
    @staticmethod
    def build_key(
        *,
        question: str,
        config_hash: str,
        prompt_hash: str,
        model: str,
        index_version: str,
    ) -> str:
        """The cache key. Every component is here to prevent one failure.

        The components are joined with a separator that cannot appear in any
        of them, so two different tuples cannot produce the same string. A
        plain concatenation would let a question ending in a digit collide
        with a different question plus a different fingerprint.
        """
        canonical = "\x1f".join(
            (
                normalize_question(question),
                config_hash,
                prompt_hash,
                model,
                index_version,
            )
        )
        return "answer:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    # --------------------------------------------------------------- access
    def get(self, key: str, *, bypass: bool = False) -> CacheResult:
        if bypass:
            cache_requests_total.labels(result="bypass").inc()
            return CacheResult(hit=False, reason="bypass")
        client = self._client
        if not self.available or client is None:
            cache_requests_total.labels(result="disabled").inc()
            return CacheResult(hit=False, reason="disabled")
        try:
            raw = client.get(key)
        except Exception as exc:
            cache_requests_total.labels(result="error").inc()
            logger.warning("cache_get_failed", extra={"detail": type(exc).__name__})
            return CacheResult(hit=False, reason="error")
        if raw is None:
            cache_requests_total.labels(result="miss").inc()
            return CacheResult(hit=False, reason="miss")
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            # A corrupt entry is dropped rather than returned. This can happen
            # if the response schema changed shape without the prompt or
            # config changing - rare, but a stale shape would break the client.
            cache_requests_total.labels(result="error").inc()
            logger.warning("cache_entry_corrupt")
            with contextlib.suppress(Exception):
                # Best-effort cleanup. If the delete also fails, the entry
                # expires on its own TTL and every read of it meanwhile takes
                # this same path, which is correct behaviour.
                client.delete(key)
            return CacheResult(hit=False, reason="corrupt")
        cache_requests_total.labels(result="hit").inc()
        return CacheResult(hit=True, value=value, reason="hit")

    def set(self, key: str, value: dict[str, Any]) -> None:
        """Store a successful full answer.

        The caller decides what is cacheable; this method does not second-guess
        it. The rules live in services/answer.py::is_cacheable so that they
        sit next to the answer object they inspect, and are tested there.
        """
        client = self._client
        if not self.available or client is None:
            return
        try:
            client.setex(
                key,
                self.settings.cache_ttl_seconds,
                json.dumps(value, default=str),
            )
        except Exception as exc:
            logger.warning("cache_set_failed", extra={"detail": type(exc).__name__})

    def client(self) -> Redis | None:
        """The raw client, for the rate limiter to share the connection."""
        return self._client if self.available else None
