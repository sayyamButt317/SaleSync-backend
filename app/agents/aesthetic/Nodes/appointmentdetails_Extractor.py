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
)

PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You extract appointment fields from a WhatsApp message for an aesthetic clinic.

Current intent: {intent}
Already known (do not clear these unless the user replaces them):
{known_fields}

Extract ONLY values clearly present in the latest message.
Never invent missing values — use null.

Date/time examples you MUST handle:
- 9/9/2026, 09-09-2026, 2026-09-09 → date YYYY-MM-DD
- 7pm, 7:00pm, 7:00 pm, 19:00 → time HH:MM 24-hour
- Combined: "PRP, 9/9/2026, 7:00pm"
- Multiline: "Sayyam\\nPRP\\n9/9/2026\\n7:00 pm"

BOOKING / CONSULTATION → fill:
  patient_name, phone_number, treatment, new_appointment_date, new_appointment_time

CANCELLATION / REQUEST_APPOINTMENT → fill:
  current_appointment_date, current_appointment_time

RESCHEDULE → fill:
  current_appointment_date, current_appointment_time,
  new_appointment_date, new_appointment_time

Treatment examples: PRP, Botox, HydraFacial, laser, filler.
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

    # If LLM put booking date/time into current_* by mistake, recover it.
    if booking_like and not new_date and cur_date and not state.get(
        "current_appointment_date"
    ):
        new_date, cur_date = cur_date, None
    if booking_like and not new_time and cur_time and not state.get(
        "current_appointment_time"
    ):
        new_time, cur_time = cur_time, None

    return {
        "patient_name": _prefer(
            details.patient_name, parsed_name, state.get("patient_name")
        ),
        "phone_number": _prefer(details.phone_number, state.get("phone_number")),
        "treatment": _prefer(
            details.treatment, parsed_treatment, state.get("treatment")
        ),
        "current_appointment_date": _prefer(
            cur_date, state.get("current_appointment_date")
        ),
        "current_appointment_time": _prefer(
            cur_time, state.get("current_appointment_time")
        ),
        "new_appointment_date": _prefer(new_date, state.get("new_appointment_date")),
        "new_appointment_time": _prefer(new_time, state.get("new_appointment_time")),
    }


async def AppointmentDetailsExtractor(state: AestheticState) -> Command:
    message = state["message"]
    classification = coerce_classification(state.get("classification"))
    if classification is None:
        return Command(
            update={
                "response": (
                    "I couldn't determine your request yet. Please try again."
                ),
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
