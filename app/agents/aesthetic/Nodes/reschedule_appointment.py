from langgraph.types import Command
from app.agents.aesthetic.Nodes.schedule_appointment import _company_name
from app.config.credentials_config import config
from app.db.connection import get_supabase
from app.agents.aesthetic.state.aesthic_state import AestheticState


async def RescheduleAppointment(state: AestheticState):
    try:
        print("Entering into Rescheduling appointment...")
        company_name = _company_name(state)
        phone_number = state.get("phone_number")
        patient_name = state.get("patient_name")
        treatment = state.get("treatment")
        current_appointment_date = state.get("current_appointment_date")
        current_appointment_time = state.get("current_appointment_time")
        new_appointment_date = state.get("new_appointment_date")
        new_appointment_time = state.get("new_appointment_time")

        required_fields = {
            "phone number": phone_number,
            "current appointment date": current_appointment_date,
            "current appointment time": current_appointment_time,
            "new appointment date": new_appointment_date,
            "new appointment time": new_appointment_time,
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

        assert phone_number
        assert current_appointment_date and current_appointment_time
        assert new_appointment_date and new_appointment_time

        supabase = get_supabase()
        update_data = {
            "appointment_date": new_appointment_date,
            "appointment_time": new_appointment_time,
            "status": "rescheduled",
            "customer_phone": str(phone_number).strip(),
        }
        if treatment:
            update_data["service"] = treatment

        query = (
            supabase.table(config.SUPABASE_TABLE_APPOINTMENT)
            .update(update_data)
            .eq("companyname", company_name)
            .eq("appointment_date", current_appointment_date)
            .eq("appointment_time", current_appointment_time)
            .neq("status", "cancelled")
        )
        if patient_name:
            query = query.eq("customer_name", patient_name)

        result = query.execute()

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
