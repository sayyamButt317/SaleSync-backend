from datetime import datetime, timezone

from app.agents.WhatsappNegotiation.state.negotiation_state import (
    get_negotiation_state,
    sync_negotiation_influencer_name,
)
from app.config.credentials_config import config
from app.core.exception import InternalServerErrorException
from app.db.connection import get_db
from app.services.websocket_manager import ws_manager
from app.utils.Enums.user_enum import SenderType


async def SaveAdminUserMessage(
    thread_id: str,
    sender: str,
    message: str,
    username: str | None = None,
    create_if_missing: bool = True,
    media_url: str | None = None,
    media_type: str | None = None,
    media_mime_type: str | None = None,
    media_filename: str | None = None,
    negotiation_id: str | None = None,
    content_id: str | None = None,
):
    try:
        print("Enter into send message to influencer")
        timestamp = datetime.now(timezone.utc).isoformat()
        payload = {
            "thread_id": thread_id,
            "username": username,
            "sender": sender,
            "message": message,
            "timestamp": timestamp,
        }
        if negotiation_id is not None:
            payload["negotiation_id"] = negotiation_id
        if media_url is not None:
            payload["media_url"] = media_url
        if media_type is not None:
            payload["media_type"] = media_type
        if media_mime_type is not None:
            payload["media_mime_type"] = media_mime_type
        if media_filename is not None:
            payload["media_filename"] = media_filename
        if content_id is not None:
            payload["content_id"] = content_id

        db = get_db()
        collection = db.get_collection(config.MONGODB_WHATSAPP_ADMIN_INFLUENCER)

        if not create_if_missing:
            exists = await collection.find_one({"thread_id": thread_id}, {"_id": 1})
            if not exists:
                return None

        await collection.insert_one(payload)
        if username and sender == SenderType.USER.value:
            negotiation = await get_negotiation_state(thread_id)
            if negotiation and (
                negotiation.get("agent_paused")
                or negotiation.get("negotiation_status") == "agreed"
                or negotiation.get("negotiation_completed")
            ):
                await sync_negotiation_influencer_name(
                    thread_id,
                    display_name=username,
                    influencer_id=negotiation.get("influencer_id"),
                )
        await ws_manager.broadcast_event("whatsapp.message", payload)
        return payload
    except Exception as e:
        print(f"save admin_influencer_message Error: {e}")
        raise InternalServerErrorException(
            message=f"Error in saving admin influencer message: {str(e)}"
        ) from e
