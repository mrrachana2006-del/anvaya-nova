"""Baseline: adopt the pre-existing reference schema without touching its data.

This revision is intentionally non-destructive. It:
  1. creates any *missing* table registered on the SQLAlchemy metadata (fresh installs), and
  2. adds the additive platform columns to the legacy ``crops`` table if they are absent.

Nothing is dropped, renamed or updated.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-11-15
"""
from __future__ import annotations

import logging

import sqlalchemy as sa
from alembic import op

import backend.app.database.domain  # noqa: F401  (registers every table)
from backend.app.database.session import Base

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.anvaya")

# Columns added to the legacy crops table by the platform upgrade.
CROP_PLATFORM_COLUMNS: list[tuple[str, sa.Column]] = [
    ("category", sa.Column("category", sa.String(length=32), nullable=True)),
    ("ai_supported", sa.Column("ai_supported", sa.Boolean(), nullable=False, server_default="0")),
    ("is_active", sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1")),
    ("default_grading_standard_id", sa.Column("default_grading_standard_id", sa.String(length=64), nullable=True)),
    ("image_url", sa.Column("image_url", sa.String(length=512), nullable=True)),
    ("description", sa.Column("description", sa.Text(), nullable=True)),
]


def upgrade() -> None:
    bind = op.get_bind()

    # 1. Create every missing table (idempotent: existing tables are skipped untouched).
    Base.metadata.create_all(bind=bind)
    logger.info("Baseline schema ensured.")

    # 2. Backfill additive columns on a legacy crops table.
    inspector = sa.inspect(bind)
    if inspector.has_table("crops"):
        existing = {col["name"] for col in inspector.get_columns("crops")}
        for name, column in CROP_PLATFORM_COLUMNS:
            if name not in existing:
                op.add_column("crops", column)
                logger.info("Added crops.%s", name)

        index_names = {idx["name"] for idx in sa.inspect(bind).get_indexes("crops")}
        if "ix_crops_category" not in index_names:
            op.create_index("ix_crops_category", "crops", ["category"], unique=False)


def downgrade() -> None:
    """Deliberately a no-op.

    Downgrading would destroy reference data and, on a legacy install, remove columns that hold
    operator-entered values. Restore from ``backend/backups/`` instead.
    """
    logger.warning("0001_baseline downgrade is a no-op; restore from a database backup if needed.")
