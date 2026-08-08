from langgraph.types import Command

from app.config.credentials_config import config
from app.db.connection import get_supabase
from app.agents.aesthetic.state.aesthic_state import AestheticState


async def RescheduleAppointment(state: AestheticState):
    try:
        print("Entering into Rescheduling appointment...")

        company_name = state.get("company_name")
        phone_number = state.get("phone_number")
        treatment = state.get("treatment")
        current_appointment_date = state.get("current_appointment_date")
        current_appointment_time = state.get("current_appointment_time")
        new_appointment_date = state.get("new_appointment_date")
        new_appointment_time = state.get("new_appointment_time")

        required_fields = {
            "company_name": company_name,
            "phone_number": phone_number,
            "current_appointment_date": current_appointment_date,
            "current_appointment_time": current_appointment_time,
            "new_appointment_date": new_appointment_date,
            "new_appointment_time": new_appointment_time,
        }
        missing = [k for k, v in required_fields.items() if not v]

        if missing:
            return Command(
                update={
                    "response": (
                        "I'm missing the following information to reschedule your appointment: "
                        + ", ".join(missing)
                    )
                },
                goto="generate_response",
            )

        assert company_name and phone_number
        assert current_appointment_date and current_appointment_time
        assert new_appointment_date and new_appointment_time

        supabase = get_supabase()
        update_data = {
            "appointment_date": new_appointment_date,
            "appointment_time": new_appointment_time,
            "appointment_status": "rescheduled",
        }
        if treatment:
            update_data["treatment"] = treatment

        result = (
            supabase.table(config.SUPABASE_TABLE_APPOINTMENT)
            .update(update_data)
            .eq("company_name", company_name)
            .eq("phone_number", phone_number)
            .eq("appointment_date", current_appointment_date)
            .eq("appointment_time", current_appointment_time)
            .neq("appointment_status", "cancelled")
            .execute()
        )

        appointments = result.data or []

        if not appointments:
            return Command(
                update={
                    "appointment": None,
                    "response": "I couldn't find your appointment to reschedule.",
                },
                goto="generate_response",
            )

        return Command(
            update={
                "appointment": appointments[0],
                "appointment_status": "rescheduled",
                "response": (
                    "Your appointment has been successfully rescheduled."
                ),
            },
            goto="generate_response",
        )

    except Exception as e:
        print(f"Reschedule appointment error: {e}")

        return Command(
            update={
                "appointment": None,
                "error": str(e),
                "response": (
                    "Sorry, I couldn't reschedule your appointment right now."
                ),
            },
            goto="generate_response",
        )
