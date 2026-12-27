"""To-do item model."""

import uuid

from tortoise import fields
from tortoise.models import Model


class Item(Model):
    """A single to-do item belonging to a list."""

    id = fields.UUIDField(primary_key=True, default=uuid.uuid4)
    list = fields.ForeignKeyField(
        "models.TodoList",
        related_name="items",
        on_delete=fields.OnDelete.CASCADE,
    )
    text = fields.CharField(max_length=500)
    is_done = fields.BooleanField(default=False)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        """Database table and index options."""

        table = "items"
        indexes = (("list_id", "is_done", "created_at"),)

    def __str__(self) -> str:
        """Return the item text."""
        return self.text
