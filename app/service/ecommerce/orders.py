"""Instagram e-commerce orders (Supabase)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.connection import get_supabase
from app.service.ecommerce.products import check_product_availability, get_product

ORDERS = "ig_orders"
ITEMS = "ig_order_items"


def _rows(data: list[Any] | None) -> list[dict[str, Any]]:
    return [r for r in (data or []) if isinstance(r, dict)]


def _first(data: list[Any] | None) -> dict[str, Any] | None:
    rows = _rows(data)
    return rows[0] if rows else None


async def create_order(
    *,
    company_id: str,
    customer_id: str | None,
    thread_id: str | None,
    items: list[dict[str, Any]],
    shipping: dict[str, Any],
    payment_method: str = "cod",
) -> dict[str, Any]:
    """Create order only after explicit customer confirmation + stock check."""
    company_id = (company_id or "").strip()
    if not company_id:
        raise ValueError("company_id is required")
    if not items:
        raise ValueError("order items required")

    line_rows: list[dict[str, Any]] = []
    total = 0.0
    currency = "PKR"

    for item in items:
        product_id = str(item.get("product_id") or "").strip()
        product = await get_product(company_id=company_id, product_id=product_id)
        if not product:
            raise ValueError(f"Product not found: {product_id}")

        size = item.get("size")
        color = item.get("color")
        qty = int(item.get("quantity") or 1)
        avail = await check_product_availability(
            company_id=company_id,
            product_id=product_id,
            variant_id=item.get("variant_id"),
            size=size,
            color=color,
        )
        if avail.get("status") == "out_of_stock":
            raise ValueError(
                f"{product.get('name')} is out of stock for the selected options."
            )

        unit = float(product.get("sale_price") or product.get("price") or 0)
        currency = str(product.get("currency") or currency)
        total += unit * qty
        variant = avail.get("variant") or {}
        line_rows.append(
            {
                "company_id": company_id,
                "product_id": product_id,
                "variant_id": variant.get("id") or item.get("variant_id"),
                "product_name": product.get("name"),
                "size": size or variant.get("size"),
                "color": color or variant.get("color"),
                "quantity": qty,
                "unit_price": unit,
            }
        )

    order_payload = {
        "company_id": company_id,
        "customer_id": customer_id,
        "thread_id": thread_id,
        "status": "confirmed",
        "total_amount": total,
        "currency": currency,
        "payment_method": payment_method,
        "shipping_name": shipping.get("name"),
        "shipping_phone": shipping.get("phone"),
        "shipping_city": shipping.get("city"),
        "shipping_address": shipping.get("address"),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    order_result = get_supabase().table(ORDERS).insert(order_payload).execute()
    order = _first(order_result.data)
    if not order:
        raise RuntimeError("Failed to create order")

    order_id = order["id"]
    for line in line_rows:
        line["order_id"] = order_id
    get_supabase().table(ITEMS).insert(line_rows).execute()

    for line in line_rows:
        vid = line.get("variant_id")
        if not vid:
            continue
        try:
            current = (
                get_supabase()
                .table("ig_product_variants")
                .select("stock_quantity")
                .eq("id", vid)
                .limit(1)
                .execute()
            )
            row = _first(current.data)
            if not row:
                continue
            new_qty = max(0, int(row.get("stock_quantity") or 0) - int(line["quantity"]))
            get_supabase().table("ig_product_variants").update(
                {"stock_quantity": new_qty}
            ).eq("id", vid).execute()
        except Exception as exc:
            print(f"[create_order] stock decrement skipped: {exc}")

    order["items"] = line_rows
    return order


async def get_order(*, company_id: str, order_id: str) -> dict[str, Any] | None:
    result = (
        get_supabase()
        .table(ORDERS)
        .select("*")
        .eq("company_id", company_id)
        .eq("id", order_id)
        .limit(1)
        .execute()
    )
    order = _first(result.data)
    if not order:
        return None
    items = (
        get_supabase()
        .table(ITEMS)
        .select("*")
        .eq("order_id", order_id)
        .execute()
    )
    order["items"] = _rows(items.data)
    return order
