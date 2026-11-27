"""Produce listing service."""
from __future__ import annotations

import secrets
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.enums import ListingStatus, QualityGrade
from backend.app.database.domain.identity import FarmerProfile
from backend.app.schemas.listings import ListingCreate, ListingOut, ListingUpdate
from backend.app.services.crops_service import CropsService

UNIT_TO_KG = {"kg": 1.0, "quintal": 100.0, "tonne": 1000.0, "ton": 1000.0}
FRESHNESS_TO_SCORE = {"Fresh": 85.0, "Moderate": 60.0, "Poor": 30.0}


def _code() -> str:
    return f"PL-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def _farmer(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def _to_kg(quantity: float, unit: str) -> float:
    factor = UNIT_TO_KG.get((unit or "kg").lower())
    if factor is None:
        raise ValueError("Invalid unit. Use kg, quintal or tonne.")
    return quantity * factor


def _grade_enum(value: Optional[str]) -> Optional[QualityGrade]:
    if not value:
        return None
    v = value.strip().upper()
    if v in ("A", "B", "C"):
        return QualityGrade(v)
    if v in ("NOT_GRADED", "NONE", "UNGRADED"):
        return None
    try:
        return QualityGrade(value)
    except ValueError:
        return None


class ListingsService:
    @staticmethod
    def create_listing(db: Session, user_id: int, payload: ListingCreate) -> ProduceListing:
        farmer = _farmer(db, user_id)
        if farmer is None:
            raise ValueError("Farmer profile not found.")
        if payload.harvest_date and payload.harvest_date > date.today():
            raise ValueError("Harvest date cannot be in the future.")
        if payload.grade and payload.grade.strip().upper() not in ("A", "B", "C", "NOT_GRADED", "NONE", "UNGRADED"):
            raise ValueError("Invalid grade. Use A, B, C or not graded.")
        if payload.freshness and payload.freshness not in ("Fresh", "Moderate", "Poor", "Unavailable"):
            raise ValueError("Invalid freshness value.")
        if payload.status and payload.status not in ("draft", "active"):
            raise ValueError("Invalid initial status.")
        # The crop must exist in the real crop registry (never a fabricated crop).
        if CropsService.get_crop_by_id(payload.crop_id) is None:
            raise ValueError("Invalid crop_id. Choose from the registered crop registry.")

        qty_kg = _to_kg(payload.quantity, payload.unit)
        status_val = ListingStatus(payload.status) if payload.status else ListingStatus.ACTIVE
        listing = ProduceListing(
            listing_code=_code(),
            farmer_id=farmer.id,
            crop_id=payload.crop_id,
            variety=payload.variety,
            quantity_kg=qty_kg,
            quantity_original=payload.quantity,
            unit=payload.unit.lower() if payload.unit else "kg",
            grade=_grade_enum(payload.grade),
            freshness_score=FRESHNESS_TO_SCORE.get(payload.freshness) if payload.freshness in FRESHNESS_TO_SCORE else None,
            freshness_label=payload.freshness if payload.freshness and payload.freshness != "Unavailable" else None,
            harvest_date=payload.harvest_date,
            state=payload.state or farmer.state,
            district=payload.district or farmer.district,
            asking_price_per_kg=payload.expected_price,
            status=status_val,
            notes=payload.description,
        )
        db.add(listing)
        db.commit()
        db.refresh(listing)
        return listing

    @staticmethod
    def list_mine(db: Session, user_id: int, page: int = 1, page_size: int = 20) -> Tuple[int, List[ProduceListing]]:
        farmer = _farmer(db, user_id)
        if farmer is None:
            return 0, []
        q = db.query(ProduceListing).filter(ProduceListing.farmer_id == farmer.id)
        total = q.count()
        items = q.order_by(ProduceListing.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return total, items

    @staticmethod
    def get_mine(db: Session, user_id: int, listing_id: int) -> Optional[ProduceListing]:
        farmer = _farmer(db, user_id)
        if farmer is None:
            return None
        return db.query(ProduceListing).filter(
            ProduceListing.id == listing_id, ProduceListing.farmer_id == farmer.id
        ).first()

    @staticmethod
    def update_mine(db: Session, user_id: int, listing_id: int, payload: ListingUpdate) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        if payload.variety is not None:
            listing.variety = payload.variety
        if payload.quantity is not None:
            unit = payload.unit or listing.unit or "kg"
            listing.quantity_kg = _to_kg(payload.quantity, unit)
            listing.quantity_original = payload.quantity
            listing.unit = unit.lower()
            if listing.quantity_kg <= 0:
                raise ValueError("Quantity must be greater than zero.")
        if payload.unit is not None and payload.quantity is None:
            listing.unit = payload.unit.lower()
        if payload.grade is not None:
            # _grade_enum maps "NOT_GRADED"/None-like values to QualityGrade.NOT_GRADED (i.e. no grade).
            listing.grade = _grade_enum(payload.grade)
        if payload.freshness is not None:
            if payload.freshness == "Unavailable":
                listing.freshness_label = None
                listing.freshness_score = None
            else:
                listing.freshness_label = payload.freshness
                listing.freshness_score = FRESHNESS_TO_SCORE.get(payload.freshness)
        if payload.harvest_date is not None:
            if payload.harvest_date > date.today():
                raise ValueError("Harvest date cannot be in the future.")
            listing.harvest_date = payload.harvest_date
        if payload.expected_price is not None:
            listing.asking_price_per_kg = payload.expected_price
        if payload.description is not None:
            listing.notes = payload.description
        if payload.state is not None:
            listing.state = payload.state
        if payload.district is not None:
            listing.district = payload.district
        db.commit()
        db.refresh(listing)
        return listing

    @staticmethod
    def deactivate(db: Session, user_id: int, listing_id: int) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        if listing.status == ListingStatus.SOLD:
            raise ValueError("Sold listings cannot be deactivated.")
        listing.status = ListingStatus.INACTIVE
        db.commit()
        db.refresh(listing)
        return listing

    @staticmethod
    def activate(db: Session, user_id: int, listing_id: int) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        if listing.quantity_kg <= 0:
            raise ValueError("Cannot activate a listing with zero quantity.")
        if listing.status == ListingStatus.SOLD:
            raise ValueError("Sold listings cannot be reactivated without correction.")
        listing.status = ListingStatus.ACTIVE
        db.commit()
        db.refresh(listing)
        return listing

    @staticmethod
    def mark_sold(db: Session, user_id: int, listing_id: int) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        listing.status = ListingStatus.SOLD
        db.commit()
        db.refresh(listing)
        return listing

    @staticmethod
    def list_for_buyers(
        db: Session,
        crop_id: Optional[str] = None,
        variety: Optional[str] = None,
        grade: Optional[str] = None,
        freshness: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_qty: Optional[float] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[int, List[ProduceListing]]:
        q = db.query(ProduceListing).filter(
            ProduceListing.status.in_([ListingStatus.ACTIVE, ListingStatus.PARTIALLY_AVAILABLE])
        )
        if crop_id:
            q = q.filter(ProduceListing.crop_id == crop_id)
        if variety:
            q = q.filter(ProduceListing.variety.ilike(f"%{variety}%"))
        if grade:
            q = q.filter(ProduceListing.grade == grade.upper())
        if freshness:
            q = q.filter(ProduceListing.freshness_label == freshness)
        if state:
            q = q.filter(ProduceListing.state.ilike(f"%{state}%"))
        if district:
            q = q.filter(ProduceListing.district.ilike(f"%{district}%"))
        if min_price is not None:
            q = q.filter(ProduceListing.asking_price_per_kg >= min_price)
        if max_price is not None:
            q = q.filter(ProduceListing.asking_price_per_kg <= max_price)
        if min_qty is not None:
            q = q.filter(ProduceListing.quantity_kg >= min_qty)
        # Expire stale listings by harvest age (30-day rule) without a scheduler.
        from datetime import date, timedelta
        cutoff = date.today() - timedelta(days=30)
        q = q.filter((ProduceListing.harvest_date.is_(None)) | (ProduceListing.harvest_date >= cutoff))
        total = q.count()
        items = q.order_by(ProduceListing.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return total, items

    @staticmethod
    def to_out(l: ProduceListing) -> ListingOut:
        return ListingOut(
            id=l.id,
            listing_code=l.listing_code,
            farmer_id=l.farmer_id,
            crop_id=l.crop_id,
            variety=l.variety,
            quantity_kg=l.quantity_kg,
            quantity=getattr(l, "quantity_original", None),
            unit=getattr(l, "unit", None) or "kg",
            grade=l.grade.value if hasattr(l.grade, "value") else (l.grade if l.grade else None),
            freshness_score=l.freshness_score,
            freshness_label=getattr(l, "freshness_label", None),
            harvest_date=l.harvest_date,
            state=l.state,
            district=l.district,
            asking_price_per_kg=l.asking_price_per_kg,
            status=l.status.value if hasattr(l.status, "value") else str(l.status),
            notes=l.notes,
            quality_analysis_id=l.quality_analysis_id,
            created_at=l.created_at.isoformat() if l.created_at else "",
            updated_at=l.updated_at.isoformat() if l.updated_at else "",
        )