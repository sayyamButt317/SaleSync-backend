"""Load customer + history + handoff flags before routing."""

from __future__ import annotations

from langgraph.types import Command

from app.schema.instagram.sales_state import InstagramSalesState
from app.service.ecommerce.customers import create_customer, get_customer
from app.service.ecommerce.messages import get_recent_messages, is_agent_paused


async def load_context(state: InstagramSalesState) -> Command:
    company_id = str(state.get("company_id") or "").strip()
    ig_user = str(state.get("instagram_user_id") or "").strip()
    thread_id = str(state.get("thread_id") or f"{company_id}:{ig_user}").strip()

    if await is_agent_paused(thread_id):
        return Command(
            update={
                "thread_id": thread_id,
                "agent_paused": True,
                "human_handoff": True,
                "final_reply": "",
                "response": "",
            },
            goto="save_outbound",
        )

    customer = await get_customer(company_id=company_id, instagram_user_id=ig_user)
    if not customer:
        customer = await create_customer(
            company_id=company_id,
            instagram_user_id=ig_user,
            username=state.get("customer_username"),
            name=state.get("customer_name"),
        )

    history = await get_recent_messages(thread_id, limit=10)
    update = {
        "thread_id": thread_id,
        "customer_id": str(customer.get("id")) if customer else None,
        "customer_name": customer.get("name") or state.get("customer_name"),
        "customer_phone": customer.get("phone") or state.get("customer_phone"),
        "lead_status": customer.get("lead_status") or "new_lead",
        "conversation_history": history,
        "agent_paused": False,
    }
    return Command(update=update, goto="intent_classifier")
