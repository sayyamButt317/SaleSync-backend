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
                "response": (
                    "I just need your appointment date and appointment time "
                    "to continue."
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
            return Command(
                update={
                    "company_name": company_name,
                    "appointment": appointments[0],
                    "response": (
                        "Sorry, that appointment slot is already booked. "
                        "Please choose another date or time."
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
                "response": (
                    "Sorry, I couldn't check appointment availability right now."
                ),
            },
            goto="generate_response",
        )
