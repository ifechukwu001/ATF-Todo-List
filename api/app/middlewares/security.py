"""Security headers, origin checks, and request body limit enforcement."""

from urllib.parse import urlsplit

from starlette.types import Send, Scope, ASGIApp, Message, Receive
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.datastructures import MutableHeaders

from app.errors import failure_payload
from app.settings import EnvSettings
from app.constants import API_V1_PREFIX, MAX_BODY_SIZE_BYTES, UNSAFE_HTTP_METHODS


class SecurityMiddleware:
    """Enforce origin, body-size, and security-header policy for API requests."""

    def __init__(self, app: ASGIApp, settings: EnvSettings) -> None:
        """Store the wrapped app and the validated security configuration."""
        self.app = app
        self.settings = settings
        self._allowed_origins = frozenset(settings.allowed_origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Check request policy, buffer a bounded body, then call the app."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        path = request.url.path

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in self._headers_for(path):
                    headers[name] = value
            await send(message)

        async def send_error(status_code: int, message: str) -> None:
            response = JSONResponse(
                status_code=status_code,
                content=failure_payload(status_code, message),
            )
            await response(scope, receive, send_with_headers)

        if request.method in UNSAFE_HTTP_METHODS and not self._origin_allowed(request):
            await send_error(403, "Request origin is not allowed")
            return

        if self._declared_body_too_large(request):
            await send_error(413, "Request body is too large")
            return

        # Buffer the body ourselves so oversize requests get the JSON envelope instead of
        # FastAPI's internal plain-text 413 or a generic body-parse error.
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            body.extend(message.get("body", b""))
            if len(body) > MAX_BODY_SIZE_BYTES:
                await send_error(413, "Request body is too large")
                return
            if not message.get("more_body", False):
                break

        body_replayed = False
        buffered_body = bytes(body)

        async def replay_receive() -> Message:
            nonlocal body_replayed
            if not body_replayed:
                body_replayed = True
                return {
                    "type": "http.request",
                    "body": buffered_body,
                    "more_body": False,
                }
            return await receive()

        await self.app(scope, replay_receive, send_with_headers)

    def _origin_allowed(self, request: Request) -> bool:
        """Return whether Origin (or Referer) belongs to the configured allowlist."""
        origin_header = request.headers.get("origin")
        if origin_header is not None:
            return origin_header.strip().lower() in self._allowed_origins

        referer = request.headers.get("referer")
        if not referer:
            return False
        parsed = urlsplit(referer)
        if not parsed.scheme or not parsed.netloc:
            return False
        return f"{parsed.scheme}://{parsed.netloc}".lower() in self._allowed_origins

    @staticmethod
    def _declared_body_too_large(request: Request) -> bool:
        """Reject oversized Content-Length declarations before reading a body."""
        raw_length = request.headers.get("content-length")
        if raw_length is None:
            return False
        try:
            return int(raw_length) > MAX_BODY_SIZE_BYTES
        except ValueError:
            return False

    def _headers_for(self, path: str) -> list[tuple[str, str]]:
        """Build response headers appropriate to the request path."""
        headers = [
            ("x-content-type-options", "nosniff"),
            ("x-frame-options", "DENY"),
            ("referrer-policy", "no-referrer"),
            ("permissions-policy", "camera=(), microphone=(), geolocation=()"),
            ("cross-origin-opener-policy", "same-origin"),
        ]
        if self.settings.cookie_secure:
            headers.append(("strict-transport-security", "max-age=31536000; includeSubDomains"))
        if path == API_V1_PREFIX or path.startswith(f"{API_V1_PREFIX}/"):
            headers.append(("cache-control", "no-store"))
            headers.append(
                ("content-security-policy", "default-src 'none'; frame-ancestors 'none'")
            )
        return headers
