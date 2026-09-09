from typing_extensions import Final, Literal
from langgraph.types import Command
from app.agents.aesthetic.state.aesthic_state import AestheticState, Intent
from app.agents.aesthetic.utils.appointment_parse import booking_in_progress
from app.agents.aesthetic.utils.state_coerce import coerce_classification, coerce_plan

NextNode = Literal[
    "schedule_appointment",
    "check_appointment",
    "reschedule_appointment",
    "search_documentation",
    "cancel_appointment",
    "appointment_reminder",
    "recommend_treatment",
    "objection_handling",
    "feedback",
    "generate_response",
]

ROUTES: Final[dict[Intent, NextNode]] = {
    Intent.BOOKING: "check_appointment",
    Intent.CONSULTATION: "check_appointment",
    Intent.APPOINTMENT: "appointment_reminder",
    Intent.REMINDER: "appointment_reminder",
    Intent.RESCHEDULE: "reschedule_appointment",
    Intent.CANCELLATION: "cancel_appointment",
    Intent.PRICING: "search_documentation",
    Intent.INFO: "search_documentation",
    Intent.FAQ: "search_documentation",
    Intent.TREATMENT: "search_documentation",
    Intent.RECOMMENDATION: "recommend_treatment",
    Intent.OBJECTION: "objection_handling",
    Intent.REVIEW: "feedback",
    Intent.COMPLAINT: "feedback",
    Intent.SUGGESTION: "recommend_treatment",
    Intent.OTHER: "generate_response",
}


def IntentForCollectingAppointmentDetails(state: AestheticState) -> Intent:
    classification = coerce_classification(state.get("classification"))
    if classification is None:
        return Intent.OTHER

    intent = classification.intent
    plan = coerce_plan(state.get("conversation_plan"))

    if intent == Intent.TREATMENT and (
        state.get("new_appointment_date") or state.get("new_appointment_time")
    ):
        return Intent.BOOKING

    if intent == Intent.OTHER and (
        (plan and plan.is_continuing_booking) or booking_in_progress(state)
    ):
        return Intent.BOOKING

    if intent in {Intent.TREATMENT, Intent.PRICING, Intent.INFO} and (
        state.get("awaiting_booking_confirm")
        or (plan and plan.is_continuing_booking)
    ):
        return Intent.BOOKING

    return intent


def _missing_label(value: object | None, label: str, missing: list[str]) -> None:
    if not value:
        missing.append(label)


async def CollectAppointmentDetails(state: AestheticState) -> Command:
    print("Entering into Collecting appointment details...")
    intent = IntentForCollectingAppointmentDetails(state)
    missing: list[str] = []

    if intent in (Intent.BOOKING, Intent.CONSULTATION):
        _missing_label(state.get("patient_name"), "patient name", missing)
        _missing_label(state.get("phone_number"), "phone number", missing)
        _missing_label(state.get("treatment"), "treatment", missing)
        _missing_label(state.get("new_appointment_date"), "appointment date", missing)
        _missing_label(state.get("new_appointment_time"), "appointment time", missing)
    elif intent == Intent.CANCELLATION:
        _missing_label(state.get("phone_number"), "phone number", missing)
        _missing_label(
            state.get("current_appointment_date"), "appointment date", missing
        )
        _missing_label(
            state.get("current_appointment_time"), "appointment time", missing
        )
    elif intent == Intent.RESCHEDULE:
        _missing_label(state.get("phone_number"), "phone number", missing)
        _missing_label(
            state.get("current_appointment_date"),
            "current appointment date",
            missing,
        )
        _missing_label(
            state.get("current_appointment_time"),
            "current appointment time",
            missing,
        )
        _missing_label(
            state.get("new_appointment_date"), "new appointment date", missing
        )
        _missing_label(
            state.get("new_appointment_time"), "new appointment time", missing
        )
    elif intent in (Intent.APPOINTMENT, Intent.REMINDER):
        _missing_label(state.get("phone_number"), "phone number", missing)

    print(
        f"[CollectAppointmentDetails] intent={intent.value} "
        f"missing={missing} "
        f"date={state.get('new_appointment_date')} "
        f"time={state.get('new_appointment_time')} "
        f"treatment={state.get('treatment')}"
    )

    if missing:
        plan = coerce_plan(state.get("conversation_plan"))
        understanding = plan.understanding if plan else ""
        return Command(
            update={
                "response": "",
                "reply_hint": (
                    f"User context: {understanding}. "
                    f"Naturally ask only for these missing details: "
                    f"{', '.join(missing)}. "
                    "Keep it short, warm, and WhatsApp-friendly — "
                    "do not sound like a form."
                ),
            },
            goto="generate_response",
        )

    if intent == Intent.OTHER:
        return Command(
            update={
                "response": "",
                "reply_hint": "Help the user warmly based on their last message.",
            },
            goto="generate_response",
        )

    return Command(update={}, goto=ROUTES[intent])
