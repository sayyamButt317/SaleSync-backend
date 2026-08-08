from pydantic import BaseModel, Field


class RealEstateChatRequest(BaseModel):
    message: str = Field(..., description="The customer's latest message.")
    thread_id: str | None = Field(
        None,
        description="Conversation id (e.g. the customer's WhatsApp number). "
        "Keep it constant across turns so the agent remembers the conversation.",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "message": "Hi, I want to buy an apartment",
                "thread_id": "buyer-1",
            }
        }
    }
