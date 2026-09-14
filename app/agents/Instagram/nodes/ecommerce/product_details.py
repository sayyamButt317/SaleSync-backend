from __future__ import annotations

from langgraph.types import Command

from app.schema.instagram.sales_state import InstagramSalesState
from app.service.ecommerce.products import (
    format_product_line,
    get_product,
    get_product_variants,
    search_products,
)


async def product_details(state: InstagramSalesState) -> Command:
    company_id = str(state.get("company_id") or "")
    product_id = state.get("selected_product_id")
    product = None
    if product_id:
        product = await get_product(company_id=company_id, product_id=str(product_id))

    if not product:
        matches = state.get("matched_products") or []
        if matches:
            product = matches[0]
        else:
            found = await search_products(
                company_id=company_id,
                query=state.get("product_query") or state.get("message"),
                category=state.get("category"),
                color=state.get("color"),
                max_price=state.get("max_price"),
                limit=1,
            )
            product = found[0] if found else None

    if not product:
        return Command(
            update={
                "response": "",
                "reply_hint": (
                    "Ask which product they mean, or offer to search the catalog. "
                    "Never invent prices."
                ),
            },
            goto="generate_response",
        )

    variants = await get_product_variants(
        company_id=company_id, product_id=str(product["id"])
    )
    stock_bits = []
    for v in variants:
        stock_bits.append(
            f"{v.get('size') or '-'} / {v.get('color') or '-'}: "
            f"{v.get('stock_quantity', 0)} left"
        )

    facts = (
        f"{format_product_line(product)}\n"
        f"Description: {product.get('description') or 'n/a'}\n"
        f"Material: {product.get('material') or 'n/a'}\n"
        f"Colors: {', '.join(product.get('colors') or []) or 'n/a'}\n"
        f"Sizes: {', '.join(product.get('sizes') or []) or 'n/a'}\n"
    )
    if stock_bits:
        facts += "Stock:\n- " + "\n- ".join(stock_bits)
    if product.get("product_url"):
        facts += f"\nURL: {product.get('product_url')}"

    return Command(
        update={
            "selected_product_id": product.get("id"),
            "selected_product_name": product.get("name"),
            "matched_products": [product],
            "response": facts,
            "lead_status": "high_intent",
            "reply_hint": (
                "Share product details from facts only. Mention price and available "
                "sizes/colors. Offer to check a size or place an order."
            ),
        },
        goto="generate_response",
    )
