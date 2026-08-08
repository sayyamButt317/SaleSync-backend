from pydantic import BaseModel, Field


class RealEstateChatRequest(BaseModel):
    message: str = Field(..., description="The customer's latest message.")
    session_id: str | None = Field(
        None,
        description="Buyer's session id (e.g. their WhatsApp number or any unique string). "
        "Keep it constant across turns so the agent remembers the conversation.",
    )
    company_id: str | None = Field(
        None,
        description="UUID of your business (from businessDetails.id). "
        "The agent only searches properties linked to this company.",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "message": "Hi, I want to buy an apartment",
                "session_id": "buyer-001",
                "company_id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
            }
        }
    }
