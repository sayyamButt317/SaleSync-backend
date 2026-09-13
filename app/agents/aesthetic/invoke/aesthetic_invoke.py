from datetime import datetime, timezone
import time
from typing import Any, cast
import traceback
from fastapi import Request
from app.agents.aesthetic.graph.aesthetic_graph import WhatsappAestheticGraph_app
from app.agents.aesthetic.memory.ltm import (
    load_long_term_context,
    merge_ltm_into_state,
)
from app.agents.aesthetic.memory.stm import get_aesthetic_agent
from app.agents.aesthetic.memory.supabase_stm import (
    load_thread_stm,
    merge_stm_into_state,
    save_thread_stm,
)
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
        thread_id = _as_optional_str(state.get("thread_id")) or _as_optional_str(
            state.get("phone_number")
        )

        # Short-term memory (Supabase) — booking slots across WhatsApp turns.
        stm = await load_thread_stm(thread_id)
        state = merge_stm_into_state(state, stm)

        # Long-term memory: hydrate blanks from history / appointments.
        ltm = await load_long_term_context(
            thread_id=thread_id,
            phone_number=_as_optional_str(state.get("phone_number")),
            company_name=_as_optional_str(state.get("company_name")),
        )
        state = merge_ltm_into_state(state, ltm)
        invoke_state = cast(AestheticState, state)

        agent = None
        if request is not None:
            agent = get_aesthetic_agent(request.app)
        agent = agent or WhatsappAestheticGraph_app

        # No Redis checkpointer — full state is loaded/saved via Supabase STM.
        final_state = await agent.ainvoke(invoke_state)

        if isinstance(final_state, dict):
            await save_thread_stm(thread_id, final_state)

        return {
            "data": final_state,
            "_meta": {
                "status": "success",
                "stm": "supabase",
                "stm_keys": sorted(stm.keys()),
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
