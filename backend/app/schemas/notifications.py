"""Stage 6.7 — notification request/response contracts.

Only the recipient's own notifications are ever projected. Titles and messages
are written by the server at event time; clients cannot inject notification
content through these contracts.
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel


class NotificationOut(BaseModel):
    id: int
    event_type: str
    category: Optional[str] = None
    severity: str
    title: str
    message: Optional[str] = None
    link: Optional[str] = None
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    is_read: bool
    created_at: Optional[str] = None
    read_at: Optional[str] = None


class NotificationListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    unread_count: int
    items: List[NotificationOut] = []


class NotificationUnreadCountResponse(BaseModel):
    unread_count: int


class MarkAllReadResponse(BaseModel):
    marked_read: int
    unread_count: int
