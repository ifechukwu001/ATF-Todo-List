"""Typed application settings loaded from environment variables."""

from typing import Literal, Annotated
from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import SecretStr, BeforeValidator, field_validator, model_validator
from pydantic_settings import NoDecode, BaseSettings, SettingsConfigDict

from app.enums import Environment

INSECURE_SECRET_MARKERS = ("replace-with", "change-me")


def _split_origins(value: object) -> object:
    """Split a comma-separated origin string before Pydantic validates the list."""
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return value


def _normalize_origin(value: str) -> str:
    """Validate and normalize a browser origin to ``scheme://host[:port]``."""
    candidate = value.strip()
    if not candidate or candidate == "*":
        raise ValueError("Origins must be explicit http(s) origins")
    parsed = urlsplit(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Invalid origin: {value!r}")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError(f"Origin must not include credentials, query, or fragment: {value!r}")
    if parsed.path not in {"", "/"}:
        raise ValueError(f"Origin must not include a path: {value!r}")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError(f"Invalid port in origin: {value!r}") from exc
    return f"{parsed.scheme}://{parsed.netloc}".lower()


AllowedOrigins = Annotated[list[str], NoDecode, BeforeValidator(_split_origins)]


class EnvSettings(BaseSettings):
    """Runtime configuration. Secrets have no usable defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: Environment
    database_url: SecretStr
    jwt_access_secret: SecretStr
    jwt_refresh_secret: SecretStr
    jwt_algorithm: Literal["HS256"] = "HS256"
    allowed_origins: AllowedOrigins
    docs_username: str
    docs_password: SecretStr

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        """Require an explicit asyncpg PostgreSQL connection URL."""
        raw = value.get_secret_value()
        parsed = urlsplit(raw)
        if parsed.scheme != "asyncpg":
            raise ValueError("DATABASE_URL must use the asyncpg:// scheme")
        if not parsed.hostname or not parsed.path.lstrip("/"):
            raise ValueError("DATABASE_URL must include a host and database name")
        return value

    @field_validator("jwt_access_secret", "jwt_refresh_secret")
    @classmethod
    def validate_secret_length(cls, value: SecretStr) -> SecretStr:
        """Require at least 256 bits of secret material."""
        if len(value.get_secret_value()) < 32:
            raise ValueError("JWT secrets must be at least 32 characters long")
        return value

    @field_validator("allowed_origins")
    @classmethod
    def validate_allowed_origins(cls, value: list[str]) -> list[str]:
        """Normalize origins and reject empty or duplicate entries."""
        if not value:
            raise ValueError("ALLOWED_ORIGINS must contain at least one origin")
        normalized = [_normalize_origin(origin) for origin in value]
        return list(dict.fromkeys(normalized))

    @field_validator("docs_username")
    @classmethod
    def validate_docs_username(cls, value: str) -> str:
        """Require a non-empty HTTP Basic username for the API docs."""
        username = value.strip()
        if not username:
            raise ValueError("DOCS_USERNAME is required")
        return username

    @field_validator("docs_password")
    @classmethod
    def validate_docs_password(cls, value: SecretStr) -> SecretStr:
        """Require a non-empty HTTP Basic password for the API docs."""
        if not value.get_secret_value():
            raise ValueError("DOCS_PASSWORD is required")
        return value

    @model_validator(mode="after")
    def validate_cross_field_rules(self) -> EnvSettings:
        """Apply rules that depend on the environment and multiple fields."""
        access = self.jwt_access_secret.get_secret_value()
        refresh = self.jwt_refresh_secret.get_secret_value()
        if access == refresh:
            raise ValueError("JWT access and refresh secrets must be different")
        if self.environment is Environment.PROD:
            secrets_to_check = (
                ("JWT_ACCESS_SECRET", access),
                ("JWT_REFRESH_SECRET", refresh),
                ("DOCS_PASSWORD", self.docs_password.get_secret_value()),
            )
            for name, secret in secrets_to_check:
                lowered = secret.lower()
                if any(marker in lowered for marker in INSECURE_SECRET_MARKERS):
                    raise ValueError(f"{name} still contains a placeholder value")
            for origin in self.allowed_origins:
                if not origin.startswith("https://"):
                    raise ValueError("Production ALLOWED_ORIGINS must use https origins")
        return self

    @property
    def cookie_secure(self) -> bool:
        """Whether auth cookies carry the Secure attribute."""
        return self.environment is Environment.PROD


@lru_cache(maxsize=1)
def get_env_settings() -> EnvSettings:
    """Return the process-wide settings instance."""
    return EnvSettings()  # pyright: ignore[reportCallIssue]
