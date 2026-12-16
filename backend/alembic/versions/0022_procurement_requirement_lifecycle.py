"""Stage 6.2 — procurement requirement lifecycle and audit history.

Additive, forward-only migration:

* lifecycle and procurement detail columns on ``industry_requirements``
  (status, title, total quantity, units, indicative/confirmed price detail,
  collection/quality requirements, lifecycle timestamps and ``version``);
* a new append-only ``industry_requirement_events`` table that stores every
  lifecycle transition and material edit.

Existing rows are preserved. A previously-active requirement becomes
``published`` and an inactive one becomes ``closed`` so no historical record is
silently hidden or resurrected. Fresh installs are created from SQLAlchemy
metadata by ``0001_baseline`` and already contain these objects; every operation
below is guarded, making the migration idempotent on an up-to-date schema.
Downgrade is refused because the requirement history is audit data and cannot be
safely discarded.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0022_procurement_requirement_lifecycle"
down_revision = "0021_industry_verification_workflow"
branch_labels = None
depends_on = None


def _has_table(bind: sa.engine.Connection, table: str) -> bool:
    return sa.inspect(bind).has_table(table)


def _has_column(bind: sa.engine.Connection, table: str, column: str) -> bool:
    if not _has_table(bind, table):
        return False
    return column in {col["name"] for col in sa.inspect(bind).get_columns(table)}


def _has_index(bind: sa.engine.Connection, table: str, index: str) -> bool:
    if not _has_table(bind, table):
        return False
    return index in {idx["name"] for idx in sa.inspect(bind).get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()

    if _has_table(bind, "industry_requirements"):
        if not _has_column(bind, "industry_requirements", "status"):
            op.add_column(
                "industry_requirements",
                sa.Column(
                    "status",
                    sa.String(length=16),
                    nullable=False,
                    server_default="draft",
                ),
            )
        if not _has_column(bind, "industry_requirements", "title"):
            op.add_column(
                "industry_requirements",
                sa.Column("title", sa.String(length=200), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "total_quantity_kg"):
            op.add_column(
                "industry_requirements",
                sa.Column("total_quantity_kg", sa.Numeric(12, 2), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "quantity_unit"):
            op.add_column(
                "industry_requirements",
                sa.Column(
                    "quantity_unit",
                    sa.String(length=16),
                    nullable=False,
                    server_default="kg",
                ),
            )
        if not _has_column(bind, "industry_requirements", "currency"):
            op.add_column(
                "industry_requirements",
                sa.Column(
                    "currency",
                    sa.String(length=3),
                    nullable=False,
                    server_default="INR",
                ),
            )
        if not _has_column(bind, "industry_requirements", "price_unit"):
            op.add_column(
                "industry_requirements",
                sa.Column(
                    "price_unit",
                    sa.String(length=16),
                    nullable=False,
                    server_default="INR_per_kg",
                ),
            )
        if not _has_column(bind, "industry_requirements", "price_type"):
            op.add_column(
                "industry_requirements",
                sa.Column(
                    "price_type",
                    sa.String(length=16),
                    nullable=False,
                    server_default="indicative",
                ),
            )
        if not _has_column(bind, "industry_requirements", "min_price_per_kg"):
            op.add_column(
                "industry_requirements",
                sa.Column("min_price_per_kg", sa.Numeric(10, 2), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "max_price_per_kg"):
            op.add_column(
                "industry_requirements",
                sa.Column("max_price_per_kg", sa.Numeric(10, 2), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "price_updated_at"):
            op.add_column(
                "industry_requirements",
                sa.Column("price_updated_at", sa.DateTime(), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "collection_location"):
            op.add_column(
                "industry_requirements",
                sa.Column("collection_location", sa.String(length=255), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "quality_requirements"):
            op.add_column(
                "industry_requirements",
                sa.Column("quality_requirements", sa.Text(), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "moisture_max_pct"):
            op.add_column(
                "industry_requirements",
                sa.Column("moisture_max_pct", sa.Float(), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "published_at"):
            op.add_column(
                "industry_requirements",
                sa.Column("published_at", sa.DateTime(), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "paused_at"):
            op.add_column(
                "industry_requirements",
                sa.Column("paused_at", sa.DateTime(), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "closed_at"):
            op.add_column(
                "industry_requirements",
                sa.Column("closed_at", sa.DateTime(), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "expired_at"):
            op.add_column(
                "industry_requirements",
                sa.Column("expired_at", sa.DateTime(), nullable=True),
            )
        if not _has_column(bind, "industry_requirements", "created_by"):
            op.add_column(
                "industry_requirements",
                sa.Column(
                    "created_by",
                    sa.Integer(),
                    sa.ForeignKey("users.id", ondelete="SET NULL"),
                    nullable=True,
                ),
            )
        if not _has_column(bind, "industry_requirements", "version"):
            op.add_column(
                "industry_requirements",
                sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            )

        # Preserve the meaning of the historical ``is_active`` flag: active rows
        # stay live (published) and inactive rows stay retired (closed).
        op.execute(
            "UPDATE industry_requirements SET status = 'published' WHERE is_active = 1"
        )
        op.execute(
            "UPDATE industry_requirements SET status = 'closed' WHERE is_active = 0"
        )
        op.execute(
            "UPDATE industry_requirements SET "
            "total_quantity_kg = COALESCE(max_quantity_kg, min_quantity_kg) "
            "WHERE total_quantity_kg IS NULL"
        )
        op.execute(
            "UPDATE industry_requirements SET version = 1 WHERE version IS NULL"
        )

    if _has_table(bind, "industry_requirements") and not _has_index(
        bind, "industry_requirements", "ix_industry_requirements_status"
    ):
        op.create_index(
            "ix_industry_requirements_status",
            "industry_requirements",
            ["status"],
        )

    if not _has_table(bind, "industry_requirement_events"):
        op.create_table(
            "industry_requirement_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "requirement_id",
                sa.Integer(),
                sa.ForeignKey("industry_requirements.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("action", sa.String(length=32), nullable=False),
            sa.Column("from_status", sa.String(length=16), nullable=True),
            sa.Column("to_status", sa.String(length=16), nullable=True),
            sa.Column(
                "actor_user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("actor_role", sa.String(length=16), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("changes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )

    if _has_table(bind, "industry_requirement_events"):
        if not _has_index(
            bind,
            "industry_requirement_events",
            "ix_industry_requirement_events_requirement_id",
        ):
            op.create_index(
                "ix_industry_requirement_events_requirement_id",
                "industry_requirement_events",
                ["requirement_id"],
            )
        if not _has_index(
            bind,
            "industry_requirement_events",
            "ix_industry_requirement_events_action",
        ):
            op.create_index(
                "ix_industry_requirement_events_action",
                "industry_requirement_events",
                ["action"],
            )
        if not _has_index(
            bind,
            "industry_requirement_events",
            "ix_industry_requirement_events_actor_user_id",
        ):
            op.create_index(
                "ix_industry_requirement_events_actor_user_id",
                "industry_requirement_events",
                ["actor_user_id"],
            )
        if not _has_index(
            bind,
            "industry_requirement_events",
            "ix_industry_requirement_events_created_at",
        ):
            op.create_index(
                "ix_industry_requirement_events_created_at",
                "industry_requirement_events",
                ["created_at"],
            )


def downgrade() -> None:
    raise RuntimeError(
        "0022_procurement_requirement_lifecycle is forward-only. The requirement "
        "events are append-only audit history and cannot be safely discarded. "
        "Restore the pre-upgrade backup instead (see backend/README.md)."
    )
