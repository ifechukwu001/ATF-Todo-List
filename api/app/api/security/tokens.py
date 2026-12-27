"""Stateless JWT creation and validation."""

import uuid
from uuid import UUID
from typing import Literal
from datetime import UTC, datetime

import jwt
from jwt.exceptions import InvalidTokenError as JWTError

from app.enums import TokenType
from app.settings import EnvSettings
from app.constants import (
    REQUIRED_JWT_CLAIMS,
    ACCESS_TOKEN_TTL_SECONDS,
    REFRESH_TOKEN_TTL_SECONDS,
)


class TokenValidationError(Exception):
    """Raised when a JWT is missing, malformed, expired, or of the wrong type."""


def _encode_token(
    user_id: UUID,
    token_type: TokenType,
    secret: str,
    ttl_seconds: int,
    algorithm: Literal["HS256"],
    now: datetime | None = None,
) -> str:
    """Create a signed JWT with the shared claim set."""
    issued_at = now or datetime.now(UTC)
    issued_ts = int(issued_at.timestamp())
    payload = {
        "sub": str(user_id),
        "typ": token_type.value,
        "jti": str(uuid.uuid4()),
        "iat": issued_ts,
        "exp": issued_ts + ttl_seconds,
    }
    return jwt.encode(payload, secret, algorithm=algorithm)  # pyright: ignore[reportUnknownMemberType]


def create_access_token(
    user_id: UUID,
    settings: EnvSettings,
    *,
    now: datetime | None = None,
    ttl_seconds: int = ACCESS_TOKEN_TTL_SECONDS,
) -> str:
    """Create a short-lived access token."""
    return _encode_token(
        user_id,
        TokenType.ACCESS,
        settings.jwt_access_secret.get_secret_value(),
        ttl_seconds,
        settings.jwt_algorithm,
        now,
    )


def create_refresh_token(
    user_id: UUID,
    settings: EnvSettings,
    *,
    now: datetime | None = None,
    ttl_seconds: int = REFRESH_TOKEN_TTL_SECONDS,
) -> str:
    """Create a long-lived refresh token."""
    return _encode_token(
        user_id,
        TokenType.REFRESH,
        settings.jwt_refresh_secret.get_secret_value(),
        ttl_seconds,
        settings.jwt_algorithm,
        now,
    )


def decode_token(token: str, expected_type: TokenType, settings: EnvSettings) -> UUID:
    """Verify a JWT and return its user id, enforcing type-specific signing keys."""
    secret = (
        settings.jwt_access_secret
        if expected_type is TokenType.ACCESS
        else settings.jwt_refresh_secret
    )
    try:
        payload = jwt.decode(  # pyright: ignore[reportUnknownMemberType]
            token,
            secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": list(REQUIRED_JWT_CLAIMS)},
        )
    except JWTError as exc:
        raise TokenValidationError("Token is invalid or expired") from exc

    if payload.get("typ") != expected_type.value:
        raise TokenValidationError("Token type is invalid")
    try:
        return UUID(str(payload["sub"]))
    except (TypeError, ValueError) as exc:
        raise TokenValidationError("Token subject is invalid") from exc
