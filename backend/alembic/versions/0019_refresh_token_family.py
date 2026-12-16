"""Phase 5.1 (SEC-04): refresh-token family identification.

Additive migration. Every pre-existing refresh-token row is preserved and grouped into one
generated legacy family per user (active, revoked and expired rows alike) so those sessions keep
working after the upgrade. New tokens carry their family in both the signed JWT and this column.
"""
from __future__ import annotations

import uuid

import sqlalchemy as sa
from alembic import op

revision = "0019_refresh_token_family"
down_revision = "0018_market_ingestion_enhancements"
branch_labels = None
depends_on = None

_FAMILY_INDEX = "ix_refresh_tokens_family_id"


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


def upgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("refresh_tokens"):
        return

    # 0001_baseline uses Base.metadata.create_all(), so a fresh install already has the column
    # (and its index) when 0019 runs. Only mutate databases that predate SEC-04.
    if not _has_column(bind, "refresh_tokens", "family_id"):
        with op.batch_alter_table("refresh_tokens") as batch_op:
            batch_op.add_column(sa.Column("family_id", sa.String(length=64), nullable=True))

    # One legacy family per user, covering every historical row for that user. A deterministic,
    # user-scoped prefix makes accidental cross-user sharing impossible; the random suffix avoids
    # a guessable identifier. Nothing is deleted and no revocation/expiry value is touched.
    rows = bind.execute(
        sa.text(
            "SELECT DISTINCT user_id FROM refresh_tokens WHERE family_id IS NULL"
        )
    ).fetchall()
    for (user_id,) in rows:
        legacy_family = f"legacy-{user_id}-{uuid.uuid4().hex}"
        bind.execute(
            sa.text(
                "UPDATE refresh_tokens SET family_id = :family_id "
                "WHERE user_id = :user_id AND family_id IS NULL"
            ),
            {"family_id": legacy_family, "user_id": user_id},
        )

    # Enforce the invariant for upgraded databases. Fresh installs already have NOT NULL from the
    # model, so this only runs when the column was added above.
    if _has_column(bind, "refresh_tokens", "family_id"):
        columns = {col["name"]: col for col in sa.inspect(bind).get_columns("refresh_tokens")}
        if columns["family_id"].get("nullable", True):
            with op.batch_alter_table("refresh_tokens") as batch_op:
                batch_op.alter_column(
                    "family_id", existing_type=sa.String(length=64), nullable=False
                )

    if not _has_index(bind, "refresh_tokens", _FAMILY_INDEX):
        op.create_index(_FAMILY_INDEX, "refresh_tokens", ["family_id"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    if not _has_column(bind, "refresh_tokens", "family_id"):
        return

    if _has_index(bind, "refresh_tokens", _FAMILY_INDEX):
        op.drop_index(_FAMILY_INDEX, table_name="refresh_tokens")

    with op.batch_alter_table("refresh_tokens") as batch_op:
        batch_op.drop_column("family_id")
