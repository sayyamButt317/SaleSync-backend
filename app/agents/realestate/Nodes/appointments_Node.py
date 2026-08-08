from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState
from app.config.credentials_config import config
from app.db.connection import get_supabase


async def BookViewingNode(state: RealEstateState) -> Command:
    matches = state.get("matched_properties") or []
    top = matches[0] if matches else {}

    appointment = {
        "companyname": state.get("company_name"),
        "customer_name": state.get("customer_name"),
        "customer_phone": state.get("phone_number") or state.get("thread_id"),
        "property_id": top.get("property_id"),
        "service": "property_viewing",
        "status": "requested",
    }

    try:
        supabase = get_supabase()
        supabase.table(config.SUPABASE_TABLE_APPOINTMENT).insert(appointment).execute()
        return Command(
            update={"appointment_status": "requested"},
            goto="generate_response",
        )
    except Exception as exc:
        print(f"[BookViewingNode] booking failed: {exc}")
        return Command(
            update={"appointment_status": "failed", "error": str(exc)},
            goto="generate_response",
        )
