from typing import Optional
from pydantic import BaseModel


class ExtractInstagramRequest(BaseModel):
    campaign_id: str
    username: str


class PostingDetailsRequest(BaseModel):
    campaign_id: str
    username: str
    url: str
    influencer_id: Optional[str] = None