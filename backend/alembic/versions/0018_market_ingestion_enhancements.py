"""Phase 2: market ingestion run statistics and market-record provenance fields.

Additive only. Existing market records are not modified or deleted.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0018_market_ingestion_enhancements"
down_revision = "0017_provenance_metadata"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "market_ingestion_runs",
        sa.Column("requested_records", sa.Integer, nullable=False, server_default="0"),
    )
    op.add_column(
        "market_ingestion_runs",
        sa.Column("duplicate_records", sa.Integer, nullable=False, server_default="0"),
    )
    op.add_column(
        "market_ingestion_runs",
        sa.Column("rejected_records", sa.Integer, nullable=False, server_default="0"),
    )
    op.add_column(
        "market_ingestion_runs",
        sa.Column("failed_requests", sa.Integer, nullable=False, server_default="0"),
    )
    op.add_column(
        "market_ingestion_runs",
        sa.Column("latest_observation_date", sa.String(16), nullable=True),
    )
    op.add_column(
        "market_ingestion_runs",
        sa.Column("details_json", sa.Text, nullable=True),
    )

    op.add_column(
        "market_records",
        sa.Column("source_resource_id", sa.String(128), nullable=True),
    )
    op.add_column(
        "market_records",
        sa.Column("retrieved_at", sa.String(64), nullable=True),
    )
    op.add_column(
        "market_records",
        sa.Column("quality_flags", sa.Text, nullable=True),
    )
    op.create_index("ix_market_records_commodity", "market_records", ["commodity"])
    op.create_index("ix_market_records_arrival_date", "market_records", ["arrival_date"])
    op.create_index("ix_market_records_district", "market_records", ["district"])
    op.create_index("ix_market_records_market", "market_records", ["market"])


def downgrade() -> None:
    op.drop_index("ix_market_records_market", table_name="market_records")
    op.drop_index("ix_market_records_district", table_name="market_records")
    op.drop_index("ix_market_records_arrival_date", table_name="market_records")
    op.drop_index("ix_market_records_commodity", table_name="market_records")
    op.drop_column("market_records", "quality_flags")
    op.drop_column("market_records", "retrieved_at")
    op.drop_column("market_records", "source_resource_id")
    op.drop_column("market_ingestion_runs", "details_json")
    op.drop_column("market_ingestion_runs", "latest_observation_date")
    op.drop_column("market_ingestion_runs", "failed_requests")
    op.drop_column("market_ingestion_runs", "rejected_records")
    op.drop_column("market_ingestion_runs", "duplicate_records")
    op.drop_column("market_ingestion_runs", "requested_records")
