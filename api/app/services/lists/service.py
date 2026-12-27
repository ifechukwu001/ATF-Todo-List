"""To-do list and item business logic with owner-scoped lookups."""

from uuid import UUID
from typing import Any
from collections import defaultdict

from tortoise.transactions import in_transaction

from app.models.item import Item
from app.models.todo_list import TodoList
from app.services.responses import failure_response, success_response
from app.schemas.responses.lists import ItemData, ListDetail, ListSummary


class ListService:
    """Operations on a user's lists and items. Every lookup is owner-scoped."""

    async def get_lists(self, user_id: UUID) -> dict[str, Any]:
        """Return all lists owned by the user, newest first, with item counts."""
        lists = await TodoList.filter(user_id=user_id).order_by("-created_at", "-id")
        counts = await self._counts_by_list([todo_list.id for todo_list in lists])
        rows = [self._to_summary(todo_list, *counts[todo_list.id]) for todo_list in lists]
        return success_response(data=rows, message="Lists retrieved")

    async def create_list(self, user_id: UUID, name: str) -> dict[str, Any]:
        """Create an empty list owned by the user."""
        todo_list = await TodoList.create(user_id=user_id, name=name)
        summary = self._to_summary(todo_list, open_count=0, item_count=0)
        return success_response(data=summary, message="List created", status_code=201)

    async def get_list(self, user_id: UUID, list_id: UUID) -> dict[str, Any]:
        """Return one owned list and its items: open first, then done."""
        todo_list = await self._get_owned_list(user_id, list_id)
        items = await Item.filter(list_id=todo_list.id).order_by("is_done", "created_at", "id")
        open_count = sum(1 for item in items if not item.is_done)
        summary = self._to_summary(todo_list, open_count=open_count, item_count=len(items))
        detail = ListDetail(
            **summary.model_dump(), items=[self._to_item_data(item) for item in items]
        )
        return success_response(data=detail, message="List retrieved")

    async def rename_list(
        self,
        user_id: UUID,
        list_id: UUID,
        name: str,
    ) -> dict[str, Any]:
        """Rename an owned list and return its refreshed summary."""
        todo_list = await self._get_owned_list(user_id, list_id)
        todo_list.name = name
        await todo_list.save()
        counts = await self._counts_by_list([todo_list.id])
        summary = self._to_summary(todo_list, *counts[todo_list.id])
        return success_response(data=summary, message="List renamed")

    async def delete_list(self, user_id: UUID, list_id: UUID) -> dict[str, Any]:
        """Delete an owned list and all of its items in one transaction."""
        todo_list = await self._get_owned_list(user_id, list_id)
        async with in_transaction():
            await Item.filter(list_id=todo_list.id).delete()
            await todo_list.delete()
        return success_response(data=None, message="List deleted")

    async def add_item(
        self,
        user_id: UUID,
        list_id: UUID,
        text: str,
    ) -> dict[str, Any]:
        """Add an item to an owned list."""
        todo_list = await self._get_owned_list(user_id, list_id)
        item = await Item.create(list=todo_list, text=text)
        return success_response(
            data=self._to_item_data(item), message="Item created", status_code=201
        )

    async def update_item(
        self,
        user_id: UUID,
        list_id: UUID,
        item_id: UUID,
        *,
        text: str | None = None,
        is_done: bool | None = None,
    ) -> dict[str, Any]:
        """Edit an owned item's text and/or completion state."""
        todo_list = await self._get_owned_list(user_id, list_id)
        item = await Item.get_or_none(id=item_id, list_id=todo_list.id)
        if item is None:
            failure_response(404, "Item not found")
        if text is not None:
            item.text = text
        if is_done is not None:
            item.is_done = is_done
        await item.save()
        return success_response(data=self._to_item_data(item), message="Item updated")

    async def delete_item(
        self,
        user_id: UUID,
        list_id: UUID,
        item_id: UUID,
    ) -> dict[str, Any]:
        """Delete an owned item."""
        todo_list = await self._get_owned_list(user_id, list_id)
        item = await Item.get_or_none(id=item_id, list_id=todo_list.id)
        if item is None:
            failure_response(404, "Item not found")
        await item.delete()
        return success_response(data=None, message="Item deleted")

    @staticmethod
    async def _get_owned_list(user_id: UUID, list_id: UUID) -> TodoList:
        """Fetch a list only when it belongs to the user; otherwise return 404."""
        todo_list = await TodoList.get_or_none(id=list_id, user_id=user_id)
        if todo_list is None:
            failure_response(404, "List not found")
        return todo_list

    @staticmethod
    async def _counts_by_list(list_ids: list[UUID]) -> dict[UUID, tuple[int, int]]:
        """Compute (open_count, item_count) for lists with one items query."""
        counts: dict[UUID, list[int]] = defaultdict(lambda: [0, 0])
        for list_id in list_ids:
            counts[list_id] = [0, 0]
        if not list_ids:
            return {}
        rows: list[dict[str, Any]] = await Item.filter(list_id__in=list_ids).values(
            "list_id",
            "is_done",
        )
        for row in rows:
            list_id = row["list_id"]
            counts[list_id][1] += 1
            if not row["is_done"]:
                counts[list_id][0] += 1
        return {list_id: (pair[0], pair[1]) for list_id, pair in counts.items()}

    @staticmethod
    def _to_item_data(item: Item) -> ItemData:
        """Map an item model to its public schema."""
        return ItemData(
            id=item.id,
            text=item.text,
            is_done=item.is_done,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    @staticmethod
    def _to_summary(todo_list: TodoList, open_count: int, item_count: int) -> ListSummary:
        """Map a list model and its counts to the public summary schema."""
        return ListSummary(
            id=todo_list.id,
            name=todo_list.name,
            open_item_count=open_count,
            item_count=item_count,
            created_at=todo_list.created_at,
            updated_at=todo_list.updated_at,
        )
