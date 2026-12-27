"""Envelope builders used by the service layer."""

from typing import Any, Never

from app.errors import APIError


def success_response(
    *,
    data: object,
    message: str,
    status_code: int = 200,
) -> dict[str, Any]:
    """Build the plain-dict success envelope returned by a service."""
    return {
        "status": "success",
        "status_code": status_code,
        "message": message,
        "data": data,
    }


def failure_response(
    status_code: int,
    message: str,
    errors: list[str] | None = None,
    extra_headers: list[tuple[str, str]] | None = None,
) -> Never:
    """Raise an APIError rendered as the failure envelope by the global handler."""
    raise APIError(
        status_code=status_code,
        message=message,
        errors=errors,
        extra_headers=extra_headers,
    )
