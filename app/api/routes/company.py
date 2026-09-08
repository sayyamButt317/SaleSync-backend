from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.Model.auth_model import AuthUser
from app.api.controller.company import (
    get_conversation_by_thread_id,
    list_conversations,
)
from app.service.auth.auth import get_current_user

router = APIRouter()


@router.get("/conversations")
async def get_conversations(
    _current_user: Annotated[AuthUser, Depends(get_current_user)],
    limit: int = Query(default=50, ge=1, le=200),
):
    """List conversations (one entry per WhatsApp thread_id)."""
    return await list_conversations(limit=limit)


@router.get("/conversations/{thread_id}")
async def get_conversation(
    thread_id: str,
    _current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """Get the full message history for a conversation thread."""
    return await get_conversation_by_thread_id(thread_id)
