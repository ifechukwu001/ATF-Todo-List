"""Global exception handlers that keep every failure in the error envelope."""

import logging
from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.errors import APIError, failure_payload

logger = logging.getLogger(__name__)


def _validation_messages(exc: RequestValidationError) -> list[str]:
    """Convert Pydantic validation errors into concise client-safe strings."""
    messages: list[str] = []
    for error in exc.errors():
        error_type = str(error.get("type", ""))
        if error_type == "json_invalid":
            messages.append("Request body must be valid JSON")
            continue
        location_parts = [
            str(part)
            for part in error.get("loc", ())
            if part not in {"body", "query", "path", "cookie", "header"}
        ]
        location = ".".join(location_parts)
        message = str(error.get("msg", "Invalid value")).removeprefix("Value error, ")
        messages.append(f"{location}: {message}" if location else message)
    return messages or ["Request validation failed"]


def _error_response(
    status_code: int,
    message: str,
    errors: list[str] | None = None,
    headers: Mapping[str, str] | None = None,
    extra_headers: list[tuple[str, str]] | None = None,
) -> JSONResponse:
    """Build a JSON failure response, preserving repeated extra headers."""
    response = JSONResponse(
        status_code=status_code,
        content=failure_payload(status_code, message, errors),
        headers=headers,
    )
    for name, value in extra_headers or ():
        response.headers.append(name, value)
    return response


def register_error_handlers(app: FastAPI) -> None:
    """Register handlers for domain, validation, HTTP, and unexpected errors."""

    @app.exception_handler(APIError)
    async def handle_api_error(request: Request, exc: APIError) -> JSONResponse:
        return _error_response(
            exc.status_code,
            exc.message,
            exc.errors,
            extra_headers=exc.extra_headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return _error_response(422, "Validation failed", _validation_messages(exc))

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        message = exc.detail or "Request failed"
        return _error_response(exc.status_code, message, headers=exc.headers)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled error while processing %s %s",
            request.method,
            request.url.path,
            exc_info=exc,
        )
        return _error_response(500, "An unexpected error occurred")
