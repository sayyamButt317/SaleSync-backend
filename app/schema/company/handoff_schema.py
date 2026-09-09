from pydantic import BaseModel, Field


class ConversationHandoffRequest(BaseModel):
    agent_paused: bool = Field(
        description="True = pause AI and enable human takeover; False = resume AI",
    )
    human_takeover: bool | None = Field(
        default=None,
        description="Defaults to the same value as agent_paused",
    )
    conversation_mode: str | None = Field(
        default=None,
        description="Optional mode label, e.g. HUMAN or DEFAULT",
    )


class AdminConversationMessageRequest(BaseModel):
    message: str = Field(min_length=1, description="Message text to send on WhatsApp")
