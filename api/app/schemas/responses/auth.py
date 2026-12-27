"""Authentication response data schemas."""

from uuid import UUID
from datetime import datetime

from pydantic import BaseModel


class UserData(BaseModel):
    """Public representation of a user account."""

    id: UUID
    email: str
    created_at: datetime
    updated_at: datetime
