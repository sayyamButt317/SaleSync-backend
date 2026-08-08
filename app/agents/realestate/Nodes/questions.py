from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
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

# Static fallback prefixes — used only when the LLM call fails.
_FALLBACK_PREFIX: dict[str, dict[str, str]] = {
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

_DYNAMIC_REASK_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """You are a warm, professional real-estate assistant. The buyer's last message
did not answer the question you asked. Write a SHORT response (1-2 sentences max) that:
1. Briefly and naturally acknowledges or reacts to what they said
2. Then smoothly asks the question again

Category guidance:
- hostile: buyer was angry or rude → stay calm, empathetic, de-escalating
- off_topic: buyer went off-topic → friendly, light, redirect naturally
- unclear: buyer's message was unclear → kind and patient

Respond ONLY in {language}. Sound human and conversational, not robotic.""",
        ),
        (
            "human",
            'Buyer said: "{message}"\nCategory: {category}\nQuestion to re-ask: {question}',
        ),
    ]
)

_DYNAMIC_REASK = _DYNAMIC_REASK_PROMPT | ChatOpenAI(model="gpt-4o-mini", temperature=0.4)


async def ask_slot(state: RealEstateState, slot: str) -> Command:
    language = state.get("language", "en")
    question = SLOT_QUESTIONS[slot].get(language, SLOT_QUESTIONS[slot]["en"])
    reason = state.get("reask_reason")

    if reason:
        try:
            result = await _DYNAMIC_REASK.ainvoke(
                {
                    "message": state.get("message", ""),
                    "category": reason,
                    "question": question,
                    "language": "Arabic" if language == "ar" else "English",
                }
            )
            response = result.content.strip()
        except Exception as exc:
            print(f"[ask_slot] dynamic reask failed, using fallback: {exc}")
            prefix = _FALLBACK_PREFIX.get(reason, {}).get(language, "")
            response = f"{prefix}{question}"
    else:
        response = question

    return Command(
        update={"response": response, "last_asked_slot": slot, "reask_reason": None},
        goto=END,
    )
