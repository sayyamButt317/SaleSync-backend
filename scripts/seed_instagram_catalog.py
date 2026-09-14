from __future__ import annotations
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import config
from app.db.connection import get_supabase

COMPANY_ID = config.DEFAULT_COMPANY_NAME  # e.g. Marina AI / demo brand


def _dict_rows(data: object) -> list[dict[str, object]]:
    if not isinstance(data, list):
        return []
    return [row for row in data if isinstance(row, dict)]


PRODUCTS = [
    {
        "name": "Noir Evening Dress",
        "description": "Elegant black evening dress with subtle embellishment.",
        "category": "Dresses",
        "price": 7200,
        "currency": "PKR",
        "colors": ["Black"],
        "sizes": ["S", "M", "L"],
        "material": "Premium satin",
        "occasion": "wedding",
        "style": "elegant",
        "tags": ["black", "evening", "wedding"],
        "sku": "DRS-NOIR-001",
        "variants": [
            {"size": "S", "color": "Black", "stock_quantity": 3},
            {"size": "M", "color": "Black", "stock_quantity": 7},
            {"size": "L", "color": "Black", "stock_quantity": 2},
        ],
    },
    {
        "name": "Black Satin Dress",
        "description": "Minimal black satin midi dress.",
        "category": "Dresses",
        "price": 6500,
        "currency": "PKR",
        "colors": ["Black"],
        "sizes": ["S", "M", "L"],
        "material": "Satin",
        "occasion": "party",
        "style": "minimal",
        "tags": ["black", "satin"],
        "sku": "DRS-SAT-002",
        "variants": [
            {"size": "S", "color": "Black", "stock_quantity": 4},
            {"size": "M", "color": "Black", "stock_quantity": 5},
            {"size": "L", "color": "Black", "stock_quantity": 1},
        ],
    },
    {
        "name": "Classic Black Maxi",
        "description": "Flowing black maxi for formal evenings.",
        "category": "Dresses",
        "price": 7800,
        "currency": "PKR",
        "colors": ["Black"],
        "sizes": ["S", "M", "L", "XL"],
        "material": "Chiffon",
        "occasion": "wedding",
        "style": "classic",
        "tags": ["black", "maxi"],
        "sku": "DRS-MAX-003",
        "variants": [
            {"size": "S", "color": "Black", "stock_quantity": 2},
            {"size": "M", "color": "Black", "stock_quantity": 4},
            {"size": "L", "color": "Black", "stock_quantity": 3},
            {"size": "XL", "color": "Black", "stock_quantity": 2},
        ],
    },
    {
        "name": "Blush Embellished Dress",
        "description": "Heavily embellished blush dress for weddings.",
        "category": "Dresses",
        "price": 12500,
        "currency": "PKR",
        "colors": ["Blush", "Pink"],
        "sizes": ["S", "M", "L"],
        "material": "Net with embellishment",
        "occasion": "wedding",
        "style": "embellished",
        "tags": ["wedding", "blush"],
        "sku": "DRS-BLUSH-004",
        "variants": [
            {"size": "S", "color": "Blush", "stock_quantity": 2},
            {"size": "M", "color": "Blush", "stock_quantity": 3},
            {"size": "L", "color": "Blush", "stock_quantity": 2},
        ],
    },
]


async def main() -> None:
    db = get_supabase()
    print(f"Seeding catalog for company_id={COMPANY_ID!r}")

    # Optional connection row for default IG business id
    try:
        db.table("instagram_connections").upsert(
            {
                "company_id": None,
                "company_name": COMPANY_ID,
                "ig_business_account_id": "17841477392364619",
                "is_active": True,
            },
            on_conflict="ig_business_account_id",
        ).execute()
    except Exception as exc:
        print(f"connection upsert skipped: {exc}")

    db.table("ig_agent_configs").upsert(
        {
            "company_id": COMPANY_ID,
            "agent_name": "Sales Assistant",
            "currency": "PKR",
            "cod_enabled": True,
            "order_enabled": True,
        },
        on_conflict="company_id",
    ).execute()

    for raw in PRODUCTS:
        item = dict(raw)
        variants = item.pop("variants")
        sku = item["sku"]
        existing = (
            db.table("ig_products")
            .select("id")
            .eq("company_id", COMPANY_ID)
            .eq("sku", sku)
            .limit(1)
            .execute()
        )
        rows = _dict_rows(existing.data)
        if rows:
            product_id = str(rows[0].get("id") or "")
            print(f"exists {item['name']} -> {product_id}")
        else:
            payload = {"company_id": COMPANY_ID, "status": "active", **item}
            created = db.table("ig_products").insert(payload).execute()
            created_rows = _dict_rows(created.data)
            if not created_rows:
                raise RuntimeError(f"Failed to create product {item['name']}")
            product_id = str(created_rows[0].get("id") or "")
            print(f"created {item['name']} -> {product_id}")

        if not product_id:
            raise RuntimeError(f"Missing product_id for {item['name']}")

        db.table("ig_product_variants").delete().eq("product_id", product_id).execute()
        for v in variants:
            db.table("ig_product_variants").insert(
                {
                    "company_id": COMPANY_ID,
                    "product_id": product_id,
                    "size": v["size"],
                    "color": v["color"],
                    "stock_quantity": v["stock_quantity"],
                    "status": "active",
                    "sku": f"{sku}-{v['size']}",
                }
            ).execute()

    print("Done.")


if __name__ == "__main__":
    asyncio.run(main())
