"""Route Instagram sales intents to tool nodes."""

from __future__ import annotations

from langgraph.types import Command

from app.schema.instagram.sales_state import InstagramIntent, InstagramSalesState

_ROUTES = {
    InstagramIntent.PRODUCT_SEARCH.value: "product_search",
    InstagramIntent.PRODUCT_DETAILS.value: "product_details",
    InstagramIntent.PRODUCT_RECOMMENDATION.value: "product_recommendation",
    InstagramIntent.PRICE.value: "product_details",
    InstagramIntent.AVAILABILITY.value: "availability",
    InstagramIntent.ORDER.value: "order_flow",
    InstagramIntent.ORDER_STATUS.value: "order_flow",
    InstagramIntent.DELIVERY.value: "faq",
    InstagramIntent.PAYMENT.value: "faq",
    InstagramIntent.FAQ.value: "faq",
    InstagramIntent.COMPLAINT.value: "human_handoff",
    InstagramIntent.HUMAN_HANDOFF.value: "human_handoff",
    InstagramIntent.OTHER.value: "faq",
}


async def sales_router(state: InstagramSalesState) -> Command:
    intent = str(state.get("intent") or InstagramIntent.OTHER.value)
    # Continue open order capture when fields are still missing
    awaiting = state.get("awaiting_order_fields") or []
    if awaiting and intent not in {
        InstagramIntent.HUMAN_HANDOFF.value,
        InstagramIntent.COMPLAINT.value,
    }:
        return Command(update={}, goto="order_flow")

    if state.get("order_pending_confirm") and intent == InstagramIntent.OTHER.value:
        return Command(update={}, goto="order_flow")

    dest = _ROUTES.get(intent, "faq")
    return Command(update={}, goto=dest)
