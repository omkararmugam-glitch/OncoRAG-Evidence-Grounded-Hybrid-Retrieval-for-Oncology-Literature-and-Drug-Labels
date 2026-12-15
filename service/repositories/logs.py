"""
Writes and reads for query_log and feedback.

THE WRITE PATH NEVER RAISES. Every write goes through `optional_session`,
which yields None if the database is unavailable and swallows failures with a
warning. The reasoning is in docs/ARCHITECTURE.md: the answer is the product
and the log row is telemetry, so telemetry must not be able to fail the
product.

THE PRIVACY DEFAULT IS ENFORCED HERE, not left to the caller. `record_query`
takes the raw question because it needs to hash it, and decides for itself
whether any text is stored - so there is exactly one place that can get that
decision wrong, and one place for the privacy test to check.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, cast

from sqlalchemy import case, delete, func, select
from sqlalchemy.engine import CursorResult

from ..core.config import get_settings
from ..core.logging import get_logger
from ..core.metrics import retention_deleted_total
from ..core.privacy import question_hash, redact
from ..db.models import Feedback, LlmUsage, QueryLog
from ..db.session import optional_session, session_scope

logger = get_logger(__name__)


def record_query(response: Any, *, question: str, cached: bool) -> None:
    """Log one answered query. Never raises."""
    settings = get_settings()

    text_to_store: str | None = None
    if settings.log_question_text:
        result = redact(question)
        text_to_store = result.text
        if result.redacted_anything:
            # The COUNTS are logged, never the text. This is how an operator
            # can tell that redaction is doing something without reading what
            # it redacted.
            logger.info("question_redacted", extra={"redactions": result.counts})

    citations = response.citations
    with optional_session() as session:
        if session is None:
            return
        session.add(
            QueryLog(
                request_id=response.request_id,
                question_hash=question_hash(question),
                question_text=text_to_store,
                question_length=len(question),
                mode=response.mode,
                refused_by=response.refusal.by,
                gate_score=response.refusal.gate_score,
                sections_included=[s.tier for s in response.sections_included],
                citation_count=len(citations.verified) if citations else 0,
                invalid_citation_count=(len(citations.invalid_numbers) if citations else 0),
                disclaimers_added_count=len(response.disclaimers.added_by_code),
                cache_hit=cached,
                total_ms=response.timings_ms.get("total_ms", 0.0),
                retrieval_ms=response.timings_ms.get("retrieval_ms"),
                generation_ms=response.timings_ms.get("generation_ms"),
                model=response.model,
                provider=response.provider,
                index_version=response.index_version,
            )
        )


def record_usage(*, request_id: str, rag_mode: str, provider: str, model: str, answer_cached: bool,
                 usage: dict[str, Any], latency_ms: float) -> None:
    """One row of counts per query. Never raises."""
    with optional_session() as session:
        if session is None:
            return
        session.add(LlmUsage(
            request_id=request_id, rag_mode=rag_mode, provider=provider, model=model,
            answer_cached=answer_cached, latency_ms=latency_ms,
            **{k: usage[k] for k in ("calls", "cache_hits", "retries", "provider_failed",
                                     "input_tokens", "output_tokens", "estimated_cost_usd")},
        ))


# shortcut: percentiles are computed here over the newest rows; push into the database if this table grows large.
USAGE_ROW_LIMIT = 20_000


def _usage_group(name: str, rows: list[Any]) -> dict[str, Any]:
    latency = sorted(r.latency_ms for r in rows)
    calls = sum(r.calls for r in rows)
    failed = sum(r.provider_failed for r in rows)

    def percentile(q: float) -> float:
        return round(latency[min(len(latency) - 1, int(q * len(latency)))], 1) if latency else 0.0

    return {
        "name": name,
        "requests": len(rows),
        "answer_cache_hits": sum(r.answer_cached for r in rows),
        "model_calls": calls,
        "input_tokens": sum(r.input_tokens or 0 for r in rows),
        "output_tokens": sum(r.output_tokens or 0 for r in rows),
        "estimated_cost_usd": round(sum(r.estimated_cost_usd for r in rows), 6),
        "latency_p50_ms": percentile(0.5),
        "latency_p95_ms": percentile(0.95),
        "model_cache_hit_rate": round(sum(r.cache_hits for r in rows) / calls, 3) if calls else 0.0,
        "provider_failed_rate": round(failed / calls, 3) if calls else 0.0,
        "retries": sum(r.retries for r in rows),
    }


def usage_summary(*, window_hours: int) -> dict[str, Any]:
    since = datetime.now(UTC) - timedelta(hours=window_hours)
    with session_scope() as session:
        rows = list(session.execute(
            select(LlmUsage).where(LlmUsage.created_at >= since)
            .order_by(LlmUsage.created_at.desc()).limit(USAGE_ROW_LIMIT)
        ).scalars().all())

        def grouped(key: str) -> list[dict[str, Any]]:
            names = sorted({getattr(r, key) for r in rows})
            return [_usage_group(n, [r for r in rows if getattr(r, key) == n]) for n in names]

        return {"window_hours": window_hours, "total": _usage_group("all", rows),
                "by_mode": grouped("rag_mode"), "by_provider": grouped("provider"),
                "truncated": len(rows) == USAGE_ROW_LIMIT}


def record_feedback(payload: Any, *, index_version: str) -> int | None:
    """Store feedback. Returns the row id, or None if the store is down."""
    comment = None
    if payload.comment:
        # Always redacted, regardless of the text-logging flag: a comment box
        # invites "call me on ...", and unlike a question it has no
        # legitimate reason to be stored verbatim.
        comment = redact(payload.comment).text

    # Attach the question hash by looking up the request id, so feedback can be
    # aggregated per question without the client resending the question.
    found_hash: str | None = None
    try:
        with session_scope() as session:
            found_hash = session.scalar(
                select(QueryLog.question_hash)
                .where(QueryLog.request_id == payload.request_id)
                .limit(1)
            )
    except Exception:
        logger.warning("feedback_hash_lookup_failed")

    row = Feedback(
        request_id=payload.request_id,
        question_hash=found_hash,
        rating=payload.rating,
        category=payload.category,
        comment=comment,
        index_version=index_version,
    )
    with optional_session() as session:
        if session is None:
            return None
        session.add(row)
        session.flush()
        return int(row.id)


# --------------------------------------------------------------------------
# Admin reads. These are allowed to raise: an operator asking for the query
# log should be told the store is unavailable, not shown an empty table that
# reads as "no queries yet".
# --------------------------------------------------------------------------
def query_aggregates(*, window_hours: int, limit: int) -> dict[str, Any]:
    settings = get_settings()
    since = datetime.now(UTC) - timedelta(hours=window_hours)

    with session_scope() as session:
        total = (
            session.scalar(
                select(func.count()).select_from(QueryLog).where(QueryLog.created_at >= since)
            )
            or 0
        )

        refusal_rows = session.execute(
            select(QueryLog.refused_by, func.count())
            .where(QueryLog.created_at >= since)
            .group_by(QueryLog.refused_by)
        ).all()

        aggregate_rows = session.execute(
            select(
                QueryLog.question_hash,
                func.count().label("times_asked"),
                func.max(QueryLog.created_at).label("last_asked"),
                func.avg(QueryLog.total_ms).label("mean_ms"),
                func.sum(
                    # `case` is the standalone construct in SQLAlchemy 2;
                    # `func.case` is a generic function call and rejects
                    # `else_`, which fails at query-build time rather than in
                    # the database.
                    case((QueryLog.refused_by != "none", 1), else_=0)
                ).label("refusals"),
                func.max(QueryLog.question_text).label("sample_text"),
            )
            .where(QueryLog.created_at >= since)
            .group_by(QueryLog.question_hash)
            .order_by(func.count().desc())
            .limit(limit)
        ).all()

        recent_rows = (
            session.execute(
                select(QueryLog)
                .where(QueryLog.created_at >= since)
                .order_by(QueryLog.created_at.desc())
                .limit(limit)
            )
            .scalars()
            .all()
        )

        return {
            "total_queries": int(total),
            "window_hours": window_hours,
            "text_logging_enabled": settings.log_question_text,
            "refusals_by_kind": {str(kind): int(count) for kind, count in refusal_rows},
            "aggregates": [
                {
                    "question_hash": row.question_hash,
                    # Null unless text logging is on. The column is read
                    # rather than special-cased, so this cannot accidentally
                    # return text the flag says should not exist.
                    "question_text": row.sample_text,
                    "times_asked": int(row.times_asked),
                    "last_asked": row.last_asked,
                    "refusal_rate": round(
                        float(row.refusals or 0) / max(int(row.times_asked), 1), 3
                    ),
                    "mean_total_ms": round(float(row.mean_ms or 0.0), 1),
                }
                for row in aggregate_rows
            ],
            "recent": [
                {
                    "id": row.id,
                    "created_at": row.created_at,
                    "request_id": row.request_id,
                    "question_hash": row.question_hash,
                    "question_text": row.question_text,
                    "question_length": row.question_length,
                    "mode": row.mode,
                    "refused_by": row.refused_by,
                    "gate_score": row.gate_score,
                    "sections_included": row.sections_included or [],
                    "citation_count": row.citation_count,
                    "invalid_citation_count": row.invalid_citation_count,
                    "disclaimers_added_count": row.disclaimers_added_count,
                    "cache_hit": row.cache_hit,
                    "total_ms": row.total_ms,
                    "model": row.model,
                    "index_version": row.index_version,
                }
                for row in recent_rows
            ],
        }


def feedback_summary(*, limit: int) -> dict[str, Any]:
    with session_scope() as session:
        total = session.scalar(select(func.count()).select_from(Feedback)) or 0
        by_category = session.execute(
            select(
                Feedback.category,
                # Labelled `n`, not `count`: `Row.count` is tuple's own
                # method, and although SQLAlchemy resolves the label over it
                # at runtime (verified), relying on that is a trap for the
                # next reader and the type checker reads it as the method.
                func.count().label("n"),
                func.avg(Feedback.rating).label("mean_rating"),
            )
            .group_by(Feedback.category)
            .order_by(func.count().desc())
        ).all()
        recent = (
            session.execute(select(Feedback).order_by(Feedback.created_at.desc()).limit(limit))
            .scalars()
            .all()
        )
        return {
            "total": int(total),
            "by_category": [
                {
                    "category": row.category,
                    "count": int(row.n),
                    "mean_rating": round(float(row.mean_rating or 0.0), 2),
                }
                for row in by_category
            ],
            "recent": [
                {
                    "id": row.id,
                    "created_at": row.created_at,
                    "request_id": row.request_id,
                    "rating": row.rating,
                    "category": row.category,
                    "comment": row.comment,
                }
                for row in recent
            ],
        }


def purge_old_rows() -> int:
    """Delete query_log rows past the retention window.

    Run on a schedule by the lifespan handler. Returns the number deleted.

    Feedback is NOT purged: it carries no question text by default, its
    comments are always redacted, and it is the only record of a human having
    judged an answer - which is the thing this project has least of.
    """
    settings = get_settings()
    cutoff = datetime.now(UTC) - timedelta(days=settings.log_retention_days)
    with optional_session() as session:
        if session is None:
            return 0
        # `execute()` is typed as returning Result, but a DELETE returns a
        # CursorResult, which is where `rowcount` lives. Cast rather than
        # ignore, so the reason is readable.
        result = cast(
            CursorResult[Any],
            session.execute(delete(QueryLog).where(QueryLog.created_at < cutoff)),
        )
        deleted = int(result.rowcount or 0)
        session.execute(delete(LlmUsage).where(LlmUsage.created_at < cutoff))
        if deleted:
            retention_deleted_total.inc(deleted)
            logger.info(
                "retention_purge",
                extra={"deleted_rows": deleted, "older_than_days": settings.log_retention_days},
            )
        return deleted
