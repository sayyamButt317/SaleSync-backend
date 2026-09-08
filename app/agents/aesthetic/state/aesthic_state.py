from enum import Enum
from typing import Required, TypedDict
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
    RESCHEDULE = "reschedule"
    CANCELLATION = "cancellation"
    PRICING = "pricing"
    TREATMENT = "treatment"
    INFO = "info"
    FAQ = "faq"
    REVIEW = "review"
    COMPLAINT = "complaint"
    SUGGESTION = "suggestion"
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
    patient_name: str | None
    phone_number: str | None
    company_name: str | None
    treatment: str | None
    current_appointment_date: str | None
    current_appointment_time: str | None
    new_appointment_date: str | None
    new_appointment_time: str | None
    appointment: dict | None
    appointment_status: str | None
    retrieved_documents: list
    response: str
    final_reply: str | None
    thread_id: str | None
    error: str | None
    takeover_state: TakeoverState
    # Memory (not always present on every turn)
    conversation_history: list
    last_appointment: dict | None