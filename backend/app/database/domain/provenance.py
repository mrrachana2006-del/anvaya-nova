"""Generic provenance metadata for external agricultural/commercial records (Phase 1).

This table deliberately complements existing per-record source fields (e.g. market_records has
source_name/source_url/collected_at) rather than duplicating them. It allows an administrator to
attach an explicit, standardised provenance statement to any entity without altering many tables.
"""
from __future__ import annotations

import sqlalchemy as sa

from backend.app.database.domain.base import TimestampMixin
from backend.app.database.session import Base


class ProvenanceMetadataRecord(Base, TimestampMixin):
    __tablename__ = "provenance_metadata"

    id = sa.Column(sa.Integer, primary_key=True)
    entity_type = sa.Column(sa.String(64), nullable=False, index=True)
    entity_id = sa.Column(sa.String(64), nullable=False, index=True)
    source_name = sa.Column(sa.String(255), nullable=True)
    source_url = sa.Column(sa.String(512), nullable=True)
    source_reference = sa.Column(sa.String(255), nullable=True)
    observed_at = sa.Column(sa.DateTime, nullable=True)
    retrieved_at = sa.Column(sa.DateTime, nullable=True)
    last_verified_at = sa.Column(sa.DateTime, nullable=True)
    verification_status = sa.Column(sa.String(48), nullable=False, index=True)
    data_origin = sa.Column(sa.String(48), nullable=True)
    notes = sa.Column(sa.Text, nullable=True)
    created_by_user_id = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        sa.UniqueConstraint("entity_type", "entity_id", name="uq_provenance_entity"),
    )
