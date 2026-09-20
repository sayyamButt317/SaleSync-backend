from fastapi import Request
from typing import Any
from app.agents.realestate.state.agentstate import RealEstateState


_OUTPUT_KEYS = {
    "response",
    "lead_tier",
    "matched_properties",
    "lead_id",
    "appointment_status",
    "error",
}


async def RealEstateInvoke(
    request: Request,
    payload: RealEstateState,
) -> dict[str, Any]:
    company_id = payload.get("company_id")
    phone_number = payload.get("phone_number") or payload.get("session_id")

    if not company_id or not phone_number:
        return {
            "error": "company_id and phone_number (or session_id) are required",
        }

    app = request.app
    agent = getattr(app.state, "realestate_agent", None)
    if agent is None:
        return {
            "error": "Real-estate agent is not initialized"
        }

    # ---------------------------------------------------------
    # Tenant-isolated conversation ID
    # ---------------------------------------------------------
    thread_id = (f"whatsapp:"
                f"{company_id}:"
                f"{phone_number}")

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    try:
        final_state = await agent.ainvoke(payload, config=config)
        return {
            key: final_state[key]
            for key in _OUTPUT_KEYS
            if key in final_state
        }

    except Exception as exc:
        return {
            "error": str(exc)
        }