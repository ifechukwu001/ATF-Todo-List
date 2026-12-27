"""HTTP Basic authentication for FastAPI's generated docs and schema."""

import base64
import secrets
import binascii

from starlette.types import Send, Scope, ASGIApp, Receive
from starlette.responses import JSONResponse
from starlette.datastructures import Headers

from app.errors import failure_payload
from app.settings import EnvSettings

PROTECTED_PATHS = frozenset({"/docs", "/redoc", "/openapi.json"})
DOCS_AUTH_CHALLENGE = 'Basic realm="ATF To-Do API docs"'


class DocsAuthMiddleware:
    """Require HTTP Basic credentials for interactive docs and the OpenAPI schema."""

    def __init__(self, app: ASGIApp, settings: EnvSettings) -> None:
        """Store the wrapped app and constant-time credential bytes."""
        self.app = app
        self._username = settings.docs_username.encode("utf-8")
        self._password = settings.docs_password.get_secret_value().encode("utf-8")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Challenge unauthenticated docs requests and pass everything else through."""
        if scope["type"] == "http" and self._is_protected(str(scope.get("path", ""))):
            authorization = Headers(scope=scope).get("authorization")
            if not self._is_authorized(authorization):
                response = JSONResponse(
                    status_code=401,
                    content=failure_payload(401, "Authentication required"),
                    headers={"WWW-Authenticate": DOCS_AUTH_CHALLENGE},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)

    @staticmethod
    def _is_protected(path: str) -> bool:
        """Return whether a path belongs to the generated docs or schema."""
        return path in PROTECTED_PATHS or path.startswith("/docs/")

    def _is_authorized(self, authorization: str | None) -> bool:
        """Validate Basic credentials against the configured docs credentials."""
        if not authorization:
            return False
        scheme, separator, encoded = authorization.partition(" ")
        if not separator or scheme.lower() != "basic" or not encoded.strip():
            return False
        try:
            decoded = base64.b64decode(encoded.strip(), validate=True).decode("utf-8")
        except binascii.Error, UnicodeDecodeError, ValueError:
            return False
        username, separator, password = decoded.partition(":")
        if not separator:
            return False
        username_matches = secrets.compare_digest(username.encode("utf-8"), self._username)
        password_matches = secrets.compare_digest(password.encode("utf-8"), self._password)
        return username_matches and password_matches
