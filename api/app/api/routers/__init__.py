"""API router assembly."""

from fastapi import APIRouter

from app.constants import API_V1_PREFIX
from app.api.routers.auth import router as auth_router
from app.api.routers.lists import router as lists_router

api_router = APIRouter(prefix=API_V1_PREFIX)
api_router.include_router(auth_router)
api_router.include_router(lists_router)

__all__ = ["api_router"]
