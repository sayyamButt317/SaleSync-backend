"""Send / draft an appointment reminder for the current WhatsApp customer."""

from __future__ import annotations

from typing import Any

from langgraph.types import Command

from app.agents.aesthetic.Nodes.schedule_appointment import _company_name
from app.agents.aesthetic.state.aesthic_state import AestheticState
from app.config.credentials_config import config
from app.db.connection import get_supabase


def _as_dict_rows(data: list[Any] | None) -> list[dict[str, Any]]:
    return [row for row in (data or []) if isinstance(row, dict)]


def _format_slot(date_value: Any, time_value: Any) -> str:
    date_text = str(date_value or "").strip()
    time_text = str(time_value or "").strip()
    # Prefer date-only if ISO datetime leaked into appointment_date.
    if "T" in date_text:
        date_text = date_text.split("T", 1)[0]
    if len(time_text) >= 5 and time_text[2] == ":":
        time_text = time_text[:5]
    if date_text and time_text:
        return f"{date_text} at {time_text}"
    return date_text or time_text or "your upcoming visit"


async def _find_upcoming_appointment(state: AestheticState) -> dict[str, Any] | None:
    """Resolve the appointment to remind about (state first, then DB)."""
    for key in ("appointment", "last_appointment"):
        value = state.get(key)
        if isinstance(value, dict) and value:
            status = str(value.get("status") or value.get("appointment_status") or "")
            if status.lower() != "cancelled":
                return value

    phone = str(state.get("phone_number") or state.get("thread_id") or "").strip()
    company_name = _company_name(state)
    if not phone:
        return None

    supabase = get_supabase()
    table = config.SUPABASE_TABLE_APPOINTMENT

    # Prefer exact phone match.
    by_phone = (
        supabase.table(table)
        .select("*")
        .eq("customer_phone", phone)
        .neq("status", "cancelled")
        .order("created_at", desc=True)
        .limit(5)
        .execute()
    )
    rows = _as_dict_rows(by_phone.data)
    if rows:
        return rows[0]

    # Fallback: latest active booking for this clinic (legacy rows without phone).
    by_company = (
        supabase.table(table)
        .select("*")
        .eq("companyname", company_name)
        .neq("status", "cancelled")
        .order("created_at", desc=True)
        .limit(10)
        .execute()
    )
    for row in _as_dict_rows(by_company.data):
        customer_phone = str(row.get("customer_phone") or "").strip()
        if customer_phone and customer_phone != phone:
            continue
        # If phone not stored, match by patient name when available.
        patient = str(state.get("patient_name") or "").strip().lower()
        customer = str(row.get("customer_name") or "").strip().lower()
        if patient and customer and patient != customer:
            continue
        return row

    # Last resort from open/current slot fields in STM.
    date_value = state.get("current_appointment_date") or state.get(
        "new_appointment_date"
    )
    time_value = state.get("current_appointment_time") or state.get(
        "new_appointment_time"
    )
    if date_value and time_value:
        return {
            "customer_name": state.get("patient_name"),
            "service": state.get("treatment"),
            "appointment_date": date_value,
            "appointment_time": time_value,
            "status": state.get("appointment_status") or "scheduled",
        }
    return None


async def AppointmentReminder(state: AestheticState) -> Command:
    """Build a human reminder for the customer's upcoming appointment."""
    print("Entering into Appointment Reminder...")
    try:
        appointment = await _find_upcoming_appointment(state)
        if not appointment:
            return Command(
                update={
                    "appointment": None,
                    "response": "",
                    "reply_hint": (
                        "We could not find an upcoming appointment for this "
                        "customer. Warmly say you don't see a booking on file "
                        "and offer to help them schedule one."
                    ),
                },
                goto="generate_response",
            )

        patient = (
            appointment.get("customer_name")
            or state.get("patient_name")
            or "there"
        )
        treatment = appointment.get("service") or state.get("treatment") or "appointment"
        slot = _format_slot(
            appointment.get("appointment_date"),
            appointment.get("appointment_time"),
        )
        company = _company_name(state)

        facts = (
            f"Reminder: {patient}'s {treatment} at {company} is scheduled "
            f"for {slot}."
        )
        return Command(
            update={
                "appointment": appointment,
                "appointment_status": str(
                    appointment.get("status") or "scheduled"
                ),
                "current_appointment_date": appointment.get("appointment_date"),
                "current_appointment_time": appointment.get("appointment_time"),
                "patient_name": patient if patient != "there" else state.get(
                    "patient_name"
                ),
                "treatment": treatment,
                "response": facts,
                "reply_hint": (
                    "Send a friendly appointment reminder with the treatment, "
                    f"date/time ({slot}), and clinic name. Keep it short. "
                    "Offer to reschedule if they need to."
                ),
            },
            goto="generate_response",
        )
    except Exception as exc:
        print(f"[AppointmentReminder] Error: {exc}")
        return Command(
            update={
                "error": str(exc),
                "response": "",
                "reply_hint": (
                    "Apologize that you couldn't load their appointment "
                    "reminder right now and ask them to try again shortly."
                ),
            },
            goto="generate_response",
        )
