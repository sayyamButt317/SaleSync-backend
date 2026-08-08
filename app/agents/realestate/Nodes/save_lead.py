import logging
import uuid

from langgraph.types import Command

log = logging.getLogger("realestate.save_lead")

from app.agents.realestate.state.agentstate import RealEstateState
from app.config.credentials_config import config
from app.db.connection import get_supabase


async def SaveLeadNode(state: RealEstateState) -> Command:
    lead_id = str(uuid.uuid4())
    payload = {
        "lead_id": lead_id,
        "company_id": state.get("company_id"),
        "buyer_name": state.get("customer_name"),
        "phone_number": state.get("phone_number") or state.get("session_id"),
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

    log.info("Saving lead | id=%s | tier=%s | matches=%d", lead_id, payload.get("lead_tier"), payload.get("matched_count"))
    try:
        supabase = get_supabase()
        supabase.table(config.SUPABASE_TABLE_QUALIFIED_LEADS).insert(payload).execute()
        log.info("Lead saved successfully")
        return Command(update={"lead_id": lead_id}, goto="generate_response")
    except Exception as exc:
        log.error("Lead save failed: %s", exc)
        return Command(
            update={"lead_id": lead_id, "error": str(exc)},
            goto="generate_response",
        )
