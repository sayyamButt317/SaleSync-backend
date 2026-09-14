"""Supabase STM for Instagram sales agent booking/cart continuity."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.connection import get_supabase

TABLE = "agent_thread_state"
AGENT = "instagram_sales"

_PERSIST = (
    "company_id",
    "company_name",
    "customer_id",
    "customer_name",
    "customer_phone",
    "intent",
    "product_query",
    "category",
    "max_price",
    "min_price",
    "occasion",
    "style",
    "selected_product_id",
    "selected_product_name",
    "selected_variant_id",
    "selected_index",
    "size",
    "color",
    "quantity",
    "cart",
    "order_id",
    "order_pending_confirm",
    "shipping_city",
    "shipping_address",
    "payment_method",
    "matched_products",
    "lead_status",
    "human_handoff",
    "awaiting_order_fields",
)


def snapshot(state: dict[str, Any]) -> dict[str, Any]:
    return {k: state.get(k) for k in _PERSIST if k in state}


def merge_stm(payload: dict[str, Any], stm: dict[str, Any]) -> dict[str, Any]:
    merged = dict(payload)
    for key, value in (stm or {}).items():
        if key not in _PERSIST:
            continue
        existing = merged.get(key)
        if existing is None or (isinstance(existing, str) and not str(existing).strip()):
            merged[key] = value
        if key in {"matched_products", "cart"} and not existing:
            merged[key] = value
    return merged


async def load_stm(thread_id: str | None) -> dict[str, Any]:
    tid = (thread_id or "").strip()
    if not tid:
        return {}
    try:
        result = (
            get_supabase()
            .table(TABLE)
            .select("state")
            .eq("thread_id", tid)
            .eq("agent", AGENT)
            .limit(1)
            .execute()
        )
        rows = result.data or []
        if rows and isinstance(rows[0], dict) and isinstance(rows[0].get("state"), dict):
            return rows[0]["state"]
    except Exception as exc:
        print(f"[ig_stm.load] {exc}")
    return {}


async def save_stm(thread_id: str | None, state: dict[str, Any]) -> None:
    tid = (thread_id or "").strip()
    if not tid:
        return
    snap = snapshot(state)
    try:
        get_supabase().table(TABLE).upsert(
            {
                "thread_id": tid,
                "agent": AGENT,
                "state": snap,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            on_conflict="thread_id",
        ).execute()
    except Exception as exc:
        print(f"[ig_stm.save] {exc}")
