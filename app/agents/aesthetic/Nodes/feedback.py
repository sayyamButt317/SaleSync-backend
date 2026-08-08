from langgraph.types import Command

from app.agents.aesthetic.state.aesthic_state import AestheticState


async def Feedback(state: AestheticState) -> Command:
    return Command(
        update={
            "response": (
                "Thank you for sharing your feedback. "
                "We really appreciate it and will pass it along to our team."
            ),
        },
        goto="generate_response",
    )
