# pyright: reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportMissingParameterType=false, reportMissingTypeArgument=false
"""HTTP Basic auth protection for API docs and schema tests."""

import base64

import httpx
import pytest
from app.main import create_app

from tests.support import make_env_settings

DOCS_PATHS = ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect")
DOCS_CHALLENGE = 'Basic realm="ATF To-Do API docs"'


def _auth_header(raw_credentials: str) -> dict[str, str]:
    encoded = base64.b64encode(raw_credentials.encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {encoded}"}


def _client() -> httpx.AsyncClient:
    app = create_app(settings=make_env_settings())
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://api.test",
    )


@pytest.mark.parametrize("path", DOCS_PATHS)
async def test_docs_require_credentials(path: str) -> None:
    async with _client() as client:
        response = await client.get(path)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == DOCS_CHALLENGE
    assert response.json() == {
        "status": "failure",
        "status_code": 401,
        "message": "Authentication required",
        "errors": [],
    }


@pytest.mark.parametrize("path", DOCS_PATHS)
async def test_docs_reject_wrong_credentials(path: str) -> None:
    async with _client() as client:
        wrong_user = await client.get(path, auth=("wrong", "docs-test-password"))
        wrong_password = await client.get(path, auth=("docs-user", "wrong-password"))

    for response in (wrong_user, wrong_password):
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == DOCS_CHALLENGE


@pytest.mark.parametrize("path", DOCS_PATHS)
async def test_docs_accept_correct_credentials(path: str) -> None:
    async with _client() as client:
        response = await client.get(path, auth=("docs-user", "docs-test-password"))

    assert response.status_code == 200


async def test_openapi_returns_schema_with_credentials() -> None:
    async with _client() as client:
        response = await client.get(
            "/openapi.json",
            headers=_auth_header("docs-user:docs-test-password"),
        )

    assert response.status_code == 200
    schema = response.json()
    assert "/api/v1/lists" in schema["paths"]
    assert schema["components"]["schemas"]["ErrorResponse"]


@pytest.mark.parametrize(
    "authorization",
    [
        "Basic !!!not-base64!!!",
        "Bearer docs-user:docs-test-password",
        "Basic ",
        "Basic " + base64.b64encode(b"missing-colon").decode("ascii"),
        "Basic " + base64.b64encode(b"\xff\xfe").decode("ascii"),
    ],
)
async def test_malformed_authorization_headers_are_rejected(authorization: str) -> None:
    async with _client() as client:
        response = await client.get("/openapi.json", headers={"Authorization": authorization})

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == DOCS_CHALLENGE


async def test_api_routes_are_not_behind_docs_basic_auth() -> None:
    async with _client() as client:
        response = await client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert "www-authenticate" not in response.headers
    assert response.json()["message"] == "Not authenticated"
