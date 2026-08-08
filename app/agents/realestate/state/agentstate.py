"""State definitions for the real-estate lead-qualification agent.

This agent is a stateful, bilingual (EN/AR) slot-filling qualifier. It is kept
completely separate from the aesthetic agent: its own state, graph, nodes and
invoke entrypoint. The only shared touch-points are infra (config, db, redis).

The qualification model follows a BANT-style discovery adapted for real estate:
    - budget            (Budget)
    - investor_type     (Authority: investor vs end-user)
    - bedrooms / area   (Need)
    - move_timeline     (Timeline)
    - financing         (cash vs mortgage)
"""

from enum import Enum
from typing import TypedDict, NotRequired

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums / vocabularies
# ---------------------------------------------------------------------------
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


# The ordered slots the agent must collect before it can match properties.
# Order matters: the router asks for the first missing slot in this sequence.
REQUIRED_SLOTS: tuple[str, ...] = (
    "budget",
    "investor_type",
    "bedrooms",
    "area",
    "move_timeline",
    "financing",
)


# ---------------------------------------------------------------------------
# Structured-output models (LLM parsing)
# ---------------------------------------------------------------------------
class SlotExtraction(BaseModel):
    """Slots the LLM could extract from the latest user message.

    Every field is optional: a single message may fill zero, one or several
    slots. Only non-null fields are merged into state.
    """

    budget: str | None = Field(
        default=None,
        description="Buyer's budget as stated, e.g. '2M AED', 'up to 800k'. Null if not mentioned.",
    )
    investor_type: InvestorType | None = Field(
        default=None,
        description="Whether the buyer is an investor or an end-user. Null if unclear.",
    )
    bedrooms: str | None = Field(
        default=None,
        description="Desired number of bedrooms, e.g. '2', 'studio', '3+'. Null if not mentioned.",
    )
    area: str | None = Field(
        default=None,
        description="Preferred area / location / community. Null if not mentioned.",
    )
    move_timeline: str | None = Field(
        default=None,
        description="When they want to move/buy, e.g. 'ASAP', '3 months', 'this year'. Null if not mentioned.",
    )
    financing: Financing | None = Field(
        default=None,
        description="Whether they will pay cash or use a mortgage. Null if unclear.",
    )


# ---------------------------------------------------------------------------
# Domain models
# ---------------------------------------------------------------------------
class PropertyDetails(TypedDict, total=False):
    property_id: str
    company_id: str
    property_type: str
    location: str
    price: float
    bedrooms: str
    area: str
    status: str
    description: str
    images: list[str]


class LeadQualifier(TypedDict, total=False):
    budget: str
    bedrooms: str
    area: str
    investor_type: str
    financing: str
    move_timeline: str


# ---------------------------------------------------------------------------
# Graph state
# ---------------------------------------------------------------------------
class RealEstateState(TypedDict):
    # --- input / tenancy ---
    message: str                         # latest inbound user message
    session_id: NotRequired[str]         # buyer session id (checkpoint key)
    company_id: NotRequired[str]         # tenant scope (UUID of businessDetails row)
    customer_name: NotRequired[str | None]  # buyer display name
    phone_number: NotRequired[str | None]

    # --- conversation ---
    language: NotRequired[str]           # "en" | "ar"
    last_asked_slot: NotRequired[str]    # slot the agent last asked for
    reask_reason: NotRequired[str | None]  # hostile | off_topic | unclear (guardrail)

    # --- collected slots ---
    budget: NotRequired[str | None]
    investor_type: NotRequired[str | None]
    bedrooms: NotRequired[str | None]
    area: NotRequired[str | None]
    move_timeline: NotRequired[str | None]
    financing: NotRequired[str | None]

    # --- results ---
    matched_properties: NotRequired[list[dict]]
    lead_tier: NotRequired[str]
    lead_score: NotRequired[float]
    lead_id: NotRequired[str]
    appointment_status: NotRequired[str]

    # --- output ---
    response: NotRequired[str]
    error: NotRequired[str]


def missing_slots(state: RealEstateState) -> list[str]:
    """Return the required slots not yet filled, in ask order."""
    return [slot for slot in REQUIRED_SLOTS if not state.get(slot)]
