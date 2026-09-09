from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.Model.auth_model import AuthUser
from app.api.controller.company import (
    delete_conversation_by_thread_id,
    delete_message_by_id,
    get_conversation_by_thread_id,
    get_conversation_handoff,
    list_bookings_by_company_id,
    list_conversations,
    send_admin_conversation_message,
    update_conversation_handoff,
)
from app.schema.clinic.clinic_service_schema import (
    ClinicServiceCreate,
    ClinicServiceUpdate,
)
from app.schema.company.handoff_schema import (
    AdminConversationMessageRequest,
    ConversationHandoffRequest,
)
from app.service.auth.auth import get_current_user
from app.service.clinic.clinic_services import (
    create_clinic_service,
    delete_clinic_service,
    list_clinic_services,
    update_clinic_service,
)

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


@router.get("/conversations/{thread_id}/handoff")
async def get_handoff_status(
    thread_id: str,
    _current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """Get whether AI is paused / human takeover is active for a thread."""
    return await get_conversation_handoff(thread_id)


@router.post("/conversations/{thread_id}/handoff")
async def set_handoff_status(
    thread_id: str,
    payload: ConversationHandoffRequest,
    current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """Pause or resume the AI agent for a WhatsApp conversation.

    - `agent_paused: true` → admin takes over (AI stops replying)
    - `agent_paused: false` → release handoff (AI resumes)
    """
    return await update_conversation_handoff(thread_id, payload, current_user)


@router.post("/conversations/{thread_id}/messages")
async def post_admin_message(
    thread_id: str,
    payload: AdminConversationMessageRequest,
    current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """Send a WhatsApp reply as a human admin.

    Auto-enables handoff (pauses AI) if it is not already paused.
    """
    return await send_admin_conversation_message(thread_id, payload, current_user)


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


@router.post("/services")
async def add_clinic_service(
    payload: ClinicServiceCreate,
    _current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """Add a service/price for a clinic (by company_id and/or company_name)."""
    return await create_clinic_service(payload)


@router.get("/services")
async def get_clinic_services(
    _current_user: Annotated[AuthUser, Depends(get_current_user)],
    company_id: str | None = Query(default=None),
    company_name: str | None = Query(default=None),
    active_only: bool = Query(default=True),
):
    """List clinic services for a company."""
    return await list_clinic_services(
        company_id=company_id,
        company_name=company_name,
        active_only=active_only,
    )


@router.patch("/services/{service_id}")
async def patch_clinic_service(
    service_id: str,
    payload: ClinicServiceUpdate,
    _current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """Update a clinic service."""
    return await update_clinic_service(service_id, payload)


@router.delete("/services/{service_id}")
async def remove_clinic_service(
    service_id: str,
    _current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """Delete a clinic service."""
    return await delete_clinic_service(service_id)
