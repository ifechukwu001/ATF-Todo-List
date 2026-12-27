"""Fixed business values shared across the application."""

from typing import Final

API_V1_PREFIX: Final = "/api/v1"

ACCESS_TOKEN_TTL_SECONDS: Final = 15 * 60
REFRESH_TOKEN_TTL_SECONDS: Final = 7 * 24 * 60 * 60

REQUIRED_JWT_CLAIMS: Final = ("sub", "typ", "jti", "iat", "exp")

ACCESS_COOKIE_NAME: Final = "atf_access"
REFRESH_COOKIE_NAME: Final = "atf_refresh"
ACCESS_COOKIE_PATH: Final = API_V1_PREFIX
REFRESH_COOKIE_PATH: Final = f"{API_V1_PREFIX}/auth"

MIN_PASSWORD_LENGTH: Final = 8
MAX_PASSWORD_LENGTH: Final = 128
MAX_EMAIL_LENGTH: Final = 320
MAX_LIST_NAME_LENGTH: Final = 100
MAX_ITEM_TEXT_LENGTH: Final = 500
MAX_BODY_SIZE_BYTES: Final = 16 * 1024
# FastAPI's built-in limit sits well above our envelope-returning limit as a final safety net.
FASTAPI_MAX_BODY_SIZE_BYTES: Final = 16 * 1024 * 1024

UNSAFE_HTTP_METHODS: Final = frozenset({"POST", "PUT", "PATCH", "DELETE"})
