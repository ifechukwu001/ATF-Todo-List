# pyright: reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportMissingParameterType=false, reportMissingTypeArgument=false
"""Environment settings validation tests."""

import pytest
from pydantic import ValidationError

from tests.support import make_env_settings


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"environment": "production"}, "prod"),
        ({"jwt_access_secret": "short", "jwt_refresh_secret": "different-short"}, "at least 32"),
        (
            {"jwt_refresh_secret": "test-access-secret-0123456789abcdef0123456789"},
            "must be different",
        ),
        ({"jwt_algorithm": "HS512"}, "HS256"),
        ({"database_url": "postgres://atf:atf@localhost:5432/atf_todo"}, "asyncpg://"),
        ({"database_url": "asyncpg://atf:atf@localhost:5432/"}, "host and database"),
        ({"allowed_origins": "  "}, "at least one origin"),
        ({"allowed_origins": "*"}, "explicit http"),
        ({"allowed_origins": "http://localhost:3000/path"}, "must not include a path"),
        ({"allowed_origins": "http://user:pass@localhost:3000"}, "credentials"),
        ({"allowed_origins": "http://localhost:notaport"}, "Invalid port"),
        ({"docs_username": "   "}, "DOCS_USERNAME is required"),
        ({"docs_password": ""}, "DOCS_PASSWORD is required"),
    ],
)
def test_invalid_settings_are_rejected(overrides: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        make_env_settings(**overrides)


def test_comma_separated_origins_are_normalized_and_deduplicated() -> None:
    settings = make_env_settings(
        allowed_origins="http://localhost:3000/, http://LOCALHOST:3000, https://app.example.com/",
    )

    assert settings.allowed_origins == ["http://localhost:3000", "https://app.example.com"]
    assert settings.cookie_secure is False
    assert settings.jwt_algorithm == "HS256"


def test_prod_forces_secure_cookies() -> None:
    settings = make_env_settings(
        environment="prod",
        allowed_origins=["https://app.example.com"],
    )

    assert settings.cookie_secure is True


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"allowed_origins": "http://app.example.com"}, "https origins"),
        (
            {
                "jwt_access_secret": "replace-with-a-random-secret-of-at-least-32-characters",
                "jwt_refresh_secret": "another-production-secret-0123456789abcdef",
            },
            "placeholder",
        ),
        ({"docs_password": "change-me-docs-password"}, "placeholder"),
    ],
)
def test_prod_rejects_insecure_configuration(
    overrides: dict[str, object],
    message: str,
) -> None:
    values: dict[str, object] = {
        "environment": "prod",
        "allowed_origins": ["https://app.example.com"],
    }
    values.update(overrides)
    with pytest.raises(ValidationError, match=message):
        make_env_settings(**values)


def test_secret_values_are_masked_in_repr() -> None:
    settings = make_env_settings()

    assert "test-access-secret" not in repr(settings)
    assert "test-refresh-secret" not in repr(settings)
    assert "docs-test-password" not in repr(settings)
