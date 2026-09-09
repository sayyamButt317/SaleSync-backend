from __future__ import annotations
from typing import Any

from app.config.credentials_config import config
from app.db.connection import get_supabase

MESSAGES_TABLE = "aesthetic_messages"
DEFAULT_HISTORY_LIMIT = 20


def _first_row(data: list[Any] | None) -> dict[str, Any] | None:
    if not data:
        return None
    row = data[0]
    return row if isinstance(row, dict) else None


async def get_conversation_history(
    thread_id: str,
    *,
    limit: int = DEFAULT_HISTORY_LIMIT,
) -> list[dict[str, Any]]:
    """Load recent chat turns for this WhatsApp thread from Supabase."""
    if not thread_id:
        return []

    supabase = get_supabase()
    result = (
        supabase.table(MESSAGES_TABLE)
        .select("thread_id, username, sender, message, timestamp, conversation_mode")
        .eq("thread_id", thread_id)
        .order("timestamp", desc=True)
        .limit(limit)
        .execute()
    )
    rows = list(result.data or [])
    rows.reverse()  # chronological
    return [row for row in rows if isinstance(row, dict)]


async def get_latest_appointment_for_phone(
    phone_number: str,
    *,
    company_name: str | None = None,
) -> dict[str, Any] | None:
    """Fetch the most recent non-cancelled appointment for this customer phone.

    Note: the current appointment table stores customer_name/service/dates,
    not phone_number. We match by companyname when provided and prefer the
    newest row by created_at.
    """
    if not phone_number:
        return None

    supabase = get_supabase()
    query = (
        supabase.table(config.SUPABASE_TABLE_APPOINTMENT)
        .select("*")
        .neq("status", "cancelled")
        .order("created_at", desc=True)
        .limit(10)
    )
    brand = (company_name or config.DEFAULT_COMPANY_NAME or "").strip()
    if brand:
        query = query.eq("companyname", brand)

    result = query.execute()
    rows = [row for row in (result.data or []) if isinstance(row, dict)]
    return rows[0] if rows else None


async def load_long_term_context(
    *,
    thread_id: str | None,
    phone_number: str | None = None,
    company_name: str | None = None,
) -> dict[str, Any]:
    """Build state fields hydrated from durable storage.

    Returns only keys that should seed AestheticState when missing from
    the inbound turn (does not overwrite an explicit user message).
    """
    context: dict[str, Any] = {}
    tid = (thread_id or phone_number or "").strip()
    phone = (phone_number or thread_id or "").strip()

    if tid:
        history = await get_conversation_history(tid)
        if history:
            context["conversation_history"] = history
            # Recover patient name from prior USER username if present.
            for turn in reversed(history):
                if turn.get("sender") == "USER" and turn.get("username"):
                    name = str(turn["username"]).strip()
                    if name and name.lower() not in {"whatsapp user", "user"}:
                        context.setdefault("patient_name", name)
                        break

    if phone:
        appointment = await get_latest_appointment_for_phone(
            phone, company_name=company_name
        )
        if appointment:
            context["last_appointment"] = appointment
            customer = appointment.get("customer_name")
            if customer:
                context.setdefault("patient_name", str(customer))
            # Do NOT seed treatment from a prior appointment — that caused
            # HydraFacial threads to suddenly flip to Botox on rebook.
            # Surface last booked slot as "current" for cancel/reschedule flows.
            if appointment.get("appointment_date"):
                context.setdefault(
                    "current_appointment_date",
                    str(appointment["appointment_date"]),
                )
            if appointment.get("appointment_time"):
                context.setdefault(
                    "current_appointment_time",
                    str(appointment["appointment_time"]),
                )

    if company_name or config.DEFAULT_COMPANY_NAME:
        context.setdefault(
            "company_name",
            (company_name or config.DEFAULT_COMPANY_NAME).strip(),
        )

    return context


def merge_ltm_into_state(
    payload: dict[str, Any],
    ltm: dict[str, Any],
) -> dict[str, Any]:
    """Fill blank state fields from LTM without clobbering inbound values."""
    merged = dict(payload)
    for key, value in ltm.items():
        if key in {"conversation_history", "last_appointment"}:
            merged[key] = value
            continue
        existing = merged.get(key)
        if existing is None or (isinstance(existing, str) and not existing.strip()):
            merged[key] = value
    return merged
