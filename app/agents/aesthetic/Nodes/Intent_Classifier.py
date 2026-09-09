from typing import cast

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command

from app.agents.aesthetic.state.aesthic_state import (
    AestheticState,
    Intent,
    IntentClassification,
)
from app.agents.aesthetic.utils.appointment_parse import (
    booking_in_progress,
    has_date_or_time,
    looks_like_slot_message,
)
from app.agents.aesthetic.utils.state_coerce import (
    classification_intent,
    coerce_classification,
)

INTENT_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You classify intent for an aesthetic clinic WhatsApp assistant.

Active booking context (already known this chat):
{booking_context}

Classify the user's latest message.

Intents:
- booking: wants a NEW appointment, OR is answering booking questions
  (name, treatment, date, time) while a booking is already in progress
- consultation: wants a consultation
- request_appointment: asking about an EXISTING appointment
- reschedule: change an existing appointment
- cancellation: cancel an existing appointment
- pricing / treatment / info / faq / review / complaint / suggestion / other

Important:
- Short replies like "PRP", "9/9/2026", "7pm", "Sayyam", or
  "PRP, 9/9/2026, 7:00pm" during an active booking are intent=booking
  with high confidence (>= 0.9).
- Prefer booking over other when the user is clearly filling appointment slots.

Return structured intent + confidence only.
""",
        ),
        ("human", "{message}"),
    ]
)

_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
INTENT_CLASSIFIER = INTENT_PROMPT | _llm.with_structured_output(IntentClassification)

CONFIDENCE_THRESHOLD = 0.55
_BOOKING_FLOW = {
    Intent.BOOKING,
    Intent.CONSULTATION,
    Intent.RESCHEDULE,
    Intent.CANCELLATION,
}


def _booking_context(state: AestheticState) -> str:
    parts: list[str] = []
    for label, key in (
        ("patient_name", "patient_name"),
        ("treatment", "treatment"),
        ("date", "new_appointment_date"),
        ("time", "new_appointment_time"),
        ("phone", "phone_number"),
    ):
        value = state.get(key)
        if value:
            parts.append(f"{label}={value}")
    prev_intent = classification_intent(state.get("classification"))
    if prev_intent is not None:
        parts.append(f"previous_intent={prev_intent.value}")
    return ", ".join(parts) if parts else "none"


def _force_booking_followup(state: AestheticState, message: str) -> bool:
    if has_date_or_time(message):
        return True
    if booking_in_progress(state) and looks_like_slot_message(message):
        return True
    prev_intent = classification_intent(state.get("classification"))
    if prev_intent in _BOOKING_FLOW and looks_like_slot_message(message):
        return True
    return False


async def IntentClassifier(state: AestheticState) -> Command:
    message = state["message"]
    print(f"Entering into Intent Classifier: {message}")

    if _force_booking_followup(state, message):
        prev_intent = classification_intent(state.get("classification"))
        if prev_intent is not None and prev_intent in _BOOKING_FLOW:
            intent = prev_intent
        else:
            intent = Intent.BOOKING
        classification = IntentClassification(intent=intent, confidence=0.95)
        print(f"[IntentClassifier] Forced follow-up intent={intent.value}")
        return Command(
            update={"classification": classification},
            goto="appointment_details_extractor",
        )

    classification = cast(
        IntentClassification,
        await INTENT_CLASSIFIER.ainvoke(
            {
                "message": message,
                "booking_context": _booking_context(state),
            }
        ),
    )
    classification = coerce_classification(classification) or classification

    if (
        classification.intent == Intent.OTHER
        and booking_in_progress(state)
        and looks_like_slot_message(message)
    ):
        classification = IntentClassification(intent=Intent.BOOKING, confidence=0.9)

    if classification.confidence < CONFIDENCE_THRESHOLD:
        if looks_like_slot_message(message):
            classification = IntentClassification(
                intent=Intent.BOOKING,
                confidence=0.85,
            )
        else:
            return Command(
                update={
                    "classification": classification,
                    "response": (
                        "I'm not completely sure I understood your request. "
                        "Could you please rephrase it?"
                    ),
                },
                goto="generate_response",
            )

    return Command(
        update={"classification": classification},
        goto="appointment_details_extractor",
    )
