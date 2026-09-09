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
                    "response": "",
                    "reply_hint": (
                        "Naturally ask only for these missing details: "
                        + ", ".join(missing)
                        + ". Keep it warm and short."
                    ),
                },
                goto="generate_response",
            )

        assert patient_name and phone_number
        assert treatment and appointment_date and appointment_time

        supabase = get_supabase()
        appointment = {
            "companyname": company_name,
            "customer_name": patient_name,
            "customer_phone": str(phone_number).strip(),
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
                # Keep last booked slot for cancel/reschedule; clear open
                # booking fields so the next booking cannot reuse this slot.
                "current_appointment_date": appointment_date,
                "current_appointment_time": appointment_time,
                "new_appointment_date": "",
                "new_appointment_time": "",
                "response": (
                    f"Confirmed: {treatment} for {patient_name} on "
                    f"{appointment_date} at {appointment_time}."
                ),
                "reply_hint": (
                    "Warmly confirm the booking with treatment, date, and time. "
                    "Offer to help if they need anything else."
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
                "response": "",
                "reply_hint": (
                    "Apologize that scheduling failed and invite them to try again."
                ),
            },
            goto="generate_response",
        )
