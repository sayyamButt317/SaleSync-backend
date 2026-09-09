from typing_extensions import Final, Literal
from langgraph.types import Command

from app.agents.aesthetic.state.aesthic_state import AestheticState, Intent
from app.agents.aesthetic.utils.appointment_parse import booking_in_progress
from app.agents.aesthetic.utils.state_coerce import coerce_classification

NextNode = Literal[
    "schedule_appointment",
    "check_appointment",
    "reschedule_appointment",
    "search_documentation",
    "cancel_appointment",
    "feedback",
    "generate_response",
]

ROUTES: Final[dict[Intent, NextNode]] = {
    Intent.BOOKING: "check_appointment",
    Intent.CONSULTATION: "check_appointment",
    Intent.APPOINTMENT: "check_appointment",
    Intent.RESCHEDULE: "reschedule_appointment",
    Intent.CANCELLATION: "cancel_appointment",
    Intent.PRICING: "search_documentation",
    Intent.INFO: "search_documentation",
    Intent.FAQ: "search_documentation",
    Intent.TREATMENT: "search_documentation",
    Intent.REVIEW: "feedback",
    Intent.COMPLAINT: "feedback",
    Intent.SUGGESTION: "feedback",
    Intent.OTHER: "generate_response",
}


def IntentForCollectingAppointmentDetails(state: AestheticState) -> Intent:
    classification = coerce_classification(state.get("classification"))
    if classification is None:
        return Intent.OTHER

    intent = classification.intent

    # Treatment questions that also include booking slots → booking flow.
    if intent == Intent.TREATMENT and (
        state.get("new_appointment_date") or state.get("new_appointment_time")
    ):
        return Intent.BOOKING

    # Keep collecting if slots are partially filled.
    if intent == Intent.OTHER and booking_in_progress(state):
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
    elif intent == Intent.APPOINTMENT:
        _missing_label(state.get("phone_number"), "phone number", missing)

    print(
        f"[CollectAppointmentDetails] intent={intent.value} "
        f"missing={missing} "
        f"date={state.get('new_appointment_date')} "
        f"time={state.get('new_appointment_time')} "
        f"treatment={state.get('treatment')}"
    )

    if missing:
        return Command(
            update={
                "response": (
                    "I just need your " + ", ".join(missing) + " to continue."
                )
            },
            goto="generate_response",
        )

    return Command(update={}, goto=ROUTES[intent])
