from langgraph.types import Command

from app.agents.aesthetic.state.aesthic_state import AestheticState


async def SearchDocumentation(state: AestheticState) -> Command:
    return Command(
        update={
            "response": (
                "I don't have detailed documentation loaded right now. "
                "Please contact the clinic directly, or ask about booking an appointment."
            ),
        },
        goto="generate_response",
    )
