"""Phase 3.2.2.3: contract snapshots, two-party confirmation and cancellation attribution."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007_contracts_phase3223"
down_revision = "0006_offers_phase3222"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("contracts") as batch_op:
        # ``pending_confirmation`` and ``partially_confirmed`` do not fit the legacy width.
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=16),
            type_=sa.String(length=32),
            existing_nullable=False,
        )

        # Immutable snapshots of the accepted offer / request / listing context.
        batch_op.add_column(sa.Column("crop_name", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("variety", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("unit", sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column("freshness_label", sa.String(length=24), nullable=True))
        batch_op.add_column(sa.Column("freshness_score", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("delivery_location", sa.String(length=160), nullable=True))
        batch_op.add_column(sa.Column("delivery_window", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("delivery_date", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("listing_code", sa.String(length=48), nullable=True))
        batch_op.add_column(sa.Column("request_code", sa.String(length=48), nullable=True))
        batch_op.add_column(sa.Column("offer_code", sa.String(length=48), nullable=True))
        batch_op.add_column(sa.Column("buyer_organization", sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column("farmer_name", sa.String(length=160), nullable=True))

        # Two-party confirmation attribution.
        batch_op.add_column(sa.Column("buyer_confirmed_at", sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column("buyer_confirmed_by_user_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            constraint_name="fk_contract_buyer_confirmed_by",
            referent_table="users",
            local_cols=["buyer_confirmed_by_user_id"],
            remote_cols=["id"],
            ondelete="SET NULL",
        )
        batch_op.add_column(sa.Column("farmer_confirmed_at", sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column("farmer_confirmed_by_user_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            constraint_name="fk_contract_farmer_confirmed_by",
            referent_table="users",
            local_cols=["farmer_confirmed_by_user_id"],
            remote_cols=["id"],
            ondelete="SET NULL",
        )

        # Cancellation attribution: who cancelled, in which role, and why.
        batch_op.add_column(sa.Column("cancelled_at", sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column("cancelled_by_user_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            constraint_name="fk_contract_cancelled_by",
            referent_table="users",
            local_cols=["cancelled_by_user_id"],
            remote_cols=["id"],
            ondelete="SET NULL",
        )
        batch_op.add_column(sa.Column("cancelled_by_role", sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column("cancellation_reason", sa.String(length=500), nullable=True))

        batch_op.create_check_constraint(
            "ck_contract_freshness_range",
            "freshness_score IS NULL OR (freshness_score >= 0 AND freshness_score <= 100)",
        )


def downgrade() -> None:
    with op.batch_alter_table("contracts") as batch_op:
        batch_op.drop_constraint("ck_contract_freshness_range", type_="check")
        batch_op.drop_column("cancellation_reason")
        batch_op.drop_column("cancelled_by_role")
        batch_op.drop_constraint("fk_contract_cancelled_by", type_="foreignkey")
        batch_op.drop_column("cancelled_by_user_id")
        batch_op.drop_column("cancelled_at")
        batch_op.drop_constraint("fk_contract_farmer_confirmed_by", type_="foreignkey")
        batch_op.drop_column("farmer_confirmed_by_user_id")
        batch_op.drop_column("farmer_confirmed_at")
        batch_op.drop_constraint("fk_contract_buyer_confirmed_by", type_="foreignkey")
        batch_op.drop_column("buyer_confirmed_by_user_id")
        batch_op.drop_column("buyer_confirmed_at")
        batch_op.drop_column("farmer_name")
        batch_op.drop_column("buyer_organization")
        batch_op.drop_column("offer_code")
        batch_op.drop_column("request_code")
        batch_op.drop_column("listing_code")
        batch_op.drop_column("delivery_date")
        batch_op.drop_column("delivery_window")
        batch_op.drop_column("delivery_location")
        batch_op.drop_column("freshness_score")
        batch_op.drop_column("freshness_label")
        batch_op.drop_column("unit")
        batch_op.drop_column("variety")
        batch_op.drop_column("crop_name")
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=32),
            type_=sa.String(length=16),
            existing_nullable=False,
        )
