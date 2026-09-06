"""ACTION layer — Human Approval Gate.

1-3 star reviews require human approval before publishing.
4-5 star reviews can auto-approve when automation_mode is auto or semi_auto.
"""

from app.agents.googlereview.State.reviewstate import AutomationMode, GoogleReviewState


async def HumanApproval(state: GoogleReviewState) -> dict:
    rating = state.get("rating", 5)
    automation_mode = state.get("automation_mode", AutomationMode.SEMI_AUTO.value)
    analysis = state.get("analysis") or {}

    requires_human = analysis.get("requires_human_approval") or rating <= 3

    if requires_human and automation_mode == AutomationMode.MANUAL.value:
        approved = False
        print("[HumanApproval] Waiting for human approval (manual mode)")
    elif requires_human and automation_mode == AutomationMode.SEMI_AUTO.value:
        # Semi-auto: low ratings still need human sign-off in production;
        # here we mark unapproved so a human workflow can approve later.
        approved = False
        print("[HumanApproval] Low rating — human approval required")
    else:
        approved = True
        print("[HumanApproval] Auto-approved for publishing")

    return {
        "response_approved": approved,
        "actions": (state.get("actions") or [])
        + [
            {
                "action_type": "human_approval",
                "status": "approved" if approved else "pending",
                "message": (
                    "Reply approved for publishing"
                    if approved
                    else "Reply pending human approval"
                ),
                "external_id": None,
            }
        ],
    }
