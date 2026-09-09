from datetime import datetime, timezone
import time
from typing import Any, cast
import traceback
from fastapi import Request
from langchain_core.runnables import RunnableConfig
from app.agents.aesthetic.graph.aesthetic_graph import WhatsappAestheticGraph_app
from app.agents.aesthetic.memory.ltm import (
    load_long_term_context,
    merge_ltm_into_state,
)
from app.agents.aesthetic.memory.stm import get_aesthetic_agent, get_stm_config
from app.agents.aesthetic.state.aesthic_state import AestheticState


def _as_optional_str(value: object | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


async def AestheticInvoke(
    payload: AestheticState,
    request: Request | None = None,
) -> dict[str, Any]:
    start_time = time.time()
    try:
        state: dict[str, Any] = dict(payload)

        # Long-term memory: hydrate blanks from Supabase history / appointments.
        ltm = await load_long_term_context(
            thread_id=_as_optional_str(state.get("thread_id")),
            phone_number=_as_optional_str(state.get("phone_number")),
            company_name=_as_optional_str(state.get("company_name")),
        )
        state = merge_ltm_into_state(state, ltm)
        invoke_state = cast(AestheticState, state)

        # Short-term memory: Redis checkpointer scoped by thread_id.
        agent = get_aesthetic_agent(request.app) if request is not None else None
        stm_config = get_stm_config(_as_optional_str(state.get("thread_id")))

        if agent is not None and stm_config is not None:
            final_state = await agent.ainvoke(
                invoke_state,
                config=cast(RunnableConfig, stm_config),
            )
        else:
            # Fallback when Redis STM is unavailable (still runs the graph).
            final_state = await WhatsappAestheticGraph_app.ainvoke(invoke_state)

        return {
            "data": final_state,
            "_meta": {
                "status": "success",
                "stm": bool(agent is not None and stm_config is not None),
                "ltm_keys": sorted(ltm.keys()),
                "duration_sec": round(time.time() - start_time, 3),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }
    except Exception as exc:
        print(f"[AestheticInvoke] FAILED: {exc}")
        traceback.print_exc()
        return {
            "error": str(exc),
            "_meta": {
                "status": "failed",
                "duration_sec": round(time.time() - start_time, 3),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }
