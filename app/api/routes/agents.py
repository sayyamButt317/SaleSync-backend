from fastapi import APIRouter
from app.agents.aesthetic.invoke.aesthetic_invoke import AestheticInvoke
from app.agents.aesthetic.state.aesthic_state import AestheticRequest, AestheticState


from app.agents.aesthetic.state.aesthic_state import AestheticState
from app.schema.agents.realestate_schema import RealEstateChatRequest

router = APIRouter()


@router.post("/aesthetic-agent")
async def aesthetic_agent(payload: AestheticState):
    # Imported lazily so the two agents stay isolated at import time: a problem
    # in one agent's graph never blocks the other's endpoint from loading.
    from app.agents.aesthetic.invoke.aesthetic_invoke import AestheticInvoke

    return await AestheticInvoke(payload)


@router.post("/realestate-agent")
async def realestate_agent(payload: RealEstateChatRequest):
    from app.agents.realestate.invoke.realestate_invoke import RealEstateInvoke

    return await RealEstateInvoke(payload.model_dump())
async def aesthetic_agent(request: AestheticRequest):
    return await AestheticInvoke(AestheticState(**request.model_dump()))
