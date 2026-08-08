import logging
import re

from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState, Language

log = logging.getLogger("realestate.language")


class DetectedLanguage(BaseModel):
    language: Language = Field(description="Primary language of the message: en or ar.")


LANGUAGE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You detect the primary language of a real-estate buyer's message. "
            "Return 'ar' if the message is mostly Arabic, otherwise 'en'.",
        ),
        ("human", "{message}"),
    ]
)

LANGUAGE_DETECTOR = LANGUAGE_PROMPT | ChatOpenAI(
    model="gpt-4o-mini", temperature=0
).with_structured_output(DetectedLanguage)


def _script_detect(text: str) -> str | None:
    """Fast, free heuristic — no LLM needed for clear cases.

    Returns 'ar' if the message contains Arabic script, 'en' if it contains
    enough Latin letters, or None when the message is ambiguous (very short,
    numeric-only, emojis, etc.) and a fallback is needed.
    """
    arabic = sum(1 for c in text if "؀" <= c <= "ۿ")
    if arabic >= 2:
        return "ar"
    latin = sum(1 for c in text if c.isalpha() and c.isascii())
    if latin >= 4:
        return "en"
    return None  # ambiguous — too short or non-alphabetic


async def LanguageDetectorNode(state: RealEstateState) -> Command:
    """Detect the conversation language and update state when it changes.

    - Runs a free script check on every turn (Arabic chars → ar, Latin → en).
    - If the message is ambiguous (very short / numeric) the current language is kept.
    - Only on the very first ambiguous message (no language set yet) does it fall
      back to a cheap LLM call so 'Hi', 'Ok', '2' are handled correctly.
    - Language updates automatically when the user switches (e.g. starts English,
      switches to Arabic mid-conversation → replies flip to Arabic).
    """
    current = state.get("language")
    fast = _script_detect(state["message"])

    if fast is not None:
        if fast != current:
            log.info("Language changed: %s → %s (script detection)", current, fast)
            return Command(update={"language": fast}, goto="lead_qualifier")
        log.debug("Language confirmed by script: %s", current)
        return Command(goto="lead_qualifier")

    if current:
        log.debug("Ambiguous message — keeping existing language: %s", current)
        return Command(goto="lead_qualifier")

    # First-ever message and ambiguous → LLM fallback (runs at most once per thread).
    try:
        result = await LANGUAGE_DETECTOR.ainvoke({"message": state["message"]})
        detected = getattr(result, "language", None)
        language = getattr(detected, "value", None) or detected or Language.EN.value
    except Exception as exc:
        log.warning("Language detection failed, defaulting to en: %s", exc)
        language = Language.EN.value

    log.info("Language detected via LLM: %s", language)
    return Command(update={"language": language}, goto="lead_qualifier")
