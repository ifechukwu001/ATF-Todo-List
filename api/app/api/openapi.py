"""OpenAPI error response declarations shared by routers."""

from typing import Any

from app.schemas.common import ErrorResponse


def error_spec(description: str) -> dict[str, Any]:
    """Describe one error response in OpenAPI."""
    return {"model": ErrorResponse, "description": description}


COMMON_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    403: error_spec("Request origin is not allowed"),
    422: error_spec("Validation error"),
}
AUTH_REQUIRED_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: error_spec("Not authenticated"),
    **COMMON_ERROR_RESPONSES,
}
NOT_FOUND_RESPONSES: dict[int | str, dict[str, Any]] = {
    404: error_spec("Resource not found"),
}
