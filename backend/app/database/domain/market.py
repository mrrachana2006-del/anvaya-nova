"""
Market ingestion bookkeeping and farmer price alerts.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import relationship

from backend.app.database.session import Base
from backend.app.database.domain.base import CROP_FK, TimestampMixin, utcnow
from backend.app.database.domain.enums import (
    AlertRuleType,
    IngestionStatus,
    enum_col,
)


class MarketIngestionRun(Base):
    """Audit record for every attempted Agmarknet/OGD pull or CSV import."""

    __tablename__ = "market_ingestion_runs"

    id = sa.Column(sa.Integer, primary_key=True)
    source_id = sa.Column(
        sa.Integer, sa.ForeignKey("data_source_metadata.id", ondelete="SET NULL"), nullable=True
    )
    trigger = sa.Column(sa.String(32), nullable=False, default="manual")  # manual|cli|import
    started_at = sa.Column(sa.DateTime, nullable=False, default=utcnow)
    finished_at = sa.Column(sa.DateTime, nullable=True)
    records_fetched = sa.Column(sa.Integer, nullable=False, default=0)
    records_inserted = sa.Column(sa.Integer, nullable=False, default=0)
    records_skipped = sa.Column(sa.Integer, nullable=False, default=0)
    status = sa.Column(
        enum_col(IngestionStatus, "ingestion_status", 24),
        nullable=False,
        default=IngestionStatus.RUNNING,
        index=True,
    )
    message = sa.Column(sa.Text, nullable=True)
    error_message = sa.Column(sa.Text, nullable=True)
    requested_records = sa.Column(sa.Integer, nullable=False, default=0)
    duplicate_records = sa.Column(sa.Integer, nullable=False, default=0)
    rejected_records = sa.Column(sa.Integer, nullable=False, default=0)
    failed_requests = sa.Column(sa.Integer, nullable=False, default=0)
    latest_observation_date = sa.Column(sa.String(16), nullable=True)
    details_json = sa.Column(sa.Text, nullable=True)

    source = relationship("DataSourceMetadataModel")


class MarketAlert(Base, TimestampMixin):
    __tablename__ = "market_alerts"

    id = sa.Column(sa.Integer, primary_key=True)
    user_id = sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    crop_id = sa.Column(sa.String(64), sa.ForeignKey(CROP_FK), nullable=False, index=True)
    market = sa.Column(sa.String(128), nullable=True)
    rule_type = sa.Column(enum_col(AlertRuleType, "alert_rule_type", 16), nullable=False)
    threshold_value = sa.Column(sa.Float, nullable=False)
    is_active = sa.Column(sa.Boolean, nullable=False, default=True)
    last_triggered_at = sa.Column(sa.DateTime, nullable=True)
