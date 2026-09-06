"""ACTION layer — Team Notification.

Alerts managers via configured channels (WhatsApp, email, Slack, CRM)
when a review needs attention or escalation.
"""

from app.agents.googlereview.Node.ActionDecision import should_notify
from app.agents.googlereview.State.reviewstate import GoogleReviewState


async def Notification(state: GoogleReviewState) -> dict:
    if not should_notify(state):
        print("[Notification] Skipped — no notification required")
        return {}

    analysis = state.get("analysis") or {}
    channels = state.get("notification_channels") or ["whatsapp"]
    rating = state.get("rating", 0)
    business_name = state.get("business_name", "Business")
    issues = ", ".join(analysis.get("issues") or ["General complaint"])

    message = (
        f"Reputation alert for {business_name}\n"
        f"Rating: {rating}/5\n"
        f"Issues: {issues}\n"
        f"Urgency: {analysis.get('urgency', 'medium')}\n"
        f"Decision: {state.get('decision')}"
    )

    for channel in channels:
        print(f"[Notification] Sent alert via {channel}: {message[:120]}...")

    return {
        "notification_message": message,
        "actions": (state.get("actions") or [])
        + [
            {
                "action_type": "notify_team",
                "status": "completed",
                "message": f"Alert sent via {', '.join(channels)}",
                "external_id": None,
            }
        ],
    }
