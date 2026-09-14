"""Order capture + explicit confirmation + create_order (Supabase)."""
from __future__ import annotations
from langgraph.types import Command
from app.schema.instagram.sales_state import InstagramSalesState
from app.service.ecommerce.customers import update_customer
from app.service.ecommerce.orders import create_order
from app.service.ecommerce.products import get_product


def _missing_order_fields(state: InstagramSalesState) -> list[str]:
    missing: list[str] = []
    if not state.get("selected_product_id"):
        missing.append("product")
    if not state.get("size"):
        missing.append("size")
    if not state.get("customer_name"):
        missing.append("name")
    if not state.get("customer_phone"):
        missing.append("phone")
    if not state.get("shipping_city"):
        missing.append("city")
    if not state.get("shipping_address"):
        missing.append("delivery address")
    if not state.get("payment_method"):
        missing.append("payment method")
    if not state.get("quantity"):
        missing.append("quantity")
    return missing


async def order_flow(state: InstagramSalesState) -> Command:
    company_id = str(state.get("company_id") or "")
    message = str(state.get("message") or "").lower()

    # Resolve product from matched list / selection
    product_id = state.get("selected_product_id")
    if not product_id:
        matched = state.get("matched_products") or []
        idx = state.get("selected_index")
        if idx and matched and 1 <= int(idx) <= len(matched):
            product_id = matched[int(idx) - 1].get("id")
        elif matched:
            product_id = matched[0].get("id")

    product = None
    if product_id:
        product = await get_product(company_id=company_id, product_id=str(product_id))

    update: dict = {
        "selected_product_id": product_id,
        "selected_product_name": (product or {}).get("name")
        or state.get("selected_product_name"),
        "quantity": state.get("quantity") or 1,
        "payment_method": state.get("payment_method") or "cod",
        "lead_status": "order_ready",
    }

    # Explicit confirmation from this turn
    confirmed = bool(state.get("confirm_order"))
    if not confirmed and state.get("order_pending_confirm"):
        confirmed = any(
            w in message
            for w in ("yes", "confirm", "place it", "go ahead", "book it", "haan")
        )

    temp = {**state, **update}
    missing: list[str] = []
    for label, key in (
        ("product", "selected_product_id"),
        ("size", "size"),
        ("name", "customer_name"),
        ("phone", "customer_phone"),
        ("city", "shipping_city"),
        ("delivery address", "shipping_address"),
    ):
        if not temp.get(key):
            missing.append(label)
    update["awaiting_order_fields"] = missing

    if missing:
        ask = missing[0]
        return Command(
            update={
                **update,
                "confirm_order": False,
                "order_pending_confirm": False,
                "response": "",
                "reply_hint": (
                    f"Continue the order for "
                    f"{update.get('selected_product_name') or 'their selection'}. "
                    f"Naturally ask only for: {ask}. "
                    f"Still needed overall: {', '.join(missing)}. "
                    "Do not re-ask fields already known."
                ),
            },
            goto="generate_response",
        )

    unit = float((product or {}).get("sale_price") or (product or {}).get("price") or 0)
    currency = str((product or {}).get("currency") or "PKR")
    qty = int(update.get("quantity") or 1)
    summary = (
        f"Order summary:\n"
        f"{update.get('selected_product_name')}\n"
        f"Size: {state.get('size')}\n"
        f"Color: {state.get('color') or 'n/a'}\n"
        f"Quantity: {qty}\n"
        f"Price: {currency} {unit * qty:g}\n"
        f"Name: {state.get('customer_name')}\n"
        f"Phone: {state.get('customer_phone')}\n"
        f"City: {state.get('shipping_city')}\n"
        f"Address: {state.get('shipping_address')}\n"
        f"Payment: {update.get('payment_method')}"
    )

    if not confirmed:
        return Command(
            update={
                **update,
                "order_pending_confirm": True,
                "confirm_order": False,
                "order_facts": summary,
                "response": summary,
                "reply_hint": (
                    "Show this order summary clearly and ask if they want you to "
                    "place the order. Wait for explicit yes/confirm."
                ),
            },
            goto="generate_response",
        )

    # Explicit confirmation → create order in Supabase
    try:
        order = await create_order(
            company_id=company_id,
            customer_id=state.get("customer_id"),
            thread_id=state.get("thread_id"),
            items=[
                {
                    "product_id": product_id,
                    "variant_id": state.get("selected_variant_id"),
                    "size": state.get("size"),
                    "color": state.get("color"),
                    "quantity": qty,
                }
            ],
            shipping={
                "name": state.get("customer_name"),
                "phone": state.get("customer_phone"),
                "city": state.get("shipping_city"),
                "address": state.get("shipping_address"),
            },
            payment_method=str(update.get("payment_method") or "cod"),
        )
        customer_id = state.get("customer_id")
        if customer_id:
            await update_customer(
                str(customer_id),
                name=state.get("customer_name"),
                phone=state.get("customer_phone"),
                city=state.get("shipping_city"),
                lead_status="customer",
                last_product_id=str(product_id) if product_id else None,
            )
        return Command(
            update={
                **update,
                "order_id": order.get("id"),
                "order_pending_confirm": False,
                "awaiting_order_fields": [],
                "lead_status": "customer",
                "response": (
                    f"Order created successfully. Order ID: {order.get('id')}. "
                    f"Total: {order.get('currency')} {order.get('total_amount')}."
                ),
                "reply_hint": (
                    "Confirm the order was placed successfully. Share order id and "
                    "total from facts. Thank them warmly."
                ),
            },
            goto="generate_response",
        )
    except Exception as exc:
        return Command(
            update={
                **update,
                "error": str(exc),
                "order_pending_confirm": False,
                "response": f"Order creation failed: {exc}",
                "reply_hint": (
                    "Apologize that the order could not be created. Explain the issue "
                    "briefly from facts and offer human help. Never claim success."
                ),
            },
            goto="generate_response",
        )
