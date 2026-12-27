"""Cookie-based authentication dependencies."""

from uuid import UUID
from typing import Annotated

from fastapi import Cookie, Depends, Request

from app.constants import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME
from app.api.dependencies import AuthServiceDep
from app.services.responses import failure_response


async def get_current_user_id(
    request: Request,
    service: AuthServiceDep,
) -> UUID:
    """Resolve the authenticated user's id from the access cookie."""
    access_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if not access_token:
        failure_response(401, "Not authenticated")
    return await service.authenticate_access(access_token)


ValidUser = Annotated[UUID, Depends(get_current_user_id)]
RefreshTokenCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)]
