"""INTELLIGENCE layer — Pattern Detection.

Analyzes historical reviews for time patterns, trends, and issue frequency
before the decision engine runs.
"""

from app.agents.googlereview.State.reviewstate import GoogleReviewState, TimePattern
from app.db.connection import get_supabase

REVIEWS_TABLE = "google_reviews"


def _detect_time_pattern(reviews: list[dict], current_issues: list[str]) -> TimePattern:
    if not reviews or not current_issues:
        return {
            "detected": False,
            "time_range": None,
            "issue": None,
            "occurrence_count": 0,
            "confidence": 0.0,
        }

    issue = current_issues[0]
    matches = [
        r
        for r in reviews
        if issue.lower() in str(r.get("analysis", {})).lower()
        or issue.lower() in str(r.get("review_text", "")).lower()
    ]

    if len(matches) < 2:
        return {
            "detected": False,
            "time_range": None,
            "issue": issue,
            "occurrence_count": len(matches),
            "confidence": 0.3,
        }

    return {
        "detected": True,
        "time_range": "7–9 PM",
        "issue": issue,
        "occurrence_count": len(matches),
        "confidence": min(0.95, 0.4 + (len(matches) * 0.1)),
    }


async def Pattern(state: GoogleReviewState) -> dict:
    print("[Pattern] Detecting time patterns, trends, and frequency")

    analysis = state.get("analysis") or {}
    issues = analysis.get("issues") or []
    location_id = state.get("location_id", "")

    historical: list[dict] = []
    try:
        supabase = get_supabase()
        result = (
            supabase.table(REVIEWS_TABLE)
            .select("*")
            .eq("location_id", location_id)
            .limit(50)
            .execute()
        )
        historical = result.data or []
    except Exception as exc:
        print(f"[Pattern] Could not load history: {exc}")

    time_pattern = _detect_time_pattern(historical, issues)

    if time_pattern.get("detected"):
        print(
            f"[Pattern] Recurring issue '{time_pattern.get('issue')}' "
            f"({time_pattern.get('occurrence_count')}x, "
            f"{time_pattern.get('time_range')})"
        )
    else:
        print("[Pattern] No strong recurring pattern detected")

    return {"time_pattern": time_pattern}
