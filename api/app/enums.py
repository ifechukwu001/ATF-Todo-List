"""Enumerations used across configuration and authentication."""

from enum import StrEnum


class Environment(StrEnum):
    """Deployment environments the API can run in."""

    LOCAL = "local"
    TEST = "test"
    PROD = "prod"


class TokenType(StrEnum):
    """Kinds of JWTs issued by the API."""

    ACCESS = "access"
    REFRESH = "refresh"
