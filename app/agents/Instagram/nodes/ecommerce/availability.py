from __future__ import annotations
from langgraph.types import Command
from app.schema.instagram.sales_state import InstagramSalesState
from app.service.ecommerce.products import check_product_availability, get_product


async def availability(state: InstagramSalesState) -> Command:
    company_id = str(state.get("company_id") or "")
    product_id = state.get("selected_product_id")
    if not product_id:
        matched = state.get("matched_products") or []
        if matched:
            product_id = matched[0].get("id")

    if not product_id:
        return Command(
            update={
                "reply_hint": (
                    "Ask which product/size they want checked. Do not invent stock."
                ),
                "response": "",
            },
            goto="generate_response",
        )

    product = await get_product(company_id=company_id, product_id=str(product_id))
    avail = await check_product_availability(
        company_id=company_id,
        product_id=str(product_id),
        size=state.get("size"),
        color=state.get("color"),
        variant_id=state.get("selected_variant_id"),
    )
    name = (product or {}).get("name") or state.get("selected_product_name") or "Product"
    facts = (
        f"Product: {name}\n"
        f"Size: {state.get('size') or 'any'}\n"
        f"Color: {state.get('color') or 'any'}\n"
        f"Availability: {avail.get('status')}\n"
        f"Quantity: {avail.get('quantity')}"
    )
    variant = avail.get("variant") or {}
    update = {
        "selected_product_id": product_id,
        "selected_product_name": name,
        "availability": avail,
        "response": facts,
        "lead_status": "high_intent",
        "reply_hint": (
            "Tell them the availability from facts only. If in stock, offer to order. "
            "If out of stock, suggest another size/color from catalog context if known."
        ),
    }
    if variant.get("id"):
        update["selected_variant_id"] = variant.get("id")
    return Command(update=update, goto="generate_response")
