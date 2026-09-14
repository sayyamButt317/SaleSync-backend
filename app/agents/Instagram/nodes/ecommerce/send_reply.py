from __future__ import annotations
from langgraph.graph import END
from langgraph.types import Command
from app.schema.instagram.sales_state import InstagramSalesState


async def send_reply(state: InstagramSalesState) -> Command:
    reply = str(state.get("final_reply") or "").strip()
    recipient = str(state.get("instagram_user_id") or "").strip()
    if not reply or not recipient:
        return Command(update={}, goto=END)

    if state.get("skip_instagram_send"):
        return Command(update={}, goto=END)

    try:
        from app.service.instagram.send_instagram_message import Send_Insta_Message

        await Send_Insta_Message(message=reply, recipient_id=recipient)
    except Exception as exc:
        print(f"[send_reply] send failed: {exc}")
        return Command(update={"error": str(exc)}, goto=END)

    return Command(update={}, goto=END)
