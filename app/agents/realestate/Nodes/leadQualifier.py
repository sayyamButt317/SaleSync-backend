"""Lead-qualifier orchestrator: extract slots from the latest message, then route.

This is the hub of the slot-filling loop. On every turn it:
  1. Extracts any slots the user mentioned in their latest message (a single
     LLM call that can fill zero or more slots at once).
  2. Merges the newly-found slots into state.
  3. Routes to the question node for the first still-missing slot, or to
     property matching once every required slot is filled.

Cross-turn memory is provided by the graph's Redis checkpointer (keyed by
thread_id), so slots collected on previous turns persist automatically.
"""

import logging

from pydantic import BaseModel, Field
from typing_extensions import Literal
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command

from app.agents.realestate.state.agentstate import (
    RealEstateState,
    SlotExtraction,
    REQUIRED_SLOTS,
    missing_slots,
)

# Maps a slot name to the node that asks for it.
log = logging.getLogger("realestate.qualifier")

SLOT_TO_NODE: dict[str, str] = {
    "budget": "ask_budget",
    "investor_type": "ask_investor_type",
    "bedrooms": "ask_bedrooms",
    "area": "ask_area",
    "move_timeline": "ask_move_timeline",
    "financing": "ask_financing",
}

EXTRACT_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You extract real-estate buyer preferences from a single WhatsApp message.
Fill only the fields the user actually stated or clearly implied in THIS message.
Leave every other field null. Do not guess.

Slots:
- budget: any stated price/budget (keep the user's own wording).
- investor_type: 'investor' if buying to invest/rent out, 'end_user' if to live in.
- bedrooms: number of bedrooms or 'studio'.
- area: preferred location / community / neighbourhood.
- move_timeline: when they want to buy/move.
- financing: 'cash' or 'mortgage'.
""",
        ),
        ("human", "{message}"),
    ]
)

SLOT_EXTRACTOR = EXTRACT_PROMPT | ChatOpenAI(
    model="gpt-4o-mini", temperature=0
).with_structured_output(SlotExtraction)


class BookingIntent(BaseModel):
    wants_viewing: bool = Field(
        description="True if the buyer is agreeing to / asking to book a property viewing."
    )


BOOKING_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "The buyer has already been shown matching properties. Decide if THIS message "
            "is them confirming they want to book a viewing (yes/sure/let's do it/book it). "
            "The message may be English or Arabic.",
        ),
        ("human", "{message}"),
    ]
)

BOOKING_CLASSIFIER = BOOKING_PROMPT | ChatOpenAI(
    model="gpt-4o-mini", temperature=0
).with_structured_output(BookingIntent)


class MessageAssessment(BaseModel):
    category: Literal["hostile", "off_topic", "unclear"] = Field(
        description=(
            "hostile = angry, abusive, hateful, insulting or profane; "
            "off_topic = unrelated to buying property; "
            "unclear = gibberish, empty, or too vague to use."
        )
    )


GUARDRAIL_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "A real-estate assistant just asked the buyer a specific question, but the "
            "buyer's latest message did NOT answer it. Classify that message so we can "
            "respond gently. The message may be English or Arabic.",
        ),
        ("human", "{message}"),
    ]
)

GUARDRAIL_CLASSIFIER = GUARDRAIL_PROMPT | ChatOpenAI(
    model="gpt-4o-mini", temperature=0
).with_structured_output(MessageAssessment)


async def _assess_reason(message: str) -> str:
    """Classify why a reply failed to answer (hostile / off_topic / unclear)."""
    try:
        assessment = await GUARDRAIL_CLASSIFIER.ainvoke({"message": message})
        return getattr(assessment, "category", "unclear")
    except Exception as exc:  # pragma: no cover - defensive
        print(f"[LeadQualifierNode] guardrail assessment failed: {exc}")
        return "unclear"


async def LeadQualifierNode(state: RealEstateState) -> Command:
    log.info("── LeadQualifier | message: %s", state["message"][:80])
    try:
        extracted = await SLOT_EXTRACTOR.ainvoke({"message": state["message"]})
    except Exception as exc:
        log.error("Slot extraction failed: %s", exc)
        extracted = {}

    update: dict = {}
    for slot in REQUIRED_SLOTS:
        value = getattr(extracted, slot, None)
        if value is None:
            continue
        value = getattr(value, "value", value)
        if value and not state.get(slot):
            update[slot] = value

    if update:
        log.info("Slots extracted this turn: %s", update)
    else:
        log.debug("No new slots extracted")

    merged = {**state, **update}
    remaining = missing_slots(merged)
    log.info("Remaining slots: %s", remaining)

    if remaining:
        next_slot = remaining[0]

        if not update and not state.get("last_asked_slot"):
            log.info("First message — routing → greet_user")
            return Command(update={}, goto="greet_user")

        reason = None
        if not update and state.get("last_asked_slot") == next_slot:
            reason = await _assess_reason(state["message"])
            log.info("Guardrail triggered — reason: %s", reason)

        log.info("Routing → %s", SLOT_TO_NODE[next_slot])
        return Command(
            update={**update, "reask_reason": reason},
            goto=SLOT_TO_NODE[next_slot],
        )

    if state.get("matched_properties"):
        try:
            intent = await BOOKING_CLASSIFIER.ainvoke({"message": state["message"]})
            if getattr(intent, "wants_viewing", False):
                log.info("Booking intent confirmed → book_viewing")
                return Command(update=update, goto="book_viewing")
        except Exception as exc:
            log.error("Booking intent check failed: %s", exc)

    log.info("All slots filled → property_matcher")
    return Command(update=update, goto="property_matcher")
