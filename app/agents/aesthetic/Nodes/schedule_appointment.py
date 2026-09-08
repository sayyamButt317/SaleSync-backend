from langgraph.types import Command

from app.agents.aesthetic.state.aesthic_state import AestheticState
from app.config.credentials_config import config
from app.db.connection import get_supabase


def _company_name(state: AestheticState) -> str:
    return (state.get("company_name") or config.DEFAULT_COMPANY_NAME).strip()


async def ScheduleAppointment(state: AestheticState) -> Command:
    try:
        print("Entering into Scheduling appointment...")
        company_name = _company_name(state)
        patient_name = state.get("patient_name")
        phone_number = state.get("phone_number")
        treatment = state.get("treatment")
        appointment_date = state.get("new_appointment_date")
        appointment_time = state.get("new_appointment_time")

        # company_name is system-owned — never ask the user for it.
        required_fields = {
            "patient name": patient_name,
            "phone number": phone_number,
            "treatment": treatment,
            "appointment date": appointment_date,
            "appointment time": appointment_time,
        }
        missing = [k for k, v in required_fields.items() if not v]

        if missing:
            return Command(
                update={
                    "response": (
                        "I'm missing the following information to schedule your appointment: "
                        + ", ".join(missing)
                    )
                },
                goto="generate_response",
            )

        assert patient_name and phone_number
        assert treatment and appointment_date and appointment_time

        supabase = get_supabase()

        # Match existing Supabase appointment schema.
        appointment = {
            "companyname": company_name,
            "customer_name": patient_name,
            "service": treatment,
            "appointment_date": appointment_date,
            "appointment_time": appointment_time,
            "status": "scheduled",
        }

        result = (
            supabase.table(config.SUPABASE_TABLE_APPOINTMENT)
            .insert(appointment)
            .execute()
        )

        appointment_data = result.data[0] if result.data else None

        return Command(
            update={
                "company_name": company_name,
                "appointment": appointment_data,
                "appointment_status": "scheduled",
                "response": (
                    f"Your {treatment} appointment has been "
                    f"scheduled for {appointment_date} at "
                    f"{appointment_time}."
                ),
            },
            goto="generate_response",
        )

    except Exception as e:
        print(f"Schedule appointment error: {e}")

        return Command(
            update={
                "appointment": None,
                "appointment_status": "failed",
                "error": str(e),
                "response": (
                    "Sorry, I couldn't schedule your appointment at the moment. "
                    "Please try again later."
                ),
            },
            goto="generate_response",
        )
