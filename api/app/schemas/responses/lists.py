"""To-do list response data schemas."""

from uuid import UUID
from datetime import datetime

from pydantic import BaseModel


class ItemData(BaseModel):
    """Public representation of a to-do item."""

    id: UUID
    text: str
    is_done: bool
    created_at: datetime
    updated_at: datetime


class ListSummary(BaseModel):
    """List metadata with item counts, without item rows."""

    id: UUID
    name: str
    open_item_count: int
    item_count: int
    created_at: datetime
    updated_at: datetime


class ListDetail(ListSummary):
    """A list together with its ordered items."""

    items: list[ItemData]
