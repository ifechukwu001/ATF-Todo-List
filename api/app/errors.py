"""Domain errors and failure payload helpers."""

from typing import Any


class APIError(Exception):
    """An expected failure that maps directly to an HTTP error response."""

    def __init__(
        self,
        status_code: int,
        message: str,
        errors: list[str] | None = None,
        extra_headers: list[tuple[str, str]] | None = None,
    ) -> None:
        """Store client-safe error details and optional repeated response headers."""
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.errors = errors or []
        self.extra_headers = extra_headers or []


def failure_payload(
    status_code: int,
    message: str,
    errors: list[str] | None = None,
) -> dict[str, Any]:
    """Build the failure envelope shared by handlers and middleware."""
    return {
        "status": "failure",
        "status_code": status_code,
        "message": message,
        "errors": errors or [],
    }
