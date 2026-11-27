"""
SQLAlchemy Relational Database Models
"""
from sqlalchemy import Boolean, Column, Integer, String, Float, Text
from backend.app.database.session import Base

class CropModel(Base):
    __tablename__ = "crops"
    
    id = Column(Integer, primary_key=True, index=True)
    crop_id = Column(String(64), unique=True, index=True, nullable=False)
    common_name = Column(String(128), nullable=False)
    scientific_name = Column(String(128), nullable=False)
    botanical_classification = Column(String(255), nullable=False)
    commercial_classification = Column(String(255), nullable=False)
    agronomic_group = Column(String(64), nullable=False)
    family = Column(String(128), nullable=True)
    source_name = Column(String(255), nullable=False)
    source_url = Column(String(512), nullable=False)
    provenance_type = Column(String(64), nullable=False)
    verification_status = Column(String(64), nullable=False)
    # --- additive platform columns (nullable so pre-existing rows stay valid) ---
    category = Column(String(32), nullable=True, index=True)
    ai_supported = Column(Boolean, nullable=False, default=False, server_default="0")
    is_active = Column(Boolean, nullable=False, default=True, server_default="1")
    default_grading_standard_id = Column(String(64), nullable=True)
    image_url = Column(String(512), nullable=True)
    description = Column(Text, nullable=True)

class GradingStandardModel(Base):
    __tablename__ = "grading_standards"
    
    id = Column(Integer, primary_key=True, index=True)
    standard_id = Column(String(64), unique=True, index=True, nullable=False)
    crop_id = Column(String(64), index=True, nullable=False)
    standard_type = Column(String(64), nullable=False)
    governing_body = Column(String(255), nullable=False)
    standard_name = Column(String(255), nullable=False)
    gazette_or_protocol_reference = Column(String(255), nullable=True)
    legal_applicability = Column(Text, nullable=True)
    source_name = Column(String(255), nullable=False)
    source_url = Column(String(512), nullable=False)
    provenance_type = Column(String(64), nullable=False)
    verification_status = Column(String(64), nullable=False)

class MarketRecordModel(Base):
    __tablename__ = "market_records"
    
    id = Column(Integer, primary_key=True, index=True)
    state = Column(String(64), nullable=False)
    district = Column(String(64), nullable=False)
    market = Column(String(128), nullable=False)
    commodity = Column(String(64), nullable=False)
    variety = Column(String(64), nullable=False)
    arrival_date = Column(String(16), nullable=False)
    min_price = Column(Float, nullable=False)
    max_price = Column(Float, nullable=False)
    modal_price = Column(Float, nullable=False)
    arrivals_qtl = Column(Float, nullable=False)
    source_name = Column(String(255), nullable=False)
    source_url = Column(String(512), nullable=False)
    collected_at = Column(String(64), nullable=False)
    published_at = Column(String(64), nullable=True)
    provenance_type = Column(String(64), nullable=False)
    verification_status = Column(String(64), nullable=False)
    source_resource_id = Column(String(128), nullable=True)
    retrieved_at = Column(String(64), nullable=True)
    quality_flags = Column(Text, nullable=True)

class DataSourceMetadataModel(Base):
    __tablename__ = "data_source_metadata"
    
    id = Column(Integer, primary_key=True, index=True)
    resource_id = Column(String(128), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False)
    ministry = Column(String(255), nullable=True)
    department = Column(String(255), nullable=True)
    api_endpoint = Column(String(512), nullable=False)
    license = Column(String(128), nullable=False)
    verification_status = Column(String(64), nullable=False)
    provenance_type = Column(String(64), nullable=False)
    frequency_of_update = Column(String(128), nullable=True)

