# pyright: reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportMissingParameterType=false, reportMissingTypeArgument=false
"""Shared constants and environment setup for tests."""

import os
from typing import Any

TEST_DATABASE_URL = "asyncpg://test:test@localhost:5432/atf_todo_test"
TEST_ALLOWED_ORIGINS = "http://localhost:3000"
TEST_ACCESS_SECRET = "test-access-secret-0123456789abcdef0123456789"
TEST_REFRESH_SECRET = "test-refresh-secret-fedcba9876543210fedcba987654"
TEST_DOCS_USERNAME = "docs-user"
TEST_DOCS_PASSWORD = "docs-test-password"


def configure_test_environment() -> None:
    """Force test values so a developer's .env or exported variables cannot leak in."""
    os.environ["ENVIRONMENT"] = "test"
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    os.environ["JWT_ALGORITHM"] = "HS256"
    os.environ["JWT_ACCESS_SECRET"] = TEST_ACCESS_SECRET
    os.environ["JWT_REFRESH_SECRET"] = TEST_REFRESH_SECRET
    os.environ["ALLOWED_ORIGINS"] = TEST_ALLOWED_ORIGINS
    os.environ["DOCS_USERNAME"] = TEST_DOCS_USERNAME
    os.environ["DOCS_PASSWORD"] = TEST_DOCS_PASSWORD


def make_env_settings(**overrides: Any) -> Any:
    """Construct explicit EnvSettings without relying on a developer's values."""
    from app.settings import EnvSettings

    values: dict[str, Any] = {
        "environment": "test",
        "database_url": TEST_DATABASE_URL,
        "jwt_access_secret": TEST_ACCESS_SECRET,
        "jwt_refresh_secret": TEST_REFRESH_SECRET,
        "jwt_algorithm": "HS256",
        "allowed_origins": TEST_ALLOWED_ORIGINS,
        "docs_username": TEST_DOCS_USERNAME,
        "docs_password": TEST_DOCS_PASSWORD,
    }
    values.update(overrides)
    return EnvSettings(**values)
