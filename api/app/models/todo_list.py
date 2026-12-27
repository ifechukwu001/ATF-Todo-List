"""To-do list model."""

import uuid

from tortoise import fields
from tortoise.models import Model


class TodoList(Model):
    """A named list owned by exactly one user."""

    id = fields.UUIDField(primary_key=True, default=uuid.uuid4)
    user = fields.ForeignKeyField(
        "models.User",
        related_name="lists",
        on_delete=fields.OnDelete.CASCADE,
    )
    name = fields.CharField(max_length=100)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        """Database table and index options."""

        table = "todo_lists"
        indexes = (("user_id", "created_at"),)

    def __str__(self) -> str:
        """Return the list name."""
        return self.name
