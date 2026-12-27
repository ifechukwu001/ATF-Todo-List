"""Reusable FastAPI dependency aliases."""

from uuid import UUID
from typing import Annotated, cast

from fastapi import Path, Depends, Request

from app.settings import EnvSettings
from app.services.auth.service import AuthService
from app.services.lists.service import ListService


def get_app_settings(request: Request) -> EnvSettings:
    """Read the settings attached to the running app."""
    return cast("EnvSettings", request.app.state.settings)


EnvSettingsDep = Annotated[EnvSettings, Depends(get_app_settings)]


def get_auth_service(settings: EnvSettingsDep) -> AuthService:
    """Construct the auth service with the app's settings."""
    return AuthService(settings)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_list_service() -> ListService:
    """Construct the list service."""
    return ListService()


ListServiceDep = Annotated[ListService, Depends(get_list_service)]

ListId = Annotated[UUID, Path(description="To-do list identifier")]
ItemId = Annotated[UUID, Path(description="To-do item identifier")]
