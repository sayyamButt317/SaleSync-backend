from app.agents.googlereview.State.reviewstate import (
    GoogleReviewState,
    ReviewAnalysis,
    ReviewDecision,
)


def build_action_plan(state: GoogleReviewState) -> ReviewDecision:
    analysis: ReviewAnalysis = state.get("analysis") or {}
    time_pattern = state.get("time_pattern") or {}
    rating = state.get("rating", 5)
    urgency = analysis.get("urgency", "low")

    if analysis.get("intent") == "spam":
        return ReviewDecision.IGNORE

    if (
        analysis.get("requires_escalation")
        or urgency in ("high", "critical")
        or (
            time_pattern.get("detected")
            and (time_pattern.get("occurrence_count") or 0) >= 3
        )
    ):
        return ReviewDecision.ESCALATE

    if rating <= 3 or analysis.get("requires_human_approval"):
        return ReviewDecision.RESPOND_AND_NOTIFY

    if rating >= 4:
        return ReviewDecision.RESPOND

    return ReviewDecision.RESPOND_AND_NOTIFY


def should_notify(state: GoogleReviewState) -> bool:
    decision = state.get("decision")
    return decision in (
        ReviewDecision.RESPOND_AND_NOTIFY.value,
        ReviewDecision.ESCALATE.value,
    )


def should_create_task(state: GoogleReviewState) -> bool:
    return state.get("decision") == ReviewDecision.ESCALATE.value
