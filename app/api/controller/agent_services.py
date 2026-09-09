from datetime import datetime, timezone
from fastapi import HTTPException, Request
from app.agents.aesthetic.invoke.aesthetic_invoke import AestheticInvoke
from app.agents.aesthetic.state.aesthic_state import AestheticState
from app.config.credentials_config import config
from app.core.ws_manager import ws_manager
from app.service.whatsapp.SaveMessages import SaveConversationMessage
from app.service.whatsapp.conversation_control import is_agent_paused
from app.utils.enums import SenderType


def extract_whatsapp_message(event: dict):
    entry = event.get("entry")
    if not entry:
        return None, None, None, None, None

    changes = entry[0].get("changes")
    if not changes:
        return None, None, None, None, None

    value = changes[0].get("value", {})
    messages = value.get("messages")
    if not messages:
        return None, None, None, None, None

    first_message = messages[0]
    thread_id = first_message.get("from")

    msg_type = first_message.get("type", "text")
    msg_text = ""

    if msg_type == "text":
        msg_text = first_message.get("text", {}).get("body", "")
    elif msg_type in ["image", "audio", "video", "document"]:
        msg_text = first_message.get(msg_type, {}).get("caption", "")

    profile_name = (
        value.get("contacts", [{}])[0].get("profile", {}).get("name") or "WhatsApp User"
    )

    return first_message, thread_id, msg_text, profile_name, value


async def process_incoming_user_message(
    thread_id: str,
    profile_name: str,
    msg_text: str,
) -> None:
    """Persist the inbound user message and notify any open sockets."""
    paused = await is_agent_paused(thread_id)
    await SaveConversationMessage(
        thread_id=thread_id,
        username=profile_name,
        sender=SenderType.USER.value,
        message=msg_text,
        agent_paused=paused,
        human_takeover=paused,
        conversation_mode="HUMAN" if paused else "DEFAULT",
    )
    try:
        await ws_manager.BroadcastEvent(
            "whatsapp.message",
            {
                "thread_id": thread_id,
                "sender": "USER",
                "message": msg_text,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "agent_paused": paused,
                "human_takeover": paused,
            },
        )
    except Exception as broadcast_error:
        print(
            f"[process_incoming_user_message] Broadcast failed "
            f"(message still saved): {broadcast_error}"
        )


async def handle_whatsapp_events(request: Request):
    """Meta WhatsApp webhook → aesthetic agent → WhatsApp reply."""
    try:
        event = await request.json()
        first_message, thread_id, msg_text, profile_name, _value = (
            extract_whatsapp_message(event)
        )

        # Delivery receipts / non-text events — acknowledge without error.
        if not first_message or not thread_id or not msg_text:
            return {"status": "ignored"}

        user_name = str(profile_name or "WhatsApp User")
        print(
            f"[handle_whatsapp_events] from={thread_id} "
            f"user={user_name!r} text={msg_text!r}"
        )

        await process_incoming_user_message(str(thread_id), user_name, str(msg_text))

        if await is_agent_paused(str(thread_id)):
            print(
                f"[handle_whatsapp_events] agent paused for {thread_id}; "
                "skipping AestheticInvoke (human handoff)"
            )
            return {
                "status": "human_handoff",
                "thread_id": str(thread_id),
                "agent_paused": True,
                "message": "AI paused; message saved for admin reply",
            }

        state: AestheticState = {
            "message": str(msg_text),
            "phone_number": str(thread_id),
            "thread_id": str(thread_id),
            "company_name": config.DEFAULT_COMPANY_NAME,
        }
        # Seed patient name from WhatsApp profile when available.
        if user_name and user_name != "WhatsApp User":
            state["patient_name"] = user_name
        result = await AestheticInvoke(state, request=request)

        meta = result.get("_meta") or {}
        print(
            f"[handle_whatsapp_events] aesthetic status="
            f"{meta.get('status')}"
        )
        if meta.get("status") == "failed":
            print(f"[handle_whatsapp_events] aesthetic error={result.get('error')}")
        return result
    except Exception as e:
        print(f"[handle_whatsapp_events] Error in handle_whatsapp_events: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Webhook processing failed: {str(e)}",
        ) from e
