"""Shared success and failure response schemas."""

from typing import Literal

from pydantic import BaseModel


class SuccessResponse[T](BaseModel):
    """Envelope returned by every successful endpoint."""

    status: Literal["success"] = "success"
    status_code: int
    message: str
    data: T


class ErrorResponse(BaseModel):
    """Envelope returned by failed requests."""

    status: Literal["failure"] = "failure"
    status_code: int
    message: str
    errors: list[str]
