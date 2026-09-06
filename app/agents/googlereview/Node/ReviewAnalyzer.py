"""INTELLIGENCE layer — AI Review Analyzer.

Uses an LLM to extract sentiment, complaint categories, urgency, and intent
from the review text and star rating.
"""

from typing import cast
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from app.agents.googlereview.State.reviewstate import (
    GoogleReviewState,
    ReviewAnalysisOutput,
)

PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You analyze Google Business Profile reviews for a reputation manager.

Return structured analysis only. Do not invent facts not present in the review.

Rules:
- 1-2 stars usually imply negative sentiment
- 3 stars is mixed/neutral
- 4-5 stars are usually positive
- Flag requires_human_approval for 1-3 star reviews with complaints
- Flag requires_escalation for safety, legal, harassment, or repeated severe issues
- intent=spam for obvious spam or irrelevant content
""",
        ),
        (
            "human",
            """
Business: {business_name} ({business_type})
Rating: {rating}/5
Review: {review_text}
""",
        ),
    ]
)

_analyzer = PROMPT | ChatOpenAI(
    **{"model": "gpt-4o-mini", "temperature": 0}
).with_structured_output(ReviewAnalysisOutput)


async def ReviewAnalyzer(state: GoogleReviewState) -> dict:
    print("[ReviewAnalyzer] Analyzing sentiment, issues, urgency, and intent")

    result = cast(
        ReviewAnalysisOutput,
        await _analyzer.ainvoke(
            {
                "business_name": state.get("business_name", "Business"),
                "business_type": state.get("business_type", "general"),
                "rating": state.get("rating", 3),
                "review_text": state.get("review_text", ""),
            }
        ),
    )

    rating = state.get("rating", 3)
    requires_human = result.requires_human_approval or rating <= 3

    return {
        "analysis": {
            "sentiment": result.sentiment,
            "rating": rating,
            "categories": result.categories,
            "issues": result.issues,
            "positive_points": result.positive_points,
            "urgency": result.urgency,
            "intent": result.intent,
            "requires_escalation": result.requires_escalation,
            "requires_human_approval": requires_human,
        }
    }
