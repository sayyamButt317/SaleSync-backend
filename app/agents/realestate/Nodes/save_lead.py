import uuid

from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState
from app.config.credentials_config import config
from app.db.connection import get_supabase


async def SaveLeadNode(state: RealEstateState) -> Command:
    lead_id = str(uuid.uuid4())
    payload = {
        "lead_id": lead_id,
        "company_name": state.get("company_name"),
        "buyer_name": state.get("customer_name"),
        "phone_number": state.get("phone_number") or state.get("thread_id"),
        "language": state.get("language", "en"),
        "budget": state.get("budget"),
        "investor_type": state.get("investor_type"),
        "bedrooms": state.get("bedrooms"),
        "area": state.get("area"),
        "move_timeline": state.get("move_timeline"),
        "financing": state.get("financing"),
        "lead_tier": state.get("lead_tier"),
        "lead_score": state.get("lead_score"),
        "matched_count": len(state.get("matched_properties") or []),
    }

    try:
        supabase = get_supabase()
        supabase.table(config.SUPABASE_TABLE_QUALIFIED_LEADS).insert(payload).execute()
        return Command(update={"lead_id": lead_id}, goto="generate_response")
    except Exception as exc:
        print(f"[SaveLeadNode] save failed: {exc}")
        # Non-fatal: still respond to the buyer even if persistence failed.
        return Command(
            update={"lead_id": lead_id, "error": str(exc)},
            goto="generate_response",
        )
