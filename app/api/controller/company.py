from typing import Any

from fastapi import HTTPException, status

from app.config.credentials_config import config
from app.core.exception import InternalServerErrorException
from app.db.connection import get_supabase

MESSAGES_TABLE = "aesthetic_messages"


def _as_dict_rows(data: list[Any] | None) -> list[dict[str, Any]]:
    return [row for row in (data or []) if isinstance(row, dict)]


def _first_row(data: list[Any] | None) -> dict[str, Any] | None:
    rows = _as_dict_rows(data)
    return rows[0] if rows else None


async def list_conversations(limit: int = 100) -> list[dict[str, Any]]:
    """Return one summary row per conversation thread (newest activity first)."""
    try:
        supabase = get_supabase()
        result = (
            supabase.table(MESSAGES_TABLE)
            .select(
                "id, thread_id, username, sender, message, timestamp, conversation_mode"
            )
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


async def _resolve_company(company_id: str) -> dict[str, Any]:
    """Load businessDetails row for this company UUID."""
    company_id = (company_id or "").strip()
    if not company_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="company_id is required",
        )

    supabase = get_supabase()
    result = (
        supabase.table(config.SUPABASE_TABLE_BUSINESS_DETAILS)
        .select("id, brand_name")
        .eq("id", company_id)
        .limit(1)
        .execute()
    )
    company = _first_row(result.data)
    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No company found for company_id '{company_id}'",
        )
    return company


async def list_bookings_by_company_id(
    company_id: str,
    *,
    status_filter: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    """Return all appointments/bookings for a company."""
    try:
        company = await _resolve_company(company_id)
        brand_name = str(company.get("brand_name") or "").strip()
        supabase = get_supabase()
        table = config.SUPABASE_TABLE_APPOINTMENT

        # Prefer company_id; also match legacy companyname rows for this brand.
        bookings: list[dict[str, Any]] = []
        try:
            by_id = (
                supabase.table(table)
                .select("*")
                .eq("company_id", company_id)
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            bookings = _as_dict_rows(by_id.data)
        except Exception as e:
            print(
                f"[list_bookings_by_company_id] company_id filter skipped: {e}"
            )

        if brand_name:
            try:
                by_name = (
                    supabase.table(table)
                    .select("*")
                    .eq("companyname", brand_name)
                    .order("created_at", desc=True)
                    .limit(limit)
                    .execute()
                )
                seen_ids: set[str] = {
                    str(row.get("appointment_id") or row.get("id") or id(row))
                    for row in bookings
                }
                for row in _as_dict_rows(by_name.data):
                    key = str(
                        row.get("appointment_id") or row.get("id") or id(row)
                    )
                    if key in seen_ids:
                        continue
                    seen_ids.add(key)
                    bookings.append(row)
            except Exception as e:
                # Some schemas use company_name instead of companyname.
                print(
                    f"[list_bookings_by_company_id] companyname filter "
                    f"failed, trying company_name: {e}"
                )
                by_name_alt = (
                    supabase.table(table)
                    .select("*")
                    .eq("company_name", brand_name)
                    .order("created_at", desc=True)
                    .limit(limit)
                    .execute()
                )
                seen_ids = {
                    str(row.get("appointment_id") or row.get("id") or id(row))
                    for row in bookings
                }
                for row in _as_dict_rows(by_name_alt.data):
                    key = str(
                        row.get("appointment_id") or row.get("id") or id(row)
                    )
                    if key in seen_ids:
                        continue
                    seen_ids.add(key)
                    bookings.append(row)

        if status_filter:
            wanted = status_filter.strip().lower()
            bookings = [
                row
                for row in bookings
                if str(row.get("status") or row.get("appointment_status") or "")
                .strip()
                .lower()
                == wanted
            ]

        def _sort_key(row: dict[str, Any]) -> str:
            return str(row.get("created_at") or "")

        bookings.sort(key=_sort_key, reverse=True)
        bookings = bookings[:limit]

        return {
            "company_id": company_id,
            "company_name": brand_name or None,
            "count": len(bookings),
            "bookings": bookings,
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"[list_bookings_by_company_id] Error: {e}")
        raise InternalServerErrorException(
            message=f"Error listing bookings: {e}"
        ) from e
