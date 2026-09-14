"""Instagram DM message persistence (Supabase)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.connection import get_supabase
from app.core.ws_manager import ws_manager

TABLE = "ig_messages"
CONTROL = "ig_conversation_control"


def _rows(data: list[Any] | None) -> list[dict[str, Any]]:
    return [r for r in (data or []) if isinstance(r, dict)]


def _first(data: list[Any] | None) -> dict[str, Any] | None:
    rows = _rows(data)
    return rows[0] if rows else None


async def save_ig_message(
    *,
    company_id: str,
    thread_id: str,
    sender: str,
    message: str,
    instagram_user_id: str | None = None,
    intent: str | None = None,
    human_handoff: bool = False,
    agent_paused: bool = False,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload = {
        "company_id": company_id,
        "thread_id": thread_id,
        "instagram_user_id": instagram_user_id,
        "sender": sender,
        "message": message,
        "intent": intent,
        "human_handoff": human_handoff,
        "agent_paused": agent_paused,
        "metadata": metadata or {},
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    result = get_supabase().table(TABLE).insert(payload).execute()
    row = _first(result.data) or payload
    try:
        await ws_manager.BroadcastEvent("instagram.message", row)
    except Exception as exc:
        print(f"[save_ig_message] broadcast failed: {exc}")
    return row


async def get_recent_messages(thread_id: str, limit: int = 12) -> list[dict[str, Any]]:
    result = (
        get_supabase()
        .table(TABLE)
        .select("sender, message, intent, created_at")
        .eq("thread_id", thread_id)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    rows = _rows(result.data)
    rows.reverse()
    return rows


async def is_agent_paused(thread_id: str) -> bool:
    result = (
        get_supabase()
        .table(CONTROL)
        .select("agent_paused, human_takeover")
        .eq("thread_id", thread_id)
        .limit(1)
        .execute()
    )
    row = _first(result.data)
    if not row:
        return False
    return bool(row.get("agent_paused") or row.get("human_takeover"))


async def set_handoff(
    thread_id: str,
    *,
    company_id: str | None = None,
    agent_paused: bool = True,
) -> dict[str, Any]:
    payload = {
        "thread_id": thread_id,
        "company_id": company_id,
        "agent_paused": agent_paused,
        "human_takeover": agent_paused,
        "conversation_mode": "HUMAN" if agent_paused else "AI",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    result = (
        get_supabase()
        .table(CONTROL)
        .upsert(payload, on_conflict="thread_id")
        .execute()
    )
    return _first(result.data) or payload


async def resolve_company_id(ig_business_account_id: str | None) -> tuple[str, str | None]:
    """Return (company_id, company_name) from instagram_connections."""
    from app.config import config

    default = config.DEFAULT_COMPANY_NAME
    ig_id = (ig_business_account_id or "").strip()
    if not ig_id:
        return default, default
    try:
        result = (
            get_supabase()
            .table("instagram_connections")
            .select("company_id, company_name")
            .eq("ig_business_account_id", ig_id)
            .eq("is_active", True)
            .limit(1)
            .execute()
        )
        row = _first(result.data)
        if not row:
            return default, default
        company_name = str(row.get("company_name") or "").strip() or default
        company_id = str(row.get("company_id") or company_name or default).strip()
        return company_id, company_name
    except Exception as exc:
        print(f"[resolve_company_id] {exc}")
        return default, default
