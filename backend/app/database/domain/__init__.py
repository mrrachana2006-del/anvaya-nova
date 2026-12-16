"""
Domain model package.

Importing this package registers every table on the shared SQLAlchemy ``Base`` metadata, which is
what Alembic autogenerate and ``init_db.create_all`` rely on. The four original reference models
live in ``backend.app.database.models`` and are re-exported here for convenience.
"""
from backend.app.database.models import (  # noqa: F401  (re-exported)
    CropModel,
    DataSourceMetadataModel,
    GradingStandardModel,
    MarketRecordModel,
)
from backend.app.database.domain.agriculture import (  # noqa: F401
    AIPrediction,
    CropVariety,
    FarmerStorageRecord,
    PostHarvestProtocol,
    ProduceListing,
    ProduceListingEvent,
    QualityAnalysis,
    StorageInspection,
    StorageRecommendation,
    ValueAddedProduct,
)
from backend.app.database.domain.b2c import (  # noqa: F401
    B2CSellingPlan,
    RetailPriceReference,
)
from backend.app.database.domain.commerce import (  # noqa: F401
    BuyerOffer,
    Contract,
    DecisionScenario,
    Delivery,
    ProcurementRequest,
    Settlement,
    Transaction,
)
from backend.app.database.domain.enquiries import (  # noqa: F401
    IndustryEnquiry,
    IndustryEnquiryEvent,
)
from backend.app.database.domain.negotiations import (  # noqa: F401
    EnquiryNegotiation,
    EnquiryNegotiationEvent,
    EnquiryProposal,
    ProcurementAgreement,
    ProcurementAgreementEvent,
)
from backend.app.database.domain.identity import (  # noqa: F401
    BuyerProfile,
    FarmerCrop,
    FarmerProfile,
    Industry,
    IndustryRequirement,
    IndustryRequirementEvent,
    IndustryVerificationEvent,
    RefreshToken,
    User,
)
from backend.app.database.domain.market import (  # noqa: F401
    MarketAlert,
    MarketIngestionRun,
)
from backend.app.database.domain.provenance import ProvenanceMetadataRecord  # noqa: F401
from backend.app.database.domain.platform import (  # noqa: F401
    AuditLog,
    Notification,
    SystemSetting,
)

__all__ = [
    # reference
    "CropModel",
    "GradingStandardModel",
    "MarketRecordModel",
    "DataSourceMetadataModel",
    # identity
    "User",
    "RefreshToken",
    "FarmerProfile",
    "FarmerCrop",
    "BuyerProfile",
    "Industry",
    "IndustryRequirement",
    "IndustryRequirementEvent",
    "IndustryVerificationEvent",
    "IndustryEnquiry",
    "IndustryEnquiryEvent",
    # Stage 6.6 negotiation and agreements
    "EnquiryNegotiation",
    "EnquiryProposal",
    "EnquiryNegotiationEvent",
    "ProcurementAgreement",
    "ProcurementAgreementEvent",
    # agriculture
    "CropVariety",
    "ProduceListing",
    "QualityAnalysis",
    "AIPrediction",
    "StorageRecommendation",
    "PostHarvestProtocol",
    "ValueAddedProduct",
    "FarmerStorageRecord",
    "StorageInspection",
    # market
    "MarketIngestionRun",
    "MarketAlert",
    "ProvenanceMetadataRecord",
    # b2c (Phase C)
    "RetailPriceReference",
    "B2CSellingPlan",
    # commerce
    "DecisionScenario",
    "ProcurementRequest",
    "BuyerOffer",
    "Contract",
    "Delivery",
    "Transaction",
    "Settlement",
    # platform
    "Notification",
    "AuditLog",
    "SystemSetting",
]
