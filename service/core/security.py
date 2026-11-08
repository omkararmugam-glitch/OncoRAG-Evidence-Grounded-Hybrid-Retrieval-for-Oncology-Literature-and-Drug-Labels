"""
Bearer-token auth with two roles, and per-IP rate limiting.

See docs/adr/0005-auth-model.md. Two things here are worth more than their
line count:

CONSTANT-TIME COMPARISON. Tokens are compared with `hmac.compare_digest`
against configured SHA-256 hashes. A plain `==` on a secret leaks its prefix
through timing: an attacker who can measure response time can discover the
token one byte at a time. The comparison is also done against the HASH rather
than the token, so the configured value is useless if the environment leaks.

OPEN VIEWER MODE RATHER THAN A DEFAULT PASSWORD. With no token hashes
configured the API allows query and browse, refuses admin, and logs a warning.
The alternative - shipping a default credential - reliably reaches production,
and a default that is documented is still a default that is in the wild.
`Settings` refuses to start in `production` without tokens, so the convenience
cannot escape development.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from enum import Enum
from typing import Annotated, Any

from fastapi import Depends, Request

from .config import Settings, get_settings
from .errors import ForbiddenError, RateLimitedError, UnauthorizedError
from .logging import get_logger

logger = get_logger(__name__)


class Role(str, Enum):
    VIEWER = "viewer"
    ADMIN = "admin"


@dataclass(frozen=True)
class Principal:
    """Who is making the request - a ROLE, not a person.

    There is no user model, so `token_fingerprint` is the first 8 hex
    characters of the token hash: enough to tell two tokens apart in a log,
    not enough to reconstruct either. `anonymous` is true in open viewer mode.
    """

    role: Role
    anonymous: bool = False
    token_fingerprint: str | None = None

    @property
    def is_admin(self) -> bool:
        return self.role is Role.ADMIN


def hash_token(token: str) -> str:
    """SHA-256 of a token, for configuring the allowlist.

    Exposed so the operator can generate hashes with the same function the
    service verifies against - a mismatch there is a confusing failure.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _extract_bearer(request: Request) -> str | None:
    header = request.headers.get("authorization") or ""
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _match(token_hash: str, candidates: frozenset[str]) -> bool:
    """Constant-time membership test.

    Every candidate is compared even after a match, so the number of
    comparisons does not depend on WHICH token was supplied. `any(...)` with a
    short-circuit would leak position through timing.
    """
    found = False
    for candidate in candidates:
        if hmac.compare_digest(token_hash, candidate):
            found = True
    return found


def authenticate(request: Request, settings: Settings) -> Principal:
    """Resolve the caller's role, or raise."""
    if not settings.auth_configured:
        return Principal(role=Role.VIEWER, anonymous=True)

    token = _extract_bearer(request)
    if token is None:
        raise UnauthorizedError("Provide a bearer token: `Authorization: Bearer <token>`.")

    digest = hash_token(token)
    if _match(digest, settings.admin_hashes):
        return Principal(role=Role.ADMIN, token_fingerprint=digest[:8])
    if _match(digest, settings.viewer_hashes):
        return Principal(role=Role.VIEWER, token_fingerprint=digest[:8])

    # Logged with a fingerprint of the REJECTED hash, never the token. Enough
    # to spot a misconfigured client repeatedly failing; useless to an
    # attacker reading logs.
    logger.warning("auth_rejected", extra={"token_fingerprint": digest[:8]})
    raise UnauthorizedError("The supplied token is not recognised.")


def require_viewer(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Principal:
    return authenticate(request, settings)


def require_admin(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Principal:
    principal = authenticate(request, settings)
    if not principal.is_admin:
        # 403 and not 404: hiding the existence of admin endpoints would also
        # hide them from the operator, and the OpenAPI schema lists them
        # anyway.
        raise ForbiddenError()
    return principal


# --------------------------------------------------------------------------
# Rate limiting
# --------------------------------------------------------------------------
class RateLimiter:
    """Sliding-window limiter, per IP, Redis-backed when available.

    PER IP RATHER THAN PER TOKEN, deliberately: a token is shared by everyone
    who holds it, so it is not a useful identity for quota purposes. Per IP is
    imperfect behind a shared NAT, which is why the limits are generous enough
    for a human and tight enough to protect the LLM quota.

    The in-memory fallback is PER PROCESS. With one worker per container that
    is the whole instance; behind several containers each enforces its own
    budget, so the effective global limit is the per-instance limit times the
    instance count. Stated here because an operator sizing the LLM quota needs
    to know it, and Redis is the fix.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._memory: dict[str, deque[float]] = defaultdict(deque)
        # Typed as Any rather than `Redis`: `redis` is an optional runtime
        # dependency and this module must import without it installed.
        self._redis: Any | None = None

    def attach_redis(self, client: Any) -> None:
        self._redis = client

    def _window_seconds(self) -> int:
        return 60

    def check(self, request: Request, bucket: str, limit: int) -> None:
        if not self.settings.rate_limit_enabled:
            return

        client = request.client.host if request.client else "unknown"
        # X-Forwarded-For is trusted only because nginx sets it and the API is
        # not reachable directly in the compose topology. If the API were
        # exposed, a client could spoof this and defeat the limiter.
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            client = forwarded.split(",")[0].strip()

        key = f"ratelimit:{bucket}:{client}"
        window = self._window_seconds()

        if self._redis is not None:
            try:
                count = self._redis.incr(key)
                if count == 1:
                    self._redis.expire(key, window)
                if count > limit:
                    ttl = self._redis.ttl(key)
                    raise RateLimitedError(
                        f"Limit is {limit} requests per minute for this endpoint.",
                        retry_after_seconds=max(int(ttl), 1),
                    )
                return
            except RateLimitedError:
                raise
            except Exception as exc:
                # Redis down must not take the API down with it. Fall through
                # to the in-memory limiter and say so once.
                logger.warning(
                    "rate_limit_redis_unavailable",
                    extra={"detail": type(exc).__name__},
                )

        now = time.monotonic()
        hits = self._memory[key]
        while hits and now - hits[0] > window:
            hits.popleft()
        if len(hits) >= limit:
            retry_after = max(int(window - (now - hits[0])), 1)
            raise RateLimitedError(
                f"Limit is {limit} requests per minute for this endpoint.",
                retry_after_seconds=retry_after,
            )
        hits.append(now)

        # Bound the dictionary. Without this, one key per distinct client IP
        # accumulates for the process lifetime - a slow leak that a scanner
        # hitting random Host headers would accelerate.
        if len(self._memory) > 10_000:
            stale = [k for k, v in self._memory.items() if not v or now - v[-1] > window]
            for k in stale:
                self._memory.pop(k, None)


_limiter: RateLimiter | None = None


def get_rate_limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = RateLimiter(get_settings())
    return _limiter
