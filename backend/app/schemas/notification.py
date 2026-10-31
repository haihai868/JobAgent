import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict, Field


class NotificationBase(BaseModel):
    title: str = Field(..., description="Notification title")
    content: str = Field(..., description="Notification detailed content")
    type: str = Field("SYSTEM", description="Type of notification: SYSTEM, JOB_ALERT, CV_PARSED, MATCH_READY")
    link: Optional[str] = Field(None, description="Optional navigation link or frontend route")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Contextual metadata payload")


class NotificationCreate(NotificationBase):
    user_id: uuid.UUID = Field(..., description="Owner user UUID (N - 1 relationship)")


class NotificationResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    content: str
    type: str
    is_read: bool
    link: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_json")
    created_at: datetime
    read_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class NotificationListResponse(BaseModel):
    items: List[NotificationResponse]
    total_items: int
    unread_count: int
    page: int
    page_size: int
    total_pages: int


class UnreadCountResponse(BaseModel):
    unread_count: int


class MarkReadResponse(BaseModel):
    id: uuid.UUID
    is_read: bool
    read_at: Optional[datetime] = None
    message: str


class MarkAllReadResponse(BaseModel):
    updated_count: int
    message: str

