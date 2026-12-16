"""Stage 6.3 — farmer produce listing lifecycle, detail and history.

Additive, forward-only migration:

* listing detail/lifecycle columns on ``produce_listings`` (title, original
  price/unit, availability window, village/collection location, image paths,
  lifecycle timestamps and optimistic ``version``);
* an append-only ``produce_listing_events`` table for every transition/edit;
* a conservative data backfill that preserves the meaning of historical status
  values (``active`` becomes ``published`` and ``inactive`` becomes
  ``withdrawn``) and keeps the original asking price alongside the normalised
  per-kg value.

Every operation is guarded so the migration is idempotent on a fresh schema
created from SQLAlchemy metadata by ``0001_baseline``. Downgrade is refused
because listing history is audit data and cannot be safely discarded.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0023_farmer_listing_lifecycle"
down_revision = "0022_procurement_requirement_lifecycle"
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

    if _has_table(bind, "produce_listings"):
        if not _has_column(bind, "produce_listings", "title"):
            op.add_column(
                "produce_listings",
                sa.Column("title", sa.String(length=200), nullable=True),
            )
        if not _has_column(bind, "produce_listings", "price_original"):
            op.add_column(
                "produce_listings",
                sa.Column("price_original", sa.Numeric(12, 2), nullable=True),
            )
        if not _has_column(bind, "produce_listings", "price_unit"):
            op.add_column(
                "produce_listings",
                sa.Column(
                    "price_unit",
                    sa.String(length=16),
                    nullable=False,
                    server_default="INR_per_kg",
                ),
            )
        if not _has_column(bind, "produce_listings", "available_from"):
            op.add_column(
                "produce_listings",
                sa.Column("available_from", sa.Date(), nullable=True),
            )
        if not _has_column(bind, "produce_listings", "available_until"):
            op.add_column(
                "produce_listings",
                sa.Column("available_until", sa.Date(), nullable=True),
            )
        if not _has_column(bind, "produce_listings", "village"):
            op.add_column(
                "produce_listings",
                sa.Column("village", sa.String(length=120), nullable=True),
            )
        if not _has_column(bind, "produce_listings", "collection_location"):
            op.add_column(
                "produce_listings",
                sa.Column("collection_location", sa.String(length=255), nullable=True),
            )
        if not _has_column(bind, "produce_listings", "image_paths"):
            op.add_column(
                "produce_listings",
                sa.Column("image_paths", sa.Text(), nullable=True),
            )
        if not _has_column(bind, "produce_listings", "published_at"):
            op.add_column(
                "produce_listings",
                sa.Column("published_at", sa.DateTime(), nullable=True),
            )
        if not _has_column(bind, "produce_listings", "withdrawn_at"):
            op.add_column(
                "produce_listings",
                sa.Column("withdrawn_at", sa.DateTime(), nullable=True),
            )
        if not _has_column(bind, "produce_listings", "expired_at"):
            op.add_column(
                "produce_listings",
                sa.Column("expired_at", sa.DateTime(), nullable=True),
            )
        if not _has_column(bind, "produce_listings", "version"):
            op.add_column(
                "produce_listings",
                sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            )

        # Preserve the historical meaning of the legacy lifecycle values.
        op.execute(
            "UPDATE produce_listings SET status = 'published' WHERE status = 'active'"
        )
        op.execute(
            "UPDATE produce_listings SET status = 'withdrawn' WHERE status = 'inactive'"
        )
        op.execute(
            "UPDATE produce_listings SET "
            "price_original = asking_price_per_kg, price_unit = 'INR_per_kg' "
            "WHERE price_original IS NULL AND asking_price_per_kg IS NOT NULL"
        )
        op.execute(
            "UPDATE produce_listings SET version = 1 WHERE version IS NULL"
        )
        op.execute(
            "UPDATE produce_listings SET published_at = created_at "
            "WHERE published_at IS NULL AND status = 'published'"
        )

    if _has_table(bind, "produce_listings") and not _has_index(
        bind, "produce_listings", "ix_produce_listings_available_until"
    ):
        op.create_index(
            "ix_produce_listings_available_until",
            "produce_listings",
            ["available_until"],
        )

    if not _has_table(bind, "produce_listing_events"):
        op.create_table(
            "produce_listing_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "listing_id",
                sa.Integer(),
                sa.ForeignKey("produce_listings.id", ondelete="CASCADE"),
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
            sa.Column("changes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )

    if _has_table(bind, "produce_listing_events"):
        if not _has_index(
            bind, "produce_listing_events", "ix_produce_listing_events_listing_id"
        ):
            op.create_index(
                "ix_produce_listing_events_listing_id",
                "produce_listing_events",
                ["listing_id"],
            )
        if not _has_index(
            bind, "produce_listing_events", "ix_produce_listing_events_action"
        ):
            op.create_index(
                "ix_produce_listing_events_action",
                "produce_listing_events",
                ["action"],
            )
        if not _has_index(
            bind, "produce_listing_events", "ix_produce_listing_events_actor_user_id"
        ):
            op.create_index(
                "ix_produce_listing_events_actor_user_id",
                "produce_listing_events",
                ["actor_user_id"],
            )
        if not _has_index(
            bind, "produce_listing_events", "ix_produce_listing_events_created_at"
        ):
            op.create_index(
                "ix_produce_listing_events_created_at",
                "produce_listing_events",
                ["created_at"],
            )


def downgrade() -> None:
    raise RuntimeError(
        "0023_farmer_listing_lifecycle is forward-only. Produce listing events are "
        "append-only audit history and cannot be safely discarded. Restore the "
        "pre-upgrade backup instead (see backend/README.md)."
    )
