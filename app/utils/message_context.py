import httpx
from pydantic import BaseModel
from app.config.credentials_config import config
from app.prompt.aesthetic_prompt import AESTHETIC_PROMPT
from app.utils.printcolors import Colors


class GenerateReplyOutput(BaseModel):
    reply: str

def BuildMessageContext(last_messages: list[dict], latest: str) -> str:
    history = "\n".join(
        f"{'AI' if msg.get('sender_type') == 'AI' else 'User'}: {msg.get('message', '')}"
        for msg in last_messages
    )

    return f"""
{AESTHETIC_PROMPT}

Conversation so far:
{history}

Latest message:
User: {latest}

Write the next reply as a natural human text message.
""".strip()


def BuildWhatsappMessageContext(last_messages: list[dict], latest: str) -> str:
    history = "\n".join(
        f"{'AI' if msg.get('sender_type') == 'AI' else 'User'}: {msg.get('message', '')}"
        for msg in last_messages
    )

    return f"""
{AESTHETIC_PROMPT}

Conversation so far:
{history}

Latest message:
User: {latest}

Write the next reply as a natural WhatsApp message.
Keep it short, friendly, and human.
""".strip()


def NormalizeAiReply(reply) -> str:
    DEFAULT_REPLY = "Thank you for your message! Let me check and get back to you shortly."

    if isinstance(reply, GenerateReplyOutput):
        return reply.reply or DEFAULT_REPLY
    elif isinstance(reply, dict) and "reply" in reply:
        return reply["reply"] or DEFAULT_REPLY
    elif isinstance(reply, str):
        return reply or DEFAULT_REPLY
    else:
        return DEFAULT_REPLY


def GetHistoryList(state: dict) -> list:
    h = state.get("history")
    if isinstance(h, list):
        return h
    return []


def SetHistoryList(state: dict, history: list) -> None:
    state["history"] = history if isinstance(history, list) else []


def HistoryToAgentMessages(history: list[dict]) -> list[dict]:
    print(f"{Colors.BLUE}Enter int Agent memory History History{Colors.RESET}")
    recent_history = history[-20:] if isinstance(history, list) else []

    out = []
    for msg in recent_history:
        if not isinstance(msg, dict):
            continue
        role = (
            "user" if (msg.get("sender_type") or "").upper() == "USER" else "assistant"
        )
        content = (msg.get("message") or msg.get("content") or "").strip()
        if content:
            out.append({"role": role, "content": content})
    return out

