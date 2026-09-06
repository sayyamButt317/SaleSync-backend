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
