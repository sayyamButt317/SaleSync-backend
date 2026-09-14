"""Instagram e-commerce sales agent entrypoint (Supabase STM + catalog)."""
from __future__ import annotations
from typing import Any, cast
from app.agents.Instagram.graph.instagram_graph import instagram_graph
from app.agents.Instagram.memory.supabase_stm import load_stm, merge_stm, save_stm
from app.config import config
from app.schema.instagram.sales_state import InstagramSalesState
from app.service.ecommerce.messages import (
    is_agent_paused,
    resolve_company_id,
    save_ig_message,
)


def _thread_id(company_id: str, instagram_user_id: str) -> str:
    return f"{company_id}:{instagram_user_id}"


async def instagram_sales_agent(payload: dict[str, Any]) -> str:
    """Main invoke used by the Instagram webhook."""
    ig_user = str(
        payload.get("instagram_user_id")
        or payload.get("thread_id")
        or payload.get("psid")
        or ""
    ).strip()
    ig_business = payload.get("ig_business_account_id") or payload.get("recipient_id")
    company_id, company_name = await resolve_company_id(
        str(ig_business) if ig_business else None
    )
    if payload.get("company_id"):
        company_id = str(payload["company_id"]).strip()
    company_name = payload.get("company_name") or company_name or config.DEFAULT_COMPANY_NAME

    thread_id = str(payload.get("conversation_thread_id") or _thread_id(company_id, ig_user))
    message = str(payload.get("message") or payload.get("user_message") or "").strip()
    if not ig_user or not message:
        return "Thanks for your message! We'll get back to you shortly."

    # Persist inbound user message
    try:
        await save_ig_message(
            company_id=company_id,
            thread_id=thread_id,
            instagram_user_id=ig_user,
            sender="USER",
            message=message,
            metadata={"mid": payload.get("id") or payload.get("mid")},
        )
    except Exception as exc:
        print(f"[instagram_sales_agent] save inbound failed: {exc}")

    if await is_agent_paused(thread_id):
        return ""

    stm_key = f"ig:{thread_id}"
    stm = await load_stm(stm_key)
    state = merge_stm(
        {
            "message": message,
            "company_id": company_id,
            "company_name": company_name,
            "instagram_user_id": ig_user,
            "thread_id": thread_id,
            "customer_username": payload.get("username"),
            "customer_name": payload.get("name") or payload.get("customer_name"),
            "skip_instagram_send": bool(payload.get("skip_instagram_send", False)),
        },
        stm,
    )
    invoke_state = cast(InstagramSalesState, state)

    final_state = await instagram_graph.ainvoke(invoke_state)
    if isinstance(final_state, dict):
        await save_stm(stm_key, final_state)

    reply = str((final_state or {}).get("final_reply") or "").strip()
    return reply or "Thanks for your message! How can I help you today?"
