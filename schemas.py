from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
import re


class WebhookPayload(BaseModel):
    """Webhook message payload"""
    message_id: str = Field(..., min_length=1)
    from_: str = Field(..., alias="from")
    to: str
    ts: str
    text: Optional[str] = Field(None, max_length=4096)
    
    @field_validator("from_", "to")
    @classmethod
    def validate_e164(cls, v: str) -> str:
        """Validate E.164 format: starts with +, then digits only"""
        if not v.startswith("+"):
            raise ValueError("Phone number must start with +")
        if not re.match(r'^\+\d+$', v):
            raise ValueError("Phone number must be + followed by digits only")
        return v
    
    @field_validator("ts")
    @classmethod
    def validate_timestamp(cls, v: str) -> str:
        """Validate ISO-8601 UTC timestamp with Z suffix"""
        if not v.endswith("Z"):
            raise ValueError("Timestamp must end with Z")
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError("Invalid ISO-8601 timestamp format")
        return v


class Message(BaseModel):
    """Message response model"""
    message_id: str
    from_: str = Field(..., alias="from")
    to: str
    ts: str
    text: Optional[str] = None
    
    class Config:
        populate_by_name = True


class MessagesResponse(BaseModel):
    """Paginated messages response"""
    data: List[Message]
    total: int
    limit: int
    offset: int


class SenderCount(BaseModel):
    """Sender message count"""
    from_: str = Field(..., alias="from")
    count: int
    
    class Config:
        populate_by_name = True


class StatsResponse(BaseModel):
    """Statistics response"""
    total_messages: int
    senders_count: int
    messages_per_sender: List[SenderCount]
    first_message_ts: Optional[str] = None
    last_message_ts: Optional[str] = None