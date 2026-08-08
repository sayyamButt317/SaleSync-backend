import logging

from langgraph.graph import END
from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState

log = logging.getLogger("realestate.greet")

GREET_MESSAGES: dict[str, str] = {
    "en": (
        "Hello! Welcome. I'm here to help you find your perfect property. "
        "To get started, what budget are you working with?"
    ),
    "ar": (
        "أهلاً وسهلاً! أنا هنا لمساعدتك في إيجاد العقار المثالي. "
        "للبدء، ما هي الميزانية التي تعمل ضمنها؟"
    ),
}


def GreetUserNode(state: RealEstateState) -> Command:
    language = state.get("language", "en")
    message = GREET_MESSAGES.get(language, GREET_MESSAGES["en"])
    log.info("Greeting user | lang=%s", language)
    return Command(
        update={"response": message, "last_asked_slot": "budget"},
        goto=END,
    )
