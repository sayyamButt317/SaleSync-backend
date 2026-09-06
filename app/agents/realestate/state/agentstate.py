from enum import Enum
from typing import NotRequired, TypedDict
from pydantic import BaseModel, Field



class Language(str, Enum):
    EN = "en"
    AR = "ar"


class InvestorType(str, Enum):
    INVESTOR = "investor"
    END_USER = "end_user"


class Financing(str, Enum):
    CASH = "cash"
    MORTGAGE = "mortgage"


class LeadTier(str, Enum):
    HOT = "HOT"
    WARM = "WARM"
    COLD = "COLD"


REQUIRED_SLOTS: tuple[str, ...] = (
    "budget",
    "investor_type",
    "bedrooms",
    "area",
    "move_timeline",
    "financing",
)


class SlotExtraction(BaseModel):
    budget: str | None = Field(
        default=None,
        description=(
            "Buyer's budget as explicitly stated. "
            "Examples: '2M AED', 'up to 800k', "
            "'around 3 million AED'. "
            "Null if not mentioned."
        ),
    )

    investor_type: InvestorType | None = Field(
        default=None,
        description=(
            "INVESTOR if buying for investment, rental or ROI. "
            "END_USER if buying to live in the property. "
            "Null if unclear."
        ),
    )

    bedrooms: str | None = Field(
        default=None,
        description=(
            "Desired bedroom count. "
            "Examples: 'studio', '1', '2', '3', '3+'. "
            "Null if not mentioned."
        ),
    )

    area: str | None = Field(
        default=None,
        description=(
            "Preferred city, area, community or neighborhood. "
            "Examples: 'Dubai Hills', 'Downtown Dubai', "
            "'Palm Jumeirah'. Null if not mentioned."
        ),
    )

    move_timeline: str | None = Field(
        default=None,
        description=(
            "When the buyer wants to buy or move. "
            "Examples: 'ASAP', '3 months', "
            "'this year', 'next year'. "
            "Null if not mentioned."
        ),
    )

    financing: Financing | None = Field(
        default=None,
        description=(
            "CASH if paying cash. "
            "MORTGAGE if using mortgage or bank financing. "
            "Null if unclear."
        ),
    )

class PropertyDetails(TypedDict, total=False):
    property_id: str
    company_id: str
    property_type: str
    location: str
    area: str
    price: float
    currency: str
    bedrooms: str
    bathrooms: str
    status: str
    description: str
    images: list[str]
    developer: str
    completion_status: str
    furnishing: str
    payment_plan: str

class LeadQualifier(TypedDict, total=False):
    budget: str
    bedrooms: str
    area: str
    investor_type: str
    financing: str
    move_timeline: str

class RealEstateState(TypedDict):

    company_id: NotRequired[str]
    whatsapp_connection_id: NotRequired[str]
    message: str
    session_id: NotRequired[str]
    message_id: NotRequired[str]
    phone_number: NotRequired[str | None]
    customer_name: NotRequired[str | None]
    language: NotRequired[str]
    last_asked_slot: NotRequired[str | None]
    reask_reason: NotRequired[str | None]
    budget: NotRequired[str | None]
    investor_type: NotRequired[str | None]
    bedrooms: NotRequired[str | None]
    area: NotRequired[str | None]
    move_timeline: NotRequired[str | None]
    financing: NotRequired[str | None]
    matched_properties: NotRequired[list[PropertyDetails]]
    lead_tier: NotRequired[str | None]
    lead_score: NotRequired[float | None]
    lead_id: NotRequired[str | None]
    appointment_status: NotRequired[str | None]
    response: NotRequired[str | None]
    error: NotRequired[str | None]
 

def _has_value(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return True


def missing_slots(
    state: RealEstateState,
) -> list[str]:

    return [
        slot
        for slot in REQUIRED_SLOTS
        if not _has_value(state.get(slot))
    ]