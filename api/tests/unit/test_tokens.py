# pyright: reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportMissingParameterType=false, reportMissingTypeArgument=false
"""Stateless JWT tests."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from app.enums import TokenType
from app.constants import ACCESS_TOKEN_TTL_SECONDS, REFRESH_TOKEN_TTL_SECONDS
from app.api.security.tokens import (
    TokenValidationError,
    decode_token,
    create_access_token,
    create_refresh_token,
)

from tests.support import make_env_settings


def test_access_token_round_trip_and_claims() -> None:
    settings = make_env_settings()
    user_id = uuid.uuid4()
    now = datetime.now(UTC)

    token = create_access_token(user_id, settings, now=now)
    claims = jwt.decode(
        token,
        settings.jwt_access_secret.get_secret_value(),
        algorithms=["HS256"],
    )

    assert decode_token(token, TokenType.ACCESS, settings) == user_id
    assert claims["sub"] == str(user_id)
    assert claims["typ"] == "access"
    assert claims["iat"] == int(now.timestamp())
    assert claims["exp"] == int(now.timestamp()) + ACCESS_TOKEN_TTL_SECONDS
    assert uuid.UUID(claims["jti"])


def test_refresh_token_round_trip_and_claims() -> None:
    settings = make_env_settings()
    user_id = uuid.uuid4()
    now = datetime.now(UTC)

    token = create_refresh_token(user_id, settings, now=now)
    claims = jwt.decode(
        token,
        settings.jwt_refresh_secret.get_secret_value(),
        algorithms=["HS256"],
    )

    assert decode_token(token, TokenType.REFRESH, settings) == user_id
    assert claims["typ"] == "refresh"
    assert claims["exp"] == int(now.timestamp()) + REFRESH_TOKEN_TTL_SECONDS


def test_tokens_are_unique_per_issue() -> None:
    settings = make_env_settings()
    user_id = uuid.uuid4()

    first = create_access_token(user_id, settings)
    second = create_access_token(user_id, settings)

    assert first != second


def test_token_type_confusion_is_rejected() -> None:
    settings = make_env_settings()
    user_id = uuid.uuid4()

    access = create_access_token(user_id, settings)
    refresh = create_refresh_token(user_id, settings)

    with pytest.raises(TokenValidationError):
        decode_token(refresh, TokenType.ACCESS, settings)
    with pytest.raises(TokenValidationError):
        decode_token(access, TokenType.REFRESH, settings)


def test_wrong_typ_claim_signed_with_expected_secret_is_rejected() -> None:
    settings = make_env_settings()
    now = datetime.now(UTC)
    now_ts = int(now.timestamp())
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "typ": "access",
            "jti": str(uuid.uuid4()),
            "iat": now_ts,
            "exp": now_ts + ACCESS_TOKEN_TTL_SECONDS,
        },
        settings.jwt_refresh_secret.get_secret_value(),
        algorithm="HS256",
    )

    with pytest.raises(TokenValidationError):
        decode_token(token, TokenType.REFRESH, settings)


def test_non_uuid_subject_is_rejected() -> None:
    settings = make_env_settings()
    now_ts = int(datetime.now(UTC).timestamp())
    token = jwt.encode(
        {
            "sub": "not-a-uuid",
            "typ": "access",
            "jti": str(uuid.uuid4()),
            "iat": now_ts,
            "exp": now_ts + ACCESS_TOKEN_TTL_SECONDS,
        },
        settings.jwt_access_secret.get_secret_value(),
        algorithm="HS256",
    )

    with pytest.raises(TokenValidationError):
        decode_token(token, TokenType.ACCESS, settings)


def test_expired_tokens_are_rejected() -> None:
    settings = make_env_settings()
    user_id = uuid.uuid4()
    long_ago = datetime.now(UTC) - timedelta(days=8)

    expired_access = create_access_token(user_id, settings, now=long_ago)
    expired_refresh = create_refresh_token(user_id, settings, now=long_ago)

    with pytest.raises(TokenValidationError):
        decode_token(expired_access, TokenType.ACCESS, settings)
    with pytest.raises(TokenValidationError):
        decode_token(expired_refresh, TokenType.REFRESH, settings)


def test_tampered_tokens_are_rejected() -> None:
    settings = make_env_settings()
    token = create_access_token(uuid.uuid4(), settings)
    tampered = f"{token[:-1]}{'A' if token[-1] != 'A' else 'B'}"

    with pytest.raises(TokenValidationError):
        decode_token(tampered, TokenType.ACCESS, settings)


def test_tokens_signed_with_another_secret_are_rejected() -> None:
    original = make_env_settings()
    other = make_env_settings(jwt_access_secret="a-completely-different-access-secret-0123456789")
    token = create_access_token(uuid.uuid4(), original)

    with pytest.raises(TokenValidationError):
        decode_token(token, TokenType.ACCESS, other)


def test_missing_required_claims_are_rejected() -> None:
    settings = make_env_settings()
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "typ": "access", "iat": 1, "exp": 9999999999},
        settings.jwt_access_secret.get_secret_value(),
        algorithm="HS256",
    )

    with pytest.raises(TokenValidationError):
        decode_token(token, TokenType.ACCESS, settings)


def test_unexpected_algorithms_are_rejected() -> None:
    settings = make_env_settings(
        jwt_access_secret="long-enough-access-secret-for-hs384-tests-0123456789abcdef0123456789",
    )
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "typ": "access",
            "jti": str(uuid.uuid4()),
            "iat": int(now.timestamp()),
            "exp": int(now.timestamp()) + ACCESS_TOKEN_TTL_SECONDS,
        },
        settings.jwt_access_secret.get_secret_value(),
        algorithm="HS384",
    )

    with pytest.raises(TokenValidationError):
        decode_token(token, TokenType.ACCESS, settings)
