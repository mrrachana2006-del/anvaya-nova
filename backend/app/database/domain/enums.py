"""
Shared enumerations for the ANVAYA NOVA platform.

All enums are stored as *values* (lower-case, snake_case) in a portable VARCHAR column with a
CHECK constraint (`native_enum=False`), which keeps SQLite and PostgreSQL behaviour identical.
"""
from __future__ import annotations

import enum
from typing import Any

import sqlalchemy as sa


class StrEnum(str, enum.Enum):
    """String enum whose ``str()`` is the value (Python 3.11 friendly backport)."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return str(self.value)


def enum_col(enum_cls: type[enum.Enum], name: str, length: int = 32) -> sa.Enum:
    """Build a portable Enum column type storing member *values*."""
    return sa.Enum(
        enum_cls,
        name=name,
        native_enum=False,
        length=length,
        values_callable=lambda members: [str(m.value) for m in members],
        validate_strings=True,
    )


# --------------------------------------------------------------------------- #
# Identity
# --------------------------------------------------------------------------- #
class UserRole(StrEnum):
    FARMER = "farmer"
    BUYER = "buyer"
    ADMIN = "admin"


class VerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class ProvenanceStatus(StrEnum):
    """Standardised data-trust labels used across modules (Phase 1)."""

    VERIFIED_OFFICIAL = "VERIFIED_OFFICIAL"
    VERIFIED_RESEARCH = "VERIFIED_RESEARCH"
    REAL_TIME = "REAL_TIME"
    LATEST_AVAILABLE = "LATEST_AVAILABLE"
    FARMER_ENTERED = "FARMER_ENTERED"
    USER_ENTERED = "USER_ENTERED"
    EXPERT_VERIFIED = "EXPERT_VERIFIED"
    ESTIMATE = "ESTIMATE"
    DEMONSTRATION = "DEMONSTRATION"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    STALE = "STALE"


class DataOrigin(StrEnum):
    USER_REGISTERED = "user_registered"
    DEMONSTRATION = "demonstration"


# --------------------------------------------------------------------------- #
# Crops & produce
# --------------------------------------------------------------------------- #
class CropCategory(StrEnum):
    CEREALS = "Cereals"
    FRUITS = "Fruits"
    VEGETABLES = "Vegetables"


class QualityGrade(StrEnum):
    A = "A"
    B = "B"
    C = "C"
    REJECT = "Reject"


class ListingStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    MATCHED = "matched"
    SOLD = "sold"
    WITHDRAWN = "withdrawn"
    INACTIVE = "inactive"
    PARTIALLY_AVAILABLE = "partially_available"
    EXPIRED = "expired"


class AnalysisSource(StrEnum):
    AI_TOMATO = "ai_tomato"
    MANUAL_DECLARED = "manual_declared"


class AnalysisStatus(StrEnum):
    COMPLETED = "completed"
    MODEL_UNAVAILABLE = "model_unavailable"
    INVALID_IMAGE = "invalid_image"


# --------------------------------------------------------------------------- #
# Market
# --------------------------------------------------------------------------- #
class Provenance(StrEnum):
    LIVE = "live"
    DELAYED = "delayed"
    HISTORICAL = "historical"
    CACHED = "cached"
    DEMONSTRATION = "demonstration"


class IngestionStatus(StrEnum):
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    NO_CREDENTIALS = "no_credentials"


class AlertRuleType(StrEnum):
    SURGE = "surge"
    DROP = "drop"


# --------------------------------------------------------------------------- #
# Commerce
# --------------------------------------------------------------------------- #
class IndustryCategory(StrEnum):
    FOOD_PROCESSING = "food_processing"
    FLOUR_MILL = "flour_mill"
    RICE_MILL = "rice_mill"
    OIL_PROCESSING = "oil_processing"
    FRUIT_PROCESSING = "fruit_processing"
    VEGETABLE_PROCESSING = "vegetable_processing"
    DEHYDRATION = "dehydration"
    PULP_AND_PUREE = "pulp_and_puree"
    WHOLESALE_BUYER = "wholesale_buyer"
    RETAIL_BUYER = "retail_buyer"


class RetailChannel(StrEnum):
    """Where a farmer intends to sell directly to consumers or small buyers."""

    DIRECT_CONSUMER = "direct_consumer"
    LOCAL_RETAILER = "local_retailer"
    SUPERMARKET = "supermarket"
    ONLINE_MARKETPLACE = "online_marketplace"
    FARM_GATE = "farm_gate"


class RetailPriceProvenance(StrEnum):
    """How a retail price reference came to exist."""

    VERIFIED_REFERENCE = "VERIFIED_REFERENCE"


class ProcurementStatus(StrEnum):
    # Buyer-submitted interest -> farmer response lifecycle for Phase 3.2.2.1.
    PENDING = "pending"
    WITHDRAWN = "withdrawn"
    DECLINED = "declined"
    # Legacy commercial statuses kept for the later offers/contracts workflow.
    OPEN = "open"
    OFFERS_RECEIVED = "offers_received"
    ACCEPTED = "accepted"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class OfferStatus(StrEnum):
    # Phase 3.2.2.2 negotiation lifecycle.
    PENDING = "pending"
    COUNTERED = "countered"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"
    # Legacy statuses kept for backwards compatibility with older rows.
    SUBMITTED = "submitted"
    SHORTLISTED = "shortlisted"
    REJECTED = "rejected"


class ContractStatus(StrEnum):
    # Phase 3.2.2.3 confirmation lifecycle.
    GENERATED = "generated"
    PENDING_CONFIRMATION = "pending_confirmation"
    PARTIALLY_CONFIRMED = "partially_confirmed"
    CONFIRMED = "confirmed"
    # Legacy commercial statuses kept so existing rows and later phases stay readable.
    DRAFT = "draft"
    ACTIVE = "active"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    SETTLED = "settled"
    CANCELLED = "cancelled"


class DeliveryStatus(StrEnum):
    # Phase 3.2.2.4 delivery lifecycle (legacy values retained for historical rows).
    SCHEDULED = "scheduled"
    READY_FOR_DISPATCH = "ready_for_dispatch"
    DISPATCHED = "dispatched"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    PARTIALLY_RECEIVED = "partially_received"
    RECEIVED = "received"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class PaymentStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    PAID = "paid"
    FAILED = "failed"


# --------------------------------------------------------------------------- #
# Agricultural intelligence
# --------------------------------------------------------------------------- #
class StorageType(StrEnum):
    AMBIENT = "ambient"
    COLD = "cold"
    CONTROLLED_ATMOSPHERE = "controlled_atmosphere"
    ZECC = "zecc"


class VerificationTier(StrEnum):
    """How much trust a displayed agricultural claim deserves."""

    STATUTORY_REQUIREMENT = "statutory_requirement"
    VERIFIED_RESEARCH = "verified_research"
    PROCESS_RECOMMENDATION = "process_recommendation"
    EXPERIMENTAL_VALUE = "experimental_value"
    PENDING_VERIFICATION = "pending_verification"
    DEMONSTRATION = "demonstration"


# --------------------------------------------------------------------------- #
# Platform
# --------------------------------------------------------------------------- #
class NotificationSeverity(StrEnum):
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    CRITICAL = "critical"


__all__ = [name for name in dir() if name[0].isupper() and not name.startswith("_")]
