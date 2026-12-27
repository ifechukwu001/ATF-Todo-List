"""Authentication routes and handlers."""

from typing import Any

from fastapi import Response, APIRouter

from app.api.openapi import COMMON_ERROR_RESPONSES, error_spec
from app.schemas.common import SuccessResponse
from app.api.dependencies import AuthServiceDep
from app.schemas.requests.auth import LoginRequest, SignUpRequest
from app.schemas.responses.auth import UserData
from app.api.security.cookie_auth import ValidUser, RefreshTokenCookie

router = APIRouter(prefix="/auth", tags=["auth"], responses=COMMON_ERROR_RESPONSES)


@router.post(
    "/signup",
    status_code=201,
    response_model=SuccessResponse[UserData],
    operation_id="signup",
    summary="Create an account and start a session",
    responses={409: error_spec("Email already registered")},
)
async def signup(
    payload: SignUpRequest,
    response: Response,
    service: AuthServiceDep,
) -> dict[str, Any]:
    """Create an account, set auth cookies, and return the envelope dict."""
    return await service.signup(str(payload.email), payload.password.get_secret_value(), response)


@router.post(
    "/login",
    status_code=200,
    response_model=SuccessResponse[UserData],
    operation_id="login",
    summary="Log in with email and password",
    responses={401: error_spec("Invalid email or password")},
)
async def login(
    payload: LoginRequest,
    response: Response,
    service: AuthServiceDep,
) -> dict[str, Any]:
    """Verify credentials, set auth cookies, and return the envelope dict."""
    return await service.login(str(payload.email), payload.password.get_secret_value(), response)


@router.post(
    "/refresh",
    status_code=200,
    response_model=SuccessResponse[UserData],
    operation_id="refreshSession",
    summary="Issue a new access cookie from the refresh cookie",
    responses={401: error_spec("Refresh token missing, invalid, or expired")},
)
async def refresh(
    response: Response,
    service: AuthServiceDep,
    refresh_token: RefreshTokenCookie = None,
) -> dict[str, Any]:
    """Read the refresh cookie, set a fresh access cookie, and return the envelope dict."""
    return await service.refresh(refresh_token, response)


@router.post(
    "/logout",
    status_code=200,
    response_model=SuccessResponse[None],
    operation_id="logout",
    summary="Clear authentication cookies",
)
async def logout(
    response: Response,
    service: AuthServiceDep,
) -> dict[str, Any]:
    """Clear auth cookies and return the logout envelope dict."""
    return await service.logout(response)


@router.get(
    "/me",
    status_code=200,
    response_model=SuccessResponse[UserData],
    operation_id="getCurrentUser",
    summary="Return the authenticated user",
    responses={401: error_spec("Not authenticated")},
)
async def me(
    current_user_id: ValidUser,
    service: AuthServiceDep,
) -> dict[str, Any]:
    """Return the authenticated user's envelope dict."""
    return await service.get_current_user(current_user_id)
