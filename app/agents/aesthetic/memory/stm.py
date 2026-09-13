from __future__ import annotations
from typing import Any
from langgraph.graph.state import CompiledStateGraph
from app.agents.aesthetic.graph.aesthetic_graph import (
    WhatsappAestheticGraph_app,
    aesthetic_graph,
)

STM_NAMESPACE = "aesthetic"
STM_TTL_SECONDS = 86400
STM_TTL_MINUTES = max(1, STM_TTL_SECONDS // 60)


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
    """Legacy Redis checkpointer config — unused (Supabase STM)."""
    keyed = stm_thread_id(thread_id)
    if not keyed:
        return None
    return {"configurable": {"thread_id": keyed}}


def compile_aesthetic_with_stm(checkpointer: Any = None) -> CompiledStateGraph:
    """Compile aesthetic graph. Checkpointer is optional and unused by default."""
    if checkpointer is not None:
        return aesthetic_graph.compile(checkpointer=checkpointer)
    return WhatsappAestheticGraph_app


def get_aesthetic_agent(app: Any) -> CompiledStateGraph | None:
    """Return the compiled aesthetic agent from FastAPI app.state."""
    agent = getattr(getattr(app, "state", None), "aesthetic_agent", None)
    return agent or WhatsappAestheticGraph_app
