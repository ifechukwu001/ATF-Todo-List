"""To-do list and item routes and handlers."""

from typing import Any

from fastapi import APIRouter

from app.api.openapi import NOT_FOUND_RESPONSES, AUTH_REQUIRED_RESPONSES
from app.schemas.common import SuccessResponse
from app.api.dependencies import ItemId, ListId, ListServiceDep
from app.schemas.requests.lists import (
    CreateItemRequest,
    CreateListRequest,
    RenameListRequest,
    UpdateItemRequest,
)
from app.schemas.responses.lists import ItemData, ListDetail, ListSummary
from app.api.security.cookie_auth import ValidUser

router = APIRouter(prefix="/lists", tags=["lists"], responses=AUTH_REQUIRED_RESPONSES)


@router.get(
    "",
    status_code=200,
    response_model=SuccessResponse[list[ListSummary]],
    operation_id="listLists",
    summary="List the current user's lists",
)
async def list_lists(
    current_user_id: ValidUser,
    service: ListServiceDep,
) -> dict[str, Any]:
    """Return all lists owned by the current user."""
    return await service.get_lists(current_user_id)


@router.post(
    "",
    status_code=201,
    response_model=SuccessResponse[ListSummary],
    operation_id="createList",
    summary="Create a list",
)
async def create_list(
    payload: CreateListRequest,
    current_user_id: ValidUser,
    service: ListServiceDep,
) -> dict[str, Any]:
    """Create a list owned by the current user."""
    return await service.create_list(current_user_id, payload.name)


@router.get(
    "/{list_id}",
    status_code=200,
    response_model=SuccessResponse[ListDetail],
    operation_id="getList",
    summary="Get one list with its items",
    responses=NOT_FOUND_RESPONSES,
)
async def get_list(
    list_id: ListId,
    current_user_id: ValidUser,
    service: ListServiceDep,
) -> dict[str, Any]:
    """Return one owned list with its items."""
    return await service.get_list(current_user_id, list_id)


@router.patch(
    "/{list_id}",
    status_code=200,
    response_model=SuccessResponse[ListSummary],
    operation_id="renameList",
    summary="Rename a list",
    responses=NOT_FOUND_RESPONSES,
)
async def rename_list(
    list_id: ListId,
    payload: RenameListRequest,
    current_user_id: ValidUser,
    service: ListServiceDep,
) -> dict[str, Any]:
    """Rename an owned list."""
    return await service.rename_list(current_user_id, list_id, payload.name)


@router.delete(
    "/{list_id}",
    status_code=200,
    response_model=SuccessResponse[None],
    operation_id="deleteList",
    summary="Delete a list and its items",
    responses=NOT_FOUND_RESPONSES,
)
async def delete_list(
    list_id: ListId,
    current_user_id: ValidUser,
    service: ListServiceDep,
) -> dict[str, Any]:
    """Delete an owned list and its items."""
    return await service.delete_list(current_user_id, list_id)


@router.post(
    "/{list_id}/items",
    status_code=201,
    response_model=SuccessResponse[ItemData],
    operation_id="addItem",
    summary="Add an item to a list",
    responses=NOT_FOUND_RESPONSES,
)
async def add_item(
    list_id: ListId,
    payload: CreateItemRequest,
    current_user_id: ValidUser,
    service: ListServiceDep,
) -> dict[str, Any]:
    """Add an item to an owned list."""
    return await service.add_item(current_user_id, list_id, payload.text)


@router.patch(
    "/{list_id}/items/{item_id}",
    status_code=200,
    response_model=SuccessResponse[ItemData],
    operation_id="updateItem",
    summary="Edit or toggle an item",
    responses=NOT_FOUND_RESPONSES,
)
async def update_item(
    list_id: ListId,
    item_id: ItemId,
    payload: UpdateItemRequest,
    current_user_id: ValidUser,
    service: ListServiceDep,
) -> dict[str, Any]:
    """Edit or toggle an owned item."""
    return await service.update_item(
        current_user_id,
        list_id,
        item_id,
        text=payload.text,
        is_done=payload.is_done,
    )


@router.delete(
    "/{list_id}/items/{item_id}",
    status_code=200,
    response_model=SuccessResponse[None],
    operation_id="deleteItem",
    summary="Delete an item",
    responses=NOT_FOUND_RESPONSES,
)
async def delete_item(
    list_id: ListId,
    item_id: ItemId,
    current_user_id: ValidUser,
    service: ListServiceDep,
) -> dict[str, Any]:
    """Delete an owned item."""
    return await service.delete_item(current_user_id, list_id, item_id)
