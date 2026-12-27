"""Account, token, and auth-cookie business logic."""

from uuid import UUID
from typing import Any, Never

from starlette.responses import Response
from tortoise.exceptions import IntegrityError

from app.enums import TokenType
from app.settings import EnvSettings
from app.constants import (
    ACCESS_COOKIE_NAME,
    ACCESS_COOKIE_PATH,
    REFRESH_COOKIE_NAME,
    REFRESH_COOKIE_PATH,
    ACCESS_TOKEN_TTL_SECONDS,
    REFRESH_TOKEN_TTL_SECONDS,
)
from app.models.user import User
from app.services.responses import failure_response, success_response
from app.api.security.tokens import (
    TokenValidationError,
    decode_token,
    create_access_token,
    create_refresh_token,
)
from app.api.security.passwords import hash_password, verify_password
from app.schemas.responses.auth import UserData


class AuthService:
    """Register, authenticate, and resolve users without server-side sessions."""

    def __init__(self, settings: EnvSettings) -> None:
        """Store settings needed to sign tokens and set secure cookies."""
        self._settings = settings

    async def signup(
        self,
        email: str,
        password: str,
        response: Response,
    ) -> dict[str, Any]:
        """Create a unique account, set auth cookies, and return the envelope dict."""
        normalized_email = self._normalize_email(email)
        if await User.exists(email=normalized_email):
            failure_response(409, "An account with this email already exists")

        password_hash = await hash_password(password)
        try:
            user = await User.create(email=normalized_email, password_hash=password_hash)
        except IntegrityError:
            # A concurrent sign-up may win the unique constraint race.
            failure_response(409, "An account with this email already exists")
        self._set_auth_cookies(response, user.id)
        return success_response(
            data=self._to_user_data(user),
            message="Account created",
            status_code=201,
        )

    async def login(
        self,
        email: str,
        password: str,
        response: Response,
    ) -> dict[str, Any]:
        """Verify credentials, set auth cookies, and return the envelope dict."""
        normalized_email = self._normalize_email(email)
        user = await User.get_or_none(email=normalized_email)
        if user is None:
            failure_response(401, "Invalid email or password")

        valid, updated_hash = await verify_password(password, user.password_hash)
        if not valid:
            failure_response(401, "Invalid email or password")
        if updated_hash is not None:
            user.password_hash = updated_hash
            await user.save(update_fields=["password_hash", "updated_at"])
        self._set_auth_cookies(response, user.id)
        return success_response(data=self._to_user_data(user), message="Logged in")

    async def refresh(self, refresh_token: str | None, response: Response) -> dict[str, Any]:
        """Validate a refresh JWT, set a new access cookie, and return the envelope."""
        if not refresh_token:
            self._fail_refresh(response)
        try:
            user_id = decode_token(refresh_token, TokenType.REFRESH, self._settings)
        except TokenValidationError:
            self._fail_refresh(response)
        user = await User.get_or_none(id=user_id)
        if user is None:
            self._fail_refresh(response)
        self._set_access_cookie(response, user.id)
        return success_response(data=self._to_user_data(user), message="Session refreshed")

    async def logout(self, response: Response) -> dict[str, Any]:
        """Clear auth cookies and return the logout envelope dict."""
        self._clear_auth_cookies(response)
        return success_response(data=None, message="Logged out")

    async def authenticate_access(self, token: str) -> UUID:
        """Validate an access JWT and return only the authenticated user's id."""
        try:
            user_id = decode_token(token, TokenType.ACCESS, self._settings)
        except TokenValidationError:
            failure_response(401, "Not authenticated")
        if not await User.exists(id=user_id):
            failure_response(401, "Not authenticated")
        return user_id

    async def get_current_user(self, user_id: UUID) -> dict[str, Any]:
        """Return the current user's envelope dict for the /auth/me endpoint."""
        user = await User.get_or_none(id=user_id)
        if user is None:
            failure_response(401, "Not authenticated")
        return success_response(data=self._to_user_data(user), message="Current user")

    def _fail_refresh(self, response: Response) -> Never:
        """Clear cookies and raise a 401 carrying their Set-Cookie deletions."""
        self._clear_auth_cookies(response)
        failure_response(
            401,
            "Session expired. Please log in again.",
            extra_headers=self._response_set_cookie_headers(response),
        )

    def _set_access_cookie(self, response: Response, user_id: UUID) -> None:
        """Attach the short-lived access cookie."""
        response.set_cookie(
            key=ACCESS_COOKIE_NAME,
            value=create_access_token(user_id, self._settings),
            max_age=ACCESS_TOKEN_TTL_SECONDS,
            path=ACCESS_COOKIE_PATH,
            secure=self._settings.cookie_secure,
            httponly=True,
            samesite="lax",
        )

    def _set_auth_cookies(self, response: Response, user_id: UUID) -> None:
        """Attach both auth cookies after login or sign-up."""
        self._set_access_cookie(response, user_id)
        response.set_cookie(
            key=REFRESH_COOKIE_NAME,
            value=create_refresh_token(user_id, self._settings),
            max_age=REFRESH_TOKEN_TTL_SECONDS,
            path=REFRESH_COOKIE_PATH,
            secure=self._settings.cookie_secure,
            httponly=True,
            samesite="lax",
        )

    def _clear_auth_cookies(self, response: Response) -> None:
        """Expire both auth cookies using the same attributes used to set them."""
        response.delete_cookie(
            key=ACCESS_COOKIE_NAME,
            path=ACCESS_COOKIE_PATH,
            secure=self._settings.cookie_secure,
            httponly=True,
            samesite="lax",
        )
        response.delete_cookie(
            key=REFRESH_COOKIE_NAME,
            path=REFRESH_COOKIE_PATH,
            secure=self._settings.cookie_secure,
            httponly=True,
            samesite="lax",
        )

    @staticmethod
    def _response_set_cookie_headers(response: Response) -> list[tuple[str, str]]:
        """Extract Set-Cookie headers already written to a response."""
        return [
            (name.decode("latin-1"), value.decode("latin-1"))
            for name, value in response.raw_headers
            if name.lower() == b"set-cookie"
        ]

    @staticmethod
    def _normalize_email(email: str) -> str:
        """Canonicalize email addresses for uniqueness and lookups."""
        return email.strip().lower()

    @staticmethod
    def _to_user_data(user: User) -> UserData:
        """Map the ORM model to its public schema."""
        return UserData(
            id=user.id,
            email=user.email,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )
