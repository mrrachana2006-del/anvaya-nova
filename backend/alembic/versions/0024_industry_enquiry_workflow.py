"""Stage 6.5 — farmer enquiries and industry response workflow.

Additive, forward-only migration:

* ``industry_enquiries`` — the controlled communication record linking one of a
  farmer's published produce listings to an eligible Stage 6.4 procurement
  requirement and the owning industry organisation;
* ``industry_enquiry_events`` — append-only workflow history for every status
  transition, response and information exchange.

Both tables are new, so no existing record is modified. Every operation is
guarded and idempotent on a fresh schema created from SQLAlchemy metadata by
``0001_baseline``. Downgrade is refused because the history is audit data.

The unique partial index ``uq_industry_enquiries_active`` prevents a duplicate
*live* enquiry for the same farmer listing and industry requirement while still
allowing a deliberate resubmission after a rejection or withdrawal.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0024_industry_enquiry_workflow"
down_revision = "0023_farmer_listing_lifecycle"
branch_labels = None
depends_on = None

_ACTIVE_ENQUIRY_SQL = (
    "status IN ('submitted', 'under_review', 'information_requested', 'accepted')"
)


def _has_table(bind: sa.engine.Connection, table: str) -> bool:
    return sa.inspect(bind).has_table(table)


def _has_index(bind: sa.engine.Connection, table: str, index: str) -> bool:
    if not _has_table(bind, table):
        return False
    return index in {idx["name"] for idx in sa.inspect(bind).get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()

    if not _has_table(bind, "industry_enquiries"):
        op.create_table(
            "industry_enquiries",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("enquiry_code", sa.String(length=48), nullable=False),
            sa.Column(
                "farmer_id",
                sa.Integer(),
                sa.ForeignKey("farmer_profiles.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "listing_id",
                sa.Integer(),
                sa.ForeignKey("produce_listings.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("listing_code", sa.String(length=48), nullable=False),
            sa.Column(
                "industry_id",
                sa.Integer(),
                sa.ForeignKey("industries.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "buyer_id",
                sa.Integer(),
                sa.ForeignKey("buyer_profiles.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "requirement_id",
                sa.Integer(),
                sa.ForeignKey("industry_requirements.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "crop_id",
                sa.String(length=64),
                sa.ForeignKey("crops.crop_id"),
                nullable=False,
            ),
            sa.Column("quantity_kg", sa.Numeric(12, 2), nullable=True),
            sa.Column(
                "status",
                sa.String(length=24),
                nullable=False,
                server_default="submitted",
            ),
            sa.Column("message", sa.Text(), nullable=True),
            sa.Column("last_response", sa.Text(), nullable=True),
            sa.Column("last_farmer_message", sa.Text(), nullable=True),
            sa.Column("submitted_at", sa.DateTime(), nullable=False),
            sa.Column("review_started_at", sa.DateTime(), nullable=True),
            sa.Column("information_requested_at", sa.DateTime(), nullable=True),
            sa.Column("accepted_at", sa.DateTime(), nullable=True),
            sa.Column("rejected_at", sa.DateTime(), nullable=True),
            sa.Column("withdrawn_at", sa.DateTime(), nullable=True),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint(
                "quantity_kg IS NULL OR quantity_kg > 0",
                name="ck_industry_enquiry_quantity_positive",
            ),
        )

    if _has_table(bind, "industry_enquiries"):
        if not _has_index(bind, "industry_enquiries", "ix_industry_enquiries_enquiry_code"):
            op.create_index(
                "ix_industry_enquiries_enquiry_code",
                "industry_enquiries",
                ["enquiry_code"],
                unique=True,
            )
        if not _has_index(bind, "industry_enquiries", "ix_industry_enquiries_farmer_id"):
            op.create_index(
                "ix_industry_enquiries_farmer_id",
                "industry_enquiries",
                ["farmer_id"],
            )
        if not _has_index(bind, "industry_enquiries", "ix_industry_enquiries_listing_id"):
            op.create_index(
                "ix_industry_enquiries_listing_id",
                "industry_enquiries",
                ["listing_id"],
            )
        if not _has_index(bind, "industry_enquiries", "ix_industry_enquiries_listing_code"):
            op.create_index(
                "ix_industry_enquiries_listing_code",
                "industry_enquiries",
                ["listing_code"],
            )
        if not _has_index(bind, "industry_enquiries", "ix_industry_enquiries_industry_id"):
            op.create_index(
                "ix_industry_enquiries_industry_id",
                "industry_enquiries",
                ["industry_id"],
            )
        if not _has_index(bind, "industry_enquiries", "ix_industry_enquiries_buyer_id"):
            op.create_index(
                "ix_industry_enquiries_buyer_id",
                "industry_enquiries",
                ["buyer_id"],
            )
        if not _has_index(
            bind, "industry_enquiries", "ix_industry_enquiries_requirement_id"
        ):
            op.create_index(
                "ix_industry_enquiries_requirement_id",
                "industry_enquiries",
                ["requirement_id"],
            )
        if not _has_index(bind, "industry_enquiries", "ix_industry_enquiries_crop_id"):
            op.create_index(
                "ix_industry_enquiries_crop_id",
                "industry_enquiries",
                ["crop_id"],
            )
        if not _has_index(bind, "industry_enquiries", "ix_industry_enquiries_status"):
            op.create_index(
                "ix_industry_enquiries_status",
                "industry_enquiries",
                ["status"],
            )
        if not _has_index(bind, "industry_enquiries", "ix_industry_enquiries_created_at"):
            op.create_index(
                "ix_industry_enquiries_created_at",
                "industry_enquiries",
                ["created_at"],
            )
        if not _has_index(
            bind, "industry_enquiries", "ix_industry_enquiries_industry_status"
        ):
            op.create_index(
                "ix_industry_enquiries_industry_status",
                "industry_enquiries",
                ["industry_id", "status"],
            )
        if not _has_index(
            bind, "industry_enquiries", "ix_industry_enquiries_farmer_status"
        ):
            op.create_index(
                "ix_industry_enquiries_farmer_status",
                "industry_enquiries",
                ["farmer_id", "status"],
            )
        if not _has_index(bind, "industry_enquiries", "uq_industry_enquiries_active"):
            op.create_index(
                "uq_industry_enquiries_active",
                "industry_enquiries",
                ["farmer_id", "listing_id", "requirement_id"],
                unique=True,
                sqlite_where=sa.text(_ACTIVE_ENQUIRY_SQL),
                postgresql_where=sa.text(_ACTIVE_ENQUIRY_SQL),
            )

    if not _has_table(bind, "industry_enquiry_events"):
        op.create_table(
            "industry_enquiry_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "enquiry_id",
                sa.Integer(),
                sa.ForeignKey("industry_enquiries.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("action", sa.String(length=32), nullable=False),
            sa.Column("from_status", sa.String(length=24), nullable=True),
            sa.Column("to_status", sa.String(length=24), nullable=True),
            sa.Column(
                "actor_user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("actor_role", sa.String(length=16), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )

    if _has_table(bind, "industry_enquiry_events"):
        if not _has_index(
            bind, "industry_enquiry_events", "ix_industry_enquiry_events_enquiry_id"
        ):
            op.create_index(
                "ix_industry_enquiry_events_enquiry_id",
                "industry_enquiry_events",
                ["enquiry_id"],
            )
        if not _has_index(
            bind, "industry_enquiry_events", "ix_industry_enquiry_events_action"
        ):
            op.create_index(
                "ix_industry_enquiry_events_action",
                "industry_enquiry_events",
                ["action"],
            )
        if not _has_index(
            bind, "industry_enquiry_events", "ix_industry_enquiry_events_actor_user_id"
        ):
            op.create_index(
                "ix_industry_enquiry_events_actor_user_id",
                "industry_enquiry_events",
                ["actor_user_id"],
            )
        if not _has_index(
            bind, "industry_enquiry_events", "ix_industry_enquiry_events_created_at"
        ):
            op.create_index(
                "ix_industry_enquiry_events_created_at",
                "industry_enquiry_events",
                ["created_at"],
            )


def downgrade() -> None:
    raise RuntimeError(
        "0024_industry_enquiry_workflow is forward-only. Enquiry events are "
        "append-only communication history and cannot be safely discarded. "
        "Restore the pre-upgrade backup instead (see backend/README.md)."
    )
