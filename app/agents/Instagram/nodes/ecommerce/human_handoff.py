from __future__ import annotations
from langgraph.types import Command
from app.schema.instagram.sales_state import InstagramSalesState
from app.service.ecommerce.messages import set_handoff


async def human_handoff(state: InstagramSalesState) -> Command:
    thread_id = str(state.get("thread_id") or "")
    company_id = str(state.get("company_id") or "")
    try:
        await set_handoff(thread_id, company_id=company_id, agent_paused=True)
    except Exception as exc:
        print(f"[human_handoff] {exc}")

    return Command(
        update={
            "human_handoff": True,
            "agent_paused": True,
            "response": "Human handoff requested.",
            "reply_hint": (
                "Acknowledge warmly that you'll connect them with a team member. "
                "Keep it short. Do not continue selling."
            ),
        },
        goto="generate_response",
    )
