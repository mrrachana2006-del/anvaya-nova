"""
Common Pydantic Models & Provenance Contract
"""
from typing import Optional, Literal
from pydantic import BaseModel, HttpUrl

ProvenanceType = Literal[
    "REAL_DATA",
    "SIMULATED_DATA",
    "AI_PREDICTION",
    "USER_ENTERED_DATA",
    "UNAVAILABLE_DATA",
    "ESTIMATE",
]

VerificationStatus = Literal[
    "VERIFIED_OFFICIAL",
    "VERIFIED_RESEARCH",
    "EXPERIMENTAL_PROTOTYPE",
    "PENDING_VERIFICATION",
    "UNVERIFIED"
]

class ProvenanceMetadata(BaseModel):
    source_name: str
    source_url: str
    collected_at: str
    published_at: Optional[str] = None
    provenance_type: ProvenanceType
    verification_status: VerificationStatus
    unit: Optional[str] = None

