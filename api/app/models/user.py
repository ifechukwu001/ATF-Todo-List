"""User model."""

import uuid

from tortoise import fields
from tortoise.models import Model


class User(Model):
    """A registered account identified by a unique email address."""

    id = fields.UUIDField(primary_key=True, default=uuid.uuid4)
    email = fields.CharField(max_length=320, unique=True)
    password_hash = fields.CharField(max_length=255)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        """Database table options."""

        table = "users"

    def __str__(self) -> str:
        """Return a readable identifier without exposing credentials."""
        return self.email
