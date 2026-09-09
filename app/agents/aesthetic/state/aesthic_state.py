from enum import Enum
from typing import Literal, Required, TypedDict
from pydantic import BaseModel, Field

class SenderType(str, Enum):
    USER = "USER"
    AI = "AI"
    HUMAN = "HUMAN"
    SYSTEM = "SYSTEM"


class AccountType(str, Enum):
    USER = "user"
    BUSINESS = "business"


class AestheticRequest(BaseModel):
    message: str
    phone_number: str | None = None
    thread_id: str | None = None
    
class AppointmentDetails(BaseModel):
    patient_name: str | None = Field(
        default=None,
        description="Patient's full name if mentioned.",
    )

    phone_number: str | None = Field(
        default=None,
        description="Patient's phone number if mentioned.",
    )

    treatment: str | None = Field(
        default=None,
        description="Treatment name if mentioned, e.g. PRP, Botox, HydraFacial.",
    )

    current_appointment_date: str | None = Field(
        default=None,
        description=(
            "Existing appointment date as YYYY-MM-DD. "
            "Accept inputs like 9/9/2026 or 09-09-2026."
        ),
    )

    current_appointment_time: str | None = Field(
        default=None,
        description=(
            "Existing appointment time as HH:MM 24-hour. "
            "Accept inputs like 7pm or 7:00pm."
        ),
    )

    new_appointment_date: str | None = Field(
        default=None,
        description=(
            "New booking date as YYYY-MM-DD. "
            "Accept inputs like 9/9/2026, 9-9-2026, 2026-09-09."
        ),
    )

    new_appointment_time: str | None = Field(
        default=None,
        description=(
            "New booking time as HH:MM 24-hour. "
            "Accept inputs like 7pm, 7:00pm, 19:00."
        ),
    )


class Intent(str, Enum):
    BOOKING = "booking"
    CONSULTATION = "consultation"
    APPOINTMENT = "request_appointment"
    REMINDER = "reminder"
    RESCHEDULE = "reschedule"
    CANCELLATION = "cancellation"
    PRICING = "pricing"
    TREATMENT = "treatment"
    INFO = "info"
    FAQ = "faq"
    REVIEW = "review"
    COMPLAINT = "complaint"
    SUGGESTION = "suggestion"
    RECOMMENDATION = "recommendation"
    OBJECTION = "objection"
    OTHER = "other"


class MessageType(str, Enum):
    AUDIO = "audio"
    TEXT = "text"
    VIDEO = "video"
    IMAGE = "image"
    DOCUMENT = "document"
    OTHER = "other"


class IntentClassification(BaseModel):
    intent: Intent = Field(
        description="The user's primary intent."
    )

    confidence: float = Field(
        ge=0,
        le=1,
        description="Confidence score between 0 and 1.",
    )


class ConversationPlan(BaseModel):
    """LLM plan for how to interpret the latest user message and what to do next."""

    understanding: str = Field(
        description=(
            "One short sentence: what the user means in context of this chat."
        ),
    )
    intent: Intent = Field(description="Primary intent for routing.")
    confidence: float = Field(ge=0, le=1, description="Confidence 0-1.")
    is_continuing_booking: bool = Field(
        default=False,
        description=(
            "True if the user is continuing an in-progress booking "
            "(providing name, treatment, date, or time)."
        ),
    )
    reset_open_booking: bool = Field(
        default=False,
        description=(
            "True if this is a NEW booking request that must NOT reuse "
            "previous open date/time (e.g. another person, another slot, "
            "or booking again after one was just completed)."
        ),
    )
    clear_patient_name: bool = Field(
        default=False,
        description="True if patient name should be cleared (e.g. booking for someone else).",
    )
    clear_treatment: bool = Field(
        default=False,
        description="True if treatment should be cleared for a fresh booking.",
    )
    next_step: Literal["extract", "clarify", "direct_reply"] = Field(
        description=(
            "extract = pull booking fields then continue flow; "
            "clarify = ask a natural follow-up; "
            "direct_reply = answer without booking extraction."
        ),
    )
    reply_hint: str | None = Field(
        default=None,
        description=(
            "Guidance for the reply writer: what to say or ask, in plain English. "
            "Not shown to the user verbatim."
        ),
    )


class AppointmentState(TypedDict):
    appointment_id: str
    company_name: str
    patient_name: str
    phone_number: str
    treatment: str
    appointment_date: str
    appointment_time: str
    appointment_status: str

class TakeoverState(TypedDict):
    admin_takeover: bool
    human_takeover: bool
    agent_paused: bool
    conversation_mode: str


class AestheticState(TypedDict, total=False):
    message: Required[str]
    classification: IntentClassification
    conversation_plan: ConversationPlan
    patient_name: str | None
    phone_number: str | None
    company_name: str | None
    treatment: str | None
    current_appointment_date: str | None
    current_appointment_time: str | None
    new_appointment_date: str | None
    new_appointment_time: str | None
    preferred_appointment_time: str | None
    awaiting_booking_confirm: bool
    appointment: dict | None
    appointment_status: str | None
    retrieved_documents: list
    response: str
    reply_hint: str | None
    final_reply: str | None
    thread_id: str | None
    error: str | None
    takeover_state: TakeoverState
    # Memory (not always present on every turn)
    conversation_history: list
    last_appointment: dict | None