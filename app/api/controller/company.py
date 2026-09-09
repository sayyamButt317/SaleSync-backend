from typing import Any

from fastapi import HTTPException, status

from app.core.exception import InternalServerErrorException
from app.db.connection import get_supabase

MESSAGES_TABLE = "aesthetic_messages"


def _as_dict_rows(data: list[Any] | None) -> list[dict[str, Any]]:
    return [row for row in (data or []) if isinstance(row, dict)]


async def list_conversations(limit: int = 100) -> list[dict[str, Any]]:
    """Return one summary row per conversation thread (newest activity first)."""
    try:
        supabase = get_supabase()
        # Pull a window of recent messages, then collapse to unique threads.
        result = (
            supabase.table(MESSAGES_TABLE)
            .select("id, thread_id, username, sender, message, timestamp, conversation_mode")
            .order("timestamp", desc=True)
            .limit(max(limit * 20, 200))
            .execute()
        )
        rows = _as_dict_rows(result.data)

        conversations: list[dict[str, Any]] = []
        seen: set[str] = set()
        for row in rows:
            thread_id = str(row.get("thread_id") or "").strip()
            if not thread_id or thread_id in seen:
                continue
            seen.add(thread_id)
            conversations.append(
                {
                    "thread_id": thread_id,
                    "username": row.get("username"),
                    "last_sender": row.get("sender"),
                    "last_message": row.get("message"),
                    "last_timestamp": row.get("timestamp"),
                    "conversation_mode": row.get("conversation_mode"),
                }
            )
            if len(conversations) >= limit:
                break

        return conversations
    except Exception as e:
        print(f"[list_conversations] Error: {e}")
        raise InternalServerErrorException(
            message=f"Error listing conversations: {e}"
        ) from e


async def get_conversation_by_thread_id(thread_id: str) -> dict[str, Any]:
    """Return all messages for a conversation thread (oldest → newest)."""
    thread_id = (thread_id or "").strip()
    if not thread_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="thread_id is required",
        )

    try:
        supabase = get_supabase()
        result = (
            supabase.table(MESSAGES_TABLE)
            .select(
                "id, thread_id, username, sender, message, timestamp, "
                "agent_paused, human_takeover, conversation_mode"
            )
            .eq("thread_id", thread_id)
            .order("timestamp", desc=False)
            .execute()
        )
        messages = _as_dict_rows(result.data)
        if not messages:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No conversation found for thread_id '{thread_id}'",
            )

        latest = messages[-1]
        return {
            "thread_id": thread_id,
            "username": latest.get("username"),
            "message_count": len(messages),
            "messages": messages,
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"[get_conversation_by_thread_id] Error: {e}")
        raise InternalServerErrorException(
            message=f"Error getting conversation: {e}"
        ) from e


async def delete_conversation_by_thread_id(thread_id: str) -> dict[str, Any]:
    """Delete every message for a WhatsApp number / thread_id."""
    thread_id = (thread_id or "").strip()
    if not thread_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="thread_id is required",
        )

    try:
        supabase = get_supabase()
        existing = (
            supabase.table(MESSAGES_TABLE)
            .select("id")
            .eq("thread_id", thread_id)
            .execute()
        )
        rows = _as_dict_rows(existing.data)
        if not rows:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No conversation found for thread_id '{thread_id}'",
            )

        result = (
            supabase.table(MESSAGES_TABLE)
            .delete()
            .eq("thread_id", thread_id)
            .execute()
        )
        deleted = _as_dict_rows(result.data)
        return {
            "thread_id": thread_id,
            "deleted_count": len(deleted) or len(rows),
            "status": "deleted",
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"[delete_conversation_by_thread_id] Error: {e}")
        raise InternalServerErrorException(
            message=f"Error deleting conversation: {e}"
        ) from e


async def delete_message_by_id(message_id: str) -> dict[str, Any]:
    """Delete a single message by its id (any thread / number)."""
    message_id = (message_id or "").strip()
    if not message_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="message_id is required",
        )

    try:
        supabase = get_supabase()
        existing = (
            supabase.table(MESSAGES_TABLE)
            .select("id, thread_id, sender, message, timestamp")
            .eq("id", message_id)
            .limit(1)
            .execute()
        )
        rows = _as_dict_rows(existing.data)
        if not rows:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No message found for id '{message_id}'",
            )

        message = rows[0]
        result = (
            supabase.table(MESSAGES_TABLE)
            .delete()
            .eq("id", message_id)
            .execute()
        )
        deleted = _as_dict_rows(result.data)
        return {
            "message_id": message_id,
            "thread_id": message.get("thread_id"),
            "deleted": deleted[0] if deleted else message,
            "status": "deleted",
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"[delete_message_by_id] Error: {e}")
        raise InternalServerErrorException(
            message=f"Error deleting message: {e}"
        ) from e
