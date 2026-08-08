from langgraph.types import Command

from app.agents.realestate.state.agentstate import RealEstateState
from app.agents.realestate.Nodes.questions import ask_slot


async def AskMoveTimelineNode(state: RealEstateState) -> Command:
    return await ask_slot(state, "move_timeline")
