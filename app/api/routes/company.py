from typing import Annotated
from fastapi import APIRouter, Depends, Query
from app.Model.auth_model import AuthUser
from app.api.controller.company import (
    delete_conversation_by_thread_id,
    delete_message_by_id,
    get_conversation_by_thread_id,
    list_bookings_by_company_id,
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


@router.delete("/conversations/{thread_id}")
async def delete_conversation(
    thread_id: str,
    _current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """Delete the entire conversation for a WhatsApp number (thread_id)."""
    return await delete_conversation_by_thread_id(thread_id)


@router.delete("/messages/{message_id}")
async def delete_message(
    message_id: str,
    _current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """Delete a single message by id (any number / thread)."""
    return await delete_message_by_id(message_id)


@router.get("/bookings/{company_id}")
async def get_company_bookings(
    company_id: str,
    _current_user: Annotated[AuthUser, Depends(get_current_user)],
    status: str | None = Query(
        default=None,
        description="Optional filter, e.g. scheduled or cancelled",
    ),
    limit: int = Query(default=100, ge=1, le=500),
):
    """Get all appointments/bookings for a company UUID."""
    return await list_bookings_by_company_id(
        company_id,
        status_filter=status,
        limit=limit,
    )
