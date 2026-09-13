"""Supabase-backed short-term memory for the aesthetic WhatsApp agent.

Redis Cloud Essentials has a tiny connection limit; LangGraph's Redis
checkpointer (redisvl indexes + pool) exhausts it within a few turns.
Persisting booking slots here uses the existing Supabase client instead.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.connection import get_supabase
from app.agents.aesthetic.utils.state_coerce import (
    coerce_classification,
    coerce_plan,
)

TABLE = "agent_thread_state"
AGENT = "aesthetic"

# Fields that must survive across WhatsApp turns.
_PERSIST_KEYS = (
    "patient_name",
    "phone_number",
    "company_name",
    "treatment",
    "current_appointment_date",
    "current_appointment_time",
    "new_appointment_date",
    "new_appointment_time",
    "preferred_appointment_time",
    "awaiting_booking_confirm",
    "appointment_status",
    "appointment",
    "takeover_state",
    "classification",
    "conversation_plan",
)


def _jsonable(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def snapshot_for_stm(state: dict[str, Any]) -> dict[str, Any]:
    """Extract only the booking-continuity fields from a final graph state."""
    out: dict[str, Any] = {}
    for key in _PERSIST_KEYS:
        if key not in state:
            continue
        out[key] = _jsonable(state.get(key))
    return out


def merge_stm_into_state(
    payload: dict[str, Any],
    stm: dict[str, Any],
) -> dict[str, Any]:
    """Fill blank inbound fields from saved STM (inbound message always wins)."""
    merged = dict(payload)
    for key, value in (stm or {}).items():
        if key not in _PERSIST_KEYS:
            continue
        existing = merged.get(key)
        if existing is None or (isinstance(existing, str) and not str(existing).strip()):
            if key == "classification":
                merged[key] = coerce_classification(value) or value
            elif key == "conversation_plan":
                merged[key] = coerce_plan(value) or value
            else:
                merged[key] = value
    return merged


async def load_thread_stm(thread_id: str | None) -> dict[str, Any]:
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
        if not rows or not isinstance(rows[0], dict):
            return {}
        state = rows[0].get("state")
        return state if isinstance(state, dict) else {}
    except Exception as exc:
        print(f"[load_thread_stm] {exc}")
        return {}


async def save_thread_stm(thread_id: str | None, state: dict[str, Any]) -> None:
    tid = (thread_id or "").strip()
    if not tid:
        return
    snapshot = snapshot_for_stm(state)
    if not snapshot:
        return
    payload = {
        "thread_id": tid,
        "agent": AGENT,
        "state": snapshot,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        get_supabase().table(TABLE).upsert(payload, on_conflict="thread_id").execute()
    except Exception as exc:
        print(
            f"[save_thread_stm] {exc}. "
            "Ensure scripts/migrations/015_agent_thread_state.sql was applied."
        )
