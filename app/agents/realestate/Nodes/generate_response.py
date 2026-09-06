import logging
from typing import Literal
from langgraph.graph import END
from langgraph.types import Command
from app.agents.realestate.state.agentstate import PropertyDetails, RealEstateState


log = logging.getLogger("realestate.response")


def _format_price(price: object) -> str:
    if isinstance(price, (int, float)):
        return f"{int(price):,} AED"
    if price:
        return str(price)
    return ""


def _format_property(
    property_data: PropertyDetails,
    language: str,
) -> str:
    price = _format_price(property_data.get("price"))
    bedrooms = (property_data.get("bedrooms")or "")
    area = (property_data.get("area")or property_data.get("location") or "")
    property_type = (property_data.get("property_type")or "Property")

    if language == "ar":
        parts = [property_type]
        if bedrooms:parts.append(f"{bedrooms} غرف")
        if area:parts.append(area)
        if price:parts.append(price)
        return "• " + " - ".join(parts)

    parts = [property_type,]
    if bedrooms:parts.append(f"{bedrooms} BR")
    if area:parts.append(area)
    if price:parts.append(price)
    return "• " + " - ".join(parts)


def _format_properties(
    properties: list[dict],
    language: str,
    limit: int = 3,
) -> str:
    return "\n".join(
        _format_property(
            property_data,
            language,
        )
        for property_data in properties[:limit]
    )


async def GenerateResponseNode(
    state: RealEstateState,
) -> Command[Literal["__end__"]]:

    language = state.get("language") or "en"
    matches = state.get("matched_properties") or []
    appointment_status = state.get("appointment_status")

    log.info("Generating response | language=%s | matches=%d | appointment=%s",
        language, len(matches), appointment_status)

    if appointment_status == "requested":
        if language == "ar":
            text = (
                "تم تسجيل طلب المعاينة بنجاح. "
                "سيتواصل معك أحد وكلائنا لتأكيد الموعد."
            )
        else:
            text = (
                "Your viewing request has been registered. "
                "One of our agents will contact you shortly "
                "to confirm the viewing time."
            )

        return Command(update={"response": text}, goto=END)

    if matches:
        listing = _format_properties(matches, language, limit=3)
        match_quality = state.get("match_quality")
        if language == "ar":
            if match_quality == "relaxed":
                text = "لم أجد تطابقًا كاملاً مع جميع متطلباتك، " \
                    "لكن وجدت بعض الخيارات القريبة:\n\n" \
                    f"{listing}\n\n" \
                    "هل ترغب في حجز معاينة لأحد هذه العقارات؟"
            else:
                text = "بناءً على متطلباتك، وجدت هذه الخيارات:\n\n" \
                    f"{listing}\n\n" \
                    "هل ترغب في حجز معاينة؟"
        else:
            if match_quality == "relaxed":
                text = "I couldn't find an exact match for all your " \
                    "requirements, but I found some close options:\n\n" \
                    f"{listing}\n\n" \
                    "Would you like to book a viewing for one of these?"
            else:
                text = "Based on your requirements, " \
                    "I found these options:\n\n" \
                    f"{listing}\n\n" \
                    "Would you like to book a viewing?"

        return Command(update={"response": text}, goto=END)

    if language == "ar":
        text = "لم أجد عقارات مطابقة تمامًا لمتطلباتك حاليًا. " \
            "هل ترغب في توسيع نطاق البحث، مثل تعديل الميزانية " \
            "أو المنطقة أو عدد غرف النوم؟"
    else:

        text = (
            "I couldn't find any properties matching your "
            "requirements right now. Would you like to widen "
            "the search, for example by adjusting your budget, "
            "area, or number of bedrooms?"
        )

    return Command(
        update={"response": text}, goto=END)