"""Seed clinic_services with sample priced treatments for local testing."""

from __future__ import annotations

import json

from dotenv import load_dotenv

load_dotenv()

from app.config.credentials_config import config
from app.db.connection import get_supabase

SERVICES = [
    {
        "name": "Botox",
        "aliases": ["botox", "anti wrinkle", "anti-wrinkle"],
        "category": "Injectables",
        "price": 25000,
        "currency": "PKR",
        "duration_minutes": 30,
        "description": "Anti-wrinkle injections for forehead, frown lines, and crows feet",
    },
    {
        "name": "PRP",
        "aliases": ["prp", "vampire facial", "platelet rich plasma"],
        "category": "Skin",
        "price": 18000,
        "currency": "PKR",
        "duration_minutes": 60,
        "description": "Platelet-rich plasma for skin rejuvenation and hair",
    },
    {
        "name": "HydraFacial",
        "aliases": ["hydrafacial", "hydra facial", "facial"],
        "category": "Facial",
        "price": 12000,
        "currency": "PKR",
        "duration_minutes": 45,
        "description": "Deep cleansing and hydrating facial for glow and congestion",
    },
    {
        "name": "Chemical Peel",
        "aliases": ["peel", "acne peel", "acne scars", "acne", "scars"],
        "category": "Skin",
        "price": 15000,
        "currency": "PKR",
        "duration_minutes": 40,
        "description": "Helps with acne, acne scars, texture, and pigmentation",
    },
    {
        "name": "Microneedling",
        "aliases": ["micro needling", "dermapen", "acne scars", "scars"],
        "category": "Skin",
        "price": 20000,
        "currency": "PKR",
        "duration_minutes": 50,
        "description": "Stimulates collagen for acne scars and skin texture",
    },
    {
        "name": "Laser Hair Removal",
        "aliases": ["laser", "hair removal", "lhr"],
        "category": "Laser",
        "price": 8000,
        "currency": "PKR",
        "duration_minutes": 30,
        "description": "Laser hair reduction per session (area-dependent)",
    },
    {
        "name": "Dermal Fillers",
        "aliases": ["filler", "fillers", "lip filler", "lips"],
        "category": "Injectables",
        "price": 35000,
        "currency": "PKR",
        "duration_minutes": 45,
        "description": "Volume restoration for lips, cheeks, and facial contours",
    },
]

CLINICS = [
    {"company_name": "Marina AI", "company_id": None},
    {
        "company_name": "Aesthetica",
        "company_id": "7b048a5d-87ce-4500-90e4-30958778f28c",
    },
]


def main() -> None:
    sb = get_supabase()
    table = config.SUPABASE_TABLE_CLINIC_SERVICES

    existing = (
        sb.table(table)
        .select("id, company_name, name")
        .in_("company_name", [c["company_name"] for c in CLINICS])
        .execute()
    )
    have = {
        (str(r.get("company_name")), str(r.get("name")))
        for r in (existing.data or [])
        if isinstance(r, dict)
    }

    rows: list[dict] = []
    for clinic in CLINICS:
        for service in SERVICES:
            key = (clinic["company_name"], service["name"])
            if key in have:
                continue
            row = dict(service)
            row["company_name"] = clinic["company_name"]
            row["company_id"] = clinic["company_id"]
            row["is_active"] = True
            rows.append(row)

    if not rows:
        print("Nothing to insert; services already present.")
    else:
        result = sb.table(table).insert(rows).execute()
        print(f"Inserted {len(result.data or [])} services.")

    check = (
        sb.table(table)
        .select("company_name, name, price, currency")
        .order("company_name")
        .order("name")
        .execute()
    )
    print(json.dumps(check.data, ensure_ascii=True, default=str, indent=2))


if __name__ == "__main__":
    main()
