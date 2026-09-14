from __future__ import annotations
from langgraph.types import Command
from app.schema.instagram.sales_state import InstagramSalesState


async def faq(state: InstagramSalesState) -> Command:
    intent = str(state.get("intent") or "other")
    hints = {
        "delivery": (
            "Answer about delivery using only known policies: COD available in major "
            "cities when configured. If unsure, offer human handoff. Never invent ETA."
        ),
        "payment": (
            "Payment options: Cash on Delivery (COD) when enabled. "
            "Do not invent other payment methods."
        ),
        "faq": (
            "Answer briefly. If you lack policy data, say you'll connect them with the team."
        ),
        "other": (
            "Greet briefly if first message, then ask how you can help with products "
            "or orders. Do not invent catalog items."
        ),
    }
    return Command(
        update={
            "response": "",
            "reply_hint": hints.get(intent, hints["other"]),
        },
        goto="generate_response",
    )
