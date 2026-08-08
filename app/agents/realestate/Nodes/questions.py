from langgraph.graph import END
from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState

SLOT_QUESTIONS: dict[str, dict[str, str]] = {
    "budget": {
        "en": "To find the best options for you, what budget are you working with?",
        "ar": "لكي أجد لك أفضل الخيارات، ما هي الميزانية التي تعمل ضمنها؟",
    },
    "investor_type": {
        "en": "Are you buying as an investment, or to live in yourself?",
        "ar": "هل الشراء بغرض الاستثمار أم للسكن الشخصي؟",
    },
    "bedrooms": {
        "en": "How many bedrooms are you looking for?",
        "ar": "كم عدد غرف النوم التي تبحث عنها؟",
    },
    "area": {
        "en": "Which area or community would you prefer?",
        "ar": "ما هي المنطقة أو المجتمع الذي تفضله؟",
    },
    "move_timeline": {
        "en": "When are you looking to move or complete the purchase?",
        "ar": "متى تخطط للانتقال أو إتمام عملية الشراء؟",
    },
    "financing": {
        "en": "Will you be paying in cash, or financing with a mortgage?",
        "ar": "هل ستدفع نقدًا أم عن طريق تمويل عقاري؟",
    },
}


# Gentle, de-escalating prefixes used when the buyer's last reply didn't answer
# the question (angry/abusive, off-topic, or unclear). Keyed by guardrail reason
# then language. The agent stays warm and simply guides back to the question.
REASK_PREFIX: dict[str, dict[str, str]] = {
    "hostile": {
        "en": "I hear you, and I'm here to help — no pressure at all. ",
        "ar": "أتفهم شعورك، وأنا هنا لمساعدتك دون أي ضغط. ",
    },
    "off_topic": {
        "en": "No problem at all. ",
        "ar": "لا مشكلة على الإطلاق. ",
    },
    "unclear": {
        "en": "Sorry, I didn't quite catch that. ",
        "ar": "عذرًا، لم أفهم ذلك تمامًا. ",
    },
}


def ask_slot(state: RealEstateState, slot: str) -> Command:
    """Ask the localized question for `slot`, gently, and end the turn.

    If the previous reply didn't answer the question, `reask_reason` carries the
    guardrail category and we prepend a warm, de-escalating line before re-asking.
    Records `last_asked_slot` so the qualifier can detect a non-answer next turn,
    and clears `reask_reason` now that it's been used.
    """
    language = state.get("language", "en")
    question = SLOT_QUESTIONS[slot].get(language, SLOT_QUESTIONS[slot]["en"])

    reason = state.get("reask_reason")
    prefix = ""
    if reason and reason in REASK_PREFIX:
        prefix = REASK_PREFIX[reason].get(language, REASK_PREFIX[reason]["en"])

    return Command(
        update={
            "response": f"{prefix}{question}",
            "last_asked_slot": slot,
            "reask_reason": None,
        },
        goto=END,
    )
