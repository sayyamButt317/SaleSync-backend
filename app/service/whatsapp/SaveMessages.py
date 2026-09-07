from datetime import datetime, timezone
from app.core.exception import InternalServerErrorException
from app.db.connection import get_supabase
from app.core.ws_manager import ws_manager

MESSAGES_TABLE = "aesthetic_messages"


async def SaveConversationMessage(
    thread_id: str,
    sender: str,
    message: str,
    username: str | None = None,
    agent_paused: bool = False,
    human_takeover: bool = False,
    conversation_mode: str = "DEFAULT",
):
    try:
        timestamp = datetime.now(timezone.utc).isoformat()
        payload = {
            "thread_id": thread_id,
            "username": username,
            "sender": sender,
            "message": message,
            "agent_paused": agent_paused,
            "human_takeover": human_takeover,
            "timestamp": timestamp,
            "conversation_mode": conversation_mode,
        }

        print(f"[SaveConversationMessage] Saving to table={MESSAGES_TABLE}")
        db = get_supabase()
        db.table(MESSAGES_TABLE).insert(payload).execute()
        try:
            await ws_manager.BroadcastEvent("aesthetic.message", payload)
        except Exception as broadcast_error:
            print(
                f"[SaveConversationMessage] Broadcast failed (message still saved): "
                f"{broadcast_error}"
            )
        return True
    except Exception as e:
        print(f"[SaveConversationMessage] Error in saving conversation message: {e}")
        raise InternalServerErrorException(
            message=f"Error in saving conversation message: {str(e)}"
        ) from e
