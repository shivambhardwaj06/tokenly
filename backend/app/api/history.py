"""Authenticated, user-scoped processing history CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.exceptions import ResourceNotFoundError
from app.core.security import get_current_user
from app.db.history import get_history_repo
from app.schemas.api import (
    HistoryListResponse,
    HistoryRecord,
    HistoryUpdatePromptRequest,
)

router = APIRouter(prefix="/api/history", tags=["History"])


@router.get("", response_model=HistoryListResponse)
async def list_history(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
) -> HistoryListResponse:
    items, total = get_history_repo().list_records(
        user_id=current_user["id"], limit=limit, offset=offset
    )
    return HistoryListResponse(
        items=[HistoryRecord(**item) for item in items],
        total=total,
    )


@router.get("/{record_id}", response_model=HistoryRecord)
async def get_history_item(
    record_id: str,
    current_user: dict = Depends(get_current_user),
) -> HistoryRecord:
    record = get_history_repo().get(user_id=current_user["id"], record_id=record_id)
    if not record:
        raise ResourceNotFoundError(f"History record '{record_id}' not found.")
    return HistoryRecord(**record)


@router.patch("/{record_id}", response_model=HistoryRecord)
async def update_history_item(
    record_id: str,
    req: HistoryUpdatePromptRequest,
    current_user: dict = Depends(get_current_user),
) -> HistoryRecord:
    updated = get_history_repo().update_prompt(
        user_id=current_user["id"],
        record_id=record_id,
        generated_prompt=req.generated_prompt,
        title=req.title,
        user_question=req.user_question,
    )
    if not updated:
        raise ResourceNotFoundError(f"History record '{record_id}' not found.")
    return HistoryRecord(**updated)


@router.delete("/{record_id}")
async def delete_history_item(
    record_id: str,
    current_user: dict = Depends(get_current_user),
) -> dict:
    deleted = get_history_repo().delete(user_id=current_user["id"], record_id=record_id)
    if not deleted:
        raise ResourceNotFoundError(f"History record '{record_id}' not found.")
    return {"deleted": True, "id": record_id}


@router.delete("")
async def clear_history(current_user: dict = Depends(get_current_user)) -> dict:
    count = get_history_repo().clear_all(user_id=current_user["id"])
    return {"cleared": count}
