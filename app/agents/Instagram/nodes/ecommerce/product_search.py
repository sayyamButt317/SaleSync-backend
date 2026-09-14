from __future__ import annotations

from langgraph.types import Command

from app.schema.instagram.sales_state import InstagramSalesState
from app.service.ecommerce.products import format_product_line, search_products


async def product_search(state: InstagramSalesState) -> Command:
    company_id = str(state.get("company_id") or "")
    products = await search_products(
        company_id=company_id,
        query=state.get("product_query") or state.get("message"),
        category=state.get("category"),
        color=state.get("color"),
        size=state.get("size"),
        max_price=state.get("max_price"),
        min_price=state.get("min_price"),
        occasion=state.get("occasion"),
        style=state.get("style"),
        limit=3,
    )
    if not products:
        return Command(
            update={
                "matched_products": [],
                "response": "No matching products in catalog.",
                "reply_hint": (
                    "Politely say you couldn't find an exact match in the catalog. "
                    "Ask them to adjust budget, color, or category. Never invent products."
                ),
                "lead_status": "interested",
            },
            goto="generate_response",
        )

    lines = [format_product_line(p, index=i + 1) for i, p in enumerate(products)]
    facts = "Catalog matches:\n" + "\n".join(lines)
    return Command(
        update={
            "matched_products": products,
            "response": facts,
            "lead_status": "interested",
            "reply_hint": (
                "Present these catalog options warmly (Instagram DM style). "
                "Ask which one they want to see or order. Do not invent products/prices."
            ),
        },
        goto="generate_response",
    )
