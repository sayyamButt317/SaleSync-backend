"""Instagram webhook verify + receive for Meta callback URL.

Configured production URL:
  https://salesync-eta.vercel.app/api/meta/meta
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set

import httpx
from fastapi import BackgroundTasks, Request
from fastapi.responses import JSONResponse, Response

from app.agents.Instagram.invoke.instagram_agent import instagram_sales_agent
from app.config import config
from app.core.ws_manager import ws_manager
from app.service.ecommerce.messages import resolve_company_id

logger = logging.getLogger(__name__)

PROFILE_CACHE: Dict[str, Dict[str, Any]] = {}
PROFILE_TTL_SEC = 3600
PROCESSED_MESSAGES: Set[str] = set()
PROCESSED_TTL = 3600
_LAST_CLEANUP_AT: float | None = None


def _cleanup_processed(now: float) -> None:
    global _LAST_CLEANUP_AT
    if _LAST_CLEANUP_AT is None:
        _LAST_CLEANUP_AT = now
        return
    if now - _LAST_CLEANUP_AT > PROCESSED_TTL:
        PROCESSED_MESSAGES.clear()
        _LAST_CLEANUP_AT = now


async def get_ig_username(psid: Optional[str]) -> Optional[str]:
    if not psid or not config.PAGE_ACCESS_TOKEN:
        return None
    now = time.time()
    cached = PROFILE_CACHE.get(psid)
    if cached and now - float(cached.get("ts") or 0) < PROFILE_TTL_SEC:
        return cached.get("username")  # type: ignore[return-value]

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://graph.facebook.com/v23.0/{psid}",
                params={
                    "fields": "username",
                    "access_token": config.PAGE_ACCESS_TOKEN,
                },
            )
            if resp.status_code == 200:
                username = (resp.json() or {}).get("username")
                PROFILE_CACHE[psid] = {"username": username, "ts": now}
                return username
            logger.warning(
                "ig_username_fetch_failed psid=%s status=%s",
                psid,
                resp.status_code,
            )
    except Exception:
        logger.exception("ig_username_fetch_error psid=%s", psid)
    return None


async def verify_webhook(request: Request):
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")
    ok = mode == "subscribe" and token == config.META_VERIFY_TOKEN
    logger.info("ig_webhook_verify mode=%s token_ok=%s", mode, ok)
    if ok:
        return Response(content=challenge or "", status_code=200)
    return Response(status_code=403)


async def handle_webhook(request: Request, background_tasks: BackgroundTasks):
    """Handle Instagram (and Meta) POST events at /api/meta/meta."""
    try:
        body = await request.json()
    except json.JSONDecodeError:
        logger.error("ig_webhook_invalid_json")
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    logger.info(
        "ig_webhook_received path=/api/meta/meta body=%s",
        json.dumps(body, default=str)[:4000],
    )
    now = time.time()
    _cleanup_processed(now)

    events = 0
    for entry in body.get("entry", []) or []:
        ig_business_id = str(entry.get("id") or "")

        for messaging_event in entry.get("messaging", []) or []:
            events += int(
                await _process_event(
                    messaging_event,
                    background_tasks,
                    ig_business_account_id=ig_business_id,
                )
            )

        for change in entry.get("changes", []) or []:
            value = change.get("value") or {}
            msg = value.get("message")
            if not isinstance(msg, dict):
                logger.info(
                    "ig_webhook_non_message_change field=%s keys=%s",
                    change.get("field"),
                    list(value.keys()),
                )
                continue

            messaging_event = {
                "message": msg,
                "sender": value.get("from")
                or {"id": (value.get("sender") or {}).get("id")},
                "recipient": value.get("to") or value.get("recipient"),
            }
            events += int(
                await _process_event(
                    messaging_event,
                    background_tasks,
                    ig_business_account_id=ig_business_id
                    or str((value.get("recipient") or {}).get("id") or ""),
                )
            )

    logger.info("ig_webhook_done queued_agent_runs=%s", events)
    return JSONResponse({"status": "received", "queued": events})


async def _process_event(
    messaging_event: dict,
    background_tasks: BackgroundTasks,
    *,
    ig_business_account_id: str = "",
) -> bool:
    message = messaging_event.get("message")
    if not isinstance(message, dict):
        logger.info("ig_webhook_skip reason=no_message")
        return False
    if message.get("is_echo"):
        logger.info("ig_webhook_skip reason=echo")
        return False

    mid = str(message.get("mid") or "").strip()
    if not mid:
        logger.info("ig_webhook_skip reason=missing_mid")
        return False
    if mid in PROCESSED_MESSAGES:
        logger.info("ig_webhook_skip reason=duplicate mid=%s", mid)
        return False
    PROCESSED_MESSAGES.add(mid)

    sender = messaging_event.get("sender") or {}
    psid = str(sender.get("id") or "").strip()
    if not psid:
        logger.info("ig_webhook_skip reason=missing_sender")
        return False

    text = str(message.get("text") or "").strip()
    attachments = message.get("attachments") or []
    if not text and not attachments:
        logger.info("ig_webhook_skip reason=empty_content mid=%s", mid)
        return False

    username = await get_ig_username(psid)
    company_id, company_name = await resolve_company_id(ig_business_account_id or None)
    thread_id = f"{company_id}:{psid}"

    logger.info(
        "ig_webhook_user_message mid=%s from=%s username=%s company=%s text=%r",
        mid,
        psid,
        username,
        company_id,
        text,
    )

    payload = {
        "thread_id": psid,
        "conversation_thread_id": thread_id,
        "instagram_user_id": psid,
        "ig_business_account_id": ig_business_account_id,
        "company_id": company_id,
        "company_name": company_name,
        "username": username,
        "message": text or "[Attachment]",
        "attachments": attachments,
        "mid": mid,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sender_type": "USER",
    }

    background_tasks.add_task(
        ws_manager.BroadcastEvent,
        "ig_reply",
        {
            "from_psid": psid,
            "from_username": username,
            "text": payload["message"],
            "timestamp": payload["timestamp"],
            "company_id": company_id,
        },
    )
    background_tasks.add_task(_run_sales_agent, payload)
    return True


async def _run_sales_agent(payload: dict) -> None:
    try:
        logger.info(
            "ig_agent_start user=%s text=%r",
            payload.get("instagram_user_id"),
            payload.get("message"),
        )
        reply = await instagram_sales_agent(payload)
        logger.info(
            "ig_agent_reply user=%s reply=%r",
            payload.get("instagram_user_id"),
            (reply or "")[:500],
        )
    except Exception:
        logger.exception(
            "ig_agent_failed user=%s",
            payload.get("instagram_user_id"),
        )
