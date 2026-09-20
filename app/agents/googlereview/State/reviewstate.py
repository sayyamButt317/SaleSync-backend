from enum import Enum
from typing import List, Optional, Required, TypedDict

from pydantic import BaseModel, Field


class AutomationMode(str, Enum):
    MANUAL = "manual"
    SEMI_AUTO = "semi_auto"
    AUTO = "auto"


class ReviewDecision(str, Enum):
    RESPOND = "respond"
    RESPOND_AND_NOTIFY = "respond_and_notify"
    ESCALATE = "escalate"
    IGNORE = "ignore"


class ReviewAnalysisOutput(BaseModel):
    sentiment: str = Field(description="positive | neutral | negative")
    categories: List[str] = Field(default_factory=list)
    issues: List[str] = Field(default_factory=list)
    positive_points: List[str] = Field(default_factory=list)
    urgency: str = Field(description="low | medium | high | critical")
    intent: str = Field(description="praise | complaint | question | mixed | spam")
    requires_escalation: bool = False
    requires_human_approval: bool = False


class RecommendationOutput(BaseModel):
    problem: str
    evidence: str
    recommendation: str
    priority: str = Field(description="low | medium | high")


class GoogleReviewRequest(BaseModel):
    review_id: str
    business_id: str
    location_id: str
    review_text: str
    rating: int = Field(ge=1, le=5)
    review_created_at: str
    reviewer_name: Optional[str] = None
    business_name: str = "Business"
    business_type: str = "general"
    business_timezone: str = "UTC"
    brand_tone: str = "professional and empathetic"
    response_rules: List[str] = Field(default_factory=list)
    automation_mode: AutomationMode = AutomationMode.SEMI_AUTO
    notification_channels: List[str] = Field(default_factory=lambda: ["whatsapp"])
    user_email: Optional[str] = None
    review_name: Optional[str] = None


class ReviewAnalysis(TypedDict, total=False):
    sentiment: str
    rating: int
    categories: List[str]
    issues: List[str]
    positive_points: List[str]
    urgency: str
    intent: str
    requires_escalation: bool
    requires_human_approval: bool


class TimePattern(TypedDict, total=False):
    detected: bool
    time_range: Optional[str]
    issue: Optional[str]
    occurrence_count: int
    confidence: float


class Recommendation(TypedDict, total=False):
    problem: str
    evidence: str
    recommendation: str
    priority: str


class ActionResult(TypedDict, total=False):
    action_type: str
    status: str
    message: Optional[str]
    external_id: Optional[str]


class GoogleReviewState(TypedDict, total=False):
    # Required review input
    review_id: Required[str]
    business_id: Required[str]
    location_id: Required[str]
    review_text: Required[str]
    rating: Required[int]
    review_created_at: Required[str]

    # Business context
    reviewer_name: Optional[str]
    business_name: str
    business_type: str
    business_timezone: str
    brand_tone: str
    response_rules: List[str]
    automation_mode: str
    user_email: Optional[str]
    review_name: Optional[str]

    # Intelligence
    analysis: ReviewAnalysis
    time_pattern: TimePattern
    decision: str
    recommendation: Optional[Recommendation]

    # Action outputs
    generated_response: Optional[str]
    actions: List[ActionResult]
    notification_channels: List[str]
    notification_message: Optional[str]
    crm_task_created: bool
    crm_task_id: Optional[str]
    response_approved: bool
    response_published: bool

    # Errors
    errors: List[str]
