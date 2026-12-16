"""Stage 6.1 — verified industry registry and verification workflow.

Additive, forward-only migration:

* new registry columns on ``industries`` (business registration, GSTIN,
  supported commodities, processing capacity detail and review timestamps);
* a new append-only ``industry_verification_events`` table that stores
  verification evidence and approval history.

The historical four-value ``industry_verification`` enum is deliberately not
rewritten: ``UNDER REVIEW`` is derived from a non-null ``review_started_at`` so
existing databases keep working without a destructive CHECK change.

Fresh installs are created from SQLAlchemy metadata by ``0001_baseline`` and
already contain these objects; every operation below is guarded, making the
migration idempotent on an up-to-date schema. Downgrade is refused because the
approval history is audit data and cannot be safely discarded.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0021_industry_verification_workflow"
down_revision = "0020_reconcile_schema_history"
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

    if _has_table(bind, "industries"):
        if not _has_column(bind, "industries", "business_registration_number"):
            op.add_column(
                "industries",
                sa.Column("business_registration_number", sa.String(length=128), nullable=True),
            )
        if not _has_column(bind, "industries", "business_registration_type"):
            op.add_column(
                "industries",
                sa.Column("business_registration_type", sa.String(length=64), nullable=True),
            )
        if not _has_column(bind, "industries", "gstin"):
            op.add_column(
                "industries",
                sa.Column("gstin", sa.String(length=20), nullable=True),
            )
        if not _has_column(bind, "industries", "supported_commodities"):
            op.add_column(
                "industries",
                sa.Column("supported_commodities", sa.Text(), nullable=True),
            )
        if not _has_column(bind, "industries", "processing_capacity_note"):
            op.add_column(
                "industries",
                sa.Column("processing_capacity_note", sa.String(length=255), nullable=True),
            )
        if not _has_column(bind, "industries", "review_started_at"):
            op.add_column(
                "industries",
                sa.Column("review_started_at", sa.DateTime(), nullable=True),
            )
        if not _has_column(bind, "industries", "reviewed_at"):
            op.add_column(
                "industries",
                sa.Column("reviewed_at", sa.DateTime(), nullable=True),
            )
        if not _has_column(bind, "industries", "reviewed_by"):
            op.add_column(
                "industries",
                sa.Column(
                    "reviewed_by",
                    sa.Integer(),
                    sa.ForeignKey("users.id", ondelete="SET NULL"),
                    nullable=True,
                ),
            )
        if not _has_column(bind, "industries", "verification_note"):
            op.add_column(
                "industries",
                sa.Column("verification_note", sa.Text(), nullable=True),
            )
        if not _has_column(bind, "industries", "suspended_at"):
            op.add_column(
                "industries",
                sa.Column("suspended_at", sa.DateTime(), nullable=True),
            )

    if not _has_table(bind, "industry_verification_events"):
        op.create_table(
            "industry_verification_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "industry_id",
                sa.Integer(),
                sa.ForeignKey("industries.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("action", sa.String(length=32), nullable=False),
            sa.Column("from_state", sa.String(length=32), nullable=True),
            sa.Column("to_state", sa.String(length=32), nullable=True),
            sa.Column(
                "actor_user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("actor_role", sa.String(length=16), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("evidence_type", sa.String(length=64), nullable=True),
            sa.Column("evidence_reference", sa.String(length=255), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )

    if _has_table(bind, "industry_verification_events"):
        if not _has_index(
            bind, "industry_verification_events", "ix_industry_verification_events_industry_id"
        ):
            op.create_index(
                "ix_industry_verification_events_industry_id",
                "industry_verification_events",
                ["industry_id"],
            )
        if not _has_index(
            bind, "industry_verification_events", "ix_industry_verification_events_action"
        ):
            op.create_index(
                "ix_industry_verification_events_action",
                "industry_verification_events",
                ["action"],
            )
        if not _has_index(
            bind,
            "industry_verification_events",
            "ix_industry_verification_events_actor_user_id",
        ):
            op.create_index(
                "ix_industry_verification_events_actor_user_id",
                "industry_verification_events",
                ["actor_user_id"],
            )
        if not _has_index(
            bind, "industry_verification_events", "ix_industry_verification_events_created_at"
        ):
            op.create_index(
                "ix_industry_verification_events_created_at",
                "industry_verification_events",
                ["created_at"],
            )


def downgrade() -> None:
    raise RuntimeError(
        "0021_industry_verification_workflow is forward-only. The verification "
        "events are append-only approval history and cannot be safely discarded. "
        "Restore the verified pre-upgrade backup instead (see backend/README.md)."
    )
