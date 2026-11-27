"""Phase 3.2.2.2: offer negotiation lineage, actor attribution and response notes."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006_offers_phase3222"
down_revision = "0005_procurement_phase3221"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("buyer_offers") as batch_op:
        batch_op.add_column(sa.Column("parent_offer_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            constraint_name="fk_offer_parent",
            referent_table="buyer_offers",
            local_cols=["parent_offer_id"],
            remote_cols=["id"],
            ondelete="SET NULL",
        )
        batch_op.add_column(sa.Column("actor_user_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            constraint_name="fk_offer_actor_user",
            referent_table="users",
            local_cols=["actor_user_id"],
            remote_cols=["id"],
            ondelete="SET NULL",
        )
        batch_op.add_column(sa.Column("actor_role", sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column("response_note", sa.String(length=500), nullable=True))
        batch_op.create_index("ix_buyer_offers_parent_offer_id", ["parent_offer_id"])
        batch_op.create_index("ix_buyer_offers_actor_user_id", ["actor_user_id"])

    # A request may have only one live pending turn and one accepted agreement.
    op.create_index(
        "uq_offer_active_pending",
        "buyer_offers",
        ["request_id"],
        unique=True,
        sqlite_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        "uq_offer_accepted",
        "buyer_offers",
        ["request_id"],
        unique=True,
        sqlite_where=sa.text("status = 'accepted'"),
    )


def downgrade() -> None:
    op.drop_index("uq_offer_accepted", table_name="buyer_offers")
    op.drop_index("uq_offer_active_pending", table_name="buyer_offers")
    with op.batch_alter_table("buyer_offers") as batch_op:
        batch_op.drop_index("ix_buyer_offers_actor_user_id")
        batch_op.drop_index("ix_buyer_offers_parent_offer_id")
        batch_op.drop_column("response_note")
        batch_op.drop_column("actor_role")
        batch_op.drop_constraint("fk_offer_actor_user", type_="foreignkey")
        batch_op.drop_column("actor_user_id")
        batch_op.drop_constraint("fk_offer_parent", type_="foreignkey")
        batch_op.drop_column("parent_offer_id")
