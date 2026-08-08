"""Compose the final bilingual reply for the real-estate agent.

Handles the terminal states of the graph:
  - Viewing just booked  -> confirmation.
  - Matches found        -> present up to 3 listings + offer a viewing.
  - No matches           -> acknowledge and offer to widen the search.
"""

import logging

from langgraph.graph import END
from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState

log = logging.getLogger("realestate.response")


def _format_property(p: dict, language: str) -> str:
    price = p.get("price")
    price_str = f"{int(price):,} AED" if isinstance(price, (int, float)) else str(price or "")
    beds = p.get("bedrooms", "")
    area = p.get("area") or p.get("location") or ""
    ptype = p.get("property_type", "")
    if language == "ar":
        return f"• {ptype} - {beds} غرف - {area} - {price_str}"
    return f"• {ptype} - {beds} BR - {area} - {price_str}"


async def GenerateResponseNode(state: RealEstateState) -> Command:
    language = state.get("language", "en")
    matches = state.get("matched_properties") or []
    log.info("Generating response | lang=%s | matches=%d | appointment=%s",
             language, len(matches), state.get("appointment_status"))

    # 1. Viewing confirmation.
    if state.get("appointment_status") == "requested":
        text = (
            "تم تسجيل طلب المعاينة. سيتواصل معك أحد وكلائنا لتأكيد الموعد."
            if language == "ar"
            else "Your viewing request is registered. One of our agents will confirm the time shortly."
        )
        return Command(update={"response": text}, goto=END)

    # 2. Matches found.
    if matches:
        listing = "\n".join(_format_property(p, language) for p in matches[:3])
        if language == "ar":
            text = (
                "بناءً على متطلباتك، وجدت هذه الخيارات:\n"
                f"{listing}\n\nهل ترغب في حجز معاينة؟"
            )
        else:
            text = (
                "Based on your requirements, here are some options:\n"
                f"{listing}\n\nWould you like to book a viewing?"
            )
        return Command(update={"response": text}, goto=END)

    # 3. No matches.
    text = (
        "لم أجد عقارات مطابقة تمامًا لمتطلباتك حاليًا. هل ترغب في توسيع نطاق البحث؟"
        if language == "ar"
        else "I couldn't find an exact match right now. Would you like to widen the search criteria?"
    )
    return Command(update={"response": text}, goto=END)
