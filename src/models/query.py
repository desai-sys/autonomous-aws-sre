from pydantic import BaseModel, Field
from typing import Optional, Dict
from datetime import datetime


class Query(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    customer_id: str
    context: Optional[Dict] = None
    timestamp: datetime = Field(default_factory=datetime.now)


class Resolution(BaseModel):
    text: str
    resolution_type: str = Field(..., pattern=r'^(rag|action|escalated)$')
    confidence: float = Field(..., ge=0.0, le=1.0)
    ticket_id: Optional[str] = None
    escalate: bool = False
    metadata: Optional[Dict] = None

