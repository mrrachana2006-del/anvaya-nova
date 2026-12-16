"""Reconcile already-migrated databases with the head SQLAlchemy metadata.

Historical migrations created several tables with a different physical shape than
the current ORM metadata:

* ``delivery_acknowledgements`` never gained the ``updated_at`` column that
  ``TimestampMixin`` requires;
* ``produce_listings.unit`` was added as nullable before the model tightened it
  to ``NOT NULL``;
* several tables were indexed with ad-hoc names (for example
  ``ix_provenance_entity_type``) while the ORM declares ``index=True`` columns
  whose canonical index names are ``ix_<table>_<column>``.

Fresh installs are created directly from metadata and already have the correct
shape; only databases built by the historical Alembic chain differ. This
forward-only migration brings those databases to the metadata shape without
rewriting any migration that has already been applied and without dropping or
renaming an existing object.

Everything is guarded so the migration is idempotent and safe on a database that
already matches head metadata (for example a fresh bootstrap schema).

Downgrade is intentionally refused. Reverting the physical reconciliation would
reintroduce the exact drift this migration exists to remove, and SQLite cannot
reliably rebuild several of these tables back to their weaker historical shape.
Restore the verified pre-upgrade backup instead (see ``backend/README.md``).
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0020_reconcile_schema_history"
down_revision = "0019_refresh_token_family"
branch_labels = None
depends_on = None


def _has_column(bind: sa.engine.Connection, table: str, column: str) -> bool:
    inspector = sa.inspect(bind)
    if not inspector.has_table(table):
        return False
    return column in {col["name"] for col in inspector.get_columns(table)}


def _has_index(bind: sa.engine.Connection, table: str, index: str) -> bool:
    inspector = sa.inspect(bind)
    if not inspector.has_table(table):
        return False
    return index in {idx["name"] for idx in inspector.get_indexes(table)}


def _column_nullable(bind: sa.engine.Connection, table: str, column: str) -> bool:
    inspector = sa.inspect(bind)
    if not inspector.has_table(table):
        return False
    for col in inspector.get_columns(table):
        if col["name"] == column:
            return bool(col.get("nullable", True))
    return False


def _table_exists(bind: sa.engine.Connection, table: str) -> bool:
    return sa.inspect(bind).has_table(table)


def _should_create_index(bind: sa.engine.Connection, table: str, index: str) -> bool:
    """Create an index only when its table exists and the index is missing.

    Minimal databases used by isolated tests may not contain every historical
    table. Skipping those tables keeps this migration safe there; genuinely
    missing tables are still rejected by pre-upgrade verification before this
    migration runs, so this is not a way to bypass schema integrity checks.
    """
    if not _table_exists(bind, table):
        return False
    return not _has_index(bind, table, index)


def upgrade() -> None:
    bind = op.get_bind()

    # ------------------------------------------------------------------
    # 1. delivery_acknowledgements.updated_at (missing in the 0010 table)
    # ------------------------------------------------------------------
    if _table_exists(bind, "delivery_acknowledgements"):
        if not _has_column(bind, "delivery_acknowledgements", "updated_at"):
            op.add_column(
                "delivery_acknowledgements",
                sa.Column("updated_at", sa.DateTime(), nullable=True),
            )
        # Backfill before enforcing NOT NULL so existing rows are preserved.
        op.execute(
            sa.text(
                "UPDATE delivery_acknowledgements SET updated_at = created_at "
                "WHERE updated_at IS NULL"
            )
        )
        if _column_nullable(bind, "delivery_acknowledgements", "updated_at"):
            with op.batch_alter_table("delivery_acknowledgements") as batch_op:
                batch_op.alter_column(
                    "updated_at",
                    existing_type=sa.DateTime(),
                    nullable=False,
                )

    # ------------------------------------------------------------------
    # 2. produce_listings.unit must be NOT NULL with its existing default
    # ------------------------------------------------------------------
    if _table_exists(bind, "produce_listings") and _column_nullable(
        bind, "produce_listings", "unit"
    ):
        op.execute(
            sa.text("UPDATE produce_listings SET unit = 'kg' WHERE unit IS NULL")
        )
        with op.batch_alter_table("produce_listings") as batch_op:
            batch_op.alter_column(
                "unit",
                existing_type=sa.String(length=16),
                existing_server_default="kg",
                server_default="kg",
                nullable=False,
            )

    # ------------------------------------------------------------------
    # 3. Canonical ``index=True`` index names for historical tables.
    #
    # Only missing indexes are created. Existing ad-hoc indexes are left in
    # place: they are redundant but harmless, and dropping them here would add
    # destructive risk for no verification benefit.
    # ------------------------------------------------------------------
    if _should_create_index(bind, "b2c_selling_plans", "ix_b2c_selling_plans_created_at"):
        op.create_index(
            "ix_b2c_selling_plans_created_at", "b2c_selling_plans", ["created_at"]
        )
    if _should_create_index(bind, "b2c_selling_plans", "ix_b2c_selling_plans_farmer_id"):
        op.create_index(
            "ix_b2c_selling_plans_farmer_id", "b2c_selling_plans", ["farmer_id"]
        )
    if _should_create_index(bind, "b2c_selling_plans", "ix_b2c_selling_plans_listing_id"):
        op.create_index(
            "ix_b2c_selling_plans_listing_id",
            "b2c_selling_plans",
            ["listing_id"],
            unique=True,
        )
    if _should_create_index(
        bind, "delivery_acknowledgements", "ix_delivery_acknowledgements_created_at"
    ):
        op.create_index(
            "ix_delivery_acknowledgements_created_at",
            "delivery_acknowledgements",
            ["created_at"],
        )
    if _should_create_index(
        bind, "farmer_storage_records", "ix_farmer_storage_records_created_at"
    ):
        op.create_index(
            "ix_farmer_storage_records_created_at",
            "farmer_storage_records",
            ["created_at"],
        )
    if _should_create_index(
        bind, "farmer_storage_records", "ix_farmer_storage_records_crop_id"
    ):
        op.create_index(
            "ix_farmer_storage_records_crop_id",
            "farmer_storage_records",
            ["crop_id"],
        )
    if _should_create_index(
        bind, "farmer_storage_records", "ix_farmer_storage_records_farmer_id"
    ):
        op.create_index(
            "ix_farmer_storage_records_farmer_id",
            "farmer_storage_records",
            ["farmer_id"],
        )
    if _should_create_index(
        bind, "farmer_storage_records", "ix_farmer_storage_records_listing_id"
    ):
        op.create_index(
            "ix_farmer_storage_records_listing_id",
            "farmer_storage_records",
            ["listing_id"],
        )
    if _should_create_index(
        bind, "farmer_storage_records", "ix_farmer_storage_records_record_code"
    ):
        op.create_index(
            "ix_farmer_storage_records_record_code",
            "farmer_storage_records",
            ["record_code"],
            unique=True,
        )
    if _should_create_index(
        bind, "procurement_requests", "ix_procurement_requests_buyer_id"
    ):
        op.create_index(
            "ix_procurement_requests_buyer_id",
            "procurement_requests",
            ["buyer_id"],
        )
    if _should_create_index(
        bind, "provenance_metadata", "ix_provenance_metadata_created_at"
    ):
        op.create_index(
            "ix_provenance_metadata_created_at", "provenance_metadata", ["created_at"]
        )
    if _should_create_index(
        bind, "provenance_metadata", "ix_provenance_metadata_entity_id"
    ):
        op.create_index(
            "ix_provenance_metadata_entity_id", "provenance_metadata", ["entity_id"]
        )
    if _should_create_index(
        bind, "provenance_metadata", "ix_provenance_metadata_entity_type"
    ):
        op.create_index(
            "ix_provenance_metadata_entity_type",
            "provenance_metadata",
            ["entity_type"],
        )
    if _should_create_index(
        bind,
        "provenance_metadata",
        "ix_provenance_metadata_verification_status",
    ):
        op.create_index(
            "ix_provenance_metadata_verification_status",
            "provenance_metadata",
            ["verification_status"],
        )
    if _should_create_index(
        bind, "retail_price_references", "ix_retail_price_references_created_at"
    ):
        op.create_index(
            "ix_retail_price_references_created_at",
            "retail_price_references",
            ["created_at"],
        )
    if _should_create_index(
        bind, "retail_price_references", "ix_retail_price_references_crop_id"
    ):
        op.create_index(
            "ix_retail_price_references_crop_id",
            "retail_price_references",
            ["crop_id"],
        )
    if _should_create_index(
        bind, "retail_price_references", "ix_retail_price_references_district"
    ):
        op.create_index(
            "ix_retail_price_references_district",
            "retail_price_references",
            ["district"],
        )
    if _should_create_index(
        bind, "retail_price_references", "ix_retail_price_references_grade"
    ):
        op.create_index(
            "ix_retail_price_references_grade", "retail_price_references", ["grade"]
        )
    if _should_create_index(
        bind, "retail_price_references", "ix_retail_price_references_is_active"
    ):
        op.create_index(
            "ix_retail_price_references_is_active",
            "retail_price_references",
            ["is_active"],
        )
    if _should_create_index(
        bind, "retail_price_references", "ix_retail_price_references_observed_on"
    ):
        op.create_index(
            "ix_retail_price_references_observed_on",
            "retail_price_references",
            ["observed_on"],
        )
    if _should_create_index(
        bind, "retail_price_references", "ix_retail_price_references_state"
    ):
        op.create_index(
            "ix_retail_price_references_state", "retail_price_references", ["state"]
        )
    if _should_create_index(
        bind, "storage_inspections", "ix_storage_inspections_created_at"
    ):
        op.create_index(
            "ix_storage_inspections_created_at", "storage_inspections", ["created_at"]
        )
    if _should_create_index(
        bind, "storage_inspections", "ix_storage_inspections_record_id"
    ):
        op.create_index(
            "ix_storage_inspections_record_id", "storage_inspections", ["record_id"]
        )
    if _should_create_index(
        bind, "transactions", "ix_transactions_created_by_user_id"
    ):
        op.create_index(
            "ix_transactions_created_by_user_id",
            "transactions",
            ["created_by_user_id"],
        )
    if _should_create_index(bind, "transactions", "ix_transactions_delivery_id"):
        op.create_index(
            "ix_transactions_delivery_id", "transactions", ["delivery_id"]
        )


def downgrade() -> None:
    raise RuntimeError(
        "0020_reconcile_schema_history is forward-only. Reverting it would "
        "reintroduce the schema drift it removes and SQLite cannot safely rebuild "
        "these tables back to their historical shape. Restore the verified "
        "pre-upgrade backup instead (see backend/README.md)."
    )
