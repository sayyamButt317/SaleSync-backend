from langgraph.types import Command
from app.agents.aesthetic.Nodes.schedule_appointment import _company_name
from app.agents.aesthetic.state.aesthic_state import AestheticState
from app.config.credentials_config import config
from app.db.connection import get_supabase


async def CheckAppointment(state: AestheticState):
    appointment_date = state.get("new_appointment_date")
    appointment_time = state.get("new_appointment_time")
    print("Entering into Checking appointment...: ", appointment_date, appointment_time)
    if not appointment_date or not appointment_time:
        return Command(
            update={
                "response": "",
                "reply_hint": (
                    "Ask naturally for the preferred appointment date and time."
                ),
            },
            goto="generate_response",
        )

    try:
        company_name = _company_name(state)
        supabase = get_supabase()
        result = (
            supabase.table(config.SUPABASE_TABLE_APPOINTMENT)
            .select("*")
            .eq("companyname", company_name)
            .eq("appointment_date", appointment_date)
            .eq("appointment_time", appointment_time)
            .neq("status", "cancelled")
            .execute()
        )
        appointments = result.data or []
        if appointments:
            taken_time = appointment_time
            return Command(
                update={
                    "company_name": company_name,
                    "appointment": appointments[0],
                    "appointment_status": "slot_unavailable",
                    # Keep preferred time-of-day for the next attempt.
                    "preferred_appointment_time": taken_time,
                    # Force a new slot choice; keep name + treatment.
                    "new_appointment_date": "",
                    "new_appointment_time": "",
                    "response": (
                        f"Slot {appointment_date} at {appointment_time} "
                        "is already booked."
                    ),
                    "reply_hint": (
                        "Apologize briefly — that date/time is taken. "
                        "Invite them to share another day or time. "
                        "Do NOT change or re-ask the treatment they already chose "
                        f"({state.get('treatment') or 'their treatment'})."
                    ),
                },
                goto="generate_response",
            )

        return Command(
            update={
                "company_name": company_name,
                "appointment": None,
            },
            goto="schedule_appointment",
        )

    except Exception as e:
        print(f"Error checking appointment: {e}")
        return Command(
            update={
                "error": str(e),
                "response": "",
                "reply_hint": (
                    "Apologize — you couldn't check availability right now. "
                    "Ask them to try again shortly."
                ),
            },
            goto="generate_response",
        )
