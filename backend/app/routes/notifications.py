"""Stage 6.7 — recipient-scoped in-app notification endpoints."""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query

from backend.app.core.deps import CurrentUser, DbSession, Pagination
from backend.app.schemas.notifications import (
    MarkAllReadResponse,
    NotificationListResponse,
    NotificationOut,
    NotificationUnreadCountResponse,
)
from backend.app.services.notifications_service import (
    NotificationService,
    notification_to_out,
)

logger = logging.getLogger("anvaya_nova_notifications")

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={"code": "not_found", "message": "Notification not found."},
    )


def _ensure_due_date_notifications(db, user) -> None:
    """Best-effort read-triggered reminders; never break notification reads."""
    try:
        NotificationService.ensure_due_date_notifications(db, user)
    except Exception:  # pragma: no cover - defensive read path
        logger.exception(
            "Approaching-date notification pass failed for user %s", user.id
        )


@router.get("", response_model=NotificationListResponse)
def list_notifications(
    db: DbSession,
    user: CurrentUser,
    pagination: Pagination,
    unread_only: bool = Query(default=False),
):
    _ensure_due_date_notifications(db, user)
    total, items = NotificationService.list_for_user(
        db,
        user.id,
        page=pagination.page,
        page_size=pagination.page_size,
        unread_only=unread_only,
    )
    return NotificationListResponse(
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        unread_count=NotificationService.unread_count(db, user.id),
        items=[NotificationOut(**notification_to_out(item)) for item in items],
    )


@router.get("/unread-count", response_model=NotificationUnreadCountResponse)
def get_unread_count(db: DbSession, user: CurrentUser):
    _ensure_due_date_notifications(db, user)
    return NotificationUnreadCountResponse(
        unread_count=NotificationService.unread_count(db, user.id)
    )


@router.post("/read-all", response_model=MarkAllReadResponse)
def mark_all_notifications_read(db: DbSession, user: CurrentUser):
    marked = NotificationService.mark_all_read(db, user.id)
    return MarkAllReadResponse(
        marked_read=marked,
        unread_count=NotificationService.unread_count(db, user.id),
    )


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(notification_id: int, db: DbSession, user: CurrentUser):
    notification = NotificationService.mark_read(db, user.id, notification_id)
    if notification is None:
        raise _not_found()
    return NotificationOut(**notification_to_out(notification))
