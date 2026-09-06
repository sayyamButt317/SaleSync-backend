"""INTELLIGENCE layer — Decision Engine.

Decides what should happen next: respond, respond + notify, escalate, or ignore.
Uses ActionDecision rules plus any detected time patterns.
"""

from app.agents.googlereview.Node.ActionDecision import build_action_plan
from app.agents.googlereview.State.reviewstate import GoogleReviewState


async def DecisionNode(state: GoogleReviewState) -> dict:
    decision = build_action_plan(state)
    print(f"[DecisionNode] Selected action: {decision.value}")

    return {"decision": decision.value}
