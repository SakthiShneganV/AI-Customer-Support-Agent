"""Request/response shapes (validation)."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    role: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[int] = None


class ChatOut(BaseModel):
    conversation_id: int
    message_id: int
    answer: str
    sources: list[dict]
    category: str
    grounded: bool
    escalated: bool
    ticket_id: Optional[int] = None


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    sources: list[dict]
    category: Optional[str]
    grounded: Optional[bool]
    created_at: datetime


class ConversationOut(BaseModel):
    id: int
    title: str
    status: str
    updated_at: datetime


class FeedbackIn(BaseModel):
    message_id: int
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)


class TicketCreate(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=3000)
    conversation_id: Optional[int] = None


class TicketUpdate(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(open|in_progress|escalated|resolved|closed)$")
    priority: Optional[str] = Field(default=None, pattern="^(low|medium|high|urgent)$")
    admin_note: Optional[str] = Field(default=None, max_length=3000)


class TicketOut(BaseModel):
    id: int
    customer_email: str
    conversation_id: Optional[int]
    subject: str
    description: str
    category: str
    priority: str
    status: str
    admin_note: str
    created_at: datetime
    updated_at: datetime


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    filename: str
    file_type: str
    size_bytes: int
    chunk_count: int
    uploaded_at: datetime


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    order_code: str
    item: str
    status: str
    total_inr: float
    eta: Optional[str]
    placed_at: datetime
