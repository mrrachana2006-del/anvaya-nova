"""
Common SQLAlchemy column mixins and helpers.
"""
from __future__ import annotations

from datetime import datetime, timezone

import sqlalchemy as sa


def utcnow() -> datetime:
    """Timezone-aware UTC timestamp (stored naive-UTC by SQLite, normalised on read)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TimestampMixin:
    """Adds created_at / updated_at with server-side defaults."""

    created_at = sa.Column(sa.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = sa.Column(sa.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class CodeMixin:
    """Adds a human-readable, externally visible business key."""

    code = sa.Column(sa.String(48), unique=True, nullable=False, index=True)


# Foreign-key targets (business keys, so services never leak surrogate ids)
CROP_FK = "crops.crop_id"
USER_FK = "users.id"


def money(precision: int = 12) -> sa.Numeric:
    """Numeric money/quantity column with deterministic scale."""
    return sa.Numeric(precision, 2, asdecimal=False)
