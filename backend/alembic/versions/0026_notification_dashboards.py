"""Stage 6.7 — in-app notification event provenance and dashboard support.

Additive, forward-only migration following ``0025``:

* extends the existing ``notifications`` table with the precise business event,
  related entity, read timestamp and a deterministic idempotency key;
* adds a recipient/event unique index so retries cannot create duplicate rows;
* adds a recipient/created index for paginated notification lists.

Every operation is guarded, so a fresh schema created from SQLAlchemy metadata
and an upgrade from ``0025`` both converge. No existing notification content is
modified. The downgrade refuses to discard notification history.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0026_notification_dashboards"
down_revision = "0025_negotiation_procurement_tracking"
branch_labels = None
depends_on = None


def _has_table(bind: sa.engine.Connection, table: str) -> bool:
    return sa.inspect(bind).has_table(table)


def _column_names(bind: sa.engine.Connection, table: str) -> set[str]:
    if not _has_table(bind, table):
        return set()
    return {column["name"] for column in sa.inspect(bind).get_columns(table)}


def _has_index(bind: sa.engine.Connection, table: str, index: str) -> bool:
    if not _has_table(bind, table):
        return False
    return index in {idx["name"] for idx in sa.inspect(bind).get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()

    # ``notifications`` is created by 0001_baseline from the SQLAlchemy metadata,
    # so it exists at every supported revision. This migration only extends it.

    columns = _column_names(bind, "notifications")
    if "event_type" not in columns:
        op.add_column(
            "notifications",
            sa.Column("event_type", sa.String(length=64), nullable=True),
        )
    if "entity_type" not in columns:
        op.add_column(
            "notifications",
            sa.Column("entity_type", sa.String(length=32), nullable=True),
        )
    if "entity_id" not in columns:
        op.add_column(
            "notifications",
            sa.Column("entity_id", sa.String(length=64), nullable=True),
        )
    if "idempotency_key" not in columns:
        op.add_column(
            "notifications",
            sa.Column("idempotency_key", sa.String(length=160), nullable=True),
        )
    if "read_at" not in columns:
        op.add_column(
            "notifications",
            sa.Column("read_at", sa.DateTime(), nullable=True),
        )

    if not _has_index(bind, "notifications", "ix_notifications_user_id"):
        op.create_index(
            "ix_notifications_user_id", "notifications", ["user_id"], unique=False
        )
    if not _has_index(bind, "notifications", "ix_notifications_severity"):
        op.create_index(
            "ix_notifications_severity", "notifications", ["severity"], unique=False
        )
    if not _has_index(bind, "notifications", "ix_notifications_is_read"):
        op.create_index(
            "ix_notifications_is_read", "notifications", ["is_read"], unique=False
        )
    if not _has_index(bind, "notifications", "ix_notifications_event_type"):
        op.create_index(
            "ix_notifications_event_type", "notifications", ["event_type"], unique=False
        )
    if not _has_index(bind, "notifications", "ix_notifications_entity_type"):
        op.create_index(
            "ix_notifications_entity_type", "notifications", ["entity_type"], unique=False
        )
    if not _has_index(bind, "notifications", "ix_notifications_user_read"):
        op.create_index(
            "ix_notifications_user_read", "notifications", ["user_id", "is_read"], unique=False
        )
    if not _has_index(bind, "notifications", "ix_notifications_user_created"):
        op.create_index(
            "ix_notifications_user_created",
            "notifications",
            ["user_id", "created_at"],
            unique=False,
        )
    if not _has_index(bind, "notifications", "uq_notifications_user_idempotency"):
        op.create_index(
            "uq_notifications_user_idempotency",
            "notifications",
            ["user_id", "idempotency_key"],
            unique=True,
        )


def downgrade() -> None:
    raise RuntimeError(
        "0026_notification_dashboards is forward-only. Notification history is "
        "recipient-visible business history and cannot be safely discarded. "
        "Restore the pre-upgrade backup instead (see backend/README.md)."
    )
