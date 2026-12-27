# pyright: reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportMissingParameterType=false, reportMissingTypeArgument=false
"""App factory and OpenAPI contract tests."""

import httpx
from app.main import create_app

from tests.support import make_env_settings


async def test_prod_app_protects_docs_and_sends_hsts() -> None:
    settings = make_env_settings(
        environment="prod",
        allowed_origins="https://app.example.com",
    )
    app = create_app(settings=settings)

    assert app.docs_url == "/docs"
    assert app.redoc_url == "/redoc"
    assert app.openapi_url == "/openapi.json"

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://api.test",
    ) as client:
        unauthenticated = await client.get("/openapi.json")
        schema_response = await client.get(
            "/openapi.json",
            auth=("docs-user", "docs-test-password"),
        )
        response = await client.get("/api/v1/auth/me")

    assert unauthenticated.status_code == 401
    assert schema_response.status_code == 200
    assert "/api/v1/lists" in schema_response.json()["paths"]
    assert response.status_code == 401
    assert response.json()["status"] == "failure"
    assert response.headers["strict-transport-security"].startswith("max-age=31536000")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "access-control-allow-origin" not in response.headers


async def test_unexpected_errors_return_generic_500_envelope() -> None:
    app = create_app(settings=make_env_settings())

    @app.get("/api/v1/boom")
    async def boom() -> None:
        raise RuntimeError("sensitive internal detail")

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://api.test") as client:
        response = await client.get("/api/v1/boom")

    assert response.status_code == 500
    assert response.json() == {
        "status": "failure",
        "status_code": 500,
        "message": "An unexpected error occurred",
        "errors": [],
    }
    assert "sensitive internal detail" not in response.text


def test_openapi_documents_all_routes_and_error_envelopes() -> None:
    app = create_app(settings=make_env_settings())

    schema = app.openapi()
    paths = schema["paths"]

    assert set(paths) == {
        "/api/v1/auth/signup",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
        "/api/v1/lists",
        "/api/v1/lists/{list_id}",
        "/api/v1/lists/{list_id}/items",
        "/api/v1/lists/{list_id}/items/{item_id}",
    }
    signup_responses = paths["/api/v1/auth/signup"]["post"]["responses"]
    assert {"201", "403", "409", "422"} <= set(signup_responses)

    failure_schema = schema["components"]["schemas"]["ErrorResponse"]
    assert set(failure_schema["properties"]) == {"status", "status_code", "message", "errors"}
    for status_code in ("403", "409", "422"):
        response_schema = signup_responses[status_code]["content"]["application/json"]["schema"]
        assert response_schema == {"$ref": "#/components/schemas/ErrorResponse"}

    list_detail_responses = paths["/api/v1/lists/{list_id}"]["get"]["responses"]
    assert {"200", "401", "403", "404", "422"} <= set(list_detail_responses)

    cookie_security_schemes = schema.get("components", {}).get("securitySchemes", {})
    assert "atf_access" not in str(cookie_security_schemes)
