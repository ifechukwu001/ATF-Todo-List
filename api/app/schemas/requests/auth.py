"""Authentication request schemas."""

from pydantic import Field, EmailStr, BaseModel, SecretStr, ConfigDict, field_validator

from app.constants import MAX_EMAIL_LENGTH, MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH


class _EmailRequest(BaseModel):
    """Shared email handling for auth payloads."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=MAX_EMAIL_LENGTH)

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, value: object) -> object:
        """Trim surrounding whitespace and reject an empty email clearly."""
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Email is required")
            return cleaned
        return value


class SignUpRequest(_EmailRequest):
    """Payload for creating an account."""

    password: SecretStr

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        """Enforce the account password length policy."""
        length = len(value.get_secret_value())
        if length < MIN_PASSWORD_LENGTH:
            raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
        if length > MAX_PASSWORD_LENGTH:
            raise ValueError(f"Password must be at most {MAX_PASSWORD_LENGTH} characters")
        return value


class LoginRequest(_EmailRequest):
    """Payload for starting a session."""

    password: SecretStr

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        """Require a non-empty password within the supported size."""
        raw = value.get_secret_value()
        if not raw:
            raise ValueError("Password is required")
        if len(raw) > MAX_PASSWORD_LENGTH:
            raise ValueError(f"Password must be at most {MAX_PASSWORD_LENGTH} characters")
        return value
