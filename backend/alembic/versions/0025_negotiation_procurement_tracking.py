"""Stage 6.6 — negotiation and procurement agreement tracking.

Additive, forward-only migration:

* ``enquiry_negotiations`` — one negotiation thread per accepted Stage 6.5
  enquiry, owned by the farmer and the industry organisation;
* ``enquiry_proposals`` — append-only proposal/counterproposal turns with frozen
  commercial terms and normalised quantity/price;
* ``enquiry_negotiation_events`` — append-only negotiation history;
* ``procurement_agreements`` — a recorded arrangement created explicitly from an
  agreed negotiation and its accepted proposal;
* ``procurement_agreement_events`` — append-only agreement status history.

Every table is new, so no existing record is modified. Every operation is
guarded and idempotent on a fresh schema created from SQLAlchemy metadata by
``0001_baseline``. Downgrade is refused because the history is audit data.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0025_negotiation_procurement_tracking"
down_revision = "0024_industry_enquiry_workflow"
branch_labels = None
depends_on = None

_UNIT_SQL = "unit IN ('kg', 'quintal', 'tonne')"
_CURRENCY_SQL = "currency = 'INR'"


def _has_table(bind: sa.engine.Connection, table: str) -> bool:
    return sa.inspect(bind).has_table(table)


def _has_index(bind: sa.engine.Connection, table: str, index: str) -> bool:
    if not _has_table(bind, table):
        return False
    return index in {idx["name"] for idx in sa.inspect(bind).get_indexes(table)}


def _create_index(
    bind: sa.engine.Connection,
    table: str,
    name: str,
    columns: list[str],
    *,
    unique: bool = False,
) -> None:
    if not _has_index(bind, table, name):
        op.create_index(name, table, columns, unique=unique)


def upgrade() -> None:
    bind = op.get_bind()

    if not _has_table(bind, "enquiry_negotiations"):
        op.create_table(
            "enquiry_negotiations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("negotiation_code", sa.String(length=48), nullable=False),
            sa.Column(
                "enquiry_id",
                sa.Integer(),
                sa.ForeignKey("industry_enquiries.id", ondelete="CASCADE"),
                nullable=False,
            ),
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
            sa.Column(
                "status",
                sa.String(length=24),
                nullable=False,
                server_default="initiated",
            ),
            sa.Column("initiation_note", sa.Text(), nullable=True),
            sa.Column("expires_at", sa.DateTime(), nullable=True),
            sa.Column("agreed_at", sa.DateTime(), nullable=True),
            sa.Column("rejected_at", sa.DateTime(), nullable=True),
            sa.Column("expired_at", sa.DateTime(), nullable=True),
            sa.Column("cancelled_at", sa.DateTime(), nullable=True),
            sa.Column(
                "cancelled_by_user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("cancelled_by_role", sa.String(length=16), nullable=True),
            sa.Column("cancellation_reason", sa.Text(), nullable=True),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint(
                "enquiry_id", name="uq_enquiry_negotiations_enquiry"
            ),
            sa.CheckConstraint(
                "version >= 1", name="ck_negotiation_version_positive"
            ),
        )

    if _has_table(bind, "enquiry_negotiations"):
        _create_index(
            bind,
            "enquiry_negotiations",
            "ix_enquiry_negotiations_negotiation_code",
            ["negotiation_code"],
            unique=True,
        )
        for column in (
            "farmer_id",
            "listing_id",
            "listing_code",
            "industry_id",
            "buyer_id",
            "requirement_id",
            "crop_id",
            "status",
            "expires_at",
            "created_at",
        ):
            _create_index(
                bind,
                "enquiry_negotiations",
                f"ix_enquiry_negotiations_{column}",
                [column],
            )
        _create_index(
            bind,
            "enquiry_negotiations",
            "ix_enquiry_negotiations_farmer_status",
            ["farmer_id", "status"],
        )
        _create_index(
            bind,
            "enquiry_negotiations",
            "ix_enquiry_negotiations_industry_status",
            ["industry_id", "status"],
        )

    if not _has_table(bind, "enquiry_proposals"):
        op.create_table(
            "enquiry_proposals",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("proposal_code", sa.String(length=48), nullable=False),
            sa.Column(
                "negotiation_id",
                sa.Integer(),
                sa.ForeignKey("enquiry_negotiations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "parent_proposal_id",
                sa.Integer(),
                sa.ForeignKey("enquiry_proposals.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "actor_user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("actor_role", sa.String(length=16), nullable=False),
            sa.Column("quantity_value", sa.Numeric(14, 2), nullable=False),
            sa.Column("unit", sa.String(length=16), nullable=False),
            sa.Column("quantity_kg", sa.Numeric(14, 2), nullable=False),
            sa.Column("price_per_unit", sa.Numeric(12, 2), nullable=False),
            sa.Column("price_per_kg", sa.Numeric(12, 2), nullable=False),
            sa.Column("currency", sa.String(length=3), nullable=False),
            sa.Column("total_value", sa.Numeric(14, 2), nullable=False),
            sa.Column("collection_or_delivery_date", sa.Date(), nullable=True),
            sa.Column("location", sa.String(length=255), nullable=True),
            sa.Column("terms", sa.Text(), nullable=True),
            sa.Column(
                "status",
                sa.String(length=16),
                nullable=False,
                server_default="pending",
            ),
            sa.Column("status_changed_at", sa.DateTime(), nullable=True),
            sa.Column(
                "status_changed_by_user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("status_changed_by_role", sa.String(length=16), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint(
                "quantity_value > 0 AND quantity_kg > 0",
                name="ck_enquiry_proposal_quantity_positive",
            ),
            sa.CheckConstraint(
                "price_per_unit > 0 AND price_per_kg > 0",
                name="ck_enquiry_proposal_price_positive",
            ),
            sa.CheckConstraint(
                "total_value > 0", name="ck_enquiry_proposal_total_positive"
            ),
            sa.CheckConstraint(_UNIT_SQL, name="ck_enquiry_proposal_unit"),
            sa.CheckConstraint(_CURRENCY_SQL, name="ck_enquiry_proposal_currency"),
        )

    if _has_table(bind, "enquiry_proposals"):
        _create_index(
            bind,
            "enquiry_proposals",
            "ix_enquiry_proposals_proposal_code",
            ["proposal_code"],
            unique=True,
        )
        for column in (
            "negotiation_id",
            "parent_proposal_id",
            "actor_user_id",
            "actor_role",
            "status",
            "created_at",
        ):
            _create_index(
                bind,
                "enquiry_proposals",
                f"ix_enquiry_proposals_{column}",
                [column],
            )
        _create_index(
            bind,
            "enquiry_proposals",
            "ix_enquiry_proposals_negotiation_status",
            ["negotiation_id", "status"],
        )

    if not _has_table(bind, "enquiry_negotiation_events"):
        op.create_table(
            "enquiry_negotiation_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "negotiation_id",
                sa.Integer(),
                sa.ForeignKey("enquiry_negotiations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "proposal_id",
                sa.Integer(),
                sa.ForeignKey("enquiry_proposals.id", ondelete="SET NULL"),
                nullable=True,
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

    if _has_table(bind, "enquiry_negotiation_events"):
        for column in (
            "negotiation_id",
            "proposal_id",
            "action",
            "actor_user_id",
            "created_at",
        ):
            _create_index(
                bind,
                "enquiry_negotiation_events",
                f"ix_enquiry_negotiation_events_{column}",
                [column],
            )

    if not _has_table(bind, "procurement_agreements"):
        op.create_table(
            "procurement_agreements",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("agreement_code", sa.String(length=48), nullable=False),
            sa.Column(
                "negotiation_id",
                sa.Integer(),
                sa.ForeignKey("enquiry_negotiations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "accepted_proposal_id",
                sa.Integer(),
                sa.ForeignKey("enquiry_proposals.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "enquiry_id",
                sa.Integer(),
                sa.ForeignKey("industry_enquiries.id", ondelete="CASCADE"),
                nullable=False,
            ),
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
            sa.Column("quantity_value", sa.Numeric(14, 2), nullable=False),
            sa.Column("unit", sa.String(length=16), nullable=False),
            sa.Column("quantity_kg", sa.Numeric(14, 2), nullable=False),
            sa.Column("price_per_unit", sa.Numeric(12, 2), nullable=False),
            sa.Column("price_per_kg", sa.Numeric(12, 2), nullable=False),
            sa.Column("currency", sa.String(length=3), nullable=False),
            sa.Column("total_value", sa.Numeric(14, 2), nullable=False),
            sa.Column("collection_or_delivery_date", sa.Date(), nullable=True),
            sa.Column("location", sa.String(length=255), nullable=True),
            sa.Column("terms", sa.Text(), nullable=True),
            sa.Column("farmer_name", sa.String(length=160), nullable=True),
            sa.Column("farmer_code", sa.String(length=32), nullable=True),
            sa.Column("industry_name", sa.String(length=200), nullable=True),
            sa.Column("buyer_organization", sa.String(length=200), nullable=True),
            sa.Column("enquiry_code", sa.String(length=48), nullable=True),
            sa.Column("negotiation_code", sa.String(length=48), nullable=True),
            sa.Column("proposal_code", sa.String(length=48), nullable=True),
            sa.Column(
                "status",
                sa.String(length=24),
                nullable=False,
                server_default="draft",
            ),
            sa.Column("confirmed_at", sa.DateTime(), nullable=True),
            sa.Column("in_progress_at", sa.DateTime(), nullable=True),
            sa.Column("completed_at", sa.DateTime(), nullable=True),
            sa.Column("cancelled_at", sa.DateTime(), nullable=True),
            sa.Column("disputed_at", sa.DateTime(), nullable=True),
            sa.Column(
                "cancelled_by_user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("cancelled_by_role", sa.String(length=16), nullable=True),
            sa.Column("cancellation_reason", sa.Text(), nullable=True),
            sa.Column("dispute_reason", sa.Text(), nullable=True),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint(
                "negotiation_id", name="uq_procurement_agreements_negotiation"
            ),
            sa.UniqueConstraint(
                "accepted_proposal_id", name="uq_procurement_agreements_proposal"
            ),
            sa.CheckConstraint(
                "quantity_value > 0 AND quantity_kg > 0",
                name="ck_procurement_agreement_quantity_positive",
            ),
            sa.CheckConstraint(
                "price_per_unit > 0 AND price_per_kg > 0",
                name="ck_procurement_agreement_price_positive",
            ),
            sa.CheckConstraint(
                "total_value > 0", name="ck_procurement_agreement_total_positive"
            ),
            sa.CheckConstraint(_UNIT_SQL, name="ck_procurement_agreement_unit"),
            sa.CheckConstraint(_CURRENCY_SQL, name="ck_procurement_agreement_currency"),
            sa.CheckConstraint(
                "version >= 1", name="ck_procurement_agreement_version"
            ),
        )

    if _has_table(bind, "procurement_agreements"):
        _create_index(
            bind,
            "procurement_agreements",
            "ix_procurement_agreements_agreement_code",
            ["agreement_code"],
            unique=True,
        )
        for column in (
            "enquiry_id",
            "farmer_id",
            "listing_id",
            "industry_id",
            "buyer_id",
            "requirement_id",
            "crop_id",
            "status",
            "created_at",
        ):
            _create_index(
                bind,
                "procurement_agreements",
                f"ix_procurement_agreements_{column}",
                [column],
            )
        _create_index(
            bind,
            "procurement_agreements",
            "ix_procurement_agreements_farmer_status",
            ["farmer_id", "status"],
        )
        _create_index(
            bind,
            "procurement_agreements",
            "ix_procurement_agreements_industry_status",
            ["industry_id", "status"],
        )

    if not _has_table(bind, "procurement_agreement_events"):
        op.create_table(
            "procurement_agreement_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "agreement_id",
                sa.Integer(),
                sa.ForeignKey("procurement_agreements.id", ondelete="CASCADE"),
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

    if _has_table(bind, "procurement_agreement_events"):
        for column in ("agreement_id", "action", "actor_user_id", "created_at"):
            _create_index(
                bind,
                "procurement_agreement_events",
                f"ix_procurement_agreement_events_{column}",
                [column],
            )


def downgrade() -> None:
    raise RuntimeError(
        "0025_negotiation_procurement_tracking is forward-only. Negotiation "
        "proposals and agreement events are append-only audit history and cannot "
        "be safely discarded. Restore the pre-upgrade backup instead (see "
        "backend/README.md)."
    )
