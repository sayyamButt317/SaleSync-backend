"""DATA layer — Review Ingestion.

Normalizes an incoming Google Business Profile review into graph state.
Captures review text, rating, reviewer, timestamp, and location context.
"""

from app.agents.googlereview.State.reviewstate import GoogleReviewState


async def ReviewIngestion(state: GoogleReviewState) -> dict:
    print("[ReviewIngestion] Normalizing incoming Google review")

    return {
        "errors": state.get("errors") or [],
        "actions": state.get("actions") or [],
        "response_rules": state.get("response_rules") or [],
        "notification_channels": state.get("notification_channels") or ["whatsapp"],
        "automation_mode": state.get("automation_mode") or "semi_auto",
        "brand_tone": state.get("brand_tone") or "professional and empathetic",
        "business_name": state.get("business_name") or "Business",
        "business_type": state.get("business_type") or "general",
        "business_timezone": state.get("business_timezone") or "UTC",
        "response_approved": False,
        "response_published": False,
        "crm_task_created": False,
    }
