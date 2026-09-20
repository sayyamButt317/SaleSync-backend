from app.agents.googlereview.State.reviewstate import GoogleReviewState
from app.service.google.business_profile import reply_to_google_review


async def _publish_to_google(
    *,
    user_email: str | None,
    review_id: str,
    location_id: str,
    review_name: str | None,
    reply_text: str,
) -> str:
    if not user_email:
        raise ValueError("user_email is required to publish a Google review reply")

    resource = review_name
    if not resource:
        if location_id.startswith("accounts/") and "/locations/" in location_id:
            resource = f"{location_id}/reviews/{review_id}"
        else:
            raise ValueError(
                "review_name (full Google review resource path) is required to publish"
            )

    await reply_to_google_review(
        user_email=user_email,
        review_name=resource,
        comment=reply_text,
    )
    return resource


async def PublishReply(state: GoogleReviewState) -> dict:
    if not state.get("response_approved"):
        print("[PublishReply] Skipped — reply not approved")
        return {"response_published": False}

    reply = state.get("generated_response")
    if not reply:
        return {
            "response_published": False,
            "errors": (state.get("errors") or [])
            + ["No generated response to publish"],
        }

    try:
        external_id = await _publish_to_google(
            user_email=state.get("user_email"),
            review_id=state.get("review_id", ""),
            location_id=state.get("location_id", ""),
            review_name=state.get("review_name"),
            reply_text=reply,
        )
    except Exception as exc:
        print(f"[PublishReply] Failed: {exc}")
        return {
            "response_published": False,
            "errors": (state.get("errors") or []) + [str(exc)],
            "actions": (state.get("actions") or [])
            + [
                {
                    "action_type": "publish_reply",
                    "status": "failed",
                    "message": str(exc),
                    "external_id": None,
                }
            ],
        }

    print("[PublishReply] Reply published to Google")
    return {
        "response_published": True,
        "actions": (state.get("actions") or [])
        + [
            {
                "action_type": "publish_reply",
                "status": "completed",
                "message": "Reply published to Google",
                "external_id": external_id,
            }
        ],
    }
