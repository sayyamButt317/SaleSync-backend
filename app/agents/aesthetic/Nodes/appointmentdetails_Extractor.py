from typing import cast

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command

from app.agents.aesthetic.state.aesthic_state import (
    AestheticState,
    AppointmentDetails,
)
from app.agents.aesthetic.utils.appointment_parse import (
    extract_date_time_from_text,
    extract_patient_name,
    extract_treatment,
    normalize_date,
    normalize_time,
)
from app.agents.aesthetic.utils.state_coerce import (
    classification_intent,
    coerce_classification,
    coerce_plan,
)

PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You extract appointment fields from a WhatsApp message for an aesthetic clinic.

Current intent: {intent}
Planner understanding: {understanding}
Reset open booking slots this turn: {reset_open_booking}
Already known:
{known_fields}

Extract ONLY values clearly present in the latest message.
Never invent missing values — use null.
If reset_open_booking is true, do NOT copy previous open date/time/name/treatment
unless the user explicitly gives new values in this message.

Date/time examples:
- 9/9/2026, 09-09-2026, 2026-09-09 → YYYY-MM-DD
- 7pm, 7:00pm, 19:00 → HH:MM 24-hour

BOOKING / CONSULTATION → patient_name, phone_number, treatment,
  new_appointment_date, new_appointment_time
CANCELLATION / REQUEST_APPOINTMENT → current_appointment_date/time
RESCHEDULE → current_* and new_*
""",
        ),
        ("human", "{message}"),
    ]
)

extractor = PROMPT | ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0,
).with_structured_output(AppointmentDetails)


def _known_fields(state: AestheticState) -> str:
    parts: list[str] = []
    for key in (
        "patient_name",
        "phone_number",
        "treatment",
        "new_appointment_date",
        "new_appointment_time",
        "current_appointment_date",
        "current_appointment_time",
    ):
        value = state.get(key)
        if value:
            parts.append(f"{key}={value}")
    return ", ".join(parts) if parts else "none"


def _prefer(*values: str | None) -> str | None:
    for value in values:
        if value and str(value).strip():
            return str(value).strip()
    return None


def _merge_details(
    state: AestheticState,
    details: AppointmentDetails,
    message: str,
) -> dict[str, str | None]:
    parsed_date, parsed_time = extract_date_time_from_text(message)
    parsed_treatment = extract_treatment(message)
    parsed_name = extract_patient_name(message)

    new_date = normalize_date(details.new_appointment_date) or parsed_date
    new_time = normalize_time(details.new_appointment_time) or parsed_time
    cur_date = normalize_date(details.current_appointment_date)
    cur_time = normalize_time(details.current_appointment_time)

    intent = classification_intent(state.get("classification"))
    booking_like = bool(intent and intent.value in {"booking", "consultation"})
    plan = coerce_plan(state.get("conversation_plan"))
    reset = bool(plan and plan.reset_open_booking)

    if booking_like and not new_date and cur_date and not state.get(
        "current_appointment_date"
    ):
        new_date, cur_date = cur_date, None
    if booking_like and not new_time and cur_time and not state.get(
        "current_appointment_time"
    ):
        new_time, cur_time = cur_time, None

    prior_date = None if reset else state.get("new_appointment_date")
    prior_time = None if reset else state.get("new_appointment_time")
    prior_name = None if reset else state.get("patient_name")
    prior_treatment = None if reset else state.get("treatment")

    merged_date = _prefer(new_date, prior_date)
    merged_time = _prefer(new_time, prior_time)
    merged_name = _prefer(details.patient_name, parsed_name, prior_name)
    merged_treatment = _prefer(details.treatment, parsed_treatment, prior_treatment)

    if reset and not new_date:
        merged_date = ""
    if reset and not new_time:
        merged_time = ""
    if reset and not merged_name:
        merged_name = ""
    if reset and not merged_treatment:
        merged_treatment = ""

    return {
        "patient_name": merged_name,
        "phone_number": _prefer(details.phone_number, state.get("phone_number")),
        "treatment": merged_treatment,
        "current_appointment_date": _prefer(
            cur_date, state.get("current_appointment_date")
        ),
        "current_appointment_time": _prefer(
            cur_time, state.get("current_appointment_time")
        ),
        "new_appointment_date": merged_date,
        "new_appointment_time": merged_time,
    }


async def AppointmentDetailsExtractor(state: AestheticState) -> Command:
    message = state["message"]
    classification = coerce_classification(state.get("classification"))
    plan = coerce_plan(state.get("conversation_plan"))
    if classification is None:
        return Command(
            update={
                "reply_hint": (
                    "Apologize briefly and ask how you can help with their appointment."
                ),
                "response": "",
            },
            goto="generate_response",
        )

    print(f"Entering into Appointment Details Extractor...: {message}")
    details = cast(
        AppointmentDetails,
        await extractor.ainvoke(
            {
                "message": message,
                "intent": classification.intent.value,
                "understanding": (plan.understanding if plan else "n/a"),
                "reset_open_booking": (
                    "true" if plan and plan.reset_open_booking else "false"
                ),
                "known_fields": _known_fields(state),
            }
        ),
    )

    update = _merge_details(state, details, message)
    print(f"[AppointmentDetailsExtractor] extracted={update}")

    return Command(
        update=update,
        goto="collect_appointment_details",
    )
