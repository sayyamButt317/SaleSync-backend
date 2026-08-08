from datetime import datetime, timezone
import time

from app.agents.realestate.graph.realestate_graph import graph, realestate_graph_app
from app.agents.realestate.state.agentstate import RealEstateState
from app.config.credentials_config import config

# Cache the checkpointer-backed app so we don't rebuild the Redis connection
# on every request.
_stateful_app = None


async def _get_app():
    global _stateful_app
    if _stateful_app is not None:
        return _stateful_app

    if config.REDIS_URL:
        try:
            from langgraph.checkpoint.redis.aio import AsyncRedisSaver

            cm = AsyncRedisSaver.from_conn_string(
                config.REDIS_URL, ttl={"default_ttl": 86400}
            )
            checkpointer = await cm.__aenter__()
            _stateful_app = graph.compile(checkpointer=checkpointer)
            print("[realestate_invoke] using Redis checkpointer")
            return _stateful_app
        except Exception as exc:  # pragma: no cover - defensive
            print(f"[realestate_invoke] Redis unavailable, using in-memory checkpointer: {exc}")

    try:
        from langgraph.checkpoint.memory import MemorySaver

        _stateful_app = graph.compile(checkpointer=MemorySaver())
        print("[realestate_invoke] using in-memory checkpointer (no REDIS_URL set)")
        return _stateful_app
    except Exception as exc:  # pragma: no cover - defensive
        print(f"[realestate_invoke] checkpointer unavailable, running stateless: {exc}")
        return realestate_graph_app


async def RealEstateInvoke(payload: RealEstateState):
    start_time = time.time()
    app = await _get_app()

    # thread_id scopes the conversation memory (one buyer = one thread).
    thread_id = payload.get("thread_id") or payload.get("phone_number")
    run_config = {"configurable": {"thread_id": thread_id}} if thread_id else {}

    try:
        final_state = await app.ainvoke(payload, config=run_config)
        final_state["_meta"] = {
            "status": "success",
            "duration_sec": round(time.time() - start_time, 3),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        return final_state
    except Exception as exc:
        return {
            "error": str(exc),
            "_meta": {
                "status": "failed",
                "duration_sec": round(time.time() - start_time, 3),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }
