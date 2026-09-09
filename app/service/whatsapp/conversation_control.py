"""Persist and read AI pause / human handoff state per WhatsApp thread."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status

from app.core.exception import InternalServerErrorException
from app.core.ws_manager import ws_manager
from app.db.connection import get_supabase

CONTROL_TABLE = "conversation_control"


def _as_dict_rows(data: list[Any] | None) -> list[dict[str, Any]]:
    return [row for row in (data or []) if isinstance(row, dict)]


def _first_row(data: list[Any] | None) -> dict[str, Any] | None:
    rows = _as_dict_rows(data)
    return rows[0] if rows else None


def default_control(thread_id: str) -> dict[str, Any]:
    return {
        "thread_id": thread_id,
        "agent_paused": False,
        "human_takeover": False,
        "conversation_mode": "DEFAULT",
        "updated_by": None,
        "updated_at": None,
    }


async def get_conversation_control(thread_id: str) -> dict[str, Any]:
    thread_id = (thread_id or "").strip()
    if not thread_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="thread_id is required",
        )
    try:
        result = (
            get_supabase()
            .table(CONTROL_TABLE)
            .select("*")
            .eq("thread_id", thread_id)
            .limit(1)
            .execute()
        )
        row = _first_row(result.data)
        return row or default_control(thread_id)
    except Exception as e:
        # Table may not exist yet — fail open (agent stays on).
        print(f"[get_conversation_control] Error: {e}")
        return default_control(thread_id)


async def is_agent_paused(thread_id: str) -> bool:
    control = await get_conversation_control(thread_id)
    return bool(control.get("agent_paused") or control.get("human_takeover"))


async def set_conversation_handoff(
    thread_id: str,
    *,
    agent_paused: bool,
    human_takeover: bool | None = None,
    conversation_mode: str | None = None,
    updated_by: str | None = None,
) -> dict[str, Any]:
    thread_id = (thread_id or "").strip()
    if not thread_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="thread_id is required",
        )

    takeover = agent_paused if human_takeover is None else human_takeover
    mode = (conversation_mode or ("HUMAN" if agent_paused else "DEFAULT")).strip()
    payload = {
        "thread_id": thread_id,
        "agent_paused": bool(agent_paused),
        "human_takeover": bool(takeover),
        "conversation_mode": mode or "DEFAULT",
        "updated_by": updated_by,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        result = (
            get_supabase()
            .table(CONTROL_TABLE)
            .upsert(payload, on_conflict="thread_id")
            .execute()
        )
        row = _first_row(result.data) or payload
        try:
            await ws_manager.BroadcastEvent(
                "conversation.handoff",
                {
                    "thread_id": thread_id,
                    "agent_paused": row.get("agent_paused"),
                    "human_takeover": row.get("human_takeover"),
                    "conversation_mode": row.get("conversation_mode"),
                    "updated_by": updated_by,
                    "updated_at": row.get("updated_at"),
                },
            )
        except Exception as broadcast_error:
            print(f"[set_conversation_handoff] Broadcast failed: {broadcast_error}")
        return row
    except Exception as e:
        print(f"[set_conversation_handoff] Error: {e}")
        raise InternalServerErrorException(
            message=(
                f"Error updating handoff state: {e}. "
                "Ensure scripts/migrations/014_conversation_control.sql was applied."
            )
        ) from e


async def list_handoff_map(thread_ids: list[str]) -> dict[str, dict[str, Any]]:
    ids = [tid.strip() for tid in thread_ids if tid and tid.strip()]
    if not ids:
        return {}
    try:
        result = (
            get_supabase()
            .table(CONTROL_TABLE)
            .select("*")
            .in_("thread_id", ids)
            .execute()
        )
        return {
            str(row["thread_id"]): row
            for row in _as_dict_rows(result.data)
            if row.get("thread_id")
        }
    except Exception as e:
        print(f"[list_handoff_map] Error: {e}")
        return {}
