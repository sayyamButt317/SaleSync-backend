from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from app.agents.aesthetic.invoke.aesthetic_invoke import AestheticInvoke
from app.agents.aesthetic.state.aesthic_state import AestheticRequest, AestheticState
from app.agents.googlereview.State.reviewstate import GoogleReviewRequest
from app.agents.googlereview.invoke.googlereview_invoke import GoogleReviewInvoke
from app.agents.Instagram.invoke.instagram_agent import instagram_sales_agent
from app.agents.realestate.invoke.realestate_invoke import RealEstateInvoke
from app.agents.realestate.state.agentstate import RealEstateState
from app.config.credentials_config import config
from app.schema.agents.realestate_schema import RealEstateChatRequest
from app.service.instagram.send_instagram_message import Send_Insta_Message

router = APIRouter()


class InstagramSalesChatRequest(BaseModel):
    message: str
    instagram_user_id: str = Field(description="Instagram PSID / user id")
    company_id: str | None = None
    company_name: str | None = None
    username: str | None = None
    name: str | None = None


@router.post("/realestate-agent")
async def realestate_agent(request: Request, payload: RealEstateChatRequest):
    company_id = payload.company_id
    session_id = payload.session_id
    if not company_id or not session_id:
        raise HTTPException(
            status_code=400,
            detail="company_id and session_id are required",
        )

    state: RealEstateState = {
        "message": payload.message,
        "company_id": company_id,
        "session_id": session_id,
        "phone_number": session_id,
    }
    return await RealEstateInvoke(request, state)


@router.post("/aesthetic-agent")
async def aesthetic_agent(request: Request, payload: AestheticRequest):
    data = payload.model_dump()
    data["company_name"] = data.get("company_name") or config.DEFAULT_COMPANY_NAME
    if not data.get("thread_id") and data.get("phone_number"):
        data["thread_id"] = data["phone_number"]
    return await AestheticInvoke(AestheticState(**data), request=request)


@router.post("/google-review-agent")
async def review_agent(payload: GoogleReviewRequest):
    """Run the Google review agent on an incoming review."""
    return await GoogleReviewInvoke(payload)


@router.post("/instagram-sales-agent")
async def instagram_sales_chat(payload: InstagramSalesChatRequest):
    """Test / invoke the Instagram e-commerce sales agent (Supabase catalog)."""
    company_id = (payload.company_id or config.DEFAULT_COMPANY_NAME).strip()
    reply = await instagram_sales_agent(
        {
            "message": payload.message,
            "instagram_user_id": payload.instagram_user_id,
            "company_id": company_id,
            "company_name": payload.company_name or company_id,
            "username": payload.username,
            "name": payload.name,
            "conversation_thread_id": f"{company_id}:{payload.instagram_user_id}",
            "skip_instagram_send": True,
        }
    )
    return {
        "reply": reply,
        "company_id": company_id,
        "thread_id": f"{company_id}:{payload.instagram_user_id}",
    }


@router.post("/instagram-send-message")
async def instagram_send_message(message: str, recipient_id: str):
    return await Send_Insta_Message(message, recipient_id)