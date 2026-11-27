"""Phase 1: generic provenance metadata table.

Additive only. No existing table or row is modified.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0017_provenance_metadata"
down_revision = "0016_farmer_storage_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "provenance_metadata",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("entity_type", sa.String(64), nullable=False),
        sa.Column("entity_id", sa.String(64), nullable=False),
        sa.Column("source_name", sa.String(255), nullable=True),
        sa.Column("source_url", sa.String(512), nullable=True),
        sa.Column("source_reference", sa.String(255), nullable=True),
        sa.Column("observed_at", sa.DateTime, nullable=True),
        sa.Column("retrieved_at", sa.DateTime, nullable=True),
        sa.Column("last_verified_at", sa.DateTime, nullable=True),
        sa.Column("verification_status", sa.String(48), nullable=False),
        sa.Column("data_origin", sa.String(48), nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column(
            "created_by_user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("entity_type", "entity_id", name="uq_provenance_entity"),
    )
    op.create_index("ix_provenance_entity_type", "provenance_metadata", ["entity_type"])
    op.create_index("ix_provenance_entity_id", "provenance_metadata", ["entity_id"])
    op.create_index("ix_provenance_status", "provenance_metadata", ["verification_status"])


def downgrade() -> None:
    op.drop_index("ix_provenance_status", table_name="provenance_metadata")
    op.drop_index("ix_provenance_entity_id", table_name="provenance_metadata")
    op.drop_index("ix_provenance_entity_type", table_name="provenance_metadata")
    op.drop_table("provenance_metadata")
