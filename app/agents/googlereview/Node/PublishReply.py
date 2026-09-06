"""ACTION layer — Publish Reply.

Publishes the approved reply to Google Business Profile.
Replace `_publish_to_google` with your Google My Business API integration.
"""

from app.agents.googlereview.State.reviewstate import GoogleReviewState


async def _publish_to_google(
    review_id: str,
    location_id: str,
    reply_text: str,
) -> str:
    # TODO: integrate Google Business Profile API
    print(
        f"[PublishReply] Stub publish for review={review_id} "
        f"location={location_id}: {reply_text[:80]}..."
    )
    return f"google-reply-{review_id}"


async def PublishReply(state: GoogleReviewState) -> dict:
    if not state.get("response_approved"):
        print("[PublishReply] Skipped — reply not approved")
        return {"response_published": False}

    reply = state.get("generated_response")
    if not reply:
        return {
            "response_published": False,
            "errors": (state.get("errors") or []) + ["No generated response to publish"],
        }

    external_id = await _publish_to_google(
        review_id=state.get("review_id", ""),
        location_id=state.get("location_id", ""),
        reply_text=reply,
    )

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
