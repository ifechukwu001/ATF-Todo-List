"""Application assembly."""

from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from tortoise.contrib.fastapi import RegisterTortoise

from app.settings import EnvSettings, get_env_settings
from app.constants import FASTAPI_MAX_BODY_SIZE_BYTES
from app.db.config import build_tortoise_config
from app.api.routers import api_router
from app.error_handlers import register_error_handlers
from app.middlewares.security import SecurityMiddleware
from app.middlewares.docs_auth import DocsAuthMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Open and close the Tortoise connection for the app's lifetime."""
    settings: EnvSettings = app.state.settings
    async with RegisterTortoise(
        config=build_tortoise_config(settings),
        use_tz=True,
        timezone="UTC",
    ):
        yield


def create_app(settings: EnvSettings | None = None) -> FastAPI:
    """Create a configured FastAPI application."""
    app_settings = settings or get_env_settings()
    app = FastAPI(
        title="ATF To-Do API",
        version="0.1.0",
        description="Cookie-authenticated to-do list API.",
        lifespan=lifespan,
        max_body_size=FASTAPI_MAX_BODY_SIZE_BYTES,
    )
    app.state.settings = app_settings

    # Added order is inner to outer: CORS, docs Basic auth, then security headers/origin/body.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(app_settings.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
        max_age=600,
    )
    app.add_middleware(DocsAuthMiddleware, settings=app_settings)
    app.add_middleware(SecurityMiddleware, settings=app_settings)
    app.include_router(api_router)
    register_error_handlers(app)
    return app


app = create_app()
