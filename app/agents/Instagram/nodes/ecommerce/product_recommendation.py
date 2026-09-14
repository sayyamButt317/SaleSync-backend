from __future__ import annotations

from langgraph.types import Command

from app.schema.instagram.sales_state import InstagramSalesState
from app.service.ecommerce.products import format_product_line, search_products


async def product_recommendation(state: InstagramSalesState) -> Command:
    company_id = str(state.get("company_id") or "")
    products = await search_products(
        company_id=company_id,
        query=state.get("product_query") or state.get("message"),
        category=state.get("category") or "dress",
        color=state.get("color"),
        size=state.get("size"),
        max_price=state.get("max_price"),
        min_price=state.get("min_price"),
        occasion=state.get("occasion"),
        style=state.get("style"),
        limit=3,
    )

    if not products and not state.get("max_price") and not state.get("occasion"):
        return Command(
            update={
                "response": "",
                "reply_hint": (
                    "Ask one short clarifying question (budget, occasion, or style) "
                    "before recommending. Do not invent products."
                ),
                "lead_status": "interested",
            },
            goto="generate_response",
        )

    if not products:
        return Command(
            update={
                "matched_products": [],
                "response": "No catalog matches for recommendation.",
                "reply_hint": (
                    "Say you couldn't find a fit in the catalog and ask to adjust "
                    "budget/style. Never invent products."
                ),
            },
            goto="generate_response",
        )

    lines = [format_product_line(p, index=i + 1) for i, p in enumerate(products)]
    return Command(
        update={
            "matched_products": products,
            "response": "Recommended from catalog:\n" + "\n".join(lines),
            "lead_status": "interested",
            "reply_hint": (
                "Recommend these real catalog options briefly. Ask which they like. "
                "No invented prices or stock."
            ),
        },
        goto="generate_response",
    )
