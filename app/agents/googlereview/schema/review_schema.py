from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    username: str | None = None
    auth_method: str | None = None


class User(BaseModel):
    email: str
    full_name: str | None = None
    disabled: bool = False


class GoogleBusinessAccount(BaseModel):
    name: str
    account_name: str | None = None
    type: str | None = None
    role: str | None = None


class GoogleBusinessLocation(BaseModel):
    name: str
    title: str | None = None
    store_code: str | None = None
    address: dict[str, Any] | None = None


class GoogleBusinessConnection(BaseModel):
    user_email: str
    google_sub: str | None = None
    accounts: list[GoogleBusinessAccount] = Field(default_factory=list)
    locations: list[GoogleBusinessLocation] = Field(default_factory=list)
    connected_at: datetime | None = None


class GoogleConnectStatusResponse(BaseModel):
    connected: bool
    user_email: str | None = None
    account_count: int = 0
    location_count: int = 0


class GoogleAuthCallbackResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_email: str
    accounts: list[GoogleBusinessAccount]
    locations: list[GoogleBusinessLocation]


class GoogleBusinessReview(BaseModel):
    review_id: str
    review_name: str | None = None
    business_id: str
    location_id: str
    location_title: str | None = None
    reviewer_name: str | None = None
    review_text: str
    rating: int
    review_created_at: str
    reply_comment: str | None = None


class GoogleReviewsSyncRequest(BaseModel):
    location_id: str | None = None
    run_agent: bool = True
    limit: int = Field(default=20, ge=1, le=100)
    business_name: str | None = None
    business_type: str = "general"
    brand_tone: str = "professional and empathetic"
