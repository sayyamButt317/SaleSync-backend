"""Lead-scoring node — assigns HOT / WARM / COLD using BANT-style rules.

Tiering (from real-estate qualification best practice):
  HOT  = budget + location fit (we found matching inventory) AND near-term
         timeline (0-3 months).
  WARM = fits but timeline is uncertain / further out, or financing unclear.
  COLD = weak fit (no matches) or long / vague timeline (6+ months).

Timeline urgency is classified by a small structured LLM call so it works on
free-text answers in both English and Arabic.
"""

import logging

from pydantic import BaseModel, Field
from typing_extensions import Literal
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState, LeadTier

log = logging.getLogger("realestate.scorer")


class TimelineUrgency(BaseModel):
    urgency: Literal["near", "mid", "far", "unknown"] = Field(
        description="near = 0-3 months, mid = 3-6 months, far = 6+ months, unknown = unclear."
    )


URGENCY_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Classify how soon this real-estate buyer wants to move/buy based on their "
            "stated timeline. near=0-3 months, mid=3-6 months, far=6+ months, "
            "unknown=unclear. The text may be English or Arabic.",
        ),
        ("human", "{timeline}"),
    ]
)

URGENCY_CLASSIFIER = URGENCY_PROMPT | ChatOpenAI(
    model="gpt-4o-mini", temperature=0
).with_structured_output(TimelineUrgency)


# tier -> numeric score for downstream sorting / reporting
TIER_SCORE = {LeadTier.HOT.value: 0.9, LeadTier.WARM.value: 0.6, LeadTier.COLD.value: 0.3}


async def LeadScorerNode(state: RealEstateState) -> Command:
    has_fit = bool(state.get("matched_properties"))
    match_count = len(state.get("matched_properties") or [])
    log.info("Scoring lead | matches=%d | timeline=%s", match_count, state.get("move_timeline"))

    try:
        result = await URGENCY_CLASSIFIER.ainvoke(
            {"timeline": state.get("move_timeline") or ""}
        )
        urgency = getattr(result, "urgency", "unknown")
    except Exception as exc:
        log.error("Urgency classification failed: %s", exc)
        urgency = "unknown"

    log.info("Timeline urgency: %s", urgency)

    if has_fit and urgency == "near":
        tier = LeadTier.HOT.value
    elif not has_fit or urgency == "far":
        tier = LeadTier.COLD.value
    else:
        tier = LeadTier.WARM.value

    log.info("Lead tier: %s (score=%.1f)", tier, TIER_SCORE[tier])
    return Command(
        update={"lead_tier": tier, "lead_score": TIER_SCORE[tier]},
        goto="save_lead",
    )
