import logging
from typing import Literal
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command
from pydantic import BaseModel, Field
from app.agents.realestate.state.agentstate import (
    RealEstateState,
    SlotExtraction,
    InvestorType,
    Financing,
    REQUIRED_SLOTS,
    missing_slots,
)

log = logging.getLogger("realestate.qualifier")


NextNode = Literal[
    "greet_user",
    "ask_budget",
    "ask_investor_type",
    "ask_bedrooms",
    "ask_area",
    "ask_move_timeline",
    "ask_financing",
    "property_matcher",
    "book_viewing",
]


SLOT_TO_NODE: dict[str, NextNode] = {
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
You are a real-estate lead qualification assistant for a Dubai
real-estate company.

Extract ONLY information explicitly provided by the customer
in the CURRENT message.

Do NOT use assumptions.
Do NOT invent missing information.
Do NOT infer a value unless it is clearly stated.

Available slots:

1. budget
   Examples:
   - "2M AED"
   - "around 2 million"
   - "up to 800k"
   - "between 1.5M and 2M"

2. investor_type
   - investor = buying for investment, rental income, ROI, resale
   - end_user = buying to live in personally

3. bedrooms
   Examples:
   - studio
   - 1 bedroom
   - 2 bedroom
   - 3 BR
   - 4+

4. area
   Preferred city, community, neighbourhood or location.
   Examples:
   - Dubai Hills
   - Downtown Dubai
   - Palm Jumeirah
   - Marina

5. move_timeline
   Examples:
   - ASAP
   - immediately
   - 3 months
   - next year
   - this year

6. financing
   - cash
   - mortgage

The customer may write in English, Arabic, or a mixture of both.

Return null for anything not explicitly mentioned.
""",
        ),
        ("human", "{message}"),
    ]
)


SLOT_EXTRACTOR = (
    EXTRACT_PROMPT
    | ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0,
    ).with_structured_output(SlotExtraction)
)


class BookingIntent(BaseModel):
    wants_viewing: bool = Field(
        description=(
            "True if the customer is asking to book, schedule, "
            "arrange, or confirm a property viewing."
        )
    )


BOOKING_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are checking whether a real-estate customer wants to book
a property viewing.

Return true ONLY when the customer's current message clearly
indicates that they want to arrange or confirm a viewing.

Examples of TRUE:

- yes
- sure
- let's do it
- book it
- I want to see it
- schedule a viewing
- I'd like to visit
- نعم
- أجل
- أريد معاينة
- احجز لي موعد

Return false when the message is simply asking a question
or discussing property requirements.
""",
        ),
        ("human", "{message}"),
    ]
)


BOOKING_CLASSIFIER = (
    BOOKING_PROMPT
    | ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0,
    ).with_structured_output(BookingIntent)
)


class MessageAssessment(BaseModel):
    category: Literal[
        "hostile",
        "off_topic",
        "unclear",
    ] = Field(
        description=(
            "hostile = angry, abusive, hateful, insulting or profane; "
            "off_topic = unrelated to the real-estate conversation; "
            "unclear = message does not clearly answer the question."
        )
    )


GUARDRAIL_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are a guardrail for a Dubai real-estate WhatsApp assistant.

The assistant previously asked the customer for a specific
piece of information, but the latest message did not clearly
provide that information.

Classify the customer's latest message:

hostile:
The customer is angry, abusive, insulting, hateful or profane.

off_topic:
The customer is talking about something unrelated to buying,
renting or viewing property.

unclear:
The message is vague, incomplete, gibberish, or does not
provide the requested information.

The message may be English, Arabic, or mixed.
""",
        ),
        ("human", "{message}"),
    ]
)


GUARDRAIL_CLASSIFIER = (
    GUARDRAIL_PROMPT
    | ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0,
    ).with_structured_output(MessageAssessment)
)


async def _assess_reason(message: str) -> str:
    try:
        result = await GUARDRAIL_CLASSIFIER.ainvoke(
            {"message": message}
        )
        return result["category"]
    except Exception as exc:
        log.exception("Guardrail assessment failed: %s",exc)
        return "unclear"


def _normalize_value(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, (InvestorType, Financing)):
        return str(value.value)
    if hasattr(value, "value"):
        return str(value.value)
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
        return value
    return str(value)


async def LeadQualifierNode(
    state: RealEstateState,
) -> Command[NextNode]:
    message = state.get("message", "").strip()
    log.info(
        "LeadQualifier | message=%s",
        message[:120],
    )
    update: dict[str, object] = {}
    try:
        extracted = await SLOT_EXTRACTOR.ainvoke({"message": message})
    except Exception as exc:
        log.exception("Slot extraction failed: %s",exc)
        extracted = None
    if extracted:
        for slot in REQUIRED_SLOTS:
            value = getattr(extracted, slot, None)
            value = _normalize_value(value)
            if value is None:
                continue
            update[slot] = value
    log.info("LeadQualifier | extracted=%s",update)
    merged_state: RealEstateState = {**state, **update}
    remaining = missing_slots(merged_state)
    log.info("LeadQualifier | remaining=%s",remaining)

    if (
        not update
        and not state.get("last_asked_slot")
        and not state.get("budget")
        and not state.get("investor_type")
        and not state.get("bedrooms")
        and not state.get("area")
        and not state.get("move_timeline")
        and not state.get("financing")
    ):
        log.info("LeadQualifier | first message -> greet_user")
        return Command(
            update={},
            goto="greet_user")
    if state.get("matched_properties"):
        try:
            booking = await BOOKING_CLASSIFIER.ainvoke({"message": message})
            if booking["wants_viewing"]:
                log.info("LeadQualifier | viewing requested -> book_viewing")
                return Command(
                    update=update,
                    goto="book_viewing",
                )
        except Exception as exc:
            log.exception(
                "Booking intent classification failed: %s",exc)
    if remaining:
        next_slot = remaining[0]
        next_node = SLOT_TO_NODE[next_slot]
        reason: str | None = None
        if (
            not update
            and state.get("last_asked_slot") == next_slot
        ):
            reason = await _assess_reason(message)
            log.info("LeadQualifier | guardrail reason=%s",reason)
        log.info(
            "LeadQualifier | next slot=%s -> %s",next_slot,next_node)
        return Command(
            update={**update, "reask_reason": reason},
            goto=next_node)
    log.info("LeadQualifier | all slots collected -> property_matcher")
    return Command(
        update={**update, "reask_reason": None},
        goto="property_matcher",
    )