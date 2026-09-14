from __future__ import annotations
from langgraph.types import Command
from app.schema.instagram.sales_state import InstagramSalesState
from app.service.ecommerce.messages import save_ig_message


async def save_inbound(state: InstagramSalesState) -> Command:
    """Optional: inbound already saved by webhook; no-op friendly."""
    return Command(update={}, goto="load_context")


async def save_outbound(state: InstagramSalesState) -> Command:
    reply = str(state.get("final_reply") or "").strip()
    if not reply:
        return Command(update={}, goto="send_reply")

    try:
        await save_ig_message(
            company_id=str(state.get("company_id") or ""),
            thread_id=str(state.get("thread_id") or ""),
            instagram_user_id=str(state.get("instagram_user_id") or ""),
            sender="AI",
            message=reply,
            intent=state.get("intent"),
            human_handoff=bool(state.get("human_handoff")),
            agent_paused=bool(state.get("agent_paused")),
            metadata={
                "order_id": state.get("order_id"),
                "selected_product_id": state.get("selected_product_id"),
            },
        )
    except Exception as exc:
        print(f"[save_outbound] {exc}")
    return Command(update={}, goto="send_reply")
