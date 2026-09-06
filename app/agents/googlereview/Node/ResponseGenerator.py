"""ACTION layer — Response Generator.

Drafts a public Google review reply using brand tone, response rules,
and the AI analysis of the review.
"""

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app.agents.googlereview.State.reviewstate import GoogleReviewState

PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You write public Google Business Profile review replies.

Guidelines:
- Tone: {brand_tone}
- Keep replies concise (2-4 sentences)
- Thank the reviewer by name when available
- Never argue, blame the customer, or share private details
- For complaints: acknowledge, apologize when appropriate, invite offline resolution
- For praise: thank sincerely and reinforce what went well
- Follow business rules: {response_rules}
""",
        ),
        (
            "human",
            """
Business: {business_name}
Reviewer: {reviewer_name}
Rating: {rating}/5
Review: {review_text}

Analysis:
- Sentiment: {sentiment}
- Issues: {issues}
- Positive points: {positive_points}
- Urgency: {urgency}

Write the public reply only.
""",
        ),
    ]
)

_generator = PROMPT | ChatOpenAI(**{"model": "gpt-4o-mini", "temperature": 0.3})


async def ResponseGenerator(state: GoogleReviewState) -> dict:
    print("[ResponseGenerator] Drafting public Google reply")

    analysis = state.get("analysis") or {}
    response = await _generator.ainvoke(
        {
            "brand_tone": state.get("brand_tone", "professional and empathetic"),
            "response_rules": ", ".join(state.get("response_rules") or []),
            "business_name": state.get("business_name", "Business"),
            "reviewer_name": state.get("reviewer_name") or "there",
            "rating": state.get("rating", 3),
            "review_text": state.get("review_text", ""),
            "sentiment": analysis.get("sentiment", "neutral"),
            "issues": ", ".join(analysis.get("issues") or []),
            "positive_points": ", ".join(analysis.get("positive_points") or []),
            "urgency": analysis.get("urgency", "low"),
        }
    )

    return {
        "generated_response": response.content,
        "actions": (state.get("actions") or [])
        + [
            {
                "action_type": "generate_response",
                "status": "completed",
                "message": "Draft reply generated",
                "external_id": None,
            }
        ],
    }
