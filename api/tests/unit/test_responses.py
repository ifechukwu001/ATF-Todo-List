# pyright: reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportMissingParameterType=false, reportMissingTypeArgument=false
"""Service response helper tests."""

import pytest
from app.errors import APIError
from app.services.responses import failure_response, success_response


def test_success_response_returns_a_plain_envelope_dict() -> None:
    result = success_response(data={"id": 1}, message="Created", status_code=201)

    assert type(result) is dict
    assert result == {
        "status": "success",
        "status_code": 201,
        "message": "Created",
        "data": {"id": 1},
    }


def test_success_response_defaults_to_200() -> None:
    result = success_response(data=None, message="OK")

    assert result["status_code"] == 200
    assert result["data"] is None


def test_failure_response_raises_api_error_with_extra_headers() -> None:
    extra_headers = [("set-cookie", "atf_access=; Max-Age=0")]

    with pytest.raises(APIError) as exc_info:
        failure_response(401, "Session expired", ["expired"], extra_headers=extra_headers)

    error = exc_info.value
    assert error.status_code == 401
    assert error.message == "Session expired"
    assert error.errors == ["expired"]
    assert error.extra_headers == extra_headers
