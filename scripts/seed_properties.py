"""Seed sample properties linked by company UUID.

For each brand_name in COMPANIES:
  - Looks up its id in businessDetails (by brand_name).
  - Creates the business row if it doesn't exist yet.
  - Inserts properties for that company using company_id (UUID).

Existing properties that have no company_id are deleted first to keep the
table clean. Safe to re-run — skips (company_id, location) pairs already in DB.

Usage:
    py scripts/seed_properties.py
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config.credentials_config import config   # noqa: E402
from app.db.connection import get_supabase          # noqa: E402
from app.utils.embeddings import embed_text, property_to_text  # noqa: E402

# ── Business definitions ──────────────────────────────────────────────────────
COMPANIES = [
    {"brand_name": "DemoRealty",                "niche": "real_estate"},
    {"brand_name": "Hammad Group of companies", "niche": "real_estate"},
]

# ── Property seed data (company_name used only as a lookup key here) ──────────
PROPERTIES = [
    # DemoRealty
    {"_company": "DemoRealty", "property_type": "Apartment", "bedrooms": "1",      "area": "Dubai Marina",        "location": "Marina Gate Tower 1",          "price": 950000,   "status": "available", "description": "Modern 1BR with sea view and balcony. High floor, fully fitted kitchen."},
    {"_company": "DemoRealty", "property_type": "Apartment", "bedrooms": "2",      "area": "Dubai Marina",        "location": "Marina Walk Tower B",           "price": 1750000,  "status": "available", "description": "Spacious 2BR with marina view, parking included, ready to move in."},
    {"_company": "DemoRealty", "property_type": "Apartment", "bedrooms": "2",      "area": "Dubai Marina",        "location": "Cayan Tower",                   "price": 1950000,  "status": "available", "description": "Iconic twisted tower, 2BR with panoramic sea and skyline views."},
    {"_company": "DemoRealty", "property_type": "Apartment", "bedrooms": "3",      "area": "Downtown Dubai",      "location": "Burj Vista Tower 1",            "price": 3200000,  "status": "available", "description": "3BR with direct Burj Khalifa and fountain views. Premium finishing."},
    {"_company": "DemoRealty", "property_type": "Studio",    "bedrooms": "studio", "area": "Jumeirah Village Circle", "location": "Belgravia 2",               "price": 520000,   "status": "available", "description": "Cozy studio ideal for first-time buyers or investors. Low service charge."},
    {"_company": "DemoRealty", "property_type": "Villa",     "bedrooms": "4",      "area": "Arabian Ranches",     "location": "Savannah Cluster",              "price": 4800000,  "status": "available", "description": "4BR villa with private pool, landscaped garden, 2 parking spaces."},
    {"_company": "DemoRealty", "property_type": "Apartment", "bedrooms": "1",      "area": "Business Bay",        "location": "Executive Tower D",             "price": 880000,   "status": "available", "description": "1BR in the heart of Business Bay, canal view, metro access nearby."},
    {"_company": "DemoRealty", "property_type": "Apartment", "bedrooms": "2",      "area": "JBR",                 "location": "Murjan Tower 4",                "price": 1900000,  "status": "available", "description": "Beachfront 2BR in Jumeirah Beach Residence. Walking distance to The Walk."},
    # Hammad Group
    {"_company": "Hammad Group of companies", "property_type": "Apartment", "bedrooms": "2",      "area": "Dubai Marina",        "location": "Sunrise Bay Tower",             "price": 1600000,  "status": "available", "description": "Bright 2BR with open kitchen, gym and pool access, near tram station."},
    {"_company": "Hammad Group of companies", "property_type": "Apartment", "bedrooms": "3",      "area": "Palm Jumeirah",       "location": "Shoreline Apartments Block 4",  "price": 4500000,  "status": "available", "description": "Luxurious 3BR on the Palm trunk with private beach access."},
    {"_company": "Hammad Group of companies", "property_type": "Studio",    "bedrooms": "studio", "area": "Dubai Silicon Oasis", "location": "Cedar Tower",                   "price": 410000,   "status": "available", "description": "Affordable studio perfect for young professionals. Fully equipped."},
    {"_company": "Hammad Group of companies", "property_type": "Villa",     "bedrooms": "5",      "area": "Emirates Hills",      "location": "Sector E",                      "price": 12000000, "status": "available", "description": "5BR luxury villa with golf course view, private pool, smart home system."},
]


async def _get_or_create_company(supabase, brand_name: str, niche: str) -> str:
    """Return the UUID of the business, creating it in businessDetails if absent."""
    resp = (
        supabase.table(config.SUPABASE_TABLE_BUSINESS_DETAILS)
        .select("id")
        .eq("brand_name", brand_name)
        .limit(1)
        .execute()
    )
    if resp.data:
        return resp.data[0]["id"]

    insert_resp = (
        supabase.table(config.SUPABASE_TABLE_BUSINESS_DETAILS)
        .insert({"brand_name": brand_name, "niche": niche})
        .execute()
    )
    company_id = insert_resp.data[0]["id"]
    print(f"  [created business] {brand_name} → {company_id}")
    return company_id


async def seed():
    supabase = get_supabase()
    table = config.SUPABASE_TABLE_PROPERTIES

    # Step 1: remove old rows that have no company_id (pre-migration seed data).
    old = supabase.table(table).select("property_id").is_("company_id", "null").execute()
    if old.data:
        ids = [r["property_id"] for r in old.data]
        supabase.table(table).delete().in_("property_id", ids).execute()
        print(f"  Removed {len(ids)} old property rows (no company_id).\n")

    # Step 2: resolve company UUIDs.
    company_ids: dict[str, str] = {}
    for co in COMPANIES:
        cid = await _get_or_create_company(supabase, co["brand_name"], co["niche"])
        company_ids[co["brand_name"]] = cid
        print(f"  {co['brand_name']} → {cid}")
    print()

    # Step 3: fetch existing (company_id, location) to skip duplicates.
    existing_resp = supabase.table(table).select("company_id, location").execute()
    existing = {(r["company_id"], r["location"]) for r in (existing_resp.data or [])}

    inserted = skipped = 0
    for prop in PROPERTIES:
        company_id = company_ids[prop["_company"]]
        key = (company_id, prop["location"])

        if key in existing:
            print(f"  skip  {prop['_company']} / {prop['location']}")
            skipped += 1
            continue

        row = {k: v for k, v in prop.items() if k != "_company"}
        row["company_id"] = company_id

        text = property_to_text(row)
        print(f"  embed {prop['_company']} / {prop['location']} ...")
        row["embedding"] = await embed_text(text)

        supabase.table(table).insert(row).execute()
        print(f"  [OK]  inserted")
        inserted += 1

    print(f"\nDone. {inserted} inserted, {skipped} skipped.")
    print("\nCompany UUIDs (use these as company_id when chatting or adding properties):")
    for name, cid in company_ids.items():
        print(f"  {name}: {cid}")


if __name__ == "__main__":
    asyncio.run(seed())
