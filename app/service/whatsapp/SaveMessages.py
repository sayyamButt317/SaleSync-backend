from datetime import datetime, timezone
from app.core.exception import InternalServerErrorException
from app.db.connection import connect
from app.config.credentials_config import config
from app.core.ws_manager import ws_manager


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

        supabase = connect()
        await supabase.table(config.SUPABASE_TABLE_AESTHETIC_MESSAGES).insert(payload).execute()
        await ws_manager.BroadcastEvent("aesthetic.message", payload)
        return True
    except Exception as e:
        print(f"[SaveConversationMessage] Error in saving conversation message: {e}")
        raise InternalServerErrorException(
            message=f"Error in saving conversation message: {str(e)}"
        ) from e
