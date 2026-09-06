"""DATA layer — Store Outcome.

Persists the review, analysis, actions taken, and publish status to the database.
"""

from app.config.credentials_config import config
from app.db.connection import get_supabase
from app.agents.googlereview.State.reviewstate import GoogleReviewState

REVIEWS_TABLE = "google_reviews"


async def SaveReview(state: GoogleReviewState) -> dict:
    print("[SaveReview] Persisting review and outcome")

    payload = {
        "review_id": state.get("review_id"),
        "business_id": state.get("business_id"),
        "location_id": state.get("location_id"),
        "reviewer_name": state.get("reviewer_name"),
        "review_text": state.get("review_text"),
        "rating": state.get("rating"),
        "review_created_at": state.get("review_created_at"),
        "analysis": state.get("analysis"),
        "decision": state.get("decision"),
        "generated_response": state.get("generated_response"),
        "response_published": state.get("response_published", False),
        "crm_task_id": state.get("crm_task_id"),
        "recommendation": state.get("recommendation"),
        "actions": state.get("actions") or [],
    }

    try:
        supabase = get_supabase()
        supabase.table(REVIEWS_TABLE).upsert(payload, on_conflict="review_id").execute()
        print("[SaveReview] Saved to Supabase")
    except Exception as exc:
        print(f"[SaveReview] Database save failed: {exc}")
        return {"errors": (state.get("errors") or []) + [str(exc)]}

    return {
        "actions": (state.get("actions") or [])
        + [
            {
                "action_type": "save_review",
                "status": "completed",
                "message": "Review outcome stored",
                "external_id": state.get("review_id"),
            }
        ]
    }
