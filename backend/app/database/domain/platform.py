"""
Platform models: notifications, append-only audit log and key/value settings.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import relationship

from backend.app.database.session import Base
from backend.app.database.domain.base import TimestampMixin, utcnow
from backend.app.database.domain.enums import NotificationSeverity, enum_col


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"

    id = sa.Column(sa.Integer, primary_key=True)
    user_id = sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type = sa.Column(sa.String(48), nullable=False, default="system")
    severity = sa.Column(
        enum_col(NotificationSeverity, "notification_severity", 16),
        nullable=False,
        default=NotificationSeverity.INFO,
        index=True,
    )
    title = sa.Column(sa.String(200), nullable=False)
    message = sa.Column(sa.Text, nullable=True)
    link = sa.Column(sa.String(255), nullable=True)
    is_read = sa.Column(sa.Boolean, nullable=False, default=False, index=True)

    # ---- Stage 6.7 event provenance ---------------------------------------
    # ``type`` above remains the broad category for historical rows. New rows
    # also record the precise business event, the related entity and an optional
    # deterministic idempotency key so a retried request cannot create a second
    # notification for the same recipient and event.
    event_type = sa.Column(sa.String(64), nullable=True, index=True)
    entity_type = sa.Column(sa.String(32), nullable=True, index=True)
    entity_id = sa.Column(sa.String(64), nullable=True)
    idempotency_key = sa.Column(sa.String(160), nullable=True)
    read_at = sa.Column(sa.DateTime, nullable=True)

    __table_args__ = (
        sa.Index("ix_notifications_user_read", "user_id", "is_read"),
        sa.Index("ix_notifications_user_created", "user_id", "created_at"),
        sa.Index(
            "uq_notifications_user_idempotency",
            "user_id",
            "idempotency_key",
            unique=True,
        ),
    )


class AuditLog(Base):
    """Append-only record of security-relevant and state-changing operations."""

    __tablename__ = "audit_logs"

    id = sa.Column(sa.Integer, primary_key=True)
    user_id = sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_role = sa.Column(sa.String(16), nullable=True)
    action = sa.Column(sa.String(64), nullable=False, index=True)
    entity_type = sa.Column(sa.String(64), nullable=True, index=True)
    entity_id = sa.Column(sa.String(64), nullable=True)
    ip_address = sa.Column(sa.String(64), nullable=True)
    user_agent = sa.Column(sa.String(255), nullable=True)
    metadata_json = sa.Column(sa.Text, nullable=True)
    created_at = sa.Column(sa.DateTime, nullable=False, default=utcnow, index=True)

    user = relationship("User")


class SystemSetting(Base, TimestampMixin):
    __tablename__ = "system_settings"

    id = sa.Column(sa.Integer, primary_key=True)
    key = sa.Column(sa.String(96), unique=True, nullable=False, index=True)
    value = sa.Column(sa.Text, nullable=True)
    description = sa.Column(sa.String(255), nullable=True)
    updated_by = sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
