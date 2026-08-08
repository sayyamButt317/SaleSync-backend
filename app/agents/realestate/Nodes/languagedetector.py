from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState, Language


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


async def LanguageDetectorNode(state: RealEstateState) -> Command:
    # Detect once; keep the previously detected language on later turns.
    if state.get("language"):
        return Command(goto="lead_qualifier")

    try:
        result = await LANGUAGE_DETECTOR.ainvoke({"message": state["message"]})
        detected = getattr(result, "language", None)
        language = getattr(detected, "value", None) or detected or Language.EN.value
    except Exception as exc:  # pragma: no cover - defensive
        print(f"[LanguageDetectorNode] falling back to en: {exc}")
        language = Language.EN.value

    return Command(
        update={"language": language},
        goto="lead_qualifier",
    )
