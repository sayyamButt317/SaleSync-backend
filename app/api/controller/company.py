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
    """Return one summary row per conversation thread (newest activity first).

    username is the customer/WhatsApp profile name (from USER messages),
    not the AI sender name from the latest reply.
    """
    try:
        supabase = get_supabase()
        result = (
            supabase.table(MESSAGES_TABLE)
            .select(
                "id, thread_id, username, sender, message, timestamp, conversation_mode"
            )
            .order("timestamp", desc=True)
            .limit(max(limit * 40, 400))
            .execute()
        )
        rows = _as_dict_rows(result.data)

        conversations: dict[str, dict[str, Any]] = {}
        for row in rows:
            thread_id = str(row.get("thread_id") or "").strip()
            if not thread_id:
                continue

            sender = str(row.get("sender") or "").strip().upper()
            name = str(row.get("username") or "").strip()
            is_customer_name = bool(
                name
                and sender == "USER"
                and name.lower()
                not in {"ai aesthetic", "whatsapp user", "user", "ai"}
            )

            if thread_id not in conversations:
                conversations[thread_id] = {
                    "thread_id": thread_id,
                    "username": name if is_customer_name else None,
                    "last_sender": row.get("sender"),
                    "last_message": row.get("message"),
                    "last_timestamp": row.get("timestamp"),
                    "conversation_mode": row.get("conversation_mode"),
                }
            elif is_customer_name and not conversations[thread_id].get("username"):
                conversations[thread_id]["username"] = name

            if len(conversations) >= limit and all(
                item.get("username") for item in conversations.values()
            ):
                break

        # Fill any still-missing names with a non-AI username from the same window.
        for row in rows:
            thread_id = str(row.get("thread_id") or "").strip()
            if thread_id not in conversations:
                continue
            if conversations[thread_id].get("username"):
                continue
            name = str(row.get("username") or "").strip()
            sender = str(row.get("sender") or "").strip().upper()
            if (
                name
                and sender != "AI"
                and name.lower() not in {"ai aesthetic", "whatsapp user", "user", "ai"}
            ):
                conversations[thread_id]["username"] = name

        return list(conversations.values())[:limit]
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
        customer_name = None
        for row in reversed(messages):
            sender = str(row.get("sender") or "").strip().upper()
            name = str(row.get("username") or "").strip()
            if (
                sender == "USER"
                and name
                and name.lower()
                not in {"ai aesthetic", "whatsapp user", "user", "ai"}
            ):
                customer_name = name
                break

        return {
            "thread_id": thread_id,
            "username": customer_name or latest.get("username"),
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
    """Resolve company from businessDetails.id OR tenants.id (tenant_id)."""
    company_id = (company_id or "").strip()
    if not company_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="company_id is required",
        )

    supabase = get_supabase()

    # 1) businessDetails.id (register response company_id)
    business = _first_row(
        (
            supabase.table(config.SUPABASE_TABLE_BUSINESS_DETAILS)
            .select("id, brand_name")
            .eq("id", company_id)
            .limit(1)
            .execute()
        ).data
    )
    if business:
        return {
            "business_id": str(business["id"]),
            "tenant_id": None,
            "brand_name": str(business.get("brand_name") or "").strip(),
        }

    # 2) tenants.id (JWT tenant_id / frontend often sends this)
    tenant = _first_row(
        (
            supabase.table(config.SUPABASE_TABLE_TENANTS)
            .select("id, name, slug")
            .eq("id", company_id)
            .limit(1)
            .execute()
        ).data
    )
    if tenant:
        brand_name = str(tenant.get("name") or "").strip()
        linked_business = None
        if brand_name:
            linked_business = _first_row(
                (
                    supabase.table(config.SUPABASE_TABLE_BUSINESS_DETAILS)
                    .select("id, brand_name")
                    .eq("brand_name", brand_name)
                    .limit(1)
                    .execute()
                ).data
            )
        return {
            "business_id": (
                str(linked_business["id"]) if linked_business else None
            ),
            "tenant_id": str(tenant["id"]),
            "brand_name": brand_name
            or str((linked_business or {}).get("brand_name") or "").strip(),
        }

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=(
            f"No company found for id '{company_id}'. "
            "Use business company_id or tenant_id from login/register."
        ),
    )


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
        business_id = company.get("business_id")
        tenant_id = company.get("tenant_id")
        supabase = get_supabase()
        table = config.SUPABASE_TABLE_APPOINTMENT

        bookings: list[dict[str, Any]] = []
        id_candidates = [
            cid
            for cid in (business_id, tenant_id, company_id)
            if cid
        ]
        for cid in dict.fromkeys(id_candidates):
            try:
                by_id = (
                    supabase.table(table)
                    .select("*")
                    .eq("company_id", cid)
                    .order("created_at", desc=True)
                    .limit(limit)
                    .execute()
                )
                bookings.extend(_as_dict_rows(by_id.data))
            except Exception as e:
                print(
                    f"[list_bookings_by_company_id] company_id={cid} skipped: {e}"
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
                bookings.extend(_as_dict_rows(by_name.data))
            except Exception as e:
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
                bookings.extend(_as_dict_rows(by_name_alt.data))

        # Dedupe merged rows.
        seen_ids: set[str] = set()
        unique: list[dict[str, Any]] = []
        for row in bookings:
            key = str(row.get("appointment_id") or row.get("id") or id(row))
            if key in seen_ids:
                continue
            seen_ids.add(key)
            unique.append(row)
        bookings = unique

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
            "company_id": business_id or company_id,
            "tenant_id": tenant_id,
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
