from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class ChannelCreate(BaseModel):
    name: str


class ChannelResponse(BaseModel):
    id: str
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MessageIn(BaseModel):
    content: str
    author: str = "User"


class DecisionResponse(BaseModel):
    id: str
    channel_id: str
    decision_text: str
    context: str
    alternatives: List[str]
    rationale: str
    owner: str
    status: str
    confidence: float
    tags: List[str]
    created_at: datetime
    confirmed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class DecisionUpdate(BaseModel):
    decision_text: Optional[str] = None
    context: Optional[str] = None
    alternatives: Optional[List[str]] = None
    rationale: Optional[str] = None
    owner: Optional[str] = None


class AnalyzeResponse(BaseModel):
    detection: dict          # {detected, confidence, reasoning}
    draft: Optional[DecisionResponse] = None
    related: Optional[DecisionResponse] = None


class SearchResponse(BaseModel):
    results: List[DecisionResponse]
    query: str
