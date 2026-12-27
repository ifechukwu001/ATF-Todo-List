"""Tortoise ORM configuration shared by the app and migration CLI."""

from typing import Any

from app.settings import EnvSettings, get_env_settings

MODEL_MODULES = [
    "app.models.user",
    "app.models.todo_list",
    "app.models.item",
]
MIGRATIONS_MODULE = "app.migrations"


def build_tortoise_config(settings: EnvSettings) -> dict[str, Any]:
    """Build the Tortoise config dictionary for a given settings instance."""
    return {
        "connections": {
            "default": settings.database_url.get_secret_value(),
        },
        "apps": {
            "models": {
                "models": MODEL_MODULES,
                "default_connection": "default",
                "migrations": MIGRATIONS_MODULE,
            },
        },
    }


# The built-in Tortoise CLI resolves this path from [tool.tortoise] in pyproject.toml.
TORTOISE_ORM = build_tortoise_config(get_env_settings())
