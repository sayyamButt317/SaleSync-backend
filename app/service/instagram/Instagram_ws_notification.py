"""Instagram webhook → Supabase message store → e-commerce sales agent."""

from __future__ import annotations
import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from typing import Set

from fastapi import BackgroundTasks, Request, Response
from fastapi.responses import JSONResponse

from app.agents.Instagram.invoke.instagram_agent import instagram_sales_agent
from app.config import config
from app.core.ws_manager import ws_manager
from app.service.ecommerce.messages import resolve_company_id, save_ig_message

logger = logging.getLogger(__name__)

PROCESSED_MESSAGES: Set[str] = set()
PROCESSED_TTL = 3600
_LAST_CLEANUP_AT: float | None = None


def cleanup_processed_messages(now: float) -> None:
    global _LAST_CLEANUP_AT
    if _LAST_CLEANUP_AT is None:
        _LAST_CLEANUP_AT = now
        return
    if now - _LAST_CLEANUP_AT > PROCESSED_TTL:
        PROCESSED_MESSAGES.clear()
        _LAST_CLEANUP_AT = now


def build_attachments(attachments: list) -> list:
    return [
        {
            "type": att.get("type"),
            "url": att.get("payload", {}).get("url"),
        }
        for att in attachments or []
    ]


async def verify_webhook(request: Request):
    params = request.query_params
    if (
        params.get("hub.mode") == "subscribe"
        and params.get("hub.verify_token") == config.META_VERIFY_TOKEN
    ):
        return Response(content=params.get("hub.challenge"), status_code=200)
    return Response(status_code=403)


async def handle_webhook(request: Request, background_tasks: BackgroundTasks):
    try:
        body = await request.json()
    except json.JSONDecodeError:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    now = time.time()
    cleanup_processed_messages(now)

    for entry in body.get("entry", []):
        ig_business_id = str(entry.get("id") or "")
        for messaging_event in entry.get("messaging", []):
            await process_message_event(
                messaging_event,
                background_tasks,
                ig_business_account_id=ig_business_id,
            )
        for change in entry.get("changes", []):
            value = change.get("value", {})
            messaging_event = {
                "message": value.get("message"),
                "sender": value.get("from") or {"id": value.get("sender", {}).get("id")},
                "recipient": value.get("recipient"),
            }
            await process_message_event(
                messaging_event,
                background_tasks,
                ig_business_account_id=ig_business_id
                or str((value.get("recipient") or {}).get("id") or ""),
            )

    return JSONResponse({"status": "received"})


async def process_message_event(
    messaging_event: dict,
    background_tasks: BackgroundTasks,
    *,
    ig_business_account_id: str = "",
):
    message = messaging_event.get("message")
    if not message:
        return

    # Ignore echo messages from the page itself
    if message.get("is_echo"):
        return

    message_id = message.get("mid")
    if not message_id or message_id in PROCESSED_MESSAGES:
        return
    PROCESSED_MESSAGES.add(message_id)

    sender = messaging_event.get("sender") or {}
    psid = str(sender.get("id") or "").strip()
    if not psid:
        return

    text = str(message.get("text") or "").strip()
    attachments = build_attachments(message.get("attachments") or [])
    if not text and not attachments:
        return

    company_id, company_name = await resolve_company_id(ig_business_account_id or None)
    thread_id = f"{company_id}:{psid}"

    payload = {
        "thread_id": psid,
        "conversation_thread_id": thread_id,
        "instagram_user_id": psid,
        "ig_business_account_id": ig_business_account_id,
        "company_id": company_id,
        "company_name": company_name,
        "message": text or "[Attachment]",
        "attachments": attachments,
        "mid": message_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sender_type": "USER",
    }

    background_tasks.add_task(run_sales_agent, payload)


async def run_sales_agent(payload: dict) -> None:
    try:
        # Inbound save happens inside the agent; still broadcast quickly for admin UI
        try:
            await ws_manager.BroadcastEvent(
                "instagram.message",
                {
                    "thread_id": payload.get("conversation_thread_id"),
                    "sender": "USER",
                    "message": payload.get("message"),
                    "timestamp": payload.get("timestamp"),
                },
            )
        except Exception:
            pass
        await instagram_sales_agent(payload)
    except Exception:
        logger.exception("Instagram sales agent failed")
