"""INTELLIGENCE layer — AI Recommendation.

Produces one actionable business recommendation using analysis and
pre-detected time patterns from the Pattern node.
"""

from typing import cast

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app.agents.googlereview.State.reviewstate import (
    GoogleReviewState,
    RecommendationOutput,
)

RECOMMEND_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are a reputation intelligence analyst.

Given current review context and detected patterns, produce ONE clear
operational recommendation for the business owner.

Be specific, evidence-based, and practical.
""",
        ),
        (
            "human",
            """
Business: {business_name} ({business_type})
Current rating: {rating}/5
Current issues: {issues}
Historical pattern: {pattern_summary}

Write one recommendation.
""",
        ),
    ]
)

_recommender = RECOMMEND_PROMPT | ChatOpenAI(
    **{"model": "gpt-4o-mini", "temperature": 0.2}
).with_structured_output(RecommendationOutput)


def _pattern_summary(state: GoogleReviewState) -> str:
    time_pattern = state.get("time_pattern") or {}
    if not time_pattern.get("detected"):
        return "No strong recurring pattern yet"

    summary = (
        f"{time_pattern.get('issue')} seen "
        f"{time_pattern.get('occurrence_count')} times"
    )
    if time_pattern.get("time_range"):
        summary += f" around {time_pattern.get('time_range')}"
    return summary


async def GenerateInsight(state: GoogleReviewState) -> dict:
    print("[GenerateInsight] Generating AI recommendation")

    analysis = state.get("analysis") or {}
    issues = analysis.get("issues") or []
    pattern_summary = _pattern_summary(state)

    recommendation = cast(
        RecommendationOutput,
        await _recommender.ainvoke(
            {
                "business_name": state.get("business_name", "Business"),
                "business_type": state.get("business_type", "general"),
                "rating": state.get("rating", 3),
                "issues": ", ".join(issues) or "none",
                "pattern_summary": pattern_summary,
            }
        ),
    )

    return {
        "recommendation": {
            "problem": recommendation.problem,
            "evidence": recommendation.evidence,
            "recommendation": recommendation.recommendation,
            "priority": recommendation.priority,
        },
        "actions": (state.get("actions") or [])
        + [
            {
                "action_type": "generate_insight",
                "status": "completed",
                "message": recommendation.recommendation,
                "external_id": None,
            }
        ],
    }
