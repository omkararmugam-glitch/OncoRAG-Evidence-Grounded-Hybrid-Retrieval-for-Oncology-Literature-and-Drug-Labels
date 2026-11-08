"""
One error envelope for every failure, and handlers that make it the only shape
a client ever sees.

THE RULE: a client gets a stable code, a message safe to display, and the
request id. It never gets a traceback, a file path, a SQL fragment, or an
upstream provider's raw error. All of those are logged server-side against the
same request id, which is how an operator gets the detail without the detail
being published.

This matters more than usual here. The pipeline's exception messages are
written to help a developer fix their setup, so they contain absolute paths,
model names and remediation commands - genuinely useful in a terminal, and not
something to return to an anonymous HTTP caller.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..schemas.common import ErrorCode, ErrorDetail, ErrorEnvelope
from .logging import get_logger, get_request_id

logger = get_logger(__name__)


class ApiError(Exception):
    """Base for errors the service raises deliberately.

    Carrying the status code and the error code together means a handler
    cannot accidentally return a 500 for something it knew was a 404.
    """

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code: ErrorCode = "internal_error"
    message: str = "An unexpected error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        details: list[ErrorDetail] | None = None,
        retry_after_seconds: int | None = None,
        log_detail: str | None = None,
    ) -> None:
        super().__init__(message or self.message)
        self.public_message = message or self.message
        self.details = details or []
        self.retry_after_seconds = retry_after_seconds
        # Detail for the log only. This is where an upstream error string or a
        # file path goes - never into public_message.
        self.log_detail = log_detail


class NotFoundError(ApiError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code: ErrorCode = "not_found"
    message = "The requested resource does not exist."


class UnauthorizedError(ApiError):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code: ErrorCode = "unauthorized"
    message = "Authentication is required."


class ForbiddenError(ApiError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code: ErrorCode = "forbidden"
    message = "This endpoint requires the admin role."


class RateLimitedError(ApiError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code: ErrorCode = "rate_limited"
    message = "Too many requests. Please wait before trying again."


class OverloadedError(ApiError):
    """The executor is saturated.

    503 rather than 429, and with Retry-After: this is the server declining
    work it cannot start soon, not the client exceeding a quota. The
    distinction matters to a load balancer, which should take this instance
    out of rotation briefly rather than blaming the caller.
    """

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code: ErrorCode = "overloaded"
    message = "The service is at capacity and cannot start this request yet. Retry shortly."


class IndexUnavailableError(ApiError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code: ErrorCode = "index_unavailable"
    message = "The search index is not loaded. The service is not ready to answer questions."


def _envelope(
    error: ErrorCode,
    message: str,
    *,
    details: list[ErrorDetail] | None = None,
    retry_after_seconds: int | None = None,
) -> ErrorEnvelope:
    return ErrorEnvelope(
        error=error,
        message=message,
        details=details or [],
        request_id=get_request_id(),
        retry_after_seconds=retry_after_seconds,
    )


def _response(status_code: int, envelope: ErrorEnvelope) -> JSONResponse:
    headers: dict[str, str] = {"X-Request-ID": envelope.request_id}
    if envelope.retry_after_seconds is not None:
        headers["Retry-After"] = str(envelope.retry_after_seconds)
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json"),
        headers=headers,
    )


def install_error_handlers(app: FastAPI) -> None:
    """Register handlers so no other error shape can escape."""

    @app.exception_handler(ApiError)
    async def handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        logger.warning(
            "api_error",
            extra={
                "error_code": exc.error_code,
                "status_code": exc.status_code,
                "log_detail": exc.log_detail,
            },
        )
        return _response(
            exc.status_code,
            _envelope(
                exc.error_code,
                exc.public_message,
                details=exc.details,
                retry_after_seconds=exc.retry_after_seconds,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        """422 with field-level detail.

        Validation messages are safe to return and genuinely useful - "question
        is longer than 2000 characters" tells the caller what to change. The
        INPUT is not echoed back: Pydantic's default error payload includes the
        offending value, which for this API is the question text.
        """
        details = [
            ErrorDetail(
                field=".".join(str(part) for part in error["loc"][1:]) or None,
                message=str(error.get("msg", "invalid value")),
            )
            for error in exc.errors()
        ]
        logger.info("validation_error", extra={"error_count": len(details)})
        return _response(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            _envelope(
                "validation_error",
                "The request could not be processed as sent.",
                details=details,
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        mapping: dict[int, ErrorCode] = {
            401: "unauthorized",
            403: "forbidden",
            404: "not_found",
            429: "rate_limited",
            503: "index_unavailable",
        }
        code = mapping.get(exc.status_code, "internal_error")
        message = str(exc.detail) if exc.detail else "Request failed."
        if exc.status_code >= 500:
            # A 5xx from Starlette itself is not safe to describe.
            message = "The service encountered an internal error."
        return _response(exc.status_code, _envelope(code, message))

    @app.exception_handler(Exception)
    async def handle_unexpected(_request: Request, exc: Exception) -> JSONResponse:
        """The catch-all.

        `exc_info=True` puts the traceback in the server log. The response
        carries only the request id, so a user reporting "it failed, request
        3f2a..." gives an operator everything needed without the stack ever
        crossing the wire.
        """
        logger.error(
            "unhandled_exception",
            extra={"exception_type": type(exc).__name__},
            exc_info=True,
        )
        return _response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            _envelope(
                "internal_error",
                "The service encountered an internal error. Quote the "
                "request id if you report this.",
            ),
        )


def error_responses(*codes: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI `responses` entries, so the envelope is in the schema.

    Without this the generated TypeScript client types error bodies as
    `unknown`, and the frontend ends up guessing the shape of the thing it is
    supposed to display.
    """
    descriptions = {
        401: "Authentication required",
        403: "Admin role required",
        404: "Not found",
        422: "Request validation failed",
        429: "Rate limit exceeded",
        503: "Service unavailable or at capacity",
        500: "Internal error",
    }
    return {
        code: {
            "model": ErrorEnvelope,
            "description": descriptions.get(code, "Error"),
        }
        for code in codes
    }
