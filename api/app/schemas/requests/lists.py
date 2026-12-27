"""List and item request schemas."""

from typing import Self

from pydantic import Field, BaseModel, ConfigDict, field_validator, model_validator

from app.constants import MAX_ITEM_TEXT_LENGTH, MAX_LIST_NAME_LENGTH


class _ListNameRequest(BaseModel):
    """Shared name handling for list create and rename payloads."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=MAX_LIST_NAME_LENGTH)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        """Trim list names and reject whitespace-only values."""
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("List name cannot be empty")
            return cleaned
        return value


class CreateListRequest(_ListNameRequest):
    """Payload for creating a list."""


class RenameListRequest(_ListNameRequest):
    """Payload for renaming a list."""


class CreateItemRequest(BaseModel):
    """Payload for adding an item to a list."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(max_length=MAX_ITEM_TEXT_LENGTH)

    @field_validator("text", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        """Trim item text and reject whitespace-only values."""
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Item text cannot be empty")
            return cleaned
        return value


class UpdateItemRequest(BaseModel):
    """Payload for editing an item's text and/or completion state."""

    model_config = ConfigDict(extra="forbid")

    text: str | None = Field(default=None, max_length=MAX_ITEM_TEXT_LENGTH)
    is_done: bool | None = Field(default=None, strict=True)

    @field_validator("text", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        """Trim edited text and reject whitespace-only values."""
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Item text cannot be empty")
            return cleaned
        return value

    @model_validator(mode="after")
    def require_change(self) -> Self:
        """Reject payloads that do not contain a field to update."""
        if self.text is None and self.is_done is None:
            raise ValueError("Provide at least one of text or is_done")
        return self
