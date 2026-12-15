"""
Shared response pieces: the error envelope, pagination, and the fields every
response carries.

CONTRACT-FIRST, DELIBERATELY. These models are written before the handlers,
because the OpenAPI schema generated from them is what the frontend's
TypeScript client is generated from (see docs/adr/0002-frontend-stack.md).
Writing handlers first and schemas afterwards produces a contract that
describes whatever the code happened to return, which is how a response shape
and a client drift apart.

Two conventions are enforced across every endpoint:

  request_id    on every response and every error. The same value appears in
                the structured log line and in the X-Request-ID header, so a
                user can quote it and an operator can find the request.
  index_version on every response that depends on the corpus. An answer is
                only meaningful relative to the index that produced it, and
                the UI shows it rather than leaving the reader to assume.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ApiModel(BaseModel):
    """Base for every schema in the service.

    `extra="forbid"` on REQUESTS is what makes a typo in a client a 422 rather
    than a silently ignored parameter. It is applied per-request-model rather
    than here, because responses must stay additive: a client built against an
    older schema has to tolerate a new field.
    """

    model_config = ConfigDict(
        populate_by_name=True,
        ser_json_timedelta="float",
        use_attribute_docstrings=True,
    )


def utc_now() -> datetime:
    return datetime.now(UTC)


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------
ErrorCode = Literal[
    "validation_error",
    "unauthorized",
    "forbidden",
    "not_found",
    "rate_limited",
    "overloaded",
    "index_unavailable",
    "upstream_unavailable",
    "internal_error",
]


class ErrorDetail(ApiModel):
    """One field-level problem, for validation errors."""

    field: str | None = Field(
        default=None, description="Dotted path to the offending field, if any."
    )
    message: str = Field(description="What is wrong, in plain language.")


class ErrorEnvelope(ApiModel):
    """The body of every non-2xx response.

    One shape for every error, so a client has exactly one error-handling
    path. `message` is safe to display: it never contains a stack trace, a
    file path, a SQL fragment or an upstream provider's raw error, all of
    which are logged server-side against the same request_id instead.
    """

    error: ErrorCode = Field(description="Stable machine-readable code.")
    message: str = Field(description="Human-readable, safe to display.")
    details: list[ErrorDetail] = Field(default_factory=list)
    request_id: str = Field(description="Matches X-Request-ID and the server log.")
    retry_after_seconds: int | None = Field(
        default=None,
        description="Set on 429 and 503. Mirrors the Retry-After header.",
    )


# --------------------------------------------------------------------------
# Pagination
# --------------------------------------------------------------------------
class PageMeta(ApiModel):
    """Pagination state. Server-side only.

    Invariant 5: the browser never receives a full-corpus payload. Every
    collection endpoint is paginated with a hard server-side cap on
    `page_size`, so a client cannot request 85,000 chunks by asking nicely.
    """

    page: int = Field(ge=1, description="1-based page number.")
    page_size: int = Field(ge=1, description="Items in this page.")
    total_items: int = Field(ge=0, description="Total matching items.")
    total_pages: int = Field(ge=0)
    has_next: bool
    has_previous: bool

    @classmethod
    def build(cls, page: int, page_size: int, total_items: int) -> PageMeta:
        total_pages = (total_items + page_size - 1) // page_size if page_size else 0
        return cls(
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
            has_next=page < total_pages,
            has_previous=page > 1,
        )


class Page(ApiModel, Generic[T]):
    """A page of results plus the metadata needed to navigate."""

    items: list[T]
    meta: PageMeta
    request_id: str
    index_version: str


# --------------------------------------------------------------------------
# Health
# --------------------------------------------------------------------------
class HealthResponse(ApiModel):
    """Liveness. Deliberately cheap: no index, no database, no models.

    This endpoint must answer while the executor is saturated, which is why it
    does not go through it. A health check that queues behind retrieval gets
    the container killed exactly when it is busiest.
    """

    status: Literal["ok"] = "ok"
    service: str
    version: str
    uptime_seconds: float


class ComponentStatus(ApiModel):
    name: str
    ready: bool
    detail: str | None = None


class ReadinessResponse(ApiModel):
    """Readiness: can this process actually serve a query?

    `ready` is false until the index is loaded AND both transformer models are
    warmed. Returning ready before warm-up would hand the first real user a
    15-second first request and, behind a load balancer, would route traffic
    to a container that cannot yet serve it.
    """

    ready: bool
    index_version: str
    components: list[ComponentStatus]
    experimental_providers: list[str] = Field(
        default_factory=list,
        description="Experimental, not-recommended providers this server allows (ALLOW_EXPERIMENTAL=1). Empty by default.",
    )
    mode: Literal["full", "retrieval_only"] = Field(
        description=(
            "retrieval_only when no LLM provider is configured or available. "
            "This is a first-class mode, not a degraded state: the retrieval "
            "half of the system is the half with measured results."
        )
    )
