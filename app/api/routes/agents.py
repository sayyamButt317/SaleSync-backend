from fastapi import APIRouter, HTTPException, Request

from app.agents.aesthetic.invoke.aesthetic_invoke import AestheticInvoke
from app.agents.aesthetic.state.aesthic_state import AestheticRequest, AestheticState
from app.agents.googlereview.State.reviewstate import GoogleReviewRequest
from app.agents.googlereview.invoke.googlereview_invoke import GoogleReviewInvoke
from app.agents.realestate.invoke.realestate_invoke import RealEstateInvoke
from app.agents.realestate.state.agentstate import RealEstateState
from app.schema.agents.realestate_schema import RealEstateChatRequest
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
    return await RealEstateInvoke(request, state)


@router.post("/aesthetic-agent")
async def aesthetic_agent(request: AestheticRequest):
    return await AestheticInvoke(AestheticState(**request.model_dump()))

@router.post("/google-review-agent")
async def review_agent(payload: GoogleReviewRequest):
    """Run the Google review agent on an incoming review."""
    return await GoogleReviewInvoke(payload)