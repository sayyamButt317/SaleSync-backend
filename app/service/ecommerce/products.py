"""Product catalog + inventory for Instagram e-commerce agent (Supabase)."""

from __future__ import annotations

from typing import Any

from app.db.connection import get_supabase

PRODUCTS = "ig_products"
VARIANTS = "ig_product_variants"


def _rows(data: list[Any] | None) -> list[dict[str, Any]]:
    return [r for r in (data or []) if isinstance(r, dict)]


def _first(data: list[Any] | None) -> dict[str, Any] | None:
    rows = _rows(data)
    return rows[0] if rows else None


def _effective_price(row: dict[str, Any]) -> float:
    sale = row.get("sale_price")
    price = row.get("price")
    try:
        if sale is not None and float(sale) > 0:
            return float(sale)
        return float(price or 0)
    except (TypeError, ValueError):
        return 0.0


async def search_products(
    *,
    company_id: str,
    query: str | None = None,
    category: str | None = None,
    color: str | None = None,
    size: str | None = None,
    max_price: float | None = None,
    min_price: float | None = None,
    occasion: str | None = None,
    style: str | None = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Tenant-scoped catalog search. Never call without company_id."""
    company_id = (company_id or "").strip()
    if not company_id:
        return []

    result = (
        get_supabase()
        .table(PRODUCTS)
        .select("*")
        .eq("company_id", company_id)
        .eq("status", "active")
        .limit(80)
        .execute()
    )
    products = _rows(result.data)
    q = (query or "").strip().lower()
    category_l = (category or "").strip().lower()
    color_l = (color or "").strip().lower()
    size_l = (size or "").strip().lower()
    occasion_l = (occasion or "").strip().lower()
    style_l = (style or "").strip().lower()

    matched: list[dict[str, Any]] = []
    for row in products:
        name = str(row.get("name") or "").lower()
        desc = str(row.get("description") or "").lower()
        cat = str(row.get("category") or "").lower()
        tags = [str(t).lower() for t in (row.get("tags") or [])]
        colors = [str(c).lower() for c in (row.get("colors") or [])]
        sizes = [str(s).lower() for s in (row.get("sizes") or [])]
        occ = str(row.get("occasion") or "").lower()
        sty = str(row.get("style") or "").lower()
        price = _effective_price(row)

        if category_l and category_l not in cat and category_l not in name:
            continue
        if color_l and color_l not in colors and color_l not in name:
            continue
        if size_l and size_l not in sizes:
            continue
        if occasion_l and occasion_l not in occ and occasion_l not in tags and occasion_l not in desc:
            continue
        if style_l and style_l not in sty and style_l not in tags and style_l not in desc:
            continue
        if max_price is not None and price > max_price:
            continue
        if min_price is not None and price < min_price:
            continue
        if q:
            blob = " ".join([name, desc, cat, occ, sty, *tags, *colors])
            tokens = [t for t in q.replace(",", " ").split() if len(t) > 1]
            if tokens and not any(t in blob for t in tokens):
                continue

        matched.append(row)

    matched.sort(key=_effective_price)
    return matched[: max(1, min(limit, 10))]


async def get_product(*, company_id: str, product_id: str) -> dict[str, Any] | None:
    company_id = (company_id or "").strip()
    product_id = (product_id or "").strip()
    if not company_id or not product_id:
        return None
    result = (
        get_supabase()
        .table(PRODUCTS)
        .select("*")
        .eq("company_id", company_id)
        .eq("id", product_id)
        .limit(1)
        .execute()
    )
    return _first(result.data)


async def get_product_variants(
    *,
    company_id: str,
    product_id: str,
) -> list[dict[str, Any]]:
    company_id = (company_id or "").strip()
    product_id = (product_id or "").strip()
    if not company_id or not product_id:
        return []
    result = (
        get_supabase()
        .table(VARIANTS)
        .select("*")
        .eq("company_id", company_id)
        .eq("product_id", product_id)
        .eq("status", "active")
        .execute()
    )
    return _rows(result.data)


async def check_product_availability(
    *,
    company_id: str,
    product_id: str,
    variant_id: str | None = None,
    size: str | None = None,
    color: str | None = None,
) -> dict[str, Any]:
    """Return stock status: in_stock | low_stock | out_of_stock | unknown."""
    variants = await get_product_variants(company_id=company_id, product_id=product_id)
    if not variants:
        product = await get_product(company_id=company_id, product_id=product_id)
        if not product:
            return {"status": "unknown", "quantity": 0, "variant": None}
        return {
            "status": "in_stock",
            "quantity": None,
            "variant": None,
            "note": "No variant rows; product exists as active.",
        }

    filtered = variants
    if variant_id:
        filtered = [v for v in filtered if str(v.get("id")) == variant_id]
    if size:
        size_l = size.strip().lower()
        filtered = [
            v for v in filtered if str(v.get("size") or "").strip().lower() == size_l
        ]
    if color:
        color_l = color.strip().lower()
        filtered = [
            v
            for v in filtered
            if str(v.get("color") or "").strip().lower() == color_l
        ]

    if not filtered:
        return {"status": "out_of_stock", "quantity": 0, "variant": None}

    qty = sum(int(v.get("stock_quantity") or 0) for v in filtered)
    best = max(filtered, key=lambda v: int(v.get("stock_quantity") or 0))
    if qty <= 0:
        status = "out_of_stock"
    elif qty <= 3:
        status = "low_stock"
    else:
        status = "in_stock"
    return {"status": status, "quantity": qty, "variant": best}


def format_product_line(row: dict[str, Any], *, index: int | None = None) -> str:
    name = str(row.get("name") or "Product").strip()
    currency = str(row.get("currency") or "PKR").strip()
    price = _effective_price(row)
    sale = row.get("sale_price")
    base = row.get("price")
    price_txt = f"{currency} {price:g}"
    if sale is not None and base is not None and float(sale) < float(base):
        price_txt = f"{currency} {float(sale):g} (was {float(base):g})"
    sizes = ", ".join(str(s) for s in (row.get("sizes") or []) if s)
    prefix = f"{index}. " if index is not None else ""
    line = f"{prefix}{name} — {price_txt}"
    if sizes:
        line += f" | sizes: {sizes}"
    return line
