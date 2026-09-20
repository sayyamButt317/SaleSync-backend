from fastapi import APIRouter, HTTPException, Request
from app.agents.aesthetic.invoke.aesthetic_invoke import AestheticInvoke
from app.agents.aesthetic.state.aesthic_state import AestheticRequest, AestheticState
from app.agents.googlereview.State.reviewstate import GoogleReviewRequest
from app.agents.googlereview.invoke.googlereview_invoke import GoogleReviewInvoke
from app.agents.outreach.invoke.outreach_invoke import LinkedInOutreachAgent
from app.agents.outreach.schemas.outreach_request import LinkedInOutreachRequest
from app.agents.realestate.invoke.realestate_invoke import RealEstateInvoke
from app.agents.realestate.state.agentstate import RealEstateState
from app.config.credentials_config import config
from app.schema.agents.realestate_schema import RealEstateChatRequest
from app.service.instagram.send_instagram_message import SendInstagramMessage

router = APIRouter()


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
    return await RealEstateInvoke(request=request, payload=state)


@router.post("/aesthetic-agent")
async def aesthetic_agent(request: Request, payload: AestheticRequest):
    data = payload.model_dump()
    data["company_name"] = data.get("company_name") or config.DEFAULT_COMPANY_NAME
    if not data.get("thread_id") and data.get("phone_number"):
        data["thread_id"] = data["phone_number"]
    return await AestheticInvoke(AestheticState(**data), request=request)


@router.post("/google-review-agent")
async def review_agent(payload: GoogleReviewRequest):
    return await GoogleReviewInvoke(payload)


@router.post("/instagram-send-message")
async def instagram_send_message(message: str, recipient_id: str):
    return await SendInstagramMessage(message, recipient_id)

@router.post("/linkedin-send-message")
async def linkedin_send_message(payload: LinkedInOutreachRequest):
    return await LinkedInOutreachAgent(payload)