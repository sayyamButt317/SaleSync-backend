import logging
import re

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState

log = logging.getLogger("realestate.language_detector")

class LanguageDetection(BaseModel):
    language: str = Field(
        description=(
            "Detected language. Return exactly one of: "
            "'en' for English or 'ar' for Arabic."
        )
    )


def contains_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", text))


async def LanguageDetectorNode(
    state: RealEstateState,
) -> Command:

    message = state.get("message", "").strip()
    if not message:
        return Command(
            update={"language": "en"},
            goto="lead_qualifier",
        )
    if contains_arabic(message):
        language = "ar"
    else:
        language = "en"
    return Command(
        update={"language": language},
        goto="lead_qualifier",
    )
