"""Short-term memory (STM) for the aesthetic agent.

Uses LangGraph's Redis checkpointer so booking slots and conversation
state survive across WhatsApp turns within the same thread.
"""

from __future__ import annotations

from typing import Any

from langgraph.graph.state import CompiledStateGraph
from app.agents.aesthetic.graph.aesthetic_graph import aesthetic_graph


STM_NAMESPACE = "aesthetic"
STM_TTL_SECONDS = 86400  # 24h rolling window


def stm_thread_id(thread_id: str | None) -> str | None:
    if not thread_id:
        return None
    tid = thread_id.strip()
    if not tid:
        return None
    if tid.startswith(f"{STM_NAMESPACE}:"):
        return tid
    return f"{STM_NAMESPACE}:{tid}"


def get_stm_config(thread_id: str | None) -> dict[str, Any] | None:
    """LangGraph runnable config that scopes STM to one WhatsApp thread."""
    keyed = stm_thread_id(thread_id)
    if not keyed:
        return None
    return {
        "configurable": {
            "thread_id": keyed,
        }
    }


def compile_aesthetic_with_stm(checkpointer: Any) -> CompiledStateGraph:
    """Compile the aesthetic graph with Redis-backed short-term memory."""
    return aesthetic_graph.compile(checkpointer=checkpointer)


def get_aesthetic_agent(app: Any) -> CompiledStateGraph | None:
    """Return the STM-enabled agent from FastAPI app.state, if initialized."""
    return getattr(getattr(app, "state", None), "aesthetic_agent", None)
