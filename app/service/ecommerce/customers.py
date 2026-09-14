"""Instagram e-commerce customers (Supabase)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.connection import get_supabase

TABLE = "ig_customers"


def _rows(data: list[Any] | None) -> list[dict[str, Any]]:
    return [r for r in (data or []) if isinstance(r, dict)]


def _first(data: list[Any] | None) -> dict[str, Any] | None:
    rows = _rows(data)
    return rows[0] if rows else None


async def get_customer(
    *,
    company_id: str,
    instagram_user_id: str,
) -> dict[str, Any] | None:
    company_id = (company_id or "").strip()
    ig_id = (instagram_user_id or "").strip()
    if not company_id or not ig_id:
        return None
    result = (
        get_supabase()
        .table(TABLE)
        .select("*")
        .eq("company_id", company_id)
        .eq("instagram_user_id", ig_id)
        .limit(1)
        .execute()
    )
    return _first(result.data)


async def create_customer(
    *,
    company_id: str,
    instagram_user_id: str,
    username: str | None = None,
    name: str | None = None,
) -> dict[str, Any]:
    existing = await get_customer(
        company_id=company_id, instagram_user_id=instagram_user_id
    )
    if existing:
        return existing

    payload = {
        "company_id": company_id,
        "instagram_user_id": instagram_user_id,
        "username": username,
        "name": name,
        "lead_status": "new_lead",
        "last_conversation_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    result = get_supabase().table(TABLE).insert(payload).execute()
    rows = _rows(result.data)
    return rows[0] if rows else payload


async def update_customer(
    customer_id: str,
    **fields: Any,
) -> dict[str, Any] | None:
    customer_id = (customer_id or "").strip()
    if not customer_id:
        return None
    updates = {k: v for k, v in fields.items() if v is not None}
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = (
        get_supabase()
        .table(TABLE)
        .update(updates)
        .eq("id", customer_id)
        .execute()
    )
    return _first(result.data)
